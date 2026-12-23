"""A clip whose video was cleared must not go on offering it (2026-12-23).

Owner: "3 clips I got from a VOD scan are not playable at all". The clip
window showed a dead player at 0:00 with Download, Edit and Post beside it.

The server check that day (scripts/vod_clips_check.py) showed the VOD scan
clips nobody had reviewed without their video, the approved ones with it, and
the clip store near its cap: the size cap had cleared the videos of
unreviewed clips, as it is meant to. Nothing told the open tab. `has_file` is said once, when the clip arrives; `clip_file_ready`
turns it on when the video lands, and no event turned it off again. The tab
asked for a file that was gone (404) and the player sat dead.

Reproduced on a dev machine before anything was changed: a real Twitch clip's
file served by the real app plays in the clip window; with the file removed
behind an open tab the same window shows a <video> with error 4.

Held here:
  * the size cap and the age sweep note each video they clear, and a file
    with no clip is not noted (there is nobody to tell);
  * the web process tells the owner's tabs, with the clip as it now is, and
    only the owner's; a clip whose video is back is left alone;
  * a cleared video reads as "expired" (held for a while, then cleared to
    make room), not as a moment the recording missed, until it has a video
    again;
  * the clip window takes a video that will not load off the screen, asks
    the server what is true of the clip, and only once per clip.
"""

import asyncio
import os
import time

import pytest

from src.clips import files
from tests.test_admin_panel import client  # noqa: F401  (the admin test client)


@pytest.fixture
def store(tmp_path, monkeypatch):
    root = tmp_path / "clipfiles"
    root.mkdir()
    monkeypatch.setattr(files, "_ROOT", root)
    monkeypatch.setattr(files.settings, "clip_file_max_total_mb", 1)   # 1 MB cap, 0.9 MB target
    files._CLEARED.clear()

    def put(name, age_s=7200, size=600_000):
        p = root / f"{name}.mp4"
        p.write_bytes(b"x" * size)
        os.utime(p, (time.time() - age_s, time.time() - age_s))
    put.dir = root
    files._forget_scan()
    yield put
    files._CLEARED.clear()
    files._forget_scan()


# ── the store says what it cleared ───────────────────────────────────────────

def test_the_size_cap_notes_each_video_it_clears(store):
    store("old_pending", age_s=36000)
    store("kept", age_s=7200)
    removed = files.trim_to_cap(keep_ids={"kept"}, exempt_ids=set(),
                                ranks={"old_pending": (0, 0), "kept": (0, 0)})
    assert removed == 1 and not (store.dir / "old_pending.mp4").exists()
    assert files.take_cleared() == ["old_pending"]
    assert files.take_cleared() == [], "taken once"


def test_nothing_is_noted_when_nothing_is_cleared(store):
    store("small", size=1000)
    assert files.trim_to_cap(keep_ids=set(), exempt_ids=set(), ranks={}) == 0
    assert files.take_cleared() == []


def test_the_age_sweep_notes_a_clips_video_and_not_a_file_with_no_clip(store, monkeypatch):
    monkeypatch.setattr(files.settings, "clip_file_max_age_days", 1)
    store("too_old", age_s=3 * 86400, size=1000)
    store("orphan", age_s=600, size=1000)
    store("fine", age_s=600, size=1000)
    assert files.sweep(live_ids={"too_old", "fine"}) == 2
    assert files.take_cleared() == ["too_old"], "an orphan has no clip to tell anybody about"


def test_notes_are_capped():
    assert files._CLEARED.maxlen == 20000


# ── the owner's tabs are told ────────────────────────────────────────────────

def _clip(api, cid, uid, **over):
    c = {"id": cid, "user_id": uid, "channel": "somebody", "platform": "twitch", "status": "pending",
         "created_at": time.time() - 3 * 3600, "twitch_clip_id": "Slug", "is_vod_moment": True, **over}
    api._clips[cid] = c
    return c


def test_the_owner_is_told_with_the_clip_as_it_now_is(client, store, monkeypatch):
    api = client.api
    said = []

    async def spy(event, user_id=None):
        said.append((event.get("event"), user_id, event.get("clip")))

    monkeypatch.setattr(api, "broadcast", spy)
    _clip(api, "gone-1", "nova")
    _clip(api, "gone-2", "boss")
    _clip(api, "back", "nova")
    store("back", size=1000)                       # cleared, then fetched again before the telling
    files._forget_scan()
    for cid in ("gone-1", "gone-2", "back", "no-such-clip", "gone-1"):
        files.note_cleared(cid)
    assert asyncio.run(api.announce_cleared_videos()) == 2
    assert [(e, u) for e, u, _ in said] == [("clip_updated", "nova"), ("clip_updated", "boss")], \
        "each clip once, to its owner only"
    sent = said[0][2]
    assert sent["id"] == "gone-1" and sent["has_file"] is False and sent["file_state"] == "expired"
    assert "file_evicted_at" in api._clips["gone-1"] and "file_evicted_at" not in api._clips["back"]
    assert asyncio.run(api.announce_cleared_videos()) == 0, "nothing new: nothing said"


def test_a_cleared_video_reads_as_expired_until_it_is_back(client, store):
    api = client.api
    c = _clip(api, "ev", "nova", created_at=time.time() - 2 * 3600)
    assert api._file_state(c) != "expired", "before: a 2-hour-old clip with no file reads as a miss"
    c["file_evicted_at"] = time.time()
    assert api._file_state(c) == "expired"
    assert api._clip_out(c)["has_file"] is False
    store("ev", size=1000)
    files._forget_scan()
    assert api._file_state(c) == "ready", "a file on disk is a file, whatever happened before"
    asyncio.run(api.on_clip_file_ready("ev"))
    assert "file_evicted_at" not in c, "and the mark goes, so a later miss is not called an eviction"


def test_the_announcer_runs_with_the_server():
    import inspect
    from src import main
    from src.dashboard import api
    assert "dashboard_api.cleared_videos_task()" in inspect.getsource(main)
    src = inspect.getsource(api.cleared_videos_task)
    assert "await announce_cleared_videos()" in src and "asyncio.sleep(5)" in src
    assert "except asyncio.CancelledError" in src, "it stops with the server"


def test_one_clip_can_be_asked_about(client, store):
    api = client.api
    _clip(api, "mine", "nova")
    r = client.login("nova").get("/clips/mine", headers={"Accept": "application/json"})
    assert r.status_code == 200 and r.json()["has_file"] is False and "fetchable" in r.json()
    assert client.login("boss").get("/clips/mine", headers={"Accept": "application/json"}).status_code == 404


# ── the clip window ──────────────────────────────────────────────────────────

def test_a_video_that_will_not_load_is_taken_off_the_screen_and_the_server_is_asked():
    from src.dashboard.aurora_html import DASHBOARD_HTML as h
    modal = h[h.index("function ClipModal("):h.index("function ", h.index("function ClipModal(") + 10)]
    assert "onError={onFileError}" in modal
    assert "const fileSrc = (!embedSrc && clip.has_file && !fileFailed) ? '/clips/' + clip.id + '/file' : ''" in modal
    assert "const vodFile = !!clip.is_vod_moment && !!clip.has_file && !fileFailed;" in modal, \
        "so the platform's own player takes over when the file will not play"
    assert "if(checkedFile.current === clip.id) return;" in modal, "asked once per clip, not in a loop"
    assert "new CustomEvent('hz_clip_check',{detail:{id:clip.id}})" in modal
    # Declared above the early return, like every hook in this component.
    assert modal.index("const [fileFailed, setFileFailed]") < modal.index("if (!clip) return null;")


def test_the_app_takes_the_servers_word_for_that_clip():
    from src.dashboard.aurora_html import DASHBOARD_HTML as h
    assert "window.addEventListener('hz_clip_check', onCheck);" in h
    assert "fetch('/clips/'+encodeURIComponent(id), {headers:{'Accept':'application/json'}})" in h
    assert "setModalClip(prev=>prev&&prev.id===id?c:prev);" in h
    # And the event the server sends when it clears a video already has a
    # handler that updates the card and an open clip window.
    assert "msg.event==='clip_updated'" in h and "setModalClip(prev=>prev&&prev.id===msg.clip.id?msg.clip:prev);" in h
