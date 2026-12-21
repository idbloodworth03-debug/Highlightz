"""Scanning Kick VODs (owner, 2026-12-08: "can we make it so you can scan kick
vods"). Shapes below are what production's Kick answered that day
(scripts/kick_vod_probe.py): the channel's video list with start_time,
duration in ms, channel_id and video.uuid; chat replay ~5 s per request;
clips tagged with their livestream_id.

Held here: the link is parsed; the video is found in the channel's list; the
chat is paged across the whole VOD, deduplicated, placed by time and paced;
Kick refusing stops the scan with a sentence instead of a retry storm; viewer
clips are placed only when they can be; the scan uses the same scoring and
turns a placed clip into a Kick Highlight; and the API, the dud sweep and the
screen treat a Kick VOD moment as what it is.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import pytest

from src.vod import analyzer, kick_vod

UUID = "412ad091-c75e-4abc-a92b-3cf88cf35002"
START = datetime(2026, 12, 6, 23, 39, 24, tzinfo=timezone.utc)
CLIP = "clip_01M99PXWS50PQ9ZXV0H3A38YX2"
VIDEO = f"https://clips.kick.com/clips/7b/{CLIP}/master.m3u8"


def _list_row(**over):
    row = {"id": 142391841, "channel_id": 668, "session_title": "big stream",
           "start_time": "2026-12-06 23:39:24", "created_at": "2026-12-06 23:39:28",
           "duration": 3_600_000, "source": "", "categories": [{"name": "Just Chatting"}],
           "thumbnail": {"src": "https://images.kick.com/t.webp"},
           "video": {"id": 138089563, "uuid": UUID}}
    row.update(over)
    return row


# ── the link and the video ────────────────────────────────────────────────────

def test_a_kick_vod_link_is_parsed():
    assert kick_vod.parse_kick_vod(f"https://kick.com/xQc/videos/{UUID}") == ("xqc", UUID)
    assert kick_vod.parse_kick_vod(f"kick.com/xqc/videos/{UUID}?t=10") == ("xqc", UUID)
    assert kick_vod.parse_kick_vod("https://www.twitch.tv/videos/123456789") is None
    assert kick_vod.parse_kick_vod(f"https://kick.com/video/{UUID}") is None


@pytest.mark.parametrize("raw, ok", [
    ("2026-12-06 23:39:24", True), ("2026-12-06T23:39:28.000000Z", True),
    ("2026-12-06T23:59:24Z", True), ("2026-12-06T23:59:24-05:00", False), ("soon", False)])
def test_kick_times_are_read_as_utc_or_not_at_all(raw, ok):
    t = kick_vod._ts(raw)
    assert (t is not None) is ok
    if t:
        assert t.tzinfo == timezone.utc


def test_emotes_are_read_by_name():
    assert kick_vod._text("W [emote:37226:KEKW] [emote:1:LUL]") == "W KEKW LUL"


def _stub(monkeypatch, answer):
    calls = []

    async def fake(url, params=None):
        calls.append((url, dict(params or {})))
        return answer(url, params or {})
    monkeypatch.setattr(kick_vod, "_get", fake)
    return calls


def test_the_video_is_found_in_the_channel_list(monkeypatch):
    _stub(monkeypatch, lambda url, p: (200, [_list_row(video={"uuid": "other"}), _list_row()]))
    info = asyncio.run(kick_vod.fetch_kick_vod_info("xqc", UUID))
    assert info["livestream_id"] == "142391841" and info["channel_id"] == "668"
    assert info["duration"] == 3600.0, "Kick gives milliseconds"
    assert info["start"] == START and info["game"] == "Just Chatting"
    assert info["url"] == f"https://kick.com/xqc/videos/{UUID}"
    assert info["thumbnail_url"] == "https://images.kick.com/t.webp"


def test_a_missing_video_is_nothing(monkeypatch):
    _stub(monkeypatch, lambda url, p: (200, [_list_row(video={"uuid": "other"})]))
    assert asyncio.run(kick_vod.fetch_kick_vod_info("xqc", UUID)) == {}
    _stub(monkeypatch, lambda url, p: (403, None))
    assert asyncio.run(kick_vod.fetch_kick_vod_info("xqc", UUID)) == {}


# ── the chat ──────────────────────────────────────────────────────────────────

def _chat_answer(per_window=3):
    """Kick's shape: the messages from start_time for about five seconds."""
    def answer(url, p):
        at = kick_vod._ts(p["start_time"].replace(".000Z", "Z"))
        msgs = [{"id": f"{int((at - START).total_seconds())}-{i}",
                 "created_at": (at + timedelta(seconds=i)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                 "content": f"hi {i}", "sender": {"username": f"u{i}"}}
                for i in range(per_window)]
        return 200, {"data": {"messages": msgs}}
    return answer


@pytest.fixture
def fast(monkeypatch):
    monkeypatch.setattr(kick_vod, "REQUESTS_PER_SECOND", 10_000.0)


def test_the_whole_vod_is_paged_and_placed(monkeypatch, fast):
    calls = _stub(monkeypatch, _chat_answer())
    out = asyncio.run(kick_vod.fetch_kick_vod_chat("668", START, 60.0))
    assert all(u.endswith("/668/messages") for u, _ in calls)
    assert len(calls) >= 12, "60 s of chat is about twelve five-second pages"
    assert out == sorted(out, key=lambda m: m["offset"])
    assert out[0]["offset"] == 0.0 and out[-1]["offset"] < 70
    assert len({(m["offset"], m["text"]) for m in out}) == len(out), "no duplicates"
    assert {m["author"] for m in out} <= {"u0", "u1", "u2"}


def test_a_busy_chat_cut_short_is_continued_from_its_last_message(monkeypatch, fast):
    """If an answer stops short of five seconds (cut at a count), the next
    request starts after its last message instead of skipping the rest."""
    calls = _stub(monkeypatch, _chat_answer(per_window=2))      # covers 0-1 s of each 5
    asyncio.run(kick_vod.fetch_kick_vod_chat("668", START, 20.0))
    assert len(calls) > 4 * 2


def test_kick_refusing_stops_the_scan_with_a_sentence(monkeypatch, fast):
    monkeypatch.setattr(kick_vod.asyncio, "sleep", _no_sleep)
    _stub(monkeypatch, lambda url, p: (429, None))
    with pytest.raises(kick_vod.KickRefused) as e:
        asyncio.run(kick_vod.fetch_kick_vod_chat("668", START, 60.0))
    assert "even at the slowest pace" in str(e.value)


async def _no_sleep(*_a, **_k):
    return None


def test_requests_are_paced():
    async def go():
        pace = kick_vod._Pace(20.0)
        t0 = asyncio.get_running_loop().time()
        for _ in range(5):
            await pace.wait()
        return asyncio.get_running_loop().time() - t0
    assert asyncio.run(go()) >= 0.19


def test_the_pace_starts_where_kick_was_measured_to_answer():
    """Production answered 10 in a row at 1, 2 and 4 a second; 6 a second
    sustained was refused. Start under the measured rate, never above it."""
    assert kick_vod.START_RATE <= 4 and kick_vod.FLOOR_RATE <= 1


def test_a_refusal_slows_the_pace_and_answers_bring_it_back():
    pace = kick_vod._Pace(2.5)
    pace.refused()
    assert pace.rate == 1.25
    pace.refused(); pace.refused(); pace.refused()
    assert pace.rate == kick_vod.FLOOR_RATE and pace.at_floor
    for _ in range(kick_vod.RECOVER_AFTER):
        pace.answered()
    assert pace.rate == kick_vod.FLOOR_RATE + 0.25


def test_a_scan_that_hits_refusals_slows_down_and_still_finishes(monkeypatch):
    """The first real Kick scan died here: three refusals and it gave up."""
    monkeypatch.setattr(kick_vod.asyncio, "sleep", _no_sleep)
    monkeypatch.setattr(kick_vod, "REQUESTS_PER_SECOND", 10_000.0)
    chat = _chat_answer()
    state = {"n": 0}

    def answer(url, p):
        state["n"] += 1
        return (429, None) if state["n"] in (3, 4, 5, 9) else chat(url, p)
    calls = _stub(monkeypatch, answer)
    out = asyncio.run(kick_vod.fetch_kick_vod_chat("668", START, 60.0))
    assert out and out[-1]["offset"] > 50, "the scan stopped instead of finishing"
    asked = [p["start_time"] for _, p in calls]
    assert len(asked) > len(set(asked)), "a refused window was not asked for again"


# ── viewer clips ──────────────────────────────────────────────────────────────

def _clip(cid=CLIP, made="2026-12-07T00:10:00.123456Z", ls=142391841, **over):
    c = {"id": cid, "livestream_id": str(ls), "created_at": made, "duration": 30,
         "views": 50, "title": "W", "video_url": VIDEO, "thumbnail_url": "https://clips.kick.com/t.webp"}
    c.update(over)
    return c


def test_clips_are_placed_by_when_they_were_made(monkeypatch):
    later = _clip(cid="clip_01M99PXWS50PQ9ZXV0H3A38YX3", made="2026-12-07T18:57:39Z")
    other = _clip(cid="clip_01M99PXWS50PQ9ZXV0H3A38YX4", ls=1)
    bad = _clip(cid="clip_01M99PXWS50PQ9ZXV0H3A38YX5", video_url="https://evil.example/x.m3u8")
    _stub(monkeypatch, lambda url, p: (200, {"clips": [_clip(), later, other, bad]}))
    out = asyncio.run(kick_vod.kick_vod_clips("xqc", "142391841", START, 3600.0))
    assert [c["id"] for c in out] == [CLIP], "cut later, another stream, or a bad URL: left out"
    made_at = (datetime(2026, 12, 7, 0, 10, tzinfo=timezone.utc) - START).total_seconds()
    assert abs(out[0]["offset"] - (made_at - 30)) < 1
    assert out[0]["video_url"] == VIDEO and out[0]["view_count"] == 50


# ── the scan ──────────────────────────────────────────────────────────────────

def _hype_chat(duration=1800):
    msgs = []
    for s in range(duration):
        n = 1 if not 900 <= s < 915 else 12
        for i in range(n):
            text = "KEKW W CLIP IT" if n > 1 else "chatting"
            msgs.append({"offset": float(s), "text": text, "author": f"u{(s * 7 + i) % 400}"})
    return msgs


def test_a_kick_scan_finds_moments_and_highlights(monkeypatch):
    info = {"id": UUID, "livestream_id": "142391841", "title": "big stream", "channel": "xqc",
            "channel_id": "668", "game": "Just Chatting", "duration": 1800.0,
            "thumbnail_url": "", "url": f"https://kick.com/xqc/videos/{UUID}", "start": START}

    async def _info(slug, uuid):
        return info

    async def _chat(cid, start, duration, on_progress=None, report=None):
        return _hype_chat()

    async def _clips(slug, lsid, start, duration):
        return [{"id": CLIP, "offset": 400.0, "duration": 30.0, "view_count": 80, "title": "W",
                 "url": "https://kick.com/xqc", "video_url": VIDEO, "thumbnail_url": ""}]

    async def _no_audio(*a, **k):
        raise AssertionError("no audio pass on Kick")

    async def _no_twitch(*a, **k):
        raise AssertionError("a Kick scan asked Twitch")

    async def _profile(uid, chan):
        return None

    monkeypatch.setattr(kick_vod, "fetch_kick_vod_info", _info)
    monkeypatch.setattr(kick_vod, "fetch_kick_vod_chat", _chat)
    monkeypatch.setattr(kick_vod, "kick_vod_clips", _clips)
    monkeypatch.setattr(analyzer, "_get_app_token", _no_twitch)
    monkeypatch.setattr(analyzer, "_load_profile", _profile)
    monkeypatch.setattr(analyzer.settings, "vod_audio_enabled", True)
    from src.vod import vod_audio
    monkeypatch.setattr(vod_audio, "extract_db_timeline", _no_audio)

    got, errors = [], []

    async def _noop(*a, **k):
        return None

    async def _moment(m):
        got.append(m)

    async def _err(msg):
        errors.append(msg)

    asyncio.run(analyzer.run_vod_analysis(UUID, "xqc", "default", "u1", _noop, _moment,
                                          _noop, _err, platform="kick"))
    assert errors == [] and got, "the scan found nothing"
    assert all(m["platform"] == "kick" and m["is_vod_moment"] for m in got)
    assert all(m["twitch_url"] == "" and m["embed_url"] == "" for m in got)
    assert all(m["vod_url"] == info["url"] == m["platform_url"] for m in got)
    hype = [m for m in got if 880 <= m["offset_seconds"] <= 930 and not m.get("suggested")]
    assert hype, "the burst of hype at 15:00 was not found"
    (hl,) = [m for m in got if m.get("suggested")]
    assert hl["kick_clip_id"] == CLIP and hl["kick_video_url"] == VIDEO
    from src.clips import fetch
    monkeypatch.setattr(fetch.settings, "clip_fetch_enabled", True)
    from src.auth import optout
    monkeypatch.setattr(optout, "is_opted_out", lambda *a, **k: False)
    assert fetch.fetchable(hl), "a Kick Highlight from a VOD can be fetched, edited and posted"


# ── the API, the sweep, the screen ────────────────────────────────────────────

def test_the_api_starts_a_kick_scan():
    """A Kick link is tried first and the scan runs on Kick's path."""
    import inspect
    from src.dashboard import api
    src = inspect.getsource(api.start_vod_analysis)
    assert "parse_kick_vod(req.vod_url)" in src and "platform=platform" in src
    assert src.index("parse_kick_vod(") < src.index("parse_vod_id(")


def test_a_kick_vod_moment_is_not_swept_as_a_dud(monkeypatch, tmp_path):
    from src.dashboard import api
    from src.clips import files as clip_files
    monkeypatch.setattr(clip_files, "_ROOT", tmp_path)
    clip_files._forget_scan()
    now = 1_800_000_000.0
    monkeypatch.setattr(api, "_clips", {"v": {"id": "v", "platform": "kick", "status": "pending",
                                              "is_vod_moment": True, "user_id": "u",
                                              "created_at": now - 7200}})
    assert asyncio.run(api.sweep_videoless_kick_clips(now=now)) == 0 and "v" in api._clips


def test_the_screen_takes_kick_links_and_says_where_the_moment_is():
    from src.dashboard.aurora_html import DASHBOARD_HTML as page
    assert "Paste a Twitch or Kick VOD link first" in page
    assert "kick.com/channel/videos/" in page
    assert "href={m.twitch_url || m.vod_url || m.platform_url}" in page
    assert "Open the VOD on Kick" in page and "in the VOD.</b>" in page


# ── the newer page addresses (2026-12-08, tjr) ────────────────────────────────

TJR_ROWS = [  # what production's Kick listed for tjr that day (trimmed)
    {"id": 142575967, "channel_id": 15806887, "start_time": "2026-12-08 01:01:20",
     "duration": 5096000, "video": {"uuid": "9cd3cdad-f3e6-4fbd-a364-237d77b1593b"}},
    {"id": 141820458, "channel_id": 15806887, "start_time": "2026-12-04 01:20:37",
     "duration": 10155000, "video": {"uuid": "613102d4-7f60-4483-acb8-6d05430a989e"}},
]


def test_a_v7_link_is_matched_by_when_its_broadcast_started(monkeypatch):
    """The owner's link: its id is not in the list, but its time is the
    latest broadcast's start, to the second."""
    _stub(monkeypatch, lambda url, p: (200, TJR_ROWS))
    link = "01a2532b-5b00-747a-96e9-cbfd9db7e556"
    assert kick_vod._uuid7_time(link) == datetime(2026, 12, 8, 1, 1, 20, tzinfo=timezone.utc)
    info = asyncio.run(kick_vod.fetch_kick_vod_info("tjr", link))
    assert info["livestream_id"] == "142575967" and info["duration"] == 5096.0
    assert info["url"] == f"https://kick.com/tjr/videos/{link}"


def test_the_old_ids_still_match_directly(monkeypatch):
    _stub(monkeypatch, lambda url, p: (200, TJR_ROWS))
    info = asyncio.run(kick_vod.fetch_kick_vod_info("tjr", "613102d4-7f60-4483-acb8-6d05430a989e"))
    assert info["livestream_id"] == "141820458"


def test_a_v7_link_far_from_any_broadcast_is_not_guessed(monkeypatch):
    _stub(monkeypatch, lambda url, p: (200, TJR_ROWS))
    # 2026-12-06 00:00:00 UTC in v7 form: no broadcast started near then.
    ms = int(datetime(2026, 12, 6, tzinfo=timezone.utc).timestamp() * 1000)
    h = f"{ms:012x}"
    far = f"{h[:8]}-{h[8:]}-7000-8000-000000000000"
    assert asyncio.run(kick_vod.fetch_kick_vod_info("tjr", far)) == {}
    assert kick_vod._uuid7_time("613102d4-7f60-4483-acb8-6d05430a989e") is None


def test_a_running_scan_says_it_can_take_a_while():
    """Owner, 2026-12-08: "lets make it tell users it is scanning and can take
    awhile also". On every running scan, with Kick's estimate from its length."""
    from src.dashboard.aurora_html import DASHBOARD_HTML as page
    i = page.index("function ScanActivity(")
    body = page[i:page.index("function VodScreen(", i)]
    assert "Scanning this VOD. This can take a while." in body
    assert "about five minutes for every hour of stream" in body
    assert "Math.ceil(job.duration / 3600 * 5)" in body
    assert "You can leave this page" in body
    # Not tucked behind a phase: shown for the whole scan.
    assert body.index('<div className="vod-wait">') > body.index('<div className="rd-track working"')
