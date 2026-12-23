"""YouTube Live, read without the Data API (owner, 2026-12-16: "can we get
youtube live on our platform that would be very nice").

What these defend, with pages shaped like YouTube's own:
  1. a channel's /live page is read as live / offline / upcoming / blocked,
     and a bot check is NEVER reported as "offline";
  2. the chat pop-out gives a token for "Live chat" (every message), not
     "Top chat";
  3. one chat answer gives its messages, its Super Chats and members as hype,
     and the next token;
  4. YouTube stays out of reach for users until it is switched on.
"""

import asyncio
import json

import pytest

from src.ingestion.platform import youtube as Y
from src.chat.platform import youtube_chat as C


def _page(player=None, initial=None, extra=""):
    out = '<html><head><link rel="canonical" href="https://www.youtube.com/watch?v=abc"></head><body>'
    if player is not None:
        out += "<script>var ytInitialPlayerResponse = " + json.dumps(player) + ";</script>"
    if initial is not None:
        out += '<script>var ytInitialData = ' + json.dumps(initial) + ";</script>"
    return out + extra + "</body></html>"


LIVE = {"playabilityStatus": {"status": "OK"},
        "videoDetails": {"videoId": "vid12345678", "title": "Beats {to} relax", "author": "Chan",
                         "channelId": "UCxxxxxxxxxxxxxxxxxxxxxx", "isLive": True, "viewCount": "99"},
        "microformat": {"playerMicroformatRenderer": {"liveBroadcastDetails": {"isLiveNow": True}}}}


def test_a_live_page():
    p = Y.parse_live_page(_page(LIVE, extra='"originalViewCount":"12345"'))
    assert p["state"] == "live" and p["video_id"] == "vid12345678" and p["viewers"] == 12345
    assert p["title"] == "Beats {to} relax", "braces in a title must not break the parse"
    assert Y.parse_live_page(_page(LIVE))["viewers"] == 99, "falls back to the player's count"


def test_offline_upcoming_and_past_broadcasts():
    channel_page = ('<html><link rel="canonical" href="https://www.youtube.com/channel/UCx"><body>'
                    '<a href="/watch?v=old1">a past video</a></body></html>')
    assert Y.parse_live_page(channel_page)["state"] == "offline", "video links on a channel page are not a broadcast"
    up = {"playabilityStatus": {"status": "LIVE_STREAM_OFFLINE", "reason": "Live in 3 hours"},
          "videoDetails": {"videoId": "v", "isUpcoming": True}}
    assert Y.parse_live_page(_page(up))["state"] == "upcoming"
    past = {"playabilityStatus": {"status": "OK"}, "videoDetails": {"videoId": "v", "isLiveContent": True}}
    assert Y.parse_live_page(_page(past))["state"] == "offline"


def test_a_bot_check_is_blocked_not_offline():
    bot = {"playabilityStatus": {"status": "LOGIN_REQUIRED",
                                 "reason": "Sign in to confirm you\u2019re not a bot"},
           "videoDetails": {"videoId": "v", "isLive": True}}
    assert Y.parse_live_page(_page(bot))["state"] == "blocked"

    class Fake(Y.YouTubePlatform):
        async def read_live_page(self, channel):
            return Y.parse_live_page(_page(bot))
    with pytest.raises(Y.YouTubeBlocked):
        asyncio.run(Fake().is_live("someone"))


def test_one_refusal_is_asked_again_before_it_is_believed(monkeypatch):
    """Measured on the real site, 2026-12-22: the first request of a visit is
    refused and the next is served. The Dec 16 check stopped at the first."""
    monkeypatch.setattr(Y, "BLOCKED_PAUSE_S", 0)
    blocked = {"state": "blocked", "reason": "Sign in to confirm you\u2019re not a bot"}

    class Clears(Y.YouTubePlatform):
        calls = 0

        async def _read_once(self, channel):
            self.calls += 1
            return dict(blocked) if self.calls == 1 else Y.parse_live_page(_page(LIVE))
    yt = Clears()
    page = asyncio.run(yt.read_live_page("chan1"))
    assert page["state"] == "live" and page["attempts"] == 2 and yt.calls == 2

    class Stays(Y.YouTubePlatform):
        calls = 0

        async def _read_once(self, channel):
            self.calls += 1
            return dict(blocked)
    yt = Stays()
    page = asyncio.run(yt.read_live_page("chan2"))
    assert page["state"] == "blocked" and yt.calls == 1 + Y.BLOCKED_RETRIES
    assert Y.last_blocked["at"] > 0 and "bot" in Y.last_blocked["reason"], "the admin page is told"
    again = Stays()
    with pytest.raises(Y.YouTubeBlocked):
        asyncio.run(again.is_live("chan2"))
    assert again.calls == 0, "a refusal is remembered: the server backs off instead of asking harder"

    class Offline(Y.YouTubePlatform):
        calls = 0

        async def _read_once(self, channel):
            self.calls += 1
            return {"state": "offline", "reason": "x"}
    yt = Offline()
    assert asyncio.run(yt.read_live_page("chan3"))["attempts"] == 1 and yt.calls == 1, \
        "only a refusal is asked again"


def test_one_read_of_a_page_serves_everybody_for_a_while(monkeypatch):
    class Counts(Y.YouTubePlatform):
        calls = 0

        async def _read_once(self, channel):
            Counts.calls += 1
            return Y.parse_live_page(_page(LIVE))
    a, b = Counts(), Counts()
    asyncio.run(a.read_live_page("@SomeOne"))
    asyncio.run(b.read_live_page("someone"))
    asyncio.run(b.get_stream_info("someone"))
    assert Counts.calls == 1, "two workers, three asks, one request to YouTube"
    monkeypatch.setattr(Y, "PAGE_TTL_S", 0)
    asyncio.run(a.read_live_page("someone"))
    assert Counts.calls == 2, "and it is read again once it is old"

    class Odd(Y.YouTubePlatform):
        calls = 0

        async def _read_once(self, channel):
            Odd.calls += 1
            return {"state": "unknown", "reason": "no player on the page"}
    monkeypatch.setattr(Y, "PAGE_TTL_S", 45)
    asyncio.run(Odd().read_live_page("odd"))
    asyncio.run(Odd().read_live_page("odd"))
    assert Odd.calls == 2, "a page that could not be read is not remembered"


def test_the_broadcast_start_and_latency_are_read():
    live = json.loads(json.dumps(LIVE))
    live["microformat"]["playerMicroformatRenderer"]["liveBroadcastDetails"]["startTimestamp"] = \
        "2026-11-03T18:00:39+00:00"
    live["videoDetails"]["latencyClass"] = "MDE_STREAM_OPTIMIZATIONS_RENDERER_LATENCY_LOW"
    live["videoDetails"]["isLiveDvrEnabled"] = True
    p = Y.parse_live_page(_page(live))
    assert p["started_at"] == 1793728839.0 and p["latency_s"] == 7.0 and p["dvr"] is True
    assert Y.parse_live_page(_page(LIVE))["started_at"] == 0.0, "missing reads as unknown, not as zero o'clock"
    assert Y.parse_live_page(_page(LIVE))["latency_s"] == 15.0
    assert Y.parse_started_at("nonsense") == 0.0

    class Fake(Y.YouTubePlatform):
        async def _read_once(self, channel):
            return Y.parse_live_page(_page(live))
    info = asyncio.run(Fake().get_stream_info("startchan"))
    assert info.started_at == 1793728839.0 and info.latency_s == 7.0


def test_what_a_user_pastes_becomes_a_channel():
    n = Y.normalize_channel
    assert n("@LofiGirl") == "lofigirl" and n("LofiGirl") == "lofigirl"
    assert n("https://www.youtube.com/@LofiGirl/live") == "lofigirl"
    assert n("youtube.com/@some.name?si=abc") == "some.name"
    assert n("https://m.youtube.com/@Lofi_Girl/streams") == "lofi_girl"
    uc = "UCSJ4gkVC6NrvII8umztf0Ow"
    assert n("https://www.youtube.com/channel/" + uc) == uc, "an id is case-sensitive and kept as written"
    assert n(uc) == uc
    for bad in ("", "ab", "https://www.youtube.com/watch?v=4t4AQ15yj1M", "no spaces here",
                ".dot", "dot.", "two..dots", "a/b", "x" * 31):
        with pytest.raises(ValueError):
            n(bad)


def _check():
    import importlib.util
    import pathlib
    path = pathlib.Path(__file__).resolve().parent.parent / "scripts" / "youtube_live_check.py"
    spec = importlib.util.spec_from_file_location("youtube_live_check", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_server_check_tries_every_channel(monkeypatch, capsys):
    K = _check()
    answers = {"a": {"state": "blocked", "reason": "bot", "attempts": 3},
               "b": {"state": "offline", "reason": "nothing on"},
               "c": {**Y.parse_live_page(_page(LIVE)), "attempts": 2}}

    class Fake:
        async def read_live_page(self, ch):
            return answers[ch]

        async def close(self):
            pass
    monkeypatch.setattr(Y, "YouTubePlatform", Fake)
    page, problem = asyncio.run(K.step_page(["a", "b", "c"]))
    assert page and page["video_id"] == "vid12345678" and problem is None
    assert "served on request 2" in capsys.readouterr().out
    page, problem = asyncio.run(K.step_page(["a", "b"]))
    assert page is None and problem["state"] == "blocked", "refused only after every channel was tried"
    page, problem = asyncio.run(K.step_page(["b"]))
    assert page is None and problem is None, "nobody live is not a refusal"


def test_the_check_names_a_video_refusal():
    K = _check()
    assert K.video_refused("error: Could not get video info - LOGIN_REQUIRED: Sign in to confirm you\u2019re not a bot")
    assert not K.video_refused("error: The specified stream(s) '720p60' could not be found")
    assert "works from this server" in K.result_line(True, True, False)
    assert "refused the VIDEO" in K.result_line("refused", True, False)
    assert "while signed out" in K.result_line("refused", True, False)
    assert "even signed in" in K.result_line("refused", True, True)
    assert "MOMENTS work" in K.result_line("refused", True, True), "page and chat are all a moment needs"
    assert "MOMENTS work" not in K.result_line("refused", False, True)
    assert "the video did not" in K.result_line(False, True, False)
    assert "the chat did not" in K.result_line(True, False, False)
    assert K.ALWAYS_LIVE[0] == "LofiGirl", "a channel with chat on comes first"


def test_an_unreadable_page_is_an_error_not_offline():
    assert Y.parse_live_page("<html>nothing here</html>")["state"] == "unknown"

    class Fake(Y.YouTubePlatform):
        async def read_live_page(self, channel):
            return {"state": "unknown", "reason": "no player on the page"}
    with pytest.raises(RuntimeError):
        asyncio.run(Fake().is_live("someone"))


def test_stream_info_for_a_live_channel():
    class Fake(Y.YouTubePlatform):
        async def read_live_page(self, channel):
            return Y.parse_live_page(_page(LIVE, extra='"originalViewCount":"7"'))
    info = asyncio.run(Fake().get_stream_info("chan"))
    assert info.platform == "youtube" and info.chat_channel_id == "vid12345678"
    assert info.stream_url == "https://www.youtube.com/watch?v=vid12345678" and info.viewer_count == 7


def test_live_urls():
    assert Y.live_url("@LofiGirl") == "https://www.youtube.com/@LofiGirl/live"
    assert Y.live_url("lofigirl") == "https://www.youtube.com/@lofigirl/live"
    assert Y.live_url("UC" + "a" * 22) == "https://www.youtube.com/channel/UC" + "a" * 22 + "/live"
    for bad in ("", "a b", "x/../y", "ab"):
        with pytest.raises(ValueError):
            Y.live_url(bad)


def _token(t):
    return {"reloadContinuationData": {"continuation": t}}


def test_the_chat_page_picks_live_chat_over_top_chat():
    initial = {"contents": {"liveChatRenderer": {
        "continuations": [{"invalidationContinuationData": {"continuation": "DEFAULT"}}],
        "header": {"liveChatHeaderRenderer": {"viewSelector": {"sortFilterSubMenuRenderer": {"subMenuItems": [
            {"title": "Top chat", "selected": True, "continuation": _token("TOP")},
            {"title": "Live chat", "selected": False, "continuation": _token("ALL")}]}}}}}}}
    cfg = C.parse_chat_page(_page(initial=initial, extra='"INNERTUBE_API_KEY":"k1","INNERTUBE_CLIENT_VERSION":"2.2026"'))
    assert cfg == {"continuation": "ALL", "api_key": "k1", "client_version": "2.2026"}
    no_selector = {"contents": {"liveChatRenderer": {
        "continuations": [{"timedContinuationData": {"continuation": "T", "timeoutMs": 5000}}]}}}
    assert C.parse_chat_page(_page(initial=no_selector))["continuation"] == "T"


def test_no_chat_on_the_page():
    assert C.parse_chat_page(_page(initial={"contents": {"messageRenderer": {}}})) is None
    assert C.parse_chat_page("<html></html>") is None


def test_one_chat_answer():
    data = {"continuationContents": {"liveChatContinuation": {
        "continuations": [{"invalidationContinuationData": {"continuation": "NEXT", "timeoutMs": 3000}}],
        "actions": [
            {"addChatItemAction": {"item": {"liveChatTextMessageRenderer": {
                "authorName": {"simpleText": "ann"},
                "message": {"runs": [{"text": "no way "}, {"emoji": {"emojiId": "x", "shortcuts": [":fire:"]}}]}}}}},
            {"addChatItemAction": {"item": {"liveChatPaidMessageRenderer": {
                "authorName": {"simpleText": "bob"}, "purchaseAmountText": {"simpleText": "$5.00"},
                "message": {"runs": [{"text": "GG"}]}}}}},
            {"addChatItemAction": {"item": {"liveChatMembershipItemRenderer": {
                "authorName": {"simpleText": "cy"}}}}},
            {"markChatItemAsDeletedAction": {}},
        ]}}}
    got = C.parse_chat_response(data)
    assert got["messages"] == [("ann", "no way :fire:"), ("bob", "GG")]
    assert got["hype"] == 2 and got["continuation"] == "NEXT" and got["timeout_ms"] == 3000
    assert C.parse_chat_response({})["continuation"] is None, "no token means the chat ended"


def test_the_chat_reader_feeds_messages_and_hype(monkeypatch):
    seen, hype = [], []

    def text(author, words):
        return {"addChatItemAction": {"item": {"liveChatTextMessageRenderer": {
            "authorName": {"simpleText": author}, "message": {"runs": [{"text": words}]}}}}}

    sticker = {"addChatItemAction": {"item": {"liveChatPaidStickerRenderer": {
        "authorName": {"simpleText": "b"}}}}}
    answers = iter([
        # The first answer of a connection is history (an hour of it on the
        # real site): counted, never handed to the engine, hype included.
        {"continuationContents": {"liveChatContinuation": {
            "continuations": [{"timedContinuationData": {"continuation": "N2", "timeoutMs": 1}}],
            "actions": [text("old1", "from an hour ago"), text("old2", "so is this"), sticker]}}},
        {"continuationContents": {"liveChatContinuation": {
            "continuations": [{"timedContinuationData": {"continuation": "N3", "timeoutMs": 1}}],
            "actions": [text("a", "hi"), sticker]}}},
    ])

    async def on_message(author, text):
        seen.append((author, text))

    mon = C.YouTubeChatMonitor("vid", on_message, hype_cb=lambda n: hype.append(n))

    async def fake_open():
        return {"continuation": "N1", "api_key": "", "client_version": "2"}

    async def fake_fetch(cfg, token):
        try:
            return next(answers)
        except StopIteration:
            mon.stop()
            return {}

    monkeypatch.setattr(mon, "_open", fake_open)
    monkeypatch.setattr(mon, "_fetch", fake_fetch)
    monkeypatch.setattr(C, "MIN_POLL_S", 0.0)
    asyncio.run(asyncio.wait_for(mon.run(), timeout=10))
    assert seen == [("a", "hi")] and hype == [1]
    assert (mon.received, mon.backlog, mon.delivered) == (3, 2, 1)


def test_youtube_is_offered_to_nobody_until_the_owner_turns_it_on():
    # The admin's switch (src/youtube_live.py) starts at "off", and anything
    # unreadable is "off" too: tests/test_youtube_moments.py holds the rest.
    from src import youtube_live
    assert youtube_live.mode() == "off"
    assert not youtube_live.allowed({"id": "u", "is_admin": True})
    youtube_live._path().write_text("{not json")
    youtube_live._cache["key"] = None
    assert youtube_live.mode() == "off"


# ── Signed in with a spare account (owner, 2026-12-16: "Try a spare account"),
# after the first check on prod was refused by YouTube's bot check. ─────────

COOKIES_TXT = (
    "# Netscape HTTP Cookie File\n"
    "# This is a generated file! Do not edit.\n"
    "\n"
    ".youtube.com\tTRUE\t/\tTRUE\t1900000000\tSID\tsid-value\n"
    "#HttpOnly_.youtube.com\tTRUE\t/\tTRUE\t1900000000\t__Secure-3PSID\tpsid\n"
    ".youtube.com\tTRUE\t/\tTRUE\t1900000000\tSAPISID\tsap/isid\n"
    ".youtube.com TRUE / TRUE 1900000000 PREF f6=40000000\n"
    ".google.com\tTRUE\t/\tTRUE\t1900000000\tNID\tnot-ours\n"
)


def test_a_cookies_file_is_read_for_youtube_only():
    c = Y.parse_cookies_txt(COOKIES_TXT)
    assert c == {"SID": "sid-value", "__Secure-3PSID": "psid", "SAPISID": "sap/isid", "PREF": "f6=40000000"}
    assert Y.is_signed_in(c) and not Y.is_signed_in({"PREF": "x"})
    assert Y.parse_cookies_txt("hello\nnot a cookie file") == {}


def test_saved_cookies_go_with_every_request(tmp_path, monkeypatch):
    from config.settings import settings
    f = tmp_path / "yc.txt"
    monkeypatch.setattr(settings, "youtube_cookies_file", str(f))
    assert Y.load_cookies() == {} and Y.request_cookies() == Y.COOKIES, "signed out without a file"
    f.write_text(COOKIES_TXT)
    sent = Y.request_cookies()
    assert sent["SID"] == "sid-value" and sent["SOCS"] == "CAI"

    async def jar():
        p = Y.YouTubePlatform()
        s = await p._ensure_session()
        names = {c.key for c in s.cookie_jar}
        await p.close()
        return names
    assert {"SID", "SAPISID", "CONSENT"} <= asyncio.run(jar())


def test_the_signed_in_api_header():
    import hashlib
    h = Y.auth_headers({"SAPISID": "abc"})
    ts, digest = h["Authorization"].split(" ", 1)[1].split("_")
    assert digest == hashlib.sha1(f"{ts} abc https://www.youtube.com".encode()).hexdigest()
    assert h["X-Origin"] == "https://www.youtube.com" and Y.auth_headers({"SID": "x"}) == {}


def test_streamlink_gets_the_cookies_in_a_private_file(tmp_path):
    import os
    p = Y.streamlink_config({"SID": "s", "PREF": "f6=4"}, tmp_path / "sl.conf")
    assert p.read_text() == "http-cookie=SID=s\nhttp-cookie=PREF=f6=4\n"
    assert os.stat(p).st_mode & 0o077 == 0, "owner-only"


def _signin():
    import importlib.util
    import pathlib
    spec = importlib.util.spec_from_file_location(
        "youtube_signin", pathlib.Path(__file__).resolve().parent.parent / "scripts" / "youtube_signin.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_paste_ends_after_the_cookies_not_at_the_header_gap():
    import io
    S = _signin()
    text = S.read_paste(io.StringIO(COOKIES_TXT + "\nthis line is after the paste\n"))
    assert "SAPISID" in text and "after the paste" not in text
    assert "NID" in S.read_paste(io.StringIO(COOKIES_TXT)), "end of input ends it too"


def test_signin_refuses_what_is_not_a_signed_in_export(tmp_path, monkeypatch):
    import io
    import os
    from config.settings import settings
    S = _signin()
    assert S.check("just some words")[1], "not a cookies file"
    signed_out = ".youtube.com\tTRUE\t/\tTRUE\t1900000000\tPREF\tx\n"
    assert "NOT signed in" in S.check(signed_out)[1][0]
    f = tmp_path / "yc.txt"
    monkeypatch.setattr(settings, "youtube_cookies_file", str(f))
    monkeypatch.setattr("sys.stdin", io.StringIO(signed_out))
    with pytest.raises(SystemExit):
        S.main()
    assert not f.exists(), "a refusal writes nothing"
    monkeypatch.setattr("sys.stdin", io.StringIO(COOKIES_TXT))
    S.main()
    saved = f.read_text()
    assert "sid-value" in saved and "__Secure-3PSID" in saved and "PREF" in saved
    assert "not-ours" not in saved, "the Google account's other cookies are not kept"
    assert os.stat(f).st_mode & 0o007 == 0, "not world-readable"


def test_the_cookies_file_is_never_committed():
    import pathlib
    assert "youtube_cookies.txt" in (pathlib.Path(__file__).resolve().parent.parent / ".gitignore").read_text()
