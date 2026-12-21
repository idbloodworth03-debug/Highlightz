"""One VOD, the same chat, every scan (owner, 2026-12-21: "when you paste a
link in the VOD scanner is produces different results then when you pick from
the saved streams why is this the case ... I need them to be consistent").

Both ways send /vod/analyze the same VOD and the same preset; what differed
was the read of the VOD's chat. The first Twitch page that failed ended the
fetch, and the scan scored whatever came before it; a Kick window that failed
was left out silently; a failed read of the viewer clips dropped every
Highlight from that scan only. Held here: a failed page is asked again, the
end of a VOD is still the end, what could not be read is said on the scan,
and the viewer clips are read again before a scan goes without them.
"""

import asyncio
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest

from src.vod import analyzer as A
from src.vod import kick_vod


# ── Twitch: one page of chat ─────────────────────────────────────────────────

class _Resp:
    def __init__(self, status, body):
        self.status, self._body = status, body

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def json(self, content_type=None):
        if isinstance(self._body, Exception):
            raise self._body
        return self._body


class _Session:
    """Answers in order; counts the asks."""
    def __init__(self, answers):
        self.answers, self.asked = list(answers), 0

    def post(self, *a, **k):
        self.asked += 1
        status, body = self.answers.pop(0) if self.answers else (200, _service_error())
        return _Resp(status, body)


def _edges(n, at=100):
    return [{"data": {"video": {"comments": {"edges": [
        {"node": {"contentOffsetSeconds": at + i, "commenter": {"displayName": "v"},
                  "message": {"fragments": [{"text": f"msg {at + i}"}]}}} for i in range(n)]}}}}]


def _service_error():
    return [{"errors": [{"message": "service error", "path": ["video", "comments"]}],
             "data": {"video": {"comments": None}}}]


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(A, "_PAGE_BACKOFF", (0.0,))


def _page(session, offset, duration=7001.0):
    return asyncio.run(A._comments_page(session, {}, "2946762874", offset, duration))


def test_a_failed_page_is_asked_again():
    s = _Session([(500, None), (200, ValueError("not json")), (200, _service_error()), (200, _edges(3))])
    edges, failed = _page(s, 3000)
    assert len(edges) == 3 and failed is False and s.asked == 4


def test_past_the_end_of_the_vod_is_the_end_and_is_not_asked_again():
    s = _Session([(200, _service_error())])
    assert _page(s, 7010) == ([], False) and s.asked == 1


def test_a_vod_that_is_gone_is_the_end():
    s = _Session([(200, [{"data": {"video": None}}])])
    assert _page(s, 0) == ([], False) and s.asked == 1


def test_a_page_that_never_comes_is_a_failure_not_the_end():
    s = _Session([(503, None)] * A._PAGE_TRIES)
    assert _page(s, 3000) == ([], True) and s.asked == A._PAGE_TRIES


# ── Twitch: the whole fetch ──────────────────────────────────────────────────

def _run_fetch(monkeypatch, pages):
    """fetch_vod_chat with _comments_page answering from `pages`
    ({offset: (edges, failed)}; anything else is the end)."""
    async def fake(session, hdrs, vod_id, offset, duration):
        return pages.get(int(offset), ([], False))
    monkeypatch.setattr(A, "_comments_page", fake)
    monkeypatch.setattr(A.asyncio, "sleep", AsyncMock())
    report = {}
    msgs = asyncio.run(A.fetch_vod_chat("1", duration=7001.0, report=report))
    return msgs, report


def _node_edges(offsets):
    return [{"node": {"contentOffsetSeconds": o, "commenter": {"displayName": "v"},
                      "message": {"fragments": [{"text": f"m{o}"}]}}} for o in offsets]


def test_a_whole_read_says_nothing(monkeypatch):
    msgs, report = _run_fetch(monkeypatch, {0: (_node_edges([1, 2, 3]), False)})
    assert len(msgs) == 3 and report == {}


def test_a_read_that_stops_says_where(monkeypatch):
    msgs, report = _run_fetch(monkeypatch, {0: (_node_edges([10, 20, 30]), False), 31: ([], True)})
    assert len(msgs) == 3
    assert report == {"complete": False, "stopped_at": 31.0}


def test_the_note_says_what_was_not_read():
    t = A.chat_note({"complete": False, "stopped_at": 5025}, 10930, kick=False)
    assert t.startswith("Twitch stopped sending this stream's chat at 1h23m45s of 3h02m10s")
    assert "Scan it again" in t
    assert "2 minutes" in A.chat_note({"missed_s": 150}, 10930, kick=True)
    assert A.chat_note({"missed_s": 10}, 10930, kick=True) == "", "a few seconds is not worth a warning"
    assert A.chat_note({}, 10930, kick=False) == ""


# ── Kick: one window of chat ─────────────────────────────────────────────────

def _kick(monkeypatch, answers):
    """fetch_kick_vod_chat over 10 seconds (two windows) with _get answering
    in order."""
    calls = []

    async def fake_get(url, params=None):
        calls.append(params)
        a = answers.pop(0) if answers else (200, {"data": {"messages": []}})
        if isinstance(a, Exception):
            raise a
        return a
    monkeypatch.setattr(kick_vod, "_get", fake_get)
    monkeypatch.setattr(kick_vod.asyncio, "sleep", AsyncMock())
    monkeypatch.setattr(kick_vod, "WORKERS", 1)
    report = {}
    start = datetime(2026, 12, 20, tzinfo=timezone.utc)
    msgs = asyncio.run(kick_vod.fetch_kick_vod_chat("9", start, 10.0, report=report))
    return msgs, report, calls


def _kick_msg(sec):
    return {"id": f"m{sec}", "created_at": f"2026-12-20T00:00:{sec:02d}Z", "content": "hi",
            "sender": {"username": "v"}}


def test_a_kick_hiccup_is_asked_again(monkeypatch):
    msgs, report, calls = _kick(monkeypatch, [(502, None), (200, {"data": {"messages": [_kick_msg(2)]}})])
    assert len(msgs) == 1 and report["missed_s"] == 0


def test_a_kick_window_never_answered_is_counted(monkeypatch):
    msgs, report, calls = _kick(monkeypatch, [OSError("reset")] * kick_vod.WINDOW_TRIES)
    assert report["missed_s"] == kick_vod.WINDOW_SECS


def test_a_kick_404_is_an_answer_not_a_miss(monkeypatch):
    msgs, report, calls = _kick(monkeypatch, [(404, None)])
    assert report["missed_s"] == 0


# ── the scan ─────────────────────────────────────────────────────────────────

def _chat():
    out = []
    for t in range(0, 1800, 4):
        out.append({"offset": float(t), "text": "ok", "author": f"a{t % 7}"})
    for t in range(600, 612):
        for k in range(30):
            out.append({"offset": t + k / 30, "text": "OMG LETS GO", "author": f"b{k}"})
    return sorted(out, key=lambda m: m["offset"])


def _scan(monkeypatch, chat_fill=None, clips=None):
    from src.clips import fetch
    monkeypatch.setattr(fetch.settings, "clip_fetch_enabled", False)
    monkeypatch.setattr(A, "_load_profile", AsyncMock(return_value=None))
    from src.output import twitch_clips as tc
    monkeypatch.setattr(tc, "resolve_broadcaster_id", AsyncMock(return_value="42"))
    get_clips = AsyncMock(side_effect=clips or [[], []])
    monkeypatch.setattr(tc, "get_clips_for_vod", get_clips)
    monkeypatch.setattr(A.asyncio, "sleep", AsyncMock())
    info = {"id": "1", "title": "T", "channel": "chan", "game": "G", "duration": 1800.0,
            "thumbnail_url": "", "url": "u", "created_at": "2026-12-01T00:00:00Z"}

    async def chat(vod_id, duration=0, on_progress=None, report=None):
        if chat_fill and report is not None:
            report.update(chat_fill)
        return _chat()
    metas, done = [], []

    async def on_progress(pct, meta): metas.append(meta)
    async def on_moment(m): pass
    async def on_done(ms): done.append(ms)
    async def on_error(msg): raise AssertionError(msg)

    with patch.object(A, "_get_app_token", return_value="tok"), \
         patch.object(A, "fetch_vod_info", return_value=info), \
         patch.object(A, "fetch_vod_chat", chat):
        asyncio.run(A.run_vod_analysis("1", "", "default", "u", on_progress, on_moment, on_done, on_error))
    return metas, done, get_clips


def test_a_scan_of_part_of_the_chat_says_so(monkeypatch):
    metas, done, _ = _scan(monkeypatch, chat_fill={"complete": False, "stopped_at": 900.0})
    notes = [m["chat_note"] for m in metas if m.get("chat_note")]
    assert notes and "at 15m00s of 30m00s" in notes[0]
    assert done, "the scan did not finish"


def test_a_whole_scan_says_nothing(monkeypatch):
    metas, done, _ = _scan(monkeypatch)
    assert not any(m.get("chat_note") for m in metas)


def test_the_viewer_clips_are_read_again_before_a_scan_goes_without(monkeypatch):
    _, _, get_clips = _scan(monkeypatch, clips=[[], []])
    assert get_clips.await_count == 2
    _, _, get_clips = _scan(monkeypatch, clips=[[{"id": "c", "offset": 600.0, "duration": 20.0,
                                                   "view_count": 5, "title": "t", "url": "u"}]])
    assert get_clips.await_count == 1, "clips that came the first time were asked for again"


# ── the job and the card ─────────────────────────────────────────────────────

def test_the_note_is_kept_on_the_job_and_shown_on_its_card():
    import inspect
    from src.dashboard import api
    from src.dashboard.aurora_html import DASHBOARD_HTML
    src = inspect.getsource(api.start_vod_analysis)
    assert '"chat_note")' in src, "the note is not kept on the job, so a reconnect loses it"
    assert "...(msg.chat_note?{chat_note:msg.chat_note}:{})" in DASHBOARD_HTML
    assert "{job.chat_note && job.status!=='failed' && (" in DASHBOARD_HTML
