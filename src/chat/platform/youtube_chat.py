"""YouTube live chat, read the way the chat panel in a browser reads it
(2026-12-16).

The first version of this file polled the Data API's liveChatMessages, which
costs quota on every poll; at the 5-second floor that is 17,280 polls a day
per channel, several times a whole project's daily quota for ONE stream. So
this does what YouTube's own chat pop-out does: open
`youtube.com/live_chat?v=<video>` for its first "continuation" token, then
POST that token to `youtubei/v1/live_chat/get_live_chat`, which answers with
the new messages and the next token.

The "Live chat" view is chosen over "Top chat" when the page offers both:
Top chat filters messages out, and chat speed is a signal.

Super Chats, Super Stickers, new members and gifted memberships go to
`hype_cb`, YouTube's equivalent of Twitch subs and bits. The message attached
to a Super Chat also counts as chat.

THE FIRST ANSWER IS HISTORY (measured on the real site, 2026-12-22). The
first answer after opening the chat is not new chat: it carried 59 messages,
the oldest typed over an hour earlier. Handed to the engine as they arrive,
they would read as 59 messages in one second, a chat spike at the start of
every session and after every reconnect. So the first answer of each
connection is counted (`received`, `backlog`) and thrown away; only what
follows reaches the engine (`delivered`).

STILL TO DO before users get it: YouTube asked for a poll every 10 seconds, so
chat arrives in lumps, and the engine's 15-second window sees one or two
lumps, not a steady stream. Each message carries its own time
(`timestampUsec`), which is what to spread them by.

When a broadcast has no chat (turned off, or members-only), run() does NOT
return: returning would end the whole capture session, and the audio signal
still works without chat. It waits and tries again now and then.
"""

from __future__ import annotations

import asyncio
import re
from typing import Awaitable, Callable

import aiohttp
import structlog

from src.ingestion.platform.youtube import HEADERS, auth_headers, json_after, request_cookies

log = structlog.get_logger(__name__)

CHAT_PAGE = "https://www.youtube.com/live_chat?is_popout=1&v={}"
CHAT_API = "https://www.youtube.com/youtubei/v1/live_chat/get_live_chat"
MIN_POLL_S = 1.5      # YouTube usually asks for 1-5 s; never hammer it faster
MAX_POLL_S = 10.0
RETRY_NO_CHAT_S = 300  # chat off: look again every five minutes

_HYPE = ("liveChatPaidMessageRenderer", "liveChatPaidStickerRenderer",
         "liveChatMembershipItemRenderer",
         "liveChatSponsorshipsGiftPurchaseAnnouncementRenderer")


def _runs_text(msg: dict | None) -> str:
    """Chat text from YouTube's runs: words, and emoji as their :shortcut:."""
    if not msg:
        return ""
    if "simpleText" in msg:
        return msg["simpleText"]
    out = []
    for run in msg.get("runs") or []:
        if "text" in run:
            out.append(run["text"])
        elif "emoji" in run:
            e = run["emoji"]
            out.append((e.get("shortcuts") or [e.get("emojiId") or ""])[0])
    return "".join(out)


def _continuation(holder: dict | None) -> tuple[str | None, int | None]:
    """The token (and wait) out of any of YouTube's continuation wrappers."""
    for key in ("invalidationContinuationData", "timedContinuationData",
                "reloadContinuationData", "liveChatReplayContinuationData"):
        data = (holder or {}).get(key)
        if data and data.get("continuation"):
            return data["continuation"], data.get("timeoutMs")
    return None, None


def parse_chat_page(html: str) -> dict | None:
    """The first token, the API key and the client version from the chat
    pop-out page. None when the broadcast has no chat. Pure, for tests."""
    data = json_after(html, "ytInitialData")
    renderer = ((data or {}).get("contents") or {}).get("liveChatRenderer")
    if not renderer:
        return None
    token = None
    items = (((((renderer.get("header") or {}).get("liveChatHeaderRenderer") or {})
               .get("viewSelector") or {}).get("sortFilterSubMenuRenderer") or {})
             .get("subMenuItems") or [])
    for item in items:
        title = (item.get("title") or "").lower()
        if "live chat" in title:          # every message, not "Top chat"
            token, _ = _continuation(item.get("continuation"))
            break
    if not token:
        for c in renderer.get("continuations") or []:
            token, _ = _continuation(c)
            if token:
                break
    if not token:
        return None
    key = re.search(r'"INNERTUBE_API_KEY"\s*:\s*"([^"]+)"', html)
    ver = (re.search(r'"INNERTUBE_CLIENT_VERSION"\s*:\s*"([^"]+)"', html)
           or re.search(r'"clientVersion"\s*:\s*"([^"]+)"', html))
    return {"continuation": token, "api_key": key.group(1) if key else "",
            "client_version": ver.group(1) if ver else "2.20241201.00.00"}


def parse_chat_response(data: dict) -> dict:
    """New messages, hype events and the next token from one API answer.

    Returns {"messages": [(author, text)], "hype": int, "continuation": str|None,
    "timeout_ms": int|None}. A missing continuation means the chat ended."""
    chat = ((data or {}).get("continuationContents") or {}).get("liveChatContinuation") or {}
    messages: list[tuple[str, str]] = []
    hype = 0
    for action in chat.get("actions") or []:
        item = (action.get("addChatItemAction") or {}).get("item") or {}
        for kind, r in item.items():
            author = _runs_text(r.get("authorName"))
            if kind == "liveChatTextMessageRenderer":
                text = _runs_text(r.get("message"))
                if text:
                    messages.append((author, text))
            elif kind in _HYPE:
                hype += 1
                text = _runs_text(r.get("message"))
                if text:
                    messages.append((author, text))
    token, timeout = None, None
    for c in chat.get("continuations") or []:
        token, timeout = _continuation(c)
        if token:
            break
    return {"messages": messages, "hype": hype, "continuation": token, "timeout_ms": timeout}


class YouTubeChatMonitor:
    def __init__(
        self,
        video_id: str,
        on_message: Callable[[str, str], Awaitable[None]],
        hype_cb: Callable[[int], object] | None = None,
    ) -> None:
        self.video_id = video_id
        self.on_message = on_message
        self.hype_cb = hype_cb
        self._running = False
        self._session: aiohttp.ClientSession | None = None
        self._cookies: dict[str, str] = {}
        self.received = 0          # messages read from YouTube, history included
        self.backlog = 0           # of those, history from before we connected
        self.delivered = 0         # of those, handed to the engine

    async def _open(self) -> dict | None:
        async with self._session.get(CHAT_PAGE.format(self.video_id)) as resp:
            resp.raise_for_status()
            return parse_chat_page(await resp.text())

    async def _fetch(self, cfg: dict, token: str) -> dict:
        params = {"prettyPrint": "false"}
        if cfg.get("api_key"):
            params["key"] = cfg["api_key"]
        body = {"context": {"client": {"clientName": "WEB", "clientVersion": cfg["client_version"],
                                       "hl": "en", "gl": "US"}},
                "continuation": token}
        headers = {"X-Youtube-Client-Name": "1", "X-Youtube-Client-Version": cfg["client_version"],
                   "Origin": "https://www.youtube.com", **auth_headers(self._cookies)}
        async with self._session.post(CHAT_API, params=params, json=body, headers=headers) as resp:
            resp.raise_for_status()
            return await resp.json(content_type=None)

    async def _sleep(self, seconds: float) -> None:
        end = asyncio.get_running_loop().time() + seconds
        while self._running and asyncio.get_running_loop().time() < end:
            await asyncio.sleep(min(1.0, end - asyncio.get_running_loop().time()))

    async def run(self) -> None:
        self._running = True
        self._cookies = request_cookies()
        self._session = aiohttp.ClientSession(headers=HEADERS, cookies=self._cookies,
                                              timeout=aiohttp.ClientTimeout(total=20))
        failures = 0
        try:
            while self._running:
                try:
                    cfg = await self._open()
                except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
                    failures += 1
                    log.warning("youtube_chat_open_failed", video_id=self.video_id,
                                error=str(exc), consecutive=failures)
                    await self._sleep(min(60.0, 5.0 * failures))
                    continue
                if not cfg:
                    log.info("youtube_chat_unavailable", video_id=self.video_id)
                    await self._sleep(RETRY_NO_CHAT_S)
                    continue
                log.info("youtube_chat_connected", video_id=self.video_id)
                failures = 0
                token = cfg["continuation"]
                history = True     # the first answer of a connection is old chat
                while self._running and token:
                    try:
                        got = parse_chat_response(await self._fetch(cfg, token))
                    except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as exc:
                        failures += 1
                        log.warning("youtube_chat_poll_failed", video_id=self.video_id,
                                    error=str(exc), consecutive=failures)
                        if failures >= 5:
                            break          # reopen the page for a fresh token
                        await self._sleep(min(30.0, 2.0 * failures))
                        continue
                    failures = 0
                    self.received += len(got["messages"])
                    if history:
                        # Not chat that just happened: see the note at the top.
                        history = False
                        self.backlog += len(got["messages"])
                    else:
                        for author, text in got["messages"]:
                            self.delivered += 1
                            await self.on_message(author, text)
                        if got["hype"] and self.hype_cb:
                            for _ in range(got["hype"]):
                                try:
                                    self.hype_cb(1)
                                except Exception:
                                    pass
                    token = got["continuation"]
                    wait = (got["timeout_ms"] or 2000) / 1000.0
                    await self._sleep(max(MIN_POLL_S, min(MAX_POLL_S, wait)))
                if self._running:
                    # The chat ended or kept failing: the broadcast's liveness
                    # check decides whether the session is over, not chat.
                    await self._sleep(15.0)
        finally:
            await self._session.close()

    def stop(self) -> None:
        self._running = False
