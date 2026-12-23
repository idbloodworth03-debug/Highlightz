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

THE FIRST REQUEST OF A VISIT (measured 2026-12-22, from a data-centre
address, signed out). YouTube answered the first request of a new visit with
its bot check and served the very next one, which carried the visitor cookies
its first answer had set: eight fresh visits out of eight, then twenty
requests in a row with no refusal. So one refusal is not "this server is
refused". read_live_page() asks again in the same visit before it says
blocked, and the session is kept for the life of the platform object so the
visit is established once. The Dec 16 check on prod stopped at its first
refusal, which is why it reported the server as refused.

SIGNED IN (2026-12-16). The first run on prod was refused by the bot check,
and the owner chose to sign the server in with a SPARE YouTube account (never
the one that posts their Shorts). `scripts/youtube_signin.py` saves its
cookies to `settings.youtube_cookies_file`; every YouTube request here, the
chat reader and streamlink send them. Without the file, requests go out
signed out, as before.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import pathlib
import re
import time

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

# A refusal is asked again this many times, in the same visit, before it is
# believed (see "THE FIRST REQUEST OF A VISIT" above).
BLOCKED_RETRIES = 2
BLOCKED_PAUSE_S = 1.5

_CHANNEL_ID_RE = re.compile(r"UC[A-Za-z0-9_-]{22}")
_HANDLE_RE = re.compile(r"[A-Za-z0-9._-]{3,30}")


ROOT = pathlib.Path(__file__).resolve().parents[3]
SIGNED_IN_COOKIES = ("SID", "__Secure-3PSID", "LOGIN_INFO")
_cookie_cache: dict = {"key": None, "cookies": {}}


def server_cookies_path() -> pathlib.Path:
    """Where scripts/youtube_signin.py, run as root, saves the sign-in."""
    from config.settings import settings
    p = pathlib.Path(settings.youtube_cookies_file or "youtube_cookies.txt")
    return p if p.is_absolute() else ROOT / p


def page_cookies_path() -> pathlib.Path:
    """Where the admin page saves the sign-in (2026-12-23). The service may
    only write inside its storage folder (the unit's ReadWritePaths), so the
    page cannot use the file the root script writes. Nothing in that folder is
    served by name: it is where users.json lives."""
    from config.settings import settings
    return pathlib.Path(settings.local_storage_path) / "youtube_cookies.txt"


def cookies_path() -> pathlib.Path:
    """The sign-in in use: whichever of the two files was saved last. When
    neither exists, the server one, so messages can name a place."""
    found = []
    for p in (server_cookies_path(), page_cookies_path()):
        try:
            found.append((p.stat().st_mtime, p))
        except OSError:
            pass
    return max(found, key=lambda f: f[0])[1] if found else server_cookies_path()


MAX_COOKIES_CHARS = 300_000


def check_cookies_text(text: str) -> tuple[dict, list[str]]:
    """The YouTube cookies in `text`, and what is wrong with them (empty when
    nothing is). Shared by the root script and the admin page."""
    cookies = parse_cookies_txt(text or "")
    problems = []
    if not cookies:
        problems.append("that is not a cookies.txt file with youtube.com cookies in it. "
                        "Export it from youtube.com with the browser extension, then paste the whole file.")
    elif not is_signed_in(cookies):
        problems.append("those cookies are from a browser that is NOT signed in to YouTube. "
                        "Sign in to the spare account first, then export again.")
    return cookies, problems


def save_cookies_text(text: str, path: pathlib.Path, mode: int = 0o640) -> None:
    """Write the sign-in where only the service (and root) can read it, in one
    step, so a half-written file is never read."""
    import os
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    with os.fdopen(fd, "w") as f:
        f.write(youtube_only(text))
    try:
        import grp
        os.chown(str(tmp), 0, grp.getgrnam("highlightz").gr_gid)
    except (KeyError, PermissionError, ImportError, OSError):
        pass        # not root, or no service group: the file is already ours
    os.replace(tmp, path)


def _is_youtube(domain: str) -> bool:
    d = domain.lstrip(".").lower()
    return d == "youtube.com" or d.endswith(".youtube.com")


def _cookie_fields(raw: str) -> list[str] | None:
    """The seven fields of one cookies.txt line, or None for a comment, a
    blank or anything else."""
    line = raw.strip()
    if line.startswith("#HttpOnly_"):
        line = line[len("#HttpOnly_"):]
    elif not line or line.startswith("#"):
        return None
    parts = line.split("\t")
    if len(parts) != 7:
        parts = line.split(None, 6)
    return parts if len(parts) == 7 else None


def youtube_only(text: str) -> str:
    """The file with every line that is not a youtube.com cookie taken out.

    An export of the whole browser also carries the Google account's other
    cookies. Nothing here ever sends them, so they are not kept on the
    server."""
    keep = ["# Netscape HTTP Cookie File"]
    for raw in (text or "").splitlines():
        parts = _cookie_fields(raw)
        if parts and _is_youtube(parts[0]) and parts[5]:
            keep.append(raw.rstrip("\r\n"))
    return "\n".join(keep) + "\n"


def parse_cookies_txt(text: str) -> dict[str, str]:
    """name -> value for the youtube.com cookies in a Netscape cookies.txt.

    Tabs are the format's separator, but a terminal paste can turn them into
    spaces, so a line that does not split into seven on tabs is split on
    whitespace (cookie names and values never contain spaces)."""
    out: dict[str, str] = {}
    for raw in text.splitlines():
        parts = _cookie_fields(raw)
        if not parts:
            continue
        domain, _flag, _path, _secure, _expires, name, value = parts
        if _is_youtube(domain) and name:
            out[name] = value.strip()
    return out


def load_cookies() -> dict[str, str]:
    """The saved cookies (empty when there are none), re-read when the file
    changes so a refreshed sign-in takes effect without a restart."""
    p = cookies_path()
    try:
        st = p.stat()
    except OSError:
        return {}
    key = (str(p), st.st_mtime, st.st_size)
    if _cookie_cache["key"] != key:
        try:
            _cookie_cache["cookies"] = parse_cookies_txt(p.read_text(errors="replace"))
        except OSError:
            _cookie_cache["cookies"] = {}
        _cookie_cache["key"] = key
    return dict(_cookie_cache["cookies"])


def is_signed_in(cookies: dict[str, str]) -> bool:
    return any(name in cookies for name in SIGNED_IN_COOKIES)


def request_cookies() -> dict[str, str]:
    """What every YouTube request sends: the consent answer, plus the spare
    account's cookies when they are saved."""
    return {**COOKIES, **load_cookies()}


def auth_headers(cookies: dict[str, str], origin: str = "https://www.youtube.com") -> dict:
    """The SAPISIDHASH header YouTube's own pages send with signed-in API
    calls. Empty when signed out."""
    sapisid = cookies.get("SAPISID") or cookies.get("__Secure-3PAPISID")
    if not sapisid:
        return {}
    ts = str(int(time.time()))
    digest = hashlib.sha1(f"{ts} {sapisid} {origin}".encode()).hexdigest()
    return {"Authorization": f"SAPISIDHASH {ts}_{digest}", "X-Origin": origin,
            "X-Goog-AuthUser": "0"}


def streamlink_config(cookies: dict[str, str], path: pathlib.Path) -> pathlib.Path:
    """A streamlink config file carrying the cookies, written owner-only, so
    they never appear on a command line (which `ps` shows)."""
    import os
    lines = [f"http-cookie={k}={v}" for k, v in cookies.items()
             if "\n" not in k + v and "=" not in k]
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write("\n".join(lines) + "\n")
    return path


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
                headers=HEADERS, cookies=request_cookies(),
                timeout=aiohttp.ClientTimeout(total=20))
        return self._session

    async def _read_once(self, channel: str) -> dict:
        session = await self._ensure_session()
        async with session.get(live_url(channel), allow_redirects=True) as resp:
            if resp.status == 404:
                raise ValueError(f"YouTube channel '{channel}' not found")
            if resp.status == 429:
                return {"state": "blocked", "reason": "YouTube rate-limited this server (429)"}
            resp.raise_for_status()
            html = await resp.text()
        return parse_live_page(html)

    async def read_live_page(self, channel: str) -> dict:
        """Fetch and parse the channel's /live page. Raises aiohttp errors for
        network trouble; never decides anything itself.

        A refusal is asked again in the same visit before it is returned: the
        first request of a new visit is often refused and the next one served.
        `attempts` says how many requests it took."""
        page: dict = {}
        for attempt in range(1, BLOCKED_RETRIES + 2):
            page = await self._read_once(channel)
            page["attempts"] = attempt
            if page["state"] != "blocked":
                if attempt > 1:
                    log.info("youtube_block_cleared", channel=channel, attempts=attempt)
                return page
            if attempt <= BLOCKED_RETRIES:
                await asyncio.sleep(BLOCKED_PAUSE_S)
        return page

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
