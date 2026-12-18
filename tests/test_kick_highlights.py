"""Kick Highlights: what viewers clipped on a Kick channel, in Clip Review
(owner, 2026-12-08: "is there a way to see what other people are clipping on
kick like how we have highlight clips on twitch").

Checked from production before a line was written: the site's clips endpoint
answers HTTP 200 with twenty clips, newest first, and each clip's video_url is
an HLS playlist on clips.kick.com that ffmpeg copies to a 1080p MP4. The rows
below are shaped like what production returned that day.

What these pin: the Kick row parses into the buffer's shape and nothing else
gets through; a Kick channel's buffer and watchers are its own, never a
same-named Twitch channel's; the landed clip carries a playlist, never an
iframe URL; the fetcher copies (never encodes) only a clips.kick.com playlist,
honours Kick's opt-out list and the fetch switch; and the videoless sweep
leaves a Highlight it can fetch again alone.
"""

from __future__ import annotations

import asyncio
import inspect
import time

import pytest

from src.clips import fetch
from src.clips import files as clip_files
from src.ingestion.platform import kick

CID = "clip_01M99PXWS50PQ9ZXV0H3A38YX2"
VIDEO = f"https://clips.kick.com/clips/7b/{CID}/master.m3u8"


def _kick_clip(**over):
    c = {"id": CID, "title": "Rey Forzando", "views": 384, "view_count": 384,
         "duration": 29, "created_at": "2026-12-08T02:15:36.091074Z",
         "clip_url": VIDEO, "video_url": VIDEO,
         "thumbnail_url": f"https://clips.kick.com/clips/7b/{CID}/thumbnail.webp",
         "livestream_id": "142556241", "privacy": "CLIP_PRIVACY_PUBLIC",
         "channel": {"id": 1, "username": "Coringa", "slug": "coringa"},
         "creator": {"id": 117467500, "username": "someone", "slug": "someone"}}
    c.update(over)
    return c


# ── reading Kick ──────────────────────────────────────────────────────────────

def test_kick_time_becomes_the_shape_the_buffer_reads():
    assert kick._clip_ts("2026-12-08T02:15:36.091074Z") == "2026-12-08T02:15:36Z"
    assert kick._clip_ts("2026-12-08T02:15:36Z") == "2026-12-08T02:15:36Z"
    assert kick._clip_ts("2026-12-08T02:15:36+00:00") == "2026-12-08T02:15:36Z"
    # Not UTC, or not a time: refused rather than guessed.
    assert kick._clip_ts("2026-12-08T02:15:36-05:00") == ""
    assert kick._clip_ts("0001-01-01") == "" and kick._clip_ts(None) == ""


def test_a_kick_clip_becomes_a_buffer_row():
    row = kick._clip_row(_kick_clip(), "coringa")
    assert row["id"] == CID and row["creator_id"] == "117467500"
    assert row["created_at"] == "2026-12-08T02:15:36Z"
    assert row["embed_url"] == VIDEO and row["view_count"] == 384
    assert row["url"] == "https://kick.com/coringa"
    assert row["title"] == "Rey Forzando" and row["duration"] == 29.0


@pytest.mark.parametrize("over, why", [
    ({"video_url": "https://evil.example/x.m3u8", "clip_url": ""}, "video off clips.kick.com"),
    ({"video_url": "file:///etc/passwd", "clip_url": ""}, "not https at all"),
    ({"video_url": VIDEO + "?x=1", "clip_url": ""}, "anything after the playlist"),
    ({"id": "clip_../../x"}, "an id that is not a Kick clip id"),
    ({"created_at": "yesterday"}, "no usable time"),
    ({"privacy": "CLIP_PRIVACY_PRIVATE"}, "kept private by its maker"),
    ({"channel": {"slug": "someoneelse"}}, "another channel's clip"),
])
def test_rows_that_do_not_fit_are_dropped(over, why):
    assert kick._clip_row(_kick_clip(**over), "coringa") is None, why


def test_recent_clips_reads_the_site_endpoint(monkeypatch):
    seen = []

    class _P:
        async def _get_json(self, url, headers=None, params=None):
            seen.append((url, headers))
            return 200, {"clips": [_kick_clip(), _kick_clip(id="bad")]}
    monkeypatch.setattr(kick, "_client", lambda: _P())
    rows = asyncio.run(kick.recent_clips("Coringa"))
    assert [r["id"] for r in rows] == [CID]
    assert seen[0][0] == "https://kick.com/api/v2/channels/coringa/clips"
    assert seen[0][1] is kick._BROWSER_HEADERS


def test_recent_clips_says_none_when_kick_does_not_answer(monkeypatch):
    class _P:
        async def _get_json(self, url, headers=None, params=None):
            return 403, None
    monkeypatch.setattr(kick, "_client", lambda: _P())
    assert asyncio.run(kick.recent_clips("coringa")) is None
    assert asyncio.run(kick.recent_clips("../x")) is None


# ── one channel name, two platforms ───────────────────────────────────────────

def test_a_kick_channel_has_its_own_buffer():
    from src.trigger import suggested_clips as sc
    sc.reset()
    try:
        tw = sc.buffer_for("xqc")
        kk = sc.buffer_for("xqc", platform="kick")
        assert tw is not kk and kk is sc.buffer_for("xqc", platform="kick")
        assert kk.channel == "xqc"
    finally:
        sc.reset()


def test_watchers_are_counted_per_platform(monkeypatch):
    from src.dashboard import api
    monkeypatch.setattr(api, "_streams", {
        "a:xqc": {"channel": "xqc", "user_id": "a"},                     # Twitch (no field)
        "b:xqc": {"channel": "xqc", "user_id": "b", "platform": "kick"},
    })
    assert api.watchers_of("xqc", "kick") == ["b"]
    assert api.watchers_of("xqc", "twitch") == ["a"]
    assert api.watchers_of("xqc") == ["a", "b"]


def test_the_worker_asks_for_watchers_on_its_own_platform():
    from src.ingestion import stream_worker as sw
    src = inspect.getsource(sw.StreamWorker._land_suggestions)
    assert "host.watchers_of(self._config.channel, self._config.platform_name)" in src


# ── landing ───────────────────────────────────────────────────────────────────

def test_a_landed_kick_highlight_carries_a_playlist_not_an_iframe(monkeypatch):
    from src.ingestion import stream_worker as sw
    from src.ingestion import host
    from src.trigger import dismissed_suggestions
    from src.trigger.suggested_clips import Suggestion
    got = []

    async def _room(uid):
        return 0, 5

    async def _ready(meta):
        got.append(meta)
    monkeypatch.setattr(host, "suggestion_room", _room)
    monkeypatch.setattr(host, "notify_clip_ready", _ready)
    monkeypatch.setattr(dismissed_suggestions, "is_dismissed", lambda *a, **k: False)
    s = Suggestion(slug=CID, url="https://kick.com/coringa", embed_url=VIDEO,
                   thumbnail_url="https://clips.kick.com/t.webp", title="t",
                   created_at=time.time(), view_count=3, clipper_count=2,
                   duration=29.0, channel="coringa")
    asyncio.run(sw._land_for_user([s], "u1", None, "kick"))
    (m,) = got
    assert m["platform"] == "kick" and m["suggested"] is True
    assert m["embed_url"] == "" and m["twitch_clip_id"] == "" and m["twitch_url"] == ""
    assert m["kick_clip_id"] == CID and m["kick_video_url"] == VIDEO
    assert m["platform_url"] == "https://kick.com/coringa"


class _KickWorker:
    def __init__(self):
        self._config = type("C", (), {"user_id": "u1", "platform_name": "kick",
                                      "channel": "coringa"})()
        self._stream_info = None
        self.landed = []

    async def _land_suggestions(self, buf):
        self.landed.append(buf)


def _poll(monkeypatch, enabled=True, opted_out=False, rows=None):
    from src.ingestion import stream_worker as sw
    from src.trigger import viewer_clips, suggested_clips as sc
    from src.auth import optout
    sc.reset()
    monkeypatch.setattr(viewer_clips, "_last_poll", {})
    monkeypatch.setattr(fetch.settings, "clip_fetch_enabled", enabled)
    monkeypatch.setattr(optout, "is_opted_out", lambda name, platform=None: opted_out)
    asked = []

    async def _recent(slug):
        asked.append(slug)
        return rows if rows is not None else [kick._clip_row(_kick_clip(), "coringa")]
    monkeypatch.setattr(kick, "recent_clips", _recent)
    w = _KickWorker()
    asyncio.run(sw.StreamWorker._record_kick_clips(w))
    return w, asked


def test_the_kick_poll_offers_rows_to_the_kick_buffer(monkeypatch):
    from src.trigger import suggested_clips as sc, viewer_clips
    w, asked = _poll(monkeypatch)
    assert asked == ["coringa"] and len(w.landed) == 1
    assert w.landed[0] is sc.buffer_for("coringa", platform="kick")
    assert CID in w.landed[0]._pending
    # Its own clock: a Twitch channel of the same name is still due.
    assert not viewer_clips.due("kick:coringa") and viewer_clips.due("coringa")
    sc.reset()


@pytest.mark.parametrize("kw, why", [
    ({"enabled": False}, "with fetching off a Kick Highlight could never play"),
    ({"opted_out": True}, "the broadcaster said no"),
])
def test_the_kick_poll_stays_quiet(monkeypatch, kw, why):
    w, asked = _poll(monkeypatch, **kw)
    assert asked == [] and w.landed == [], why


def test_a_kick_worker_takes_the_kick_path():
    from src.ingestion import stream_worker as sw
    src = inspect.getsource(sw.StreamWorker._record_viewer_clips)
    assert src.index("_record_kick_clips") < src.index('!= "twitch"')


# ── fetching ──────────────────────────────────────────────────────────────────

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
    from src.auth import optout
    monkeypatch.setattr(optout, "is_opted_out", lambda name, platform=None: False)
    return root


def _highlight(**over):
    c = {"id": "k1", "platform": "kick", "channel": "coringa", "suggested": True,
         "kick_clip_id": CID, "kick_video_url": VIDEO}
    c.update(over)
    return c


def test_a_kick_highlight_is_fetchable(store):
    assert fetch.fetchable(_highlight())
    assert fetch.source_args(_highlight()) == (CID, VIDEO)


@pytest.mark.parametrize("over, why", [
    ({"kick_video_url": "", "kick_clip_id": ""}, "a Kick clip Highlightz cut has nowhere to come from"),
    ({"kick_video_url": "https://evil.example/x.m3u8"}, "only clips.kick.com"),
    ({"kick_clip_id": "nope"}, "no Kick clip id"),
])
def test_what_is_not_fetchable_from_kick(store, over, why):
    assert not fetch.fetchable(_highlight(**over)), why


def test_kick_opt_outs_are_honoured(store, monkeypatch):
    from src.auth import optout
    asked = []
    monkeypatch.setattr(optout, "is_opted_out",
                        lambda name, platform=None: asked.append((name, platform)) or True)
    assert not fetch.fetchable(_highlight())
    assert asked == [("coringa", "kick")]


def test_kick_is_off_when_fetching_is_off(store, monkeypatch):
    monkeypatch.setattr(fetch.settings, "clip_fetch_enabled", False)
    assert not fetch.fetchable(_highlight())


class _Proc:
    def __init__(self, out):
        self.returncode, self._out = 0, out

    async def communicate(self):
        self._out.write_bytes(b"\0" * 4096)
        return b"", b""


def test_a_kick_clip_is_copied_by_ffmpeg_never_encoded(store, monkeypatch):
    calls = []

    async def fake(*argv, **_kw):
        from pathlib import Path
        calls.append(list(argv))
        return _Proc(Path(argv[-1]))
    monkeypatch.setattr(fetch.asyncio, "create_subprocess_exec", fake)
    path = asyncio.run(fetch.fetch_clip(_highlight()))
    (argv,) = calls
    assert argv[0] == fetch.settings.ffmpeg_path
    assert argv[argv.index("-i") + 1] == VIDEO
    assert argv[argv.index("-c") + 1] == "copy"
    for encoder in ("libx264", "libx265", "-crf", "-preset"):
        assert encoder not in argv
    assert path.is_file() and path.name == "k1.mp4"
    assert not list(store.glob("*.part"))


def test_a_bad_kick_url_never_reaches_a_subprocess(store, monkeypatch):
    calls = []

    async def fake(*argv, **_kw):
        calls.append(argv)
    monkeypatch.setattr(fetch.asyncio, "create_subprocess_exec", fake)
    with pytest.raises(fetch.FetchFailed):
        asyncio.run(fetch.fetch("k1", CID, kick_url="https://evil.example/x.m3u8"))
    assert calls == []


def test_a_failed_kick_fetch_names_kick(monkeypatch):
    from src.dashboard import api
    sent = []

    async def _fail(*a, **k):
        raise fetch.FetchFailed("x")

    async def _b(event, user_id=None):
        sent.append(event)
    monkeypatch.setattr(fetch, "fetch", _fail)
    monkeypatch.setattr(fetch.settings, "clip_fetch_enabled", True)
    monkeypatch.setattr(api, "broadcast", _b)
    asyncio.run(api._fetch_and_announce("k1", "u1", CID, VIDEO))
    assert sent[0]["event"] == "clip_fetch_failed" and "Kick" in sent[0]["message"]


def test_a_new_kick_highlight_is_fetched_without_waiting(monkeypatch, store):
    """Nothing captures a viewer's clip, so the capture window is not waited
    out: the card has no video until this lands."""
    from src.dashboard import api
    started, slept = [], []

    async def _announce(cid, uid, slug, kick_url=None):
        started.append((cid, slug, kick_url))

    real_sleep = asyncio.sleep

    async def _sleep(s):
        slept.append(s)
        await real_sleep(0)
    monkeypatch.setattr(api, "_fetch_and_announce", _announce)
    monkeypatch.setattr(api.asyncio, "sleep", _sleep)
    clip = _highlight(user_id="u1")
    monkeypatch.setattr(api, "_clips", {"k1": clip})
    asyncio.run(api._fetch_when_capture_misses(clip))
    assert slept == [0] and started == [("k1", CID, VIDEO)]


def test_the_sweep_leaves_a_fetchable_highlight_alone(store, monkeypatch):
    from src.dashboard import api
    now = time.time()
    monkeypatch.setattr(api, "_clips", {
        "k1": _highlight(status="pending", user_id="u1", created_at=now - 7200)})
    assert asyncio.run(api.sweep_videoless_kick_clips(now=now)) == 0
    assert "k1" in api._clips


# ── the dashboard ─────────────────────────────────────────────────────────────

def test_the_modal_fetches_a_kick_highlight_when_opened():
    from src.dashboard.aurora_html import DASHBOARD_HTML as page
    i = page.index("function ClipModal(")
    body = page[i:page.index("if (!clip) return null;", i)]
    # Since 2026-12-18 the same opening fetch also cuts a VOD clip again.
    assert "(clip.platform==='kick' && clip.suggested)" in body and "hz_fetch_clip" in body
    assert "Get it from Kick" in page
    assert "Getting the video from {outName}" in page


def test_the_legal_pages_say_kick_clips_are_retrieved():
    from src.dashboard import api
    assert "retrieving that clip's video from Kick" in api.TOS_HTML
    assert "is retrieved from Kick so it can play for you" in api.PRIVACY_HTML
