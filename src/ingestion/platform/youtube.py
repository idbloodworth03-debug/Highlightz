"""YouTube Live, read from the channel's own /live page (2026-12-16).

Owner: "can we get youtube live on our platform that would be very nice".

Why not the YouTube Data API, which the first version of this file used: its
quota cannot pay for live monitoring. A live check is `search.list` at 100
units, the default project gets 10,000 units a day, and we recheck an offline
channel every 30 seconds. One channel would spend the whole day's quota in
under an hour. So this reads what a browser reads: `youtube.com/@handle/live`,
which YouTube points at the channel's current broadcast when there is one.
The video itself is opened by streamlink (already the capture engine), which
reads the same page.

What can go wrong, and what each looks like here:
  - Offline: the /live page is the channel page, or a past broadcast, or a
    scheduled one ("upcoming"). All three are ChannelOffline.
  - Bot check: YouTube asks servers in data centres to "sign in to confirm
    you're not a bot". That is YouTubeBlocked, NOT offline: telling a user
    their channel is offline when YouTube is refusing us would be a lie.
  - The page changes shape: parse_live_page() returns "unknown" with the
    reason, and the caller treats it as an error, never as offline.

`scripts/youtube_live_check.py` runs all of this on the server for real.
"""

from __future__ import annotations

import json
import re

import aiohttp
import structlog

from .base import BasePlatform, ChannelOffline, StreamInfo

log = structlog.get_logger(__name__)

WATCH_URL = "https://www.youtube.com/watch?v={}"

# A current desktop browser. YouTube serves a different, script-only page to
# clients it does not recognise.
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
    "Accept-Language": "en-US,en;q=0.9",
}
# Answers the cookie-consent interstitial YouTube shows some regions, which
# otherwise replaces every page with a consent form.
COOKIES = {"CONSENT": "YES+cb", "SOCS": "CAI"}

_CHANNEL_ID_RE = re.compile(r"UC[A-Za-z0-9_-]{22}")
_HANDLE_RE = re.compile(r"[A-Za-z0-9._-]{3,30}")


class YouTubeBlocked(RuntimeError):
    """YouTube refused this server (its "not a bot" check). Not offline."""


def live_url(channel: str) -> str:
    """The page YouTube points at a channel's current broadcast.

    A channel is either its id (UC + 22 characters) or its @handle, with or
    without the @."""
    c = (channel or "").strip()
    if _CHANNEL_ID_RE.fullmatch(c):
        return f"https://www.youtube.com/channel/{c}/live"
    c = c.lstrip("@")
    if not _HANDLE_RE.fullmatch(c):
        raise ValueError(f"'{channel}' is not a YouTube handle or channel id")
    return f"https://www.youtube.com/@{c}/live"


def json_after(html: str, name: str) -> dict | None:
    """The JSON object a YouTube page assigns to `name` (ytInitialPlayerResponse,
    ytInitialData), parsed with a real JSON decoder rather than a regex, since
    titles and chat are full of braces."""
    for m in re.finditer(re.escape(name) + r'"?\]?\s*=\s*', html):
        start = html.find("{", m.end(), m.end() + 4)
        if start < 0:
            continue
        try:
            obj, _ = json.JSONDecoder().raw_decode(html, start)
        except ValueError:
            continue
        if isinstance(obj, dict):
            return obj
    return None


def _viewers(html: str, details: dict) -> int:
    # "12,345 watching now" carries its plain number as originalViewCount in
    # ytInitialData; the player's viewCount is the fallback.
    m = re.search(r'"originalViewCount":"(\d+)"', html)
    if m:
        return int(m.group(1))
    try:
        return int(details.get("viewCount") or 0)
    except (TypeError, ValueError):
        return 0


def parse_live_page(html: str) -> dict:
    """What a channel's /live page says. Pure, so it is tested on its own.

    Returns {"state": live | offline | upcoming | blocked | unknown, ...}, with
    video_id, title, author, channel_id and viewers when live, and reason when
    it is not."""
    player = json_after(html, "ytInitialPlayerResponse")
    if player is None:
        if "consent.youtube.com" in html or "before you continue to youtube" in html.lower():
            return {"state": "unknown", "reason": "YouTube showed its cookie-consent page"}
        canon = re.search(r'<link rel="canonical" href="([^"]+)"', html)
        if canon and "/watch" not in canon.group(1):
            # The channel page itself: nothing on air and nothing scheduled.
            return {"state": "offline", "reason": "no broadcast on the channel page"}
        return {"state": "unknown", "reason": "no player on the page"}

    status = player.get("playabilityStatus") or {}
    reason = (status.get("reason") or "").strip()
    details = player.get("videoDetails") or {}
    micro = ((player.get("microformat") or {}).get("playerMicroformatRenderer") or {})
    live_details = micro.get("liveBroadcastDetails") or {}
    base = {"video_id": details.get("videoId") or "", "title": details.get("title") or "",
            "author": details.get("author") or "", "channel_id": details.get("channelId") or ""}

    if status.get("status") == "LOGIN_REQUIRED" and (
            "bot" in reason.lower() or "sign in" in reason.lower()):
        return {**base, "state": "blocked", "reason": reason or "sign-in required"}
    if details.get("isUpcoming") or status.get("status") == "LIVE_STREAM_OFFLINE":
        return {**base, "state": "upcoming", "reason": reason or "scheduled, not started"}
    if details.get("isLive") or live_details.get("isLiveNow"):
        if status.get("status") not in (None, "OK"):
            return {**base, "state": "unknown",
                    "reason": f"live but not playable here: {status.get('status')} {reason}".strip()}
        return {**base, "state": "live", "viewers": _viewers(html, details)}
    # A past broadcast or an ordinary video: the channel is not on air.
    return {**base, "state": "offline", "reason": "the /live page shows a video that is not live"}


class YouTubePlatform(BasePlatform):
    def __init__(self) -> None:
        self._session: aiohttp.ClientSession | None = None

    async def _ensure_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                headers=HEADERS, cookies=COOKIES,
                timeout=aiohttp.ClientTimeout(total=20))
        return self._session

    async def read_live_page(self, channel: str) -> dict:
        """Fetch and parse the channel's /live page. Raises aiohttp errors for
        network trouble; never decides anything itself."""
        session = await self._ensure_session()
        async with session.get(live_url(channel), allow_redirects=True) as resp:
            if resp.status == 404:
                raise ValueError(f"YouTube channel '{channel}' not found")
            if resp.status == 429:
                return {"state": "blocked", "reason": "YouTube rate-limited this server (429)"}
            resp.raise_for_status()
            html = await resp.text()
        return parse_live_page(html)

    async def get_stream_info(self, channel: str) -> StreamInfo:
        page = await self.read_live_page(channel)
        state = page["state"]
        if state in ("offline", "upcoming"):
            raise ChannelOffline(f"Channel '{channel}' is not live on YouTube")
        if state == "blocked":
            log.warning("youtube_blocked", channel=channel, reason=page.get("reason"))
            raise YouTubeBlocked(f"YouTube refused this server: {page.get('reason')}")
        if state != "live" or not page.get("video_id"):
            log.warning("youtube_live_page_unreadable", channel=channel, reason=page.get("reason"))
            raise RuntimeError(f"Could not read YouTube's page for '{channel}': {page.get('reason')}")
        return StreamInfo(
            channel=channel,
            platform="youtube",
            stream_url=WATCH_URL.format(page["video_id"]),
            chat_channel_id=page["video_id"],
            title=page.get("title", ""),
            game="",
            viewer_count=int(page.get("viewers") or 0),
        )

    async def is_live(self, channel: str) -> bool:
        try:
            await self.get_stream_info(channel)
            return True
        except ValueError:
            # ChannelOffline is a ValueError; so is a channel that does not
            # exist. YouTubeBlocked and unreadable pages are NOT: they surface
            # as errors, so a refusal is never reported as "offline".
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
