"""The simpler editor (owner, 2026-12-18: "how can we really make the editor
better ... I want something super smooth and simple").

Held here:
  * Fix words: a caption line's text is corrected in the editor, saved beside
    the video, and broadcast to every tab; only the text comes from the
    browser, so timings and the number of lines are the server's own.
  * Caption looks are one-tap tiles over the same four knobs.
  * The app-buttons overlay is HTML over the preview, never in the export.
  * The last export's style comes back on the next open (not Auto Edit's).
  * Export is the one gradient button in the side panel; the preview is the
    output's own shape; after an export the Scheduler is one press away.
"""

from __future__ import annotations

import asyncio
import base64
import json
import re

import pytest

from src.captions import transcribe as cap
from src.dashboard.aurora_html import DASHBOARD_HTML as SRC
from src.uploads import library as lib

MP4 = b"\x00\x00\x00\x20ftypisom" + b"\x00" * 64
ED = SRC[SRC.index("function ClipEditor("):SRC.index("function UploadScreen(")]


def _payload():
    return {"language": "en", "took_s": 1.0, "segments": [
        {"start": 1.0, "end": 2.0, "text": "no way", "words": [[1.0, 1.4, "no"], [1.5, 2.0, "way"]]},
        {"start": 3.0, "end": 5.0, "text": "four in one", "words": [[3.0, 3.5, "four"], [3.6, 4.1, "in"], [4.2, 5.0, "one"]]},
        {"start": 6.0, "end": 7.0, "text": "kept whole", "words": []},
    ]}


# ── the rule, without the server ─────────────────────────────────────────────

def test_an_unchanged_line_keeps_its_real_word_timings():
    p = _payload()
    out = cap.apply_text_edits(p, [s["text"] for s in p["segments"]])
    assert out["segments"] == p["segments"]


def test_a_changed_line_spreads_its_words_over_the_lines_span():
    out = cap.apply_text_edits(_payload(), ["no way", "FOUR  in one   shot", "kept whole"])
    seg = out["segments"][1]
    assert seg["text"] == "FOUR in one shot"
    assert [w[2] for w in seg["words"]] == ["FOUR", "in", "one", "shot"]
    assert seg["words"][0][0] == 3.0 and seg["words"][-1][1] == 5.0
    assert (seg["start"], seg["end"]) == (3.0, 5.0)
    assert out["edited"] is True


def test_a_line_without_word_timings_stays_without_them():
    out = cap.apply_text_edits(_payload(), ["no way", "four in one", "now fixed"])
    assert out["segments"][2] == {"start": 6.0, "end": 7.0, "text": "now fixed", "words": []}


def test_the_browser_cannot_add_lines_or_send_anything_but_text():
    with pytest.raises(ValueError):
        cap.apply_text_edits(_payload(), ["one", "two"])
    with pytest.raises(ValueError):
        cap.apply_text_edits(_payload(), ["one", {"start": 0}, "three"])
    long = cap.apply_text_edits(_payload(), ["x" * 999, "four in one", "kept whole"])
    assert len(long["segments"][0]["text"]) == cap.MAX_CUE_CHARS


# ── the endpoint ─────────────────────────────────────────────────────────────

@pytest.fixture
def env(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from itsdangerous import TimestampSigner
    from src.dashboard import api
    from src.auth import users as user_store
    people = {"pro": {"id": "pro", "subscription_status": "active", "plan": "pro"},
              "other": {"id": "other", "subscription_status": "active", "plan": "pro"}}
    monkeypatch.setattr(user_store, "get_by_id", lambda uid: people.get(uid))
    monkeypatch.setattr(user_store, "_load", lambda: list(people.values()))
    monkeypatch.setattr(user_store, "_save", lambda users: None)
    monkeypatch.setattr(api.settings, "uploads_enabled", True)
    monkeypatch.setattr(api.settings, "captions_enabled", True)
    monkeypatch.setattr(lib, "_ROOT", tmp_path / "uploads")
    monkeypatch.setattr(lib, "_INDEX", tmp_path / "uploads.json")
    lib.load()
    sent = []

    async def _bcast(msg, user_id=None): sent.append((msg, user_id))
    monkeypatch.setattr(api, "broadcast", _bcast)
    api._caption_jobs.clear()
    c = TestClient(api.app, base_url="https://testserver")

    def login(uid):
        c.cookies.clear()
        data = base64.b64encode(json.dumps({"auth": True, "user_id": uid, "subscription_status": "active"}).encode())
        c.cookies.set("session", TimestampSigner(api.settings.dashboard_secret_key).sign(data).decode())
        return c

    async def chunks():
        yield MP4
    up = asyncio.run(lib.save_stream("pro", "clip.mp4", chunks()))
    return {"login": login, "up": up, "sent": sent, "api": api}


def test_fixed_words_are_saved_and_reach_every_tab(env):
    up = env["up"]
    cap.save(lib.path_for(up), _payload())
    c = env["login"]("pro")
    r = c.put(f"/uploads/{up.id}/captions", json={"texts": ["no way", "FOUR in one", "kept whole"], "tab": "abc"})
    assert r.status_code == 200, r.text
    saved = cap.load(lib.path_for(up))
    assert saved["segments"][1]["text"] == "FOUR in one" and saved["edited"] is True
    msg, uid = env["sent"][-1]
    assert msg["event"] == "captions_ready" and msg["upload_id"] == up.id and uid == "pro"
    assert msg["tab"] == "abc" and msg["captions"]["segments"][1]["text"] == "FOUR in one"


def test_fixing_words_needs_captions_and_the_owner(env):
    up = env["up"]
    c = env["login"]("pro")
    assert c.put(f"/uploads/{up.id}/captions", json={"texts": []}).status_code == 404     # none made yet
    cap.save(lib.path_for(up), _payload())
    assert c.put(f"/uploads/{up.id}/captions", json={"texts": ["a"]}).status_code == 409  # wrong line count
    other = env["login"]("other")
    assert other.put(f"/uploads/{up.id}/captions", json={"texts": ["a", "b", "c"]}).status_code == 404
    assert cap.load(lib.path_for(up))["segments"][0]["text"] == "no way"


def test_words_cannot_be_fixed_while_captions_are_being_made(env):
    up = env["up"]
    cap.save(lib.path_for(up), _payload())
    env["api"]._caption_jobs[up.id] = {"status": "running", "user_id": "pro"}
    r = env["login"]("pro").put(f"/uploads/{up.id}/captions", json={"texts": ["a", "b", "c"]})
    assert r.status_code == 409


# ── the editor ───────────────────────────────────────────────────────────────

def test_the_tab_that_typed_a_fix_skips_its_own_echo():
    assert "if(m.tab && m.tab === ED_TAB_ID) return;" in ED
    assert "body: JSON.stringify({ texts: next.map(c => c.text), tab: ED_TAB_ID })" in ED
    assert "method: 'PUT'" in ED and "retimeCue(c, value)" in ED
    js = SRC[SRC.index("function retimeCue("):SRC.index("function ClipEditor(")]
    assert "\\" not in js


def test_caption_looks_set_the_same_four_knobs_the_style_panel_does():
    m = re.search(r"const CAP_LOOKS = \[(.*?)\n\];", SRC, re.S)
    assert m and len(re.findall(r"id: '(\w+)'", m.group(1))) == 4
    for body in re.findall(r"set: \{(.*?)\}", m.group(1)):
        assert set(re.findall(r"(\w+):", body)) == {"capHi", "capUpper", "capWord", "capSize"}
    assert "Object.keys(L.set).forEach(k => SETTERS[k](L.set[k]))" in ED


def test_the_app_buttons_overlay_is_never_exported():
    assert 'className="ed-safe"' in ED and "safe && ratio === '9:16'" in ED
    paint = SRC[SRC.index("function paintFrame("):SRC.index("function ClipEditor(")]
    assert "safe" not in paint, "the overlay must be HTML over the preview, not drawn into the frame"


def test_the_last_style_comes_back_but_not_auto_edit():
    assert "rememberStyle();" in ED[ED.index("setOutFile({ blob, ext, name, ratio, secs: editSecs });"):][:200]
    load = ED[ED.index("JSON.parse(localStorage.getItem(ED_STYLE_KEY)"):][:400]
    assert "saved.tpl === 'auto'" in load and "ED_STYLE_KEYS.forEach" in load
    keys = re.search(r"const ED_STYLE_KEYS = \[(.*?)\];", SRC, re.S).group(1)
    setters = re.search(r"const SETTERS = \{(.*?)\};", ED, re.S).group(1)
    for k in re.findall(r"'(\w+)'", keys):
        assert re.search(r"\b" + k + r": set", setters), k
    assert "onClick={forgetStyle}" in ED


def test_export_is_the_one_gradient_button_in_the_side_panel():
    side = ED[ED.index('<div className="ed-side">'):ED.index('<div className="ed-foot">')]
    assert "rd-btn sm grad" not in side and "' grad'" not in side
    assert 'className="rd-btn grad ed-export"' in ED


def test_the_preview_is_the_outputs_own_shape():
    assert "style={{aspectRatio: ratio.replace(':', ' / ')}}" in ED
    stage = SRC[SRC.index(".ed-stage{"):]
    assert "margin:0 auto" in stage[:stage.index("}")]


def test_after_an_export_the_scheduler_is_one_press_away():
    assert "onOpenScheduler={()=>setRoute('schedule')}" in SRC
    assert "onClick={() => { onClose(); onOpenScheduler(); }}" in ED


def test_blur_bars_puts_captions_above_the_apps_buttons():
    blur = SRC[SRC.index("{ id: 'blur', name: 'Blur Bars',"):SRC.index("{ id: 'punch', name: 'Punch In',")]
    assert "capPos: 'bottom'" in blur
