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
    assert "streams={streams}" in src and "function VodScreen({ clips = {}, me, streams = {}, onOpen })" in src
    assert "findPast(s.channel, s.platform)" in vod, "the channels you watch are one tap away"


def test_a_scan_from_the_list_answers_where_it_was_pressed():
    """Its error goes under the row whose Scan was pressed, and a scan that
    starts is scrolled into view: both cards sit above the progress card."""
    _, vod = _vod_screen()
    assert "setErrAt(picked ? given : 'paste')" in vod
    assert "err && errAt===v.url" in vod and "err && errAt==='paste'" in vod
    assert "id={'vodjob-'+job.id}" in vod and "getElementById('vodjob-'+job.id)" in vod


# ── advertised (owner, 2026-12-18: "advertise about this on the landing page
# and also throw this in the tutorial") ──────────────────────────────────────

def test_the_landing_page_shows_past_streams():
    from src.dashboard import api
    html = api.render_landing()
    watch = html[html.index('<section class="watch" id="watch"'):html.index('id="pricing"')]
    assert 'id="vods"' in watch, "the block left the Watch section"
    assert 'src="/static/landing/tour-vod.webp"' in watch
    assert "Your first scan is free." in watch
    top = html[html.index('id="proof"'):html.index("<h1 ")]
    assert 'class="proof-new" href="#vods"' in top, "the line above the headline is gone"
    assert "#vods{" in html or ",#vods{" in html, "the jump lands under the sticky bar"


def test_free_says_one_scan_wherever_the_plans_are_listed():
    from src.dashboard import api
    from src.dashboard import tutorial_content as T
    assert "1 free scan" in api.render_landing()
    row = next(r for r in T.PLAN_ROWS if r[0] == "VOD Scanner")
    assert row[1:] == ("1 free scan", "Yes", "Yes")


def test_the_tutorial_walks_through_the_picker():
    from src.dashboard import tutorial_content as T
    vod = next(s for s in T.FEATURES if s.id == "vod-scanner")
    steps = " ".join(vod.steps)
    for label in ("**Pick a past stream**", "**Show streams**", "**Scan**", "**Yours**"):
        assert label in steps, label
    assert "one free scan" in vod.note
    assert (Path(__file__).resolve().parent.parent / "src/dashboard/static/tutorial"
            / vod.media.src).exists()
