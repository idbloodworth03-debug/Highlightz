"""The Clip Editor follows the Clip Library (owner, 2026-12-07):

"clips stay in the editor despite removing them from the clip library. You
also cannot see the progress of a clip being edited when you close it even
though it says it is going on in the background."

1. Deleting a clip takes its plain editor copy with it (and tells every open
   tab with `upload_removed`). Exports made from it stay, and so does a copy
   a Scheduler post uses.
2. Auto Edit jobs can be listed (GET /uploads/auto-edits) and carry the step
   they are on, so the Clip Editor list shows a render after the editor is
   closed, on open, on every reconnect and live over `upload_auto_edit`.
"""
import asyncio
import base64
import json as _j

import pytest
from fastapi.testclient import TestClient
from itsdangerous import TimestampSigner

from src.clips import files as clip_files
from src.dashboard import api
from src.publish import schedule as sched
from src.uploads import library as upload_lib

PEOPLE = {
    "pro_user": {"id": "pro_user", "subscription_status": "active", "plan": "pro"},
    "admin": {"id": "admin", "subscription_status": "active", "plan": "pro", "is_admin": True},
}
CUT = b"\x00\x00\x00\x20ftypisom" + bytes(range(256)) * 8


@pytest.fixture
def scene(tmp_path, monkeypatch):
    from src.auth import users as user_store
    monkeypatch.setattr(user_store, "get_by_id", lambda uid: PEOPLE.get(uid))
    sent = []

    async def _bcast(msg, user_id=None):
        sent.append((msg.get("event"), user_id, msg))
    monkeypatch.setattr(api, "broadcast", _bcast)
    monkeypatch.setattr(clip_files, "_ROOT", tmp_path / "clipfiles")
    (tmp_path / "clipfiles").mkdir()
    monkeypatch.setattr(upload_lib, "_ROOT", tmp_path / "uploads")
    monkeypatch.setattr(upload_lib, "_INDEX", tmp_path / "uploads.json")
    upload_lib.load()
    monkeypatch.setattr(sched, "_INDEX", tmp_path / "schedule.json")
    monkeypatch.setattr(sched, "_items", {})
    monkeypatch.setattr(sched, "_loaded", True)
    monkeypatch.setattr(api.settings, "uploads_enabled", True)
    api._clips.clear()
    monkeypatch.setattr(api, "_save_clips", lambda: None)
    api._upload_edits.clear()
    yield sent
    api._clips.clear()
    upload_lib._uploads.clear()
    api._upload_edits.clear()


def _login(uid):
    c = TestClient(api.app)
    signer = TimestampSigner(api.settings.dashboard_secret_key)
    data = base64.b64encode(_j.dumps({"auth": True, "user_id": uid,
                                      "subscription_status": "active"}).encode())
    c.cookies.set("session", signer.sign(data).decode())
    return c


def _approved_with_copy(uid="pro_user", clip_id="clip-1"):
    api._clips[clip_id] = {"id": clip_id, "user_id": uid, "channel": "novafps",
                           "clip_title": "1v5 clutch", "status": "approved",
                           "platform": "twitch", "created_at": 1000.0}
    p = clip_files.path_for(clip_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(CUT)
    asyncio.run(api.library_copy_if_approved(clip_id))
    return upload_lib.get(api._clips[clip_id]["editor_upload_id"], uid)


def test_deleting_a_clip_takes_its_editor_copy_with_it(scene):
    up = _approved_with_copy()
    assert up and up.source == "clip"
    r = _login("pro_user").delete("/clips/clip-1")
    assert r.status_code == 204
    assert upload_lib.get(up.id, "pro_user") is None
    assert ("upload_removed", "pro_user") in [(e, u) for e, u, _ in scene]


def test_a_copy_a_scheduler_post_uses_stays(scene):
    up = _approved_with_copy()
    sched.add("pro_user", up.id, up.filename, "caption", ["youtube"], 0.0)
    assert _login("pro_user").delete("/clips/clip-1").status_code == 204
    assert upload_lib.get(up.id, "pro_user") is not None
    assert ("upload_removed", "pro_user") not in [(e, u) for e, u, _ in scene]


def test_exports_are_never_touched(scene):
    up = _approved_with_copy()
    up.source = "render"            # pretend the link points at an export
    assert _login("pro_user").delete("/clips/clip-1").status_code == 204
    assert upload_lib.get(up.id, "pro_user") is not None


def test_auto_edit_jobs_are_listed_for_their_owner(scene):
    up = _approved_with_copy(uid="admin")
    api._upload_edits[up.id] = {"status": "rendering", "at": 1.0, "stage": "captions"}
    api._upload_edits["someone-elses"] = {"status": "rendering", "at": 1.0}
    r = _login("admin").get("/uploads/auto-edits")
    assert r.status_code == 200
    assert r.json() == {"jobs": {up.id: {"status": "rendering", "at": 1.0, "stage": "captions"}}}


def test_the_list_is_empty_for_accounts_without_auto_edit(scene):
    up = _approved_with_copy()
    api._upload_edits[up.id] = {"status": "rendering", "at": 1.0}
    assert _login("pro_user").get("/uploads/auto-edits").json() == {"jobs": {}}


def test_the_render_reports_its_step():
    import inspect
    src = inspect.getsource(api._run_upload_auto_edit)
    assert "on_stage=on_stage" in src and '"stage": name' in src


def test_the_editor_list_shows_a_render_after_the_editor_is_closed():
    from src.dashboard.aurora_html import DASHBOARD_HTML as h
    screen = h[h.index("function UploadScreen("):]
    screen = screen[:screen.index("\nfunction ")]
    assert "fetch('/uploads/auto-edits')" in screen
    assert "window.addEventListener('hz_refetch', loadJobs)" in screen
    assert "m.event==='upload_auto_edit'" in screen
    assert "<AutoEditLine job={aeJobs[u.id]}/>" in screen
