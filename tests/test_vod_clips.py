"""A VOD scan sends clips, not timestamps (owner, 2026-12-18): "I want it to
send an actual clip not just send the part of the stream it came from", "the
highlight clips ... some are literally 5 seconds long with no context those
have to be better and more accurate", and "the thumbnail ... I would like it
to be a section of the clip".

Held here:
  * every detected Twitch moment gets a 30-60 s window around it (lead-up
    before the chat reaction, the beat after it settles) and is cut from the
    VOD into an MP4 before it reaches the queue;
  * a short viewer clip is cut again with context; a long one stays the
    viewer's clip, fetched as a file; a lone low-view clip nobody reacted to
    is not a Highlight;
  * a clip's picture is its own frame, never the stream's thumbnail;
  * the cut goes through fetch.py (the one allowlisted Twitch puller): the
    same switch, opt-out, slot, caps, copy-never-encode;
  * the dashboard plays the cut, cuts it again if the file was cleared, and
    Watch on the scan opens the clip, not the whole stream.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from src.clips import fetch
from src.clips import files as clip_files
from src.vod import analyzer as A


# ── windows ──────────────────────────────────────────────────────────────────

def test_a_detected_moment_gets_the_lead_up_and_the_settle():
    start, dur = A._detected_window(1000, 1010, 1015, 7200)
    assert A.CLIP_MIN_S <= dur <= A.CLIP_MAX_S
    assert start <= 1000 - 2 - 20, "no lead-up before chat reacted"
    assert start + dur >= 1015, "cut off before the excitement settled"


def test_a_long_run_is_held_to_its_peak():
    start, dur = A._detected_window(1000, 1100, 1110, 7200)
    assert dur == A.CLIP_MAX_S
    assert start <= 1098 - 20 and start + dur >= 1098 + 5, "the peak is not in the clip"


def test_windows_stay_inside_the_vod():
    s, d = A._detected_window(10, 12, 14, 7200)
    assert s == 0.0 and A.CLIP_MIN_S <= d <= A.CLIP_MAX_S
    s, d = A._detected_window(1000, 1005, 1010, 1020)
    assert s + d <= 1020 and d >= A.CLIP_MIN_S


@pytest.mark.parametrize("dur", [5.0, 10.0, 20.0])
def test_a_short_viewer_clip_is_cut_again_with_context(dur):
    off = 500.0
    s, d = A._highlight_window(off, dur, 7200)
    assert A.CLIP_MIN_S <= d <= A.CLIP_MAX_S
    # Either reading of Twitch's offset: [off, off+dur] or [off+dur, off+2dur].
    assert s < off and s + d >= off + 2 * dur, "the viewer's moment is not inside the cut"


# ── which viewer clips are Highlights ────────────────────────────────────────

def test_clips_of_the_same_moment_are_one_group():
    g = A._viewer_clip_groups([
        {"offset": 100.0, "view_count": 2}, {"offset": 120.0, "view_count": 5},
        {"offset": 400.0, "view_count": 1}])
    assert [x["n"] for x in g] == [2, 1]
    assert g[0]["views"] == 7 and g[0]["rep"]["offset"] == 120.0


def test_a_lone_low_view_clip_nobody_reacted_to_is_dropped():
    lone = {"n": 1, "views": 1, "rep": {}}
    assert not A._highlight_kept(lone, 40, chat=10.0, bar=50.0)
    assert A._highlight_kept(lone, 40, chat=60.0, bar=50.0), "chat reacted there"
    assert A._highlight_kept({"n": 2, "views": 2, "rep": {}}, 40, 0.0, 50.0), "two people clipped it"
    assert A._highlight_kept({"n": 1, "views": 10, "rep": {}}, 40, 0.0, 50.0)
    assert not A._highlight_kept({"n": 1, "views": 2, "rep": {}}, 2, 0.0, 50.0)


def test_corroboration_raises_the_score():
    one = A._highlight_score({"n": 1, "views": 10}, 100, 0.0, 50.0)
    both = A._highlight_score({"n": 2, "views": 10}, 100, 60.0, 50.0)
    assert 50.0 <= one < both <= 100.0


# ── the cut ──────────────────────────────────────────────────────────────────

@pytest.fixture
def store(tmp_path, monkeypatch):
    root = tmp_path / "clipfiles"
    root.mkdir()
    monkeypatch.setattr(clip_files, "_ROOT", root)
    clip_files._forget_scan()
    monkeypatch.setattr(fetch, "_slot", asyncio.Semaphore(1))
    monkeypatch.setattr(fetch, "_inflight", {})
    monkeypatch.setattr(fetch.settings, "clip_fetch_enabled", True)
    monkeypatch.setattr(fetch.settings, "clip_fetch_timeout_s", 5)
    monkeypatch.setattr(fetch.settings, "clip_fetch_max_mb", 200)
    return root


def test_a_vod_cut_is_shape_checked():
    ok = {"platform": "twitch", "vod_cut": {"vod_id": "2271400100", "start": 12.5, "duration": 40}}
    assert fetch.vod_cut_of(ok) == ("2271400100", 12.5, 40.0, "")
    for bad in ({"vod_id": "12; rm", "start": 0, "duration": 40},
                {"vod_id": "1", "start": -1, "duration": 40},
                {"vod_id": "1", "start": 0, "duration": 3600},
                {"vod_id": "1", "start": "x", "duration": 40}):
        assert fetch.vod_cut_of({"vod_cut": bad}) is None, bad
    assert fetch.vod_cut_of({**ok, "platform": "kick"}) is None


def test_the_cut_copies_and_never_encodes():
    argv = fetch.vod_cut_argv("https://x.cloudfront.net/a/index-dvr.m3u8", 30, 40, "p")
    assert argv[argv.index("-c") + 1] == "copy"
    assert argv.index("-ss") < argv.index("-i"), "seek before -i: only the stretch is read"
    for enc in ("libx264", "-crf", "-preset"):
        assert enc not in argv
    assert "0:v:0" in argv and "0:a:0?" in argv


def test_a_vod_cut_honours_the_opt_out_and_the_switch(store, monkeypatch):
    from src.auth import optout
    clip = {"channel": "someone", "vod_cut": {"vod_id": "1", "start": 0, "duration": 40}}
    monkeypatch.setattr(optout, "is_opted_out", lambda *a, **k: False)
    assert fetch.fetchable(clip)
    monkeypatch.setattr(optout, "is_opted_out", lambda *a, **k: True)
    assert not fetch.fetchable(clip)
    monkeypatch.setattr(optout, "is_opted_out", lambda *a, **k: False)
    monkeypatch.setattr(fetch.settings, "clip_fetch_enabled", False)
    assert not fetch.fetchable(clip)


def test_the_cut_lands_as_an_mp4(store, monkeypatch):
    calls = []

    async def fake_proc(argv, timeout):
        calls.append(argv)
        if "--stream-url" in argv:
            return 0, b"https://d1.cloudfront.net/abc/720p60/index-dvr.m3u8\n", b""
        Path(argv[-1]).write_bytes(b"\0" * 2048)
        return 0, b"", b""

    monkeypatch.setattr(fetch, "_proc", fake_proc)
    out = asyncio.run(fetch.fetch("clip-1", "", vod=("2271400100", 30.0, 40.0)))
    assert out.suffix == ".mp4" and out.is_file()
    assert calls[0][-2:] == ["https://www.twitch.tv/videos/2271400100", fetch.VOD_QUALITY]


def test_a_vod_that_will_not_resolve_is_a_failed_fetch(store, monkeypatch):
    async def fake_proc(argv, timeout):
        return 1, b"", b"error: This video is only available to subscribers"

    monkeypatch.setattr(fetch, "_proc", fake_proc)
    with pytest.raises(fetch.FetchFailed):
        asyncio.run(fetch.fetch("clip-2", "", vod=("2271400100", 30.0, 40.0)))
    assert not clip_files.exists("clip-2")


# ── a whole scan, with cutting on ────────────────────────────────────────────

def _chat():
    msgs = [{"offset": float(t), "text": "just chatting normally here",
             "author": f"b{t % 15}"} for t in range(0, 1800)]
    for start in (300, 900):
        for t in range(start, start + 15):
            for k in range(12):
                msgs.append({"offset": float(t), "text": "LETSGO",
                             "author": f"h{(t * 12 + k) % 150}"})
    return sorted(msgs, key=lambda m: m["offset"])


VIEWER = [
    # short, well viewed: cut again with context
    {"id": "ShortOne-a", "offset": 600.0, "duration": 6.0, "view_count": 80, "title": "huge",
     "url": "https://clips.twitch.tv/ShortOne-a", "embed_url": "https://clips.twitch.tv/embed?clip=ShortOne-a",
     "thumbnail_url": "https://t/1.jpg"},
    # long: kept as the viewer's clip
    {"id": "LongOne-b", "offset": 1300.0, "duration": 30.0, "view_count": 60, "title": "the play",
     "url": "https://clips.twitch.tv/LongOne-b", "embed_url": "https://clips.twitch.tv/embed?clip=LongOne-b",
     "thumbnail_url": "https://t/2.jpg"},
    # lone, one view, quiet chat: not a Highlight
    {"id": "Junk-c", "offset": 1600.0, "duration": 5.0, "view_count": 1, "title": "test",
     "url": "https://clips.twitch.tv/Junk-c", "embed_url": "", "thumbnail_url": ""},
]


def test_a_scan_sends_clips(monkeypatch):
    async def _none(user_id, channel):
        return None
    monkeypatch.setattr(A, "_load_profile", _none)
    monkeypatch.setattr(fetch.settings, "clip_fetch_enabled", True)
    monkeypatch.setattr(fetch, "fetchable", lambda c: True)
    fetched = []

    async def fake_fetch_clip(clip):
        fetched.append(clip["id"])
        return Path("/dev/null")

    monkeypatch.setattr(fetch, "fetch_clip", fake_fetch_clip)
    from src.clips import thumbs
    monkeypatch.setattr(thumbs, "ensure", AsyncMock(return_value=None))
    from src.output import twitch_clips as tc
    monkeypatch.setattr(tc, "resolve_broadcaster_id", AsyncMock(return_value="42"))
    monkeypatch.setattr(tc, "get_clips_for_vod", AsyncMock(return_value=[dict(v) for v in VIEWER]))

    info = {"id": "2271400100", "title": "T", "channel": "chan", "game": "G",
            "duration": 1800.0, "thumbnail_url": "http://stream-thumb", "url": "u",
            "created_at": "2026-12-01T00:00:00Z"}
    emitted, phases = [], []

    async def on_moment(m):
        assert m["id"] in fetched, "a moment reached the queue before its clip was made"
        emitted.append(m)

    async def on_progress(pct, meta):
        phases.append(meta.get("phase"))

    async def noop(*a, **k):
        pass

    with patch.object(A, "_get_app_token", return_value="tok"), \
         patch.object(A, "fetch_vod_info", return_value=info), \
         patch.object(A, "fetch_vod_chat", return_value=_chat()):
        asyncio.run(A.run_vod_analysis("2271400100", "chan", "balanced", "u",
                                       on_progress, on_moment, noop, noop))

    assert "cut" in phases
    titles = {m.get("clip_title") for m in emitted}
    assert "test" not in titles, "the lone one-view clip became a Highlight"
    for m in emitted:
        assert m["thumbnail_url"] == "", "the card would show the stream's thumbnail"
        if m.get("vod_cut"):
            c = m["vod_cut"]
            assert c["vod_id"] == "2271400100"
            assert A.CLIP_MIN_S <= c["duration"] <= A.CLIP_MAX_S
            assert m["embed_url"] == "", "a cut clip would play the whole stream"
            assert m["duration_seconds"] == c["duration"]
            assert 0.0 <= m["thumb_at"] <= c["duration"]
    short = next(m for m in emitted if m.get("clip_title") == "huge")
    assert short["suggested"] and short.get("vod_cut") and not short.get("twitch_clip_id")
    assert short["vod_cut"]["start"] < 600.0 and \
        short["vod_cut"]["start"] + short["vod_cut"]["duration"] >= 612.0
    long_ = next(m for m in emitted if m.get("clip_title") == "the play")
    assert long_["twitch_clip_id"] == "LongOne-b" and not long_.get("vod_cut")
    detected = [m for m in emitted if not m.get("suggested")]
    assert detected and all(m.get("vod_cut") for m in detected)


def test_with_fetching_off_a_scan_is_as_before(monkeypatch):
    async def _none(user_id, channel):
        return None
    monkeypatch.setattr(A, "_load_profile", _none)
    monkeypatch.setattr(fetch.settings, "clip_fetch_enabled", False)
    from src.output import twitch_clips as tc
    monkeypatch.setattr(tc, "resolve_broadcaster_id", AsyncMock(return_value=""))
    info = {"id": "1", "title": "T", "channel": "chan", "game": "G", "duration": 1800.0,
            "thumbnail_url": "http://stream-thumb", "url": "u"}
    emitted, phases = [], []

    async def on_moment(m): emitted.append(m)
    async def on_progress(pct, meta): phases.append(meta.get("phase"))
    async def noop(*a, **k): pass

    with patch.object(A, "_get_app_token", return_value="tok"), \
         patch.object(A, "fetch_vod_info", return_value=info), \
         patch.object(A, "fetch_vod_chat", return_value=_chat()):
        asyncio.run(A.run_vod_analysis("1", "chan", "balanced", "u",
                                       on_progress, on_moment, noop, noop))
    assert emitted and "cut" not in phases
    assert all(m["embed_url"].startswith("https://player.twitch.tv/?video=1") for m in emitted)


# ── the dashboard ────────────────────────────────────────────────────────────

def _src():
    return Path(__file__).resolve().parent.parent.joinpath("src/dashboard/aurora_html.py").read_text()


def test_the_clip_window_plays_the_cut_and_cuts_it_again():
    src = _src()
    assert "const vodFile = !!clip.is_vod_moment && !!clip.has_file && !fileFailed;" in src
    assert "(embed && !gated && !vodFile)" in src
    assert "|| !!clip.vod_cut;" in src, "an evicted VOD clip is not cut again on open"
    assert "Cutting this clip from the VOD." in src
    assert "{!vodRecut && fileOnly && !fileSrc && <div" in src, "two lines while a Kick clip is re-cut"


def test_watch_on_a_scan_opens_the_clip():
    src = _src()
    assert "onClick={()=>onOpen(clips[m.id])}" in src
    assert "streams={streams} onOpen={setModalClip}" in src
    assert "cut:   'Cutting the clips…'" in src


def test_the_queue_gets_the_clip_as_the_browser_sees_it():
    import inspect
    from src.dashboard import api
    src = inspect.getsource(api.start_vod_analysis)
    assert "out = _clip_out(moment)" in src and '"clip": out' in src


# ── said on the site (owner, 2026-12-18: "update the landing page and tutorial") ─

def test_the_landing_says_a_scan_sends_clips_while_it_does(monkeypatch):
    from src.dashboard import api
    # The page is built at import, from the setting as it was then.
    assert api._vods_clips_line() in api.LANDING_HTML
    monkeypatch.setattr(api.settings, "clip_fetch_enabled", True)
    on = api._vods_clips_line()
    assert "as its own clip" in on and "Twitch and Kick alike." in on
    monkeypatch.setattr(api.settings, "clip_fetch_enabled", False)
    off = api._vods_clips_line()
    assert "as its own clip" not in off and "linked to its spot in the VOD" in off
    assert "<!--VODS_CLIPS-->" not in api.LANDING_HTML


def test_the_tutorial_and_the_bot_page_say_it_too():
    src = Path(__file__).resolve().parent.parent.joinpath("src/dashboard/tutorial_content.py").read_text()
    assert "lands in **Clip Review** as its own clip" in src
    assert "if settings.clip_fetch_enabled else" in src, "said even when nothing cuts clips"
    assert "copied from the VOD so it arrives as a clip" in src
    from src.dashboard import bot_content
    assert "arrives as its own clip" in Path(bot_content.__file__).read_text()


# ── Kick too (owner, 2026-12-18: "make the kick vod moments real clips too") ──

KUUID = "412ad091-c75e-4abc-a92b-3cf88cf35002"


def test_a_kick_vod_is_cut_by_its_list_uuid():
    k = {"platform": "kick", "channel": "xqc",
         "vod_cut": {"vod_id": KUUID, "start": 5, "duration": 40}}
    assert fetch.vod_cut_of(k) == (KUUID, 5.0, 40.0, "")
    assert fetch.vod_cut_of({**k, "vod_cut": {**k["vod_cut"], "channel_id": "668"}})[3] == "668"
    assert fetch.vod_cut_of({**k, "vod_cut": {**k["vod_cut"], "channel_id": "6;8"}})[3] == ""
    assert fetch.vod_page(KUUID) == f"https://kick.com/video/{KUUID}"
    # each platform's own id shape, never the other's
    assert fetch.vod_cut_of({**k, "platform": "twitch"}) is None
    assert fetch.vod_cut_of({**k, "vod_cut": {"vod_id": "2271400100", "start": 5, "duration": 40}}) is None


def test_streamlinks_kick_plugin_takes_that_address():
    import streamlink
    assert streamlink.Streamlink().resolve_url(fetch.vod_page(KUUID))[0] == "kick"


def test_a_kick_cut_asks_kicks_opt_out_list(store, monkeypatch):
    from src.auth import optout
    seen = []
    monkeypatch.setattr(optout, "is_opted_out", lambda *a, **k: seen.append(a) or False)
    assert fetch.fetchable({"platform": "kick", "channel": "xqc",
                            "vod_cut": {"vod_id": KUUID, "start": 5, "duration": 40}})
    assert seen == [("xqc", "kick")]


def test_the_kick_vod_info_carries_the_uuid_streamlink_plays():
    from src.vod import kick_vod
    assert kick_vod._video_uuid({"video": {"uuid": KUUID.upper()}}) == KUUID
    assert kick_vod._video_uuid({"video": {"uuid": "../x"}}) == ""
    assert kick_vod._video_uuid({}) == ""


def test_a_kick_scan_sends_clips(monkeypatch):
    from datetime import datetime, timezone
    from src.vod import kick_vod
    start = datetime(2026, 12, 6, 23, 39, 24, tzinfo=timezone.utc)
    info = {"id": "01a2532b-5b00-747a-0000-000000000000", "livestream_id": "142391841",
            "title": "big stream", "channel": "xqc", "channel_id": "668", "game": "Just Chatting",
            "duration": 1800.0, "thumbnail_url": "https://images.kick.com/t.webp",
            "url": "https://kick.com/xqc/videos/x", "start": start, "video_uuid": KUUID}
    clip_video = "https://clips.kick.com/clips/7b/clip_01M99PXWS50PQ9ZXV0H3A38YX2/master.m3u8"

    async def _info(slug, uuid): return info
    async def _chat(cid, s, duration, on_progress=None, report=None): return _chat_msgs()
    async def _clips(slug, lsid, s, duration):
        return [{"id": "clip_01M99PXWS50PQ9ZXV0H3A38YX2", "offset": 600.0, "duration": 8.0,
                 "view_count": 80, "title": "short one", "url": "https://kick.com/xqc",
                 "video_url": clip_video, "thumbnail_url": ""},
                {"id": "clip_01M99PXWS50PQ9ZXV0H3A38YX3", "offset": 1300.0, "duration": 30.0,
                 "view_count": 60, "title": "long one", "url": "https://kick.com/xqc",
                 "video_url": clip_video.replace("YX2", "YX3"), "thumbnail_url": ""}]
    async def _none(*a, **k): return None

    monkeypatch.setattr(kick_vod, "fetch_kick_vod_info", _info)
    monkeypatch.setattr(kick_vod, "fetch_kick_vod_chat", _chat)
    monkeypatch.setattr(kick_vod, "kick_vod_clips", _clips)
    monkeypatch.setattr(A, "_load_profile", _none)
    monkeypatch.setattr(fetch.settings, "clip_fetch_enabled", True)
    monkeypatch.setattr(fetch, "fetchable", lambda c: True)
    fetched = []

    async def fake_fetch_clip(clip):
        fetched.append(clip["id"])
        return Path("/dev/null")

    monkeypatch.setattr(fetch, "fetch_clip", fake_fetch_clip)
    from src.clips import thumbs
    monkeypatch.setattr(thumbs, "ensure", AsyncMock(return_value=None))
    got = []

    async def on_moment(m):
        assert m["id"] in fetched
        got.append(m)

    asyncio.run(A.run_vod_analysis(info["id"], "xqc", "default", "u1", _none, on_moment,
                                   _none, _none, platform="kick"))
    assert got
    for m in got:
        assert m["platform"] == "kick" and m["thumbnail_url"] == ""
    detected = [m for m in got if not m.get("suggested")]
    assert detected and all(m["vod_cut"]["vod_id"] == KUUID for m in detected), \
        "Kick's detected moments were not cut from the VOD"
    short = next(m for m in got if m.get("clip_title") == "short one")
    assert short["vod_cut"]["vod_id"] == KUUID and not short.get("kick_clip_id")
    long_ = next(m for m in got if m.get("clip_title") == "long one")
    assert long_["kick_clip_id"].endswith("YX3") and not long_.get("vod_cut")


def _chat_msgs():
    return _chat()


def test_a_kick_vod_with_no_list_uuid_keeps_its_links(monkeypatch):
    """Nothing to cut by: the moments stay links to the VOD, as before."""
    from datetime import datetime, timezone
    from src.vod import kick_vod
    info = {"id": KUUID, "livestream_id": "1", "title": "t", "channel": "xqc", "channel_id": "668",
            "game": "", "duration": 1800.0, "thumbnail_url": "", "url": "https://kick.com/xqc/videos/x",
            "start": datetime(2026, 12, 6, tzinfo=timezone.utc), "video_uuid": ""}

    async def _info(slug, uuid): return info
    async def _chat(cid, s, duration, on_progress=None, report=None): return _chat_msgs()
    async def _clips(*a, **k): return []
    async def _none(*a, **k): return None

    monkeypatch.setattr(kick_vod, "fetch_kick_vod_info", _info)
    monkeypatch.setattr(kick_vod, "fetch_kick_vod_chat", _chat)
    monkeypatch.setattr(kick_vod, "kick_vod_clips", _clips)
    monkeypatch.setattr(A, "_load_profile", _none)
    monkeypatch.setattr(fetch.settings, "clip_fetch_enabled", True)
    got = []

    async def on_moment(m): got.append(m)

    asyncio.run(A.run_vod_analysis(KUUID, "xqc", "default", "u1", _none, on_moment,
                                   _none, _none, platform="kick"))
    assert got and not any(m.get("vod_cut") for m in got)


def test_a_kick_broadcast_still_live_is_not_offered_or_picked(monkeypatch):
    """A live channel's Kick list starts with the broadcast still running
    (is_live, no length yet). It cannot be scanned until it ends, so neither
    the picker nor "their last stream" offers it (2026-12-18: the server's
    check found no busy channel whose newest row had finished)."""
    from src.vod import kick_vod
    live = {"is_live": True, "duration": 0, "session_title": "on now",
            "video": {"uuid": "11111111-1111-4111-8111-111111111111"}}
    done = {"is_live": False, "duration": 3_600_000, "session_title": "yesterday",
            "start_time": "2026-12-17 20:00:00", "video": {"uuid": KUUID}}
    assert [r["title"] for r in kick_vod.kick_vod_rows([live, done], "xqc")] == ["yesterday"]

    async def fake(url, params=None):
        return 200, [live, done]
    monkeypatch.setattr(kick_vod, "_get", fake)
    assert asyncio.run(kick_vod.latest_kick_vod("xqc"))["title"] == "yesterday"



# ── Kick's newer VOD API (the server's check: v7 ids 404 on the old one) ─────

def test_kicks_newer_vod_api_gives_the_recording(monkeypatch):
    from src.vod import kick_vod
    seen = []
    rec = "https://stream.kick.com/ivs/v1/1/abc/2026/12/17/20/0/xyz/media/hls/master.m3u8"

    async def fake(url, params=None):
        seen.append(url)
        return 200, {"data": {"recording_url": rec, "title": "t"}}
    monkeypatch.setattr(kick_vod, "_get", fake)
    assert asyncio.run(kick_vod.kick_vod_recording("668", KUUID)) == rec
    assert seen == [f"https://web.kick.com/api/v1/channels/668/videos/{KUUID}"]
    # nothing loose in, nothing loose out
    assert asyncio.run(kick_vod.kick_vod_recording("6;8", KUUID)) == ""
    for bad in ("http://stream.kick.com/a.m3u8", "https://127.0.0.1/a.m3u8",
                "https://localhost/a.m3u8", "https://x.kick.com/a.mp4", "https://a b.m3u8"):
        assert not kick_vod._recording_ok(bad), bad


def test_a_kick_playlist_comes_from_the_api_then_streamlink_picks_720p(store, monkeypatch):
    from src.vod import kick_vod
    rec = "https://stream.kick.com/ivs/v1/1/abc/media/hls/master.m3u8"
    asked = []

    async def recording(cid, uuid):
        return rec

    async def fake_proc(argv, timeout):
        asked.append(argv)
        return 0, (rec.replace("master", "720p60/playlist") + "\n").encode(), b""

    monkeypatch.setattr(kick_vod, "kick_vod_recording", recording)
    monkeypatch.setattr(fetch, "_proc", fake_proc)
    url, why = asyncio.run(fetch.vod_playlist(KUUID, "668"))
    assert url.endswith("720p60/playlist.m3u8") and why == ""
    assert asked[0][-2:] == ["hls://" + rec, fetch.VOD_QUALITY]


def test_with_no_recording_a_kick_vod_falls_back_to_streamlinks_plugin(store, monkeypatch):
    from src.vod import kick_vod
    asked = []

    async def none(cid, uuid):
        return ""

    async def fake_proc(argv, timeout):
        asked.append(argv)
        return 1, b"", b"error: 404"

    monkeypatch.setattr(kick_vod, "kick_vod_recording", none)
    monkeypatch.setattr(fetch, "_proc", fake_proc)
    url, why = asyncio.run(fetch.vod_playlist(KUUID, "668"))
    assert url == "" and "Kick's VOD API gave no recording" in why
    assert asked[0][-2] == f"https://kick.com/video/{KUUID}"


def test_a_kick_scans_cuts_carry_the_channel_id():
    import inspect
    src = inspect.getsource(A.run_vod_analysis)
    assert 'cut_extra = {"channel_id": str(info.get("channel_id") or "")} if kick else {}' in src
    assert src.count("**cut_extra") == 2
