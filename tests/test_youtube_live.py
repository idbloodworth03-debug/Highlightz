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
    answers = iter([
        {"continuationContents": {"liveChatContinuation": {
            "continuations": [{"timedContinuationData": {"continuation": "N2", "timeoutMs": 1}}],
            "actions": [{"addChatItemAction": {"item": {"liveChatTextMessageRenderer": {
                "authorName": {"simpleText": "a"}, "message": {"runs": [{"text": "hi"}]}}}}},
                        {"addChatItemAction": {"item": {"liveChatPaidStickerRenderer": {
                            "authorName": {"simpleText": "b"}}}}}]}}},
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
    assert seen == [("a", "hi")] and hype == [1] and mon.received == 1


def test_youtube_is_not_offered_to_users_yet():
    # Switched on only after scripts/youtube_live_check.py passes on the server.
    from src.dashboard import api
    assert "youtube" not in api._VALID_PLATFORMS
