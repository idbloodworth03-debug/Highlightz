"""Pick a past stream (owner, 2026-12-18: "can we build in VODs to the site so
people can just select past VODs").

What these defend:
  1. a Twitch and a Kick past-stream list read into the same rows: link,
     title, length in seconds, when, thumbnail, views;
  2. a Kick row the scanner could not read is left out, not offered;
  3. /vod/list is signed-in, any streamer, cleans the name, refuses an unknown
     platform, and remembers a list briefly instead of asking again;
  4. the Past Streams screen lists them and a pick scans that stream.
"""

import asyncio
from pathlib import Path

from tests.test_first_clip import client  # noqa: F401  (the signed-in client fixture)

UUID = "0190c3a4-0000-7000-8000-000000000000"


def test_a_twitch_past_stream_row():
    from src.vod.analyzer import twitch_vod_row
    r = twitch_vod_row({"id": "123", "title": "big night", "created_at": "2026-12-14T03:00:00Z", "duration": "3h12m5s",
                        "thumbnail_url": "https://static-cdn.jtvnw.net/cf_vods/x/thumb/thumb0-%{width}x%{height}.jpg",
                        "view_count": 1520})
    assert r["url"] == "https://www.twitch.tv/videos/123" and r["duration"] == 3 * 3600 + 12 * 60 + 5
    assert r["thumbnail_url"].endswith("thumb0-320x180.jpg") and r["views"] == 1520
    assert r["created_at"] == 1797217200.0
    assert twitch_vod_row({"id": "1", "created_at": "nonsense"})["created_at"] == 0.0


def test_kick_past_stream_rows():
    from src.vod.kick_vod import kick_vod_rows
    rows = [
        {"session_title": "late one", "duration": 33848000, "start_time": "2026-12-06 23:39:24",
         "thumbnail": {"src": "https://images.kick.com/video_thumbnails/a.webp"}, "video": {"uuid": UUID, "views": 42}},
        {"session_title": "no address", "video": {"uuid": "not-a-uuid"}},
        "junk",
    ]
    out = kick_vod_rows(rows, "someone")
    assert len(out) == 1
    v = out[0]
    assert v["url"] == f"https://kick.com/someone/videos/{UUID}" and v["duration"] == 33848.0
    assert v["thumbnail_url"].startswith("https://images.kick.com/") and v["views"] == 42 and v["created_at"] > 0
    assert kick_vod_rows(None, "x") == [] and len(kick_vod_rows(rows * 30, "s", limit=5)) == 5


def test_the_list_endpoint(client, monkeypatch):
    import src.vod.analyzer as analyzer
    import src.vod.kick_vod as kick_vod
    from src.dashboard import api
    calls = []

    async def tw(login, limit=20):
        calls.append(("twitch", login))
        return [{"id": "9", "url": "https://www.twitch.tv/videos/9", "title": "t", "duration": 60.0, "created_at": 1.0,
                 "thumbnail_url": "", "views": 3}] if login == "somebody" else []

    async def kk(slug, limit=20):
        calls.append(("kick", slug))
        return [{"id": UUID, "url": f"https://kick.com/{slug}/videos/{UUID}", "title": "k", "duration": 1.0,
                 "created_at": 1.0, "thumbnail_url": "", "views": 0}]
    monkeypatch.setattr(analyzer, "list_twitch_vods", tw)
    monkeypatch.setattr(kick_vod, "list_kick_vods", kk)
    monkeypatch.setattr(api, "_vod_list_cache", {})
    c = client.login("free_user")
    d = c.get("/vod/list?channel=@SomeBody").json()
    assert d["channel"] == "somebody" and d["platform"] == "twitch" and d["vods"][0]["url"].endswith("/videos/9")
    c.get("/vod/list?channel=somebody")
    assert calls.count(("twitch", "somebody")) == 1, "a list asked for again within two minutes is remembered"
    assert c.get("/vod/list?channel=nobody").json()["vods"] == []
    assert "kick.com/someone/videos/" in c.get("/vod/list?platform=kick&channel=someone").json()["vods"][0]["url"]
    assert c.get("/vod/list?channel=").status_code == 400
    assert c.get("/vod/list?channel=x&platform=youtube").status_code == 400
    c.cookies.clear()
    assert c.get("/vod/list?channel=somebody", follow_redirects=False).status_code in (302, 303, 401, 403)


def _vod_screen():
    src = Path(__file__).resolve().parent.parent.joinpath("src/dashboard/aurora_html.py").read_text()
    i = src.index("function VodScreen(")
    return src, src[i:src.index("\n}\n", i)]


def test_the_past_streams_screen_lets_you_pick_one():
    src, vod = _vod_screen()
    assert "Pick a past stream" in vod and "'/vod/list?platform='" in vod
    assert "onClick={()=>analyze(v.url)}" in vod, "a pick scans that stream"
    assert "if(!picked) setUrl('')" in vod, "picking does not wipe what was typed in the paste box"
    assert "streams={streams}" in src and "function VodScreen({ clips, me, streams = {} })" in src
    assert "findPast(s.channel, s.platform)" in vod, "the channels you watch are one tap away"
