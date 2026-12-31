"""The VOD scanner, brought up to date (owner, 2026-12-08: "make sure the VOD
scanner is up to date with all the changes we have made including the
highlight clips we have done so people can use it and get good results").

Held here:
  * the viewer-clip lookup asks Twitch for clips made since the broadcast
    began, not the channel's all-time top clips (which on a busy channel
    rarely included the scanned VOD's clips at all);
  * a moment viewers already clipped IS that Twitch clip: it carries the clip
    id, plays the clip, can be fetched (so downloaded, edited and posted), and
    is a Highlight, which keeps a reject from teaching the live detector;
  * a detected moment is untouched.
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from src.vod import analyzer


def _session(pages, seen):
    calls = {"n": 0}

    class _Resp:
        status = 200

        async def json(self):
            i = calls["n"]
            calls["n"] += 1
            return pages[i]

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

    class _Sess:
        def get(self, url, headers=None, params=None):
            seen.append(dict(params or {}))
            return _Resp()

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

    return MagicMock(side_effect=lambda *a, **k: _Sess())


PAGE = {"data": [
    {"id": "BraveClip-abc123", "video_id": "999", "vod_offset": 300, "duration": 28.0,
     "view_count": 120, "title": "Insane clutch", "url": "https://clips.twitch.tv/BraveClip-abc123",
     "embed_url": "https://clips.twitch.tv/embed?clip=BraveClip-abc123",
     "thumbnail_url": "https://clips-media.example/t.jpg"},
], "pagination": {}}


def test_the_lookup_asks_for_clips_since_the_broadcast_began():
    from src.output import twitch_clips as tc
    seen = []
    with patch.object(tc, "_get_app_token", new=AsyncMock(return_value="t")), \
         patch.object(tc.aiohttp, "ClientSession", _session([PAGE], seen)):
        out = asyncio.run(tc.get_clips_for_vod("123", "999", started_at="2026-12-01T18:00:00Z"))
    assert seen[0]["started_at"] == "2026-12-01T18:00:00Z" and seen[0]["ended_at"].endswith("Z")
    assert out[0]["embed_url"].endswith("clip=BraveClip-abc123")
    assert out[0]["thumbnail_url"] == "https://clips-media.example/t.jpg"


def test_without_a_start_the_lookup_is_as_before():
    from src.output import twitch_clips as tc
    seen = []
    with patch.object(tc, "_get_app_token", new=AsyncMock(return_value="t")), \
         patch.object(tc.aiohttp, "ClientSession", _session([PAGE], seen)):
        asyncio.run(tc.get_clips_for_vod("123", "999"))
    assert "started_at" not in seen[0] and "ended_at" not in seen[0]


def test_the_scan_passes_the_vod_start_along():
    import inspect
    src = inspect.getsource(analyzer.run_vod_analysis)
    assert 'started_at=info.get("created_at", "")' in src
    assert '"created_at":    v.get("created_at", "")' in inspect.getsource(analyzer.fetch_vod_info)


def _moment():
    return {"id": "m1", "platform": "twitch", "channel": "lacy", "status": "pending",
            "user_id": "u1", "is_vod_moment": True, "trigger_signals": [],
            "twitch_url": "https://www.twitch.tv/videos/999?t=4m30s",
            "embed_url": "https://player.twitch.tv/?video=999&t=4m30s",
            "thumbnail_url": "https://vod/thumb.jpg"}


VC = {"id": "BraveClip-abc123", "offset": 270.0, "duration": 28.0, "view_count": 120,
      "title": "Insane clutch", "url": "https://clips.twitch.tv/BraveClip-abc123",
      "embed_url": "https://clips.twitch.tv/embed?clip=BraveClip-abc123",
      "thumbnail_url": "https://clips-media.example/t.jpg"}


def test_a_viewer_clipped_moment_becomes_the_clip_and_a_highlight():
    m = _moment()
    analyzer._as_highlight(m, VC, "999")
    assert m["twitch_clip_id"] == "BraveClip-abc123"
    assert m["twitch_url"] == VC["url"] and m["embed_url"] == VC["embed_url"]
    assert m["vod_url"] == "https://www.twitch.tv/videos/999?t=4m30s"
    assert m["thumbnail_url"] == VC["thumbnail_url"] and m["duration_seconds"] == 28.0
    assert m["suggested"] is True and m["suggested_views"] == 120


def test_a_bad_clip_id_leaves_the_moment_alone():
    m = _moment()
    analyzer._as_highlight(m, {**VC, "id": "../nope"}, "999")
    assert "twitch_clip_id" not in m and "suggested" not in m


def test_it_can_be_downloaded_edited_and_posted(monkeypatch):
    """fetchable is what turns on Download, Edit and Post for a clip with no
    file yet (the Twitch fetch, on demand)."""
    from src.clips import fetch
    from src.auth import optout
    monkeypatch.setattr(fetch.settings, "clip_fetch_enabled", True)
    monkeypatch.setattr(optout, "is_opted_out", lambda *a, **k: False)
    m = _moment()
    assert not fetch.fetchable(m), "a detected moment has no clip to fetch"
    analyzer._as_highlight(m, VC, "999")
    assert fetch.fetchable(m)


def test_rejecting_one_does_not_teach_the_live_detector():
    from src.dashboard import api
    m = _moment()
    assert not api._excluded_from_learning(m)
    analyzer._as_highlight(m, VC, "999")
    assert api._excluded_from_learning(m)


def test_the_scan_list_says_highlight_clip_and_never_viewer_clipped():
    """Owner, 2026-12-08: "Make this not say viewer clipped make it say
    highlight clip and make it sparkly and lit up more"."""
    from src.dashboard.aurora_html import DASHBOARD_HTML as page
    i = page.index("const sc = Math.round(m.score||0);")
    row = page[i:i + 2500]
    assert "s.type!=='VIEWER_CLIPPED'" in row, "the signal list still prints VIEWER CLIPPED"
    assert ">Highlight clip</span>" in row and "vod-hl" in row
    css = page[page.index(".vod-row.vod-hl{"):page.index(".vod-wait{")]
    assert "hlShimmer" in css and "hlTwinkle" in css
    # The badge is lit and sparkly and the row's score is filled in the same
    # purple; the glow round the row went with the flat look (2026-12-31).
    assert ".vod-sc.hl{" in css and "var(--sug)" in css
    # Lit and sparkly, but still quiet under reduced motion and behind a player.
    assert "prefers-reduced-motion" in css and "body.hz-player .vod-hl-badge" in css
