"""Clips reach the Scheduler by themselves only when its own switch is on, and
an edited clip can be deleted from the Clip Library.

Owner, 2026-12-28, looking at the Clip Library's Edited shelf with "In the
Scheduler" on every card: "these are clips in my library that went straight
to the scheduler. Make it so that you only get clips in the scheduler if you
turn it on in the scheduler otherwise dont put them there. Also make it so
you can delete them in the clip library".

The switch is the account's `scheduler_auto` preference, off for everyone
until it is turned on from the Scheduler screen. What these hold:

  * the preference: off by default, saved through /prefs, told to every tab;
  * Autopilot with it off: the clip is edited and saved to the library, the
    record says "edited", and NOTHING is queued; that clip is finished (no
    pass takes it again, "Clear queue" leaves it, the X is refused);
  * Autopilot with it on: queued as it always was;
  * an account Autopilot used to queue for is told once, in the bell;
  * the Editor adds an export by itself only when the switch is on (the
    export's own tests are tests/test_export_is_not_a_post.py);
  * the Scheduler screen has the switch, and the Autopilot section says which
    of the two it is doing;
  * the Edited shelf's delete: asked first, in words that say what else goes,
    never while the clip is posting (the button, and the server's own 409),
    and the server takes the file and its Scheduler card away and tells every
    tab.
"""

from __future__ import annotations

import asyncio
import base64
import io
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from src import autopilot as ap
from src.autopilot import render as ap_render, runner
from src.publish import schedule as sched
from src.uploads import library as lib

SRC = Path("src/dashboard/aurora_html.py").read_text()
JS = SRC.split('<script type="text/babel">')[1]
NODE = shutil.which("node") or "/opt/node22/bin/node"
needs_node = pytest.mark.skipif(not Path(NODE).exists(), reason="node is not installed here")
MP4 = b"\x00\x00\x00\x20ftypisom" + b"\x00" * 64


def _run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


def _fn(name: str) -> str:
    m = re.search(r"\nfunction " + name + r"\(.*?\n\}\n", JS, re.S)
    assert m, name + " moved: this test no longer tests anything"
    return m.group(0)


# ── the preference ───────────────────────────────────────────────────────────

def test_it_is_off_until_somebody_turns_it_on():
    from src.auth import users as user_store
    assert user_store.PREF_DEFAULTS["scheduler_auto"] is False
    assert user_store.normalize_prefs({})["scheduler_auto"] is False
    assert user_store.normalize_prefs({"scheduler_auto": True})["scheduler_auto"] is True
    assert user_store.normalize_prefs({"scheduler_auto": 0})["scheduler_auto"] is False


@pytest.fixture
def people(monkeypatch):
    from src.auth import users as user_store
    rows = {"pro_user": {"id": "pro_user", "username": "pat", "subscription_status": "active", "plan": "pro"}}
    monkeypatch.setattr(user_store, "get_by_id", lambda uid: rows.get(uid))
    monkeypatch.setattr(user_store, "_load", lambda: list(rows.values()))
    monkeypatch.setattr(user_store, "_save", lambda users: None)
    return rows


@pytest.fixture
def client(monkeypatch, people):
    from fastapi.testclient import TestClient
    from src.dashboard import api
    sent = []

    async def _bcast(msg, user_id=None):
        sent.append((msg.get("event"), user_id, msg))
    monkeypatch.setattr(api, "broadcast", _bcast)
    monkeypatch.setattr(api.settings, "uploads_enabled", True)
    c = TestClient(api.app, base_url="https://testserver")
    from itsdangerous import TimestampSigner
    signer = TimestampSigner(api.settings.dashboard_secret_key)
    data = base64.b64encode(json.dumps({"auth": True, "user_id": "pro_user",
                                        "subscription_status": "active"}).encode())
    c.cookies.set("session", signer.sign(data).decode())
    c.sent, c.people, c.api = sent, people, api
    return c


def test_the_switch_is_saved_through_prefs_and_every_tab_is_told(client):
    assert client.get("/me").json()["prefs"]["scheduler_auto"] is False
    r = client.put("/prefs", json={"scheduler_auto": True})
    assert r.status_code == 200 and r.json()["scheduler_auto"] is True
    assert client.people["pro_user"]["prefs"]["scheduler_auto"] is True
    told = [(e, u, m) for e, u, m in client.sent if e == "prefs_changed"]
    assert told and told[-1][1] == "pro_user" and told[-1][2]["prefs"]["scheduler_auto"] is True
    assert client.get("/me").json()["prefs"]["scheduler_auto"] is True      # the reload and the reconnect
    assert client.put("/prefs", json={"scheduler_auto": False}).json()["scheduler_auto"] is False
    assert runner.queues_edits("pro_user") is False


# ── Autopilot ────────────────────────────────────────────────────────────────

@pytest.fixture
def world(tmp_path, monkeypatch, people):
    """An isolated clip store, upload library and queue, a render that writes a
    valid MP4, a notify that records events, and the bell notices sent."""
    from src.auth import users as user_store
    from src.clips import files as clip_files
    from src.dashboard import api
    monkeypatch.setattr(api, "_clips", {})
    monkeypatch.setattr(api, "_save_clips", lambda: None)
    monkeypatch.setattr(lib, "_ROOT", tmp_path / "uploads")
    monkeypatch.setattr(lib, "_INDEX", tmp_path / "uploads.json")
    lib.load()
    monkeypatch.setattr(sched, "_INDEX", tmp_path / "schedule.json")
    sched._items.clear(); sched._loaded = False
    monkeypatch.setattr(ap_render.settings, "local_storage_path", str(tmp_path))
    src_dir = tmp_path / "clipfiles"; src_dir.mkdir()
    monkeypatch.setattr(clip_files, "path_for", lambda cid: src_dir / f"{cid}.mp4")

    async def fake_render(src, dst, template, *, title="", captions=None, duration=0.0, priority=False):
        dst.parent.mkdir(parents=True, exist_ok=True); dst.write_bytes(MP4); return dst
    monkeypatch.setattr(ap_render, "render", fake_render)
    events, notices = [], []

    async def notify(msg, uid):
        events.append((msg["event"], uid, msg))
    real_add = user_store.add_notices
    monkeypatch.setattr(user_store, "add_notices", lambda notes: (notices.append(notes), real_add(notes))[1])
    runner._inflight.clear()

    class W: pass
    w = W(); w.api, w.src_dir, w.events, w.notify, w.notices, w.people = api, src_dir, events, notify, notices, people
    yield w
    sched._items.clear(); sched._loaded = False; lib._uploads.clear()


def _clip(w, cid="c1", **kw):
    c = {"id": cid, "user_id": "pro_user", "status": "approved", "channel": "lacy", "platform": "twitch",
         "clip_title": "Insane clutch", "game": "VALORANT", "duration_seconds": 30.0,
         "approved_at": time.time(), "created_at": time.time()}
    c.update(kw); w.api._clips[cid] = c
    (w.src_dir / f"{cid}.mp4").write_bytes(MP4)
    return c


CFG = ap.normalize({"enabled": True, "platforms": ["youtube"], "timing": "now"})


def test_with_the_switch_off_autopilot_edits_the_clip_and_queues_nothing(world):
    w = world
    c = _clip(w)
    rec = _run(runner.process_clip(c, CFG, w.notify, connected={"youtube"}))
    assert rec["status"] == "edited" and "item_id" not in rec and "due_at" not in rec
    assert sched.for_user("pro_user") == [], "nothing may reach the Scheduler by itself"
    up = lib.get(rec["upload_id"], "pro_user")
    assert up and up.source == "render" and up.filename.endswith("-9x16.mp4"), \
        "the edit is theirs, in the Clip Library's Edited shelf"
    kinds = [e[0] for e in w.events]
    assert "schedule_added" not in kinds
    assert "upload_added" in kinds and kinds[-1] == "clip_updated"
    assert all(e[1] == "pro_user" for e in w.events), "scoped to the account"
    assert w.events[-1][2]["clip"]["autopilot"]["status"] == "edited"


def test_an_edited_clip_is_finished(world):
    w = world
    c = _clip(w)
    _run(runner.process_clip(c, CFG, w.notify, connected=set()))
    assert not runner.eligible(c, CFG), "it would be edited again on the next approval hook"
    assert runner._collect("pro_user", time.time(), retry_failed=True, skip=set()) == [], \
        "a pass would edit it again"
    # "Clear queue" clears what Autopilot has NOT finished.
    out = _run(runner.clear_queue("pro_user", w.notify))
    assert out == {"removed": 0, "kept_posted": 0} and c["autopilot"]["status"] == "edited"
    assert lib.get(c["autopilot"]["upload_id"], "pro_user"), "the edit was thrown away"
    # The X in the activity list: nothing of Autopilot's is left to take back.
    assert _run(runner.remove_clip("pro_user", c, w.notify)) == "edited"
    assert c["autopilot"]["status"] == "edited"


def test_the_x_on_an_edited_clip_is_refused_in_words(client, monkeypatch):
    monkeypatch.setitem(client.api._clips, "c9", {"id": "c9", "user_id": "pro_user", "status": "approved",
                                                  "autopilot": {"status": "edited", "upload_id": "u"}})
    monkeypatch.setattr(client.api, "_save_clips", lambda: None)
    r = client.post("/autopilot/clips/c9/remove")
    assert r.status_code == 409
    assert r.json()["detail"] == ("That clip is already edited and in your Clip Library. "
                                  "Delete the edit there if you do not want it.")


def test_with_the_switch_on_autopilot_queues_it_as_before(world):
    w = world
    w.people["pro_user"]["prefs"] = {"scheduler_auto": True}
    c = _clip(w)
    rec = _run(runner.process_clip(c, CFG, w.notify, connected={"youtube"}))
    assert rec["status"] == "scheduled" and rec["platforms"] == ["youtube"]
    items = sched.for_user("pro_user")
    assert len(items) == 1 and items[0].id == rec["item_id"] and items[0].source == "autopilot"
    assert "schedule_added" in [e[0] for e in w.events]


def test_turning_it_on_later_does_not_queue_what_was_edited_before(world):
    w = world
    old = _clip(w, "old")
    _run(runner.process_clip(old, CFG, w.notify, connected=set()))
    w.people["pro_user"]["prefs"] = {"scheduler_auto": True}
    new = _clip(w, "new")
    assert [c["id"] for c in runner._collect("pro_user", time.time(), retry_failed=True, skip=set())] == ["new"]
    _run(runner.process_clip(new, CFG, w.notify, connected=set()))
    items = sched.for_user("pro_user")
    assert [i.id for i in items] == [new["autopilot"]["item_id"]], "only the clip edited after it was turned on"
    assert old["autopilot"]["status"] == "edited" and items[0].upload_id != old["autopilot"]["upload_id"]


def test_an_account_autopilot_used_to_queue_for_is_told_once(world):
    w = world
    # It has a post Autopilot queued before the switch existed.
    sched.add("pro_user", "old-upload", "old-9x16.mp4", "", [], time.time() + 3600, source="autopilot")
    _run(runner.process_clip(_clip(w, "a"), CFG, w.notify, connected=set()))
    assert len(w.notices) == 1
    note = w.notices[0]["pro_user"]
    assert note["title"] == "Autopilot no longer fills your Scheduler by itself"
    assert "Clip Library" in note["body"] and "Add edited clips automatically" in note["body"]
    assert ("inbox_changed", "pro_user") in [(e[0], e[1]) for e in w.events], "the bell is not told live"
    _run(runner.process_clip(_clip(w, "b"), CFG, w.notify, connected=set()))
    assert len(w.notices) == 1, "said twice"
    assert w.people["pro_user"].get("scheduler_switch_told_at")


def test_an_account_it_never_queued_for_is_not_told_anything(world):
    w = world
    _run(runner.process_clip(_clip(w), CFG, w.notify, connected=set()))
    assert w.notices == [] and "inbox_changed" not in [e[0] for e in w.events]


# ── deleting an edit ─────────────────────────────────────────────────────────

def test_deleting_an_edit_takes_its_scheduler_card_and_tells_every_tab(client, tmp_path, monkeypatch):
    monkeypatch.setattr(lib, "_ROOT", tmp_path / "uploads")
    monkeypatch.setattr(lib, "_INDEX", tmp_path / "uploads.json")
    monkeypatch.setattr(lib, "_uploads", {})
    monkeypatch.setattr(lib, "_loaded", True)
    monkeypatch.setattr(sched, "_INDEX", tmp_path / "schedule.json")
    sched._items.clear(); sched._loaded = False
    try:
        mp4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 4096
        r = client.post("/uploads?source=render", files={"file": ("clix-9x16.mp4", io.BytesIO(mp4), "video/mp4")})
        assert r.status_code == 201, r.text
        up_id = r.json()["id"]
        item = client.post("/publish/schedule", json={"upload_id": up_id}).json()
        assert [i["id"] for i in client.get("/publish/schedule").json()["items"]] == [item["id"]]
        client.sent.clear()

        # While the poster has it in hand it is refused, and nothing goes.
        from src.publish import poster
        monkeypatch.setattr(poster, "_inflight", {item["id"]})
        r = client.delete("/uploads/" + up_id)
        assert r.status_code == 409
        assert r.json()["detail"] == "This clip is being posted right now. Delete it when that has finished."
        assert len(client.get("/uploads").json()["uploads"]) == 1 and client.sent == []
        monkeypatch.setattr(poster, "_inflight", set())

        assert client.delete("/uploads/" + up_id).status_code == 200
        assert client.get("/uploads").json()["uploads"] == []
        assert client.get("/publish/schedule").json()["items"] == []
        told = {e: (u, m) for e, u, m in client.sent}
        assert told["schedule_removed"] == ("pro_user", {"event": "schedule_removed", "item_id": item["id"]})
        assert told["upload_removed"][0] == "pro_user" and told["upload_removed"][1]["upload_id"] == up_id
        # Pressed again in another tab: gone is what was asked for.
        assert client.delete("/uploads/" + up_id).status_code == 404
    finally:
        sched._items.clear(); sched._loaded = False


def _ask(item):
    prog = _fn("editDeleteAsk") + f"\nconsole.log(JSON.stringify(editDeleteAsk({json.dumps(item)})));"
    out = subprocess.run([NODE, "-e", prog], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@needs_node
def test_the_question_says_what_else_goes():
    assert _ask(None) == "Delete this edited clip? This cannot be undone."
    assert _ask({"status": "pending", "results": {}}) == \
        "Delete this edited clip? It comes out of your Scheduler too. This cannot be undone."
    assert _ask({"status": "posted", "results": {"youtube": {"status": "posted", "url": "u"}}}) == \
        ("Delete this edited clip? What is already posted stays up; only the copy here goes. "
         "This cannot be undone.")


def test_the_edited_card_has_a_delete_button():
    card = _fn("EditedCard")
    assert "function EditedCard({ up, item, onEdit, onDeleted })" in card
    assert "if (!confirm(editDeleteAsk(item))) return;" in card, "deleted with no question"
    assert "fetch('/uploads/' + up.id, {method: 'DELETE'})" in card
    assert "const posting = !!item && item.status === 'posting';" in card
    assert "if (busy || posting) return;" in card and "disabled={busy || posting}" in card, \
        "a clip being posted right now must not be deleted from under the post"
    assert "if (r.ok || r.status === 404) { edCacheForget(up.id); if (onDeleted) onDeleted(up.id); return; }" in card
    assert 'aria-label="Delete this edited clip"' in card and '<Icon name="trash" size={13}/>' in card
    assert "{err && <div className=\"rd-edit-err\" role=\"alert\">{err}</div>}" in card, "a refusal is not shown"


def test_the_card_goes_at_once_and_in_every_other_tab():
    hook = _fn("useEdits")
    assert "const forget = useCallback(id=>setEdits(p=>p.filter(u=>u.id!==id)),[]);" in hook
    assert "return [[...edits].sort((a,b)=>(b.created_at||0)-(a.created_at||0)), forget];" in hook
    assert "else if(m.event==='upload_removed')" in hook, "another tab would keep the card"
    assert "window.addEventListener('hz_refetch', load);" in hook, "and a reconnect would not bring it right"
    assert "const [edits, forgetEdit] = useEdits(uploadsOn && editorOn);" in JS
    assert "<EditedShelf edits={edits} queue={queue} onEdit={onEditUpload} onDeleted={forgetEdit}/>" in JS
    assert "onEdit={onEdit} onDeleted={onDeleted}/>)}" in _fn("EditedShelf")
    # The Scheduler's own card for it leaves on the server's event.
    assert "msg.event==='schedule_removed'" in JS


# ── the Scheduler screen and the Autopilot section ───────────────────────────

def test_the_scheduler_has_the_switch():
    sw = _fn("SchedulerAutoSwitch")
    assert "const on = !!(me && me.prefs && me.prefs.scheduler_auto);" in sw
    assert "fetch('/prefs', {method: 'PUT'," in sw and "JSON.stringify({scheduler_auto: !on})" in sw
    assert "if (r.ok) { const prefs = await r.json(); if (onPrefs) onPrefs(prefs); }" in sw, \
        "the switch would wait for the socket to move"
    assert "<b>Add edited clips automatically</b>" in sw
    assert "'Off. Nothing is added here by itself'" in sw
    assert 'role="switch" aria-checked={on}' in sw
    screen = JS[JS.index("\nfunction ScheduleScreen("):JS.index("\nfunction ", JS.index("\nfunction ScheduleScreen(") + 5)]
    assert "<SchedulerAutoSwitch me={me} onPrefs={onPrefs}" in screen
    assert "onPrefs={prefs=>setMe(m=>({...(m||{}), prefs: prefs||{}}))}/>" in JS
    # Other tabs and a reconnect: the existing prefs_changed handler and /me.
    assert "else if(msg.event==='prefs_changed'){" in JS
    assert "setMe(m=>({...(m||{}), prefs: msg.prefs||{}}));" in JS


def test_the_autopilot_section_says_which_of_the_two_it_is_doing():
    sec = JS[JS.index("\nfunction AutopilotSection("):JS.index("\nfunction ScheduleScreen(")]
    assert "const queues = !!(me && me.prefs && me.prefs.scheduler_auto);" in sec
    assert "const edited    = accepted.filter(c => st(c) === 'edited');" in sec
    assert "const finished  = scheduled.length + edited.length;" in sec
    assert "'Every clip you accept is edited automatically and saved to your Clip Library.'" in sec
    assert "'Every clip you accept is edited and added to the Scheduler automatically.'" in sec, "the on wording"
    assert "{!queues && <div className=\"apx-note\">" in sec
    assert "turn on <b>Add edited clips automatically</b> in the Scheduler." in sec
    assert "!sentOut(c) && st(c) !== 'edited' && <button className=\"apt-x\"" in sec, \
        "the X on a finished edit only ever answers 409"
    assert "edited:'Edited, in your Clip Library'" in JS
    assert "edited:'Autopilot · edited'" in JS, "the clip card's badge has no word for it"
    # The count the bar is drawn from includes finished edits, or a pass that
    # only edits would sit at 0% for ever.
    assert "const pct = total ? Math.round(100 * (finished + failed.length) / total) : 0;" in sec
