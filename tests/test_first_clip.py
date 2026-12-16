"""The first clip, pushed (owner, 2026-12-16: "build all of them including the
free vod scan").

What these defend:
  1. the one free VOD scan: a Free account gets exactly one; it is claimed
     before the scan starts and only after the link parses; it comes back if
     the scan fails or is cancelled before finding anything; /me says so and
     every change reaches open tabs as `free_vod_changed`;
  2. /vod/latest finds a channel's newest past stream, read-only;
  3. the dashboard side is wired: the event has a handler, the first screen
     offers live Twitch and Kick channels, the empty Review hands picks off to
     Live Streams, and a background tab's title counts new clips.
"""

import asyncio
import base64
import json as _j
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
VOD = "https://www.twitch.tv/videos/123456789"


@pytest.fixture
def client(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from src.dashboard import api
    from src.auth import users as user_store
    import src.vod.analyzer as analyzer

    people = {
        "free_user": {"id": "free_user", "username": "freddy", "subscription_status": "none", "grandfathered": True},
        "pro_user":  {"id": "pro_user", "username": "patty", "subscription_status": "active", "plan": "pro"},
    }
    monkeypatch.setattr(user_store, "get_by_id", lambda uid: people.get(uid))
    monkeypatch.setattr(user_store, "get_all", lambda: list(people.values()))
    marks = []

    def _set(uid, at):
        marks.append((uid, at))
        if at is None:
            people[uid].pop("free_vod_used_at", None)
        else:
            people[uid]["free_vod_used_at"] = at
    monkeypatch.setattr(user_store, "set_free_vod_used", _set)

    events = []

    async def _bc(msg, user_id=None):
        events.append((msg.get("event"), user_id))
    monkeypatch.setattr(api, "broadcast", _bc)

    # The scan itself never runs here: the job stays "running" until a test
    # plays the failure or the cancel by hand.
    async def _fake_run(vod_id, channel, preset, uid, on_progress, on_moment, on_done, on_error, platform="twitch"):
        return None
    monkeypatch.setattr(analyzer, "run_vod_analysis", _fake_run)
    monkeypatch.setattr(api, "_save_clips", lambda: None)
    api._vod_jobs.clear()
    api._vod_rate_hits.clear()

    c = TestClient(api.app)

    def login(uid):
        from itsdangerous import TimestampSigner
        c.cookies.clear()
        signer = TimestampSigner(api.settings.dashboard_secret_key)
        data = base64.b64encode(_j.dumps({
            "auth": True, "user_id": uid, "username": people[uid]["username"],
            "subscription_status": people[uid]["subscription_status"]}).encode())
        c.cookies.set("session", signer.sign(data).decode())
        return c

    c.login, c.api, c.people, c.marks, c.events = login, api, people, marks, events
    yield c
    for t in list(api._vod_tasks.values()):
        t.cancel()
    api._vod_tasks.clear()
    api._vod_jobs.clear()
    api._vod_rate_hits.clear()


def test_me_says_whether_the_free_scan_is_there(client):
    assert client.login("free_user").get("/me").json()["free_vod_scan"] is True
    client.people["free_user"]["free_vod_used_at"] = 1.0
    assert client.login("free_user").get("/me").json()["free_vod_scan"] is False
    assert client.login("pro_user").get("/me").json()["free_vod_scan"] is False


def test_a_free_account_gets_exactly_one_scan(client):
    c = client.login("free_user")
    r = c.post("/vod/analyze", json={"vod_url": VOD})
    assert r.status_code == 201, r.text
    assert r.json()["free"] is True
    assert client.marks and client.marks[-1][0] == "free_user" and client.marks[-1][1]
    assert ("free_vod_changed", "free_user") in client.events
    client.api._vod_rate_hits.clear()
    r2 = c.post("/vod/analyze", json={"vod_url": VOD})
    assert r2.status_code == 403
    assert "free scan" in r2.json()["detail"]


def test_a_bad_link_does_not_use_up_the_free_scan(client):
    r = client.login("free_user").post("/vod/analyze", json={"vod_url": "not a vod"})
    assert r.status_code == 400
    assert not client.marks and "free_vod_used_at" not in client.people["free_user"]


def test_a_paying_account_never_touches_the_free_scan(client):
    r = client.login("pro_user").post("/vod/analyze", json={"vod_url": VOD})
    assert r.status_code == 201 and r.json()["free"] is False
    assert not client.marks


def test_a_failed_scan_that_found_nothing_gives_it_back(client):
    c = client.login("free_user")
    job = c.post("/vod/analyze", json={"vod_url": VOD}).json()
    j = client.api._vod_jobs[job["id"]]
    asyncio.run(client.api._give_back_free_vod(j))
    assert client.marks[-1] == ("free_user", None)
    assert client.login("free_user").get("/me").json()["free_vod_scan"] is True
    # Once only, however many times it is asked.
    n = len(client.marks)
    asyncio.run(client.api._give_back_free_vod(j))
    assert len(client.marks) == n


def test_a_scan_that_found_something_keeps_it_used(client):
    c = client.login("free_user")
    job = c.post("/vod/analyze", json={"vod_url": VOD}).json()
    j = client.api._vod_jobs[job["id"]]
    j["moments"].append({"id": "m1"})
    asyncio.run(client.api._give_back_free_vod(j))
    assert client.marks[-1][1] is not None


def test_cancelling_a_running_free_scan_gives_it_back(client):
    c = client.login("free_user")
    job = c.post("/vod/analyze", json={"vod_url": VOD}).json()
    assert c.delete(f"/vod/jobs/{job['id']}").status_code == 204
    assert client.marks[-1] == ("free_user", None)


def test_latest_vod_finds_the_newest_past_stream(client, monkeypatch):
    import src.vod.analyzer as analyzer
    import src.vod.kick_vod as kick_vod

    async def tw(login):
        return {"url": "https://www.twitch.tv/videos/42", "title": "t", "duration": 60.0} if login == "somebody" else {}

    async def kk(slug):
        return {"url": f"https://kick.com/{slug}/videos/0190c3a4-0000-7000-8000-000000000000", "title": "k", "duration": 1.0}
    monkeypatch.setattr(analyzer, "latest_twitch_vod", tw)
    monkeypatch.setattr(kick_vod, "latest_kick_vod", kk)
    c = client.login("free_user")
    assert c.get("/vod/latest?channel=somebody").json()["url"].endswith("/videos/42")
    assert c.get("/vod/latest?channel=nobody").status_code == 404
    assert c.get("/vod/latest?channel=").status_code == 400
    assert "kick.com/someone/videos/" in c.get("/vod/latest?platform=kick&channel=someone").json()["url"]


def _dash():
    from src.dashboard.aurora_html import DASHBOARD_HTML
    return DASHBOARD_HTML


def test_the_free_scan_event_has_a_handler():
    api_src = (ROOT / "src/dashboard/api.py").read_text()
    assert '"event": "free_vod_changed"' in api_src
    d = _dash()
    handler = d[d.index("ws.onmessage = e=>{"):]
    assert "msg.event==='free_vod_changed'" in handler


def test_the_first_screen_offers_live_twitch_and_kick_channels():
    d = _dash()
    body = d[d.index("function FirstRun("):]
    body = body[:body.index("\n}\n")]
    assert "<LivePicks platforms={['twitch', 'kick']}" in body
    assert "kick.com/" in body, "the one input does not take a Kick link"


def test_the_empty_review_waits_with_the_score_and_the_free_scan():
    d = _dash()
    wait = d[d.index("function FirstClipWait("):d.index("/* ONE INPUT, ONE BUTTON.")]
    assert "_threshold" in wait, "no clip line while waiting"
    assert "me.free_vod_scan" in wait and "/vod/latest" in wait and "/vod/analyze" in wait
    assert "onWatch(" in wait and "onAdd" not in wait, "the empty Review must hand picks to Live Streams"
    assert "notify_clips" in wait


def test_a_background_tab_counts_new_clips_in_its_title():
    d = _dash()
    assert re.search(r"document\.title = '\(' \+ unseenRef\.current \+ '\) New clip", d)
    clip = d[d.index("if(msg.event==='clip_ready'){setClips"):]
    assert "bumpUnseen();" in clip[:400]
    assert "visibilitychange" in d
