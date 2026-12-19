"""Kick platform — liveness, metadata and the broadcaster id for a channel.

Two doors, because Kick keeps them apart (verified against Kick's public API
docs, September 2026):

  * **api.kick.com/public/v1** is the sanctioned one. It needs an APP access
    token (client-credentials grant against id.kick.com, no user involved) and
    answers whether a channel is live, its title, category, viewer count and
    the broadcaster's user id — which is what chat is subscribed by. It has
    no clips endpoint at all — which is why a Kick clip is a file Highlightz
    captures itself (src/ingestion/clip_recorder.py), never a Kick-hosted clip.
  * **kick.com/api/v2/channels/<slug>** is the site's own endpoint, sitting
    behind Cloudflare. It is the only source of the HLS playlist, it carries
    liveness when the public API is not configured, and its `user_id` stands
    in for the broadcaster id when the public API could not be read. It is
    asked with browser-shaped headers; it may still answer 403 from a
    datacenter IP. It also holds the Pusher chatroom id, still cached on disk
    (kick_chatrooms.json) but no longer used: Kick retired the Pusher chat
    key, and chat now arrives as the public API's signed webhooks
    (src/chat/platform/kick_events.py).

When the broadcaster id cannot be learned the channel still runs: the worker
scores it from audio and viewer count and says so in the log
(`kick_chat_unavailable`). Chat is the best signal, not the only one.
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

import aiohttp
import structlog
from tenacity import (retry, retry_if_not_exception_type, stop_after_attempt,
                      wait_exponential)

from config.settings import settings
from .base import BasePlatform, StreamInfo, ChannelOffline

log = structlog.get_logger(__name__)

KICK_API_BASE = "https://api.kick.com/public/v1"
KICK_TOKEN_URL = "https://id.kick.com/oauth/token"
KICK_SITE_API = "https://kick.com/api/v2/channels/{slug}"

# The site endpoint is meant for a browser; these are the headers a Chromium
# sends it. Nothing here is a secret or a login, it is what makes the request
# look like the page's own fetch rather than a script's.
_BROWSER_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"),
    "Accept": "application/json",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://kick.com/",
    "sec-ch-ua": '"Not:A-Brand";v="24", "Chromium";v="128"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"Windows"',
    "sec-fetch-dest": "empty",
    "sec-fetch-mode": "cors",
    "sec-fetch-site": "same-origin",
}

_CHATROOMS_FILE = Path(settings.local_storage_path) / "kick_chatrooms.json"
_chatrooms: dict[str, str] = {}
_chatrooms_loaded = False


def _load_chatrooms() -> None:
    global _chatrooms_loaded
    if _chatrooms_loaded:
        return
    _chatrooms_loaded = True
    try:
        if _CHATROOMS_FILE.exists():
            _chatrooms.update({str(k): str(v) for k, v in
                               json.loads(_CHATROOMS_FILE.read_text(encoding="utf-8")).items()})
    except (OSError, ValueError, AttributeError):
        log.warning("kick_chatroom_cache_unreadable", path=str(_CHATROOMS_FILE))


def _remember_chatroom(slug: str, chatroom_id: str) -> None:
    _load_chatrooms()
    if not chatroom_id or _chatrooms.get(slug) == chatroom_id:
        return
    _chatrooms[slug] = chatroom_id
    try:
        _CHATROOMS_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = _CHATROOMS_FILE.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(_chatrooms, indent=2), encoding="utf-8")
        tmp.replace(_CHATROOMS_FILE)
    except OSError as exc:
        log.warning("kick_chatroom_cache_write_failed", error=str(exc))


def cached_chatroom(slug: str) -> str:
    _load_chatrooms()
    return _chatrooms.get(slug.lower(), "")


def _ascii(s) -> str:
    return (s or "").encode("ascii", errors="ignore").decode()


class KickPlatform(BasePlatform):
    def __init__(self) -> None:
        self._session: aiohttp.ClientSession | None = None
        self._app_token: str = ""
        self._app_token_exp: float = 0.0

    async def _ensure_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    # ── HTTP, in one place so tests can stand in front of it ─────────────
    async def _get_json(self, url: str, *, headers: dict | None = None,
                        params: dict | None = None) -> tuple[int, object]:
        session = await self._ensure_session()
        async with session.get(url, headers=headers, params=params,
                               timeout=aiohttp.ClientTimeout(total=20)) as resp:
            try:
                body = await resp.json(content_type=None)
            except Exception:
                body = None
            return resp.status, body

    async def _post_form(self, url: str, data: dict) -> tuple[int, object]:
        session = await self._ensure_session()
        async with session.post(url, data=data,
                                timeout=aiohttp.ClientTimeout(total=20)) as resp:
            try:
                body = await resp.json(content_type=None)
            except Exception:
                body = None
            return resp.status, body

    # ── the public API ───────────────────────────────────────────────────
    def configured(self) -> bool:
        return bool(settings.kick_client_id and settings.kick_client_secret)

    async def _get_app_token(self) -> str:
        """An app token (client credentials). Cached until a minute before it
        expires; a 401 downstream clears it so the next call mints a new one."""
        if self._app_token and time.time() < self._app_token_exp - 60:
            return self._app_token
        status, tok = await self._post_form(KICK_TOKEN_URL, {
            "grant_type": "client_credentials",
            "client_id": settings.kick_client_id,
            "client_secret": settings.kick_client_secret})
        if status != 200 or not isinstance(tok, dict) or not tok.get("access_token"):
            raise RuntimeError(f"Kick app token refused (HTTP {status})")
        self._app_token = str(tok["access_token"])
        self._app_token_exp = time.time() + float(tok.get("expires_in") or 3600)
        return self._app_token

    async def _public_channel(self, slug: str) -> dict | None:
        """The public API's row for a slug, or None when it is not usable
        (not configured, token refused, 5xx). ChannelOffline for a slug it
        does not know."""
        if not self.configured():
            return None
        token = await self._get_app_token()
        status, body = await self._get_json(
            f"{KICK_API_BASE}/channels", params={"slug": slug},
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"})
        if status == 401:
            self._app_token = ""              # stale token; the retry mints another
            raise RuntimeError("Kick app token rejected")
        if status == 404:
            raise ChannelOffline(f"Channel '{slug}' not found on Kick")
        if status != 200 or not isinstance(body, dict):
            log.warning("kick_public_api_unusable", slug=slug, status=status)
            return None
        rows = body.get("data") or []
        if not rows:
            raise ChannelOffline(f"Channel '{slug}' not found on Kick")
        row = rows[0]
        if isinstance(row, dict) and str(row.get("slug") or slug).lower() != slug:
            # The API can answer with a different channel for a near-miss;
            # do not monitor someone the user did not ask for.
            raise ChannelOffline(f"Channel '{slug}' not found on Kick")
        return row if isinstance(row, dict) else None

    async def slug_for_broadcaster(self, broadcaster_id: str) -> str:
        """The slug of the channel this Kick user owns, from the public API
        (channels?broadcaster_user_id=, the same endpoint and token as the
        slug lookup above). "" when it cannot be told: not configured,
        refused, or no channel for that id. Used by the opt-out, which must
        block the channel by the name users actually add it under."""
        bid = str(broadcaster_id or "")
        if not self.configured() or not bid:
            return ""
        token = await self._get_app_token()
        status, body = await self._get_json(
            f"{KICK_API_BASE}/channels", params={"broadcaster_user_id": bid},
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"})
        if status == 401:
            self._app_token = ""
        if status != 200 or not isinstance(body, dict):
            return ""
        for row in body.get("data") or []:
            if isinstance(row, dict) and str(row.get("broadcaster_user_id") or "") == bid:
                return str(row.get("slug") or "").strip().lower()
        return ""

    # ── the site endpoint (chatroom id, liveness fallback) ───────────────
    async def _site_channel(self, slug: str) -> dict | None:
        status, body = await self._get_json(KICK_SITE_API.format(slug=slug),
                                            headers=_BROWSER_HEADERS)
        if status == 404:
            raise ChannelOffline(f"Channel '{slug}' not found on Kick")
        if status != 200 or not isinstance(body, dict):
            log.info("kick_site_api_unusable", slug=slug, status=status)
            return None
        chatroom = (body.get("chatroom") or {})
        cid = str(chatroom.get("id") or "")
        if cid:
            _remember_chatroom(slug, cid)
        return body

    # "Not live" is an ANSWER, not a failure — see twitch.py for why it is
    # excluded from the retry.
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10),
           retry=retry_if_not_exception_type(ChannelOffline))
    async def get_stream_info(self, channel: str) -> StreamInfo:
        slug = channel.lower()
        live = False
        title = game = ""
        viewers = 0
        mature = False
        chatroom_id = cached_chatroom(slug)

        pub = await self._public_channel(slug)
        # The site endpoint is asked on EVERY session start, not only for the
        # chatroom id: it is the only source of `playback_url`, the channel's
        # HLS playlist, which is how the video is pulled (see below). Verified
        # on prod 2026-09-15: kick.com/api/v2/channels answers the droplet
        # with HTTP 200 and a playback_url; streamlink's own Kick plugin, on
        # the same box, found "No playable streams".
        site: dict | None = None
        try:
            site = await self._site_channel(slug)
        except ChannelOffline:
            raise
        except Exception as exc:
            log.info("kick_site_lookup_failed", slug=slug, error=str(exc))
        broadcaster_id = ""
        if pub is not None:
            stream = pub.get("stream") or {}
            live = bool(stream.get("is_live"))
            title = _ascii(pub.get("stream_title"))
            game = _ascii((pub.get("category") or {}).get("name"))
            viewers = int(stream.get("viewer_count") or 0)
            mature = bool(stream.get("is_mature"))
            broadcaster_id = str(pub.get("broadcaster_user_id") or "")
        else:
            # No app credentials (or the public API is down): the site
            # endpoint carries liveness too.
            if site is None:
                raise RuntimeError(f"Kick did not answer for '{slug}'")
            ls = site.get("livestream")
            live = bool(ls)
            if ls:
                title = _ascii(ls.get("session_title"))
                cats = ls.get("categories") or []
                game = _ascii(cats[0].get("name")) if cats and isinstance(cats[0], dict) else ""
                viewers = int(ls.get("viewer_count") or 0)
                mature = bool(ls.get("is_mature"))

        if site is not None and not chatroom_id:
            chatroom_id = str((site.get("chatroom") or {}).get("id") or "")
        if site is not None and not broadcaster_id:
            broadcaster_id = str(site.get("user_id") or (site.get("user") or {}).get("id") or "")
        if not live:
            raise ChannelOffline(f"Channel '{slug}' is not live on Kick")
        if not broadcaster_id:
            log.warning("kick_chat_unavailable", slug=slug,
                        why="broadcaster id not learned; scoring on audio and viewers")

        # The HLS playlist itself, handed to streamlink's generic HLS reader
        # (`hls://` forces that plugin), so nothing depends on the Kick plugin
        # or its Cloudflare browser challenge. The page URL is the fallback
        # when the site endpoint could not be read.
        playback = str((site or {}).get("playback_url") or "")
        stream_url = "hls://" + playback if playback.startswith("http") else f"https://kick.com/{slug}"

        return StreamInfo(
            channel=slug,
            platform="kick",
            stream_url=stream_url,
            chat_channel_id=chatroom_id,
            title=title,
            game=game,
            viewer_count=viewers,
            is_mature=mature,
            broadcaster_id=broadcaster_id,
        )

    async def is_live(self, channel: str) -> bool:
        try:
            await self.get_stream_info(channel)
            return True
        except ValueError:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()


# ── suggestions for the add-stream box ───────────────────────────────────────
#
# Same two rows the Twitch dropdown draws (src/output/twitch_clips.py
# search_channels / get_top_streams): {login, name, avatar, is_live, game} for
# a search hit and {login, name, game, viewers} for a popular channel. Kick's
# public API has "who is live, sorted by viewers" but no name search, so
# search goes to the site endpoint and falls back to an exact-slug lookup.

KICK_SITE_SEARCH = "https://kick.com/api/search"
KICK_SITE_LIVE = "https://kick.com/stream/livestreams/en"
SUGGEST_LIMIT = 24

_shared: KickPlatform | None = None


def _client() -> KickPlatform:
    global _shared
    if _shared is None:
        _shared = KickPlatform()
    return _shared


async def channel_slug_for_user(broadcaster_id: str) -> str:
    """KickPlatform.slug_for_broadcaster on the shared client; "" on any failure."""
    try:
        return await _client().slug_for_broadcaster(broadcaster_id)
    except Exception as exc:
        log.warning("kick_slug_lookup_failed", broadcaster_id=str(broadcaster_id), error=str(exc))
        return ""


def _search_row(ch: dict) -> dict | None:
    user = ch.get("user") or {}
    slug = str(ch.get("slug") or user.get("username") or "").strip().lower()
    if not slug:
        return None
    return {"login": slug,
            "name": str(user.get("username") or ch.get("username") or slug),
            "avatar": str(user.get("profile_pic") or ch.get("profile_pic") or ""),
            "is_live": bool(ch.get("is_live") or ch.get("livestream")),
            "game": ""}


def _live_row(item: dict) -> dict | None:
    """One popular-channel row from either the public API's livestream shape
    or the site's, which nest the same facts differently."""
    ch = item.get("channel") or {}
    user = ch.get("user") or {}
    slug = str(item.get("slug") or ch.get("slug") or user.get("username") or "").strip().lower()
    if not slug:
        return None
    cat = item.get("category") or {}
    cats = item.get("categories") or []
    game = cat.get("name") if isinstance(cat, dict) else ""
    if not game and cats and isinstance(cats[0], dict):
        game = cats[0].get("name")
    return {"login": slug,
            "name": str(user.get("username") or item.get("username") or slug),
            "game": _ascii(game),
            "viewers": int(item.get("viewer_count") or item.get("viewers") or 0)}


async def search_channels(query: str) -> list[dict]:
    p = _client()
    q = (query or "").strip()
    if not q:
        return []
    rows: list[dict] = []
    try:
        status, body = await p._get_json(KICK_SITE_SEARCH, params={"searched_word": q},
                                         headers=_BROWSER_HEADERS)
        if status == 200 and isinstance(body, dict):
            for ch in (body.get("channels") or [])[:SUGGEST_LIMIT]:
                row = _search_row(ch) if isinstance(ch, dict) else None
                if row:
                    rows.append(row)
    except Exception as exc:
        log.info("kick_search_failed", query=q, error=str(exc))
    if rows:
        return rows
    # No search result (or no search): the public API knows exact slugs.
    try:
        pub = await p._public_channel(q.lower())
    except ChannelOffline:
        return []
    except Exception as exc:
        log.info("kick_slug_lookup_failed", query=q, error=str(exc))
        return []
    if not pub:
        return []
    stream = pub.get("stream") or {}
    return [{"login": q.lower(), "name": str(pub.get("slug") or q),
             "avatar": str(pub.get("banner_picture") or ""),
             "is_live": bool(stream.get("is_live")),
             "game": _ascii((pub.get("category") or {}).get("name"))}]


async def top_streams() -> list[dict]:
    """The most-watched live Kick channels right now."""
    p = _client()
    if p.configured():
        try:
            token = await p._get_app_token()
            status, body = await p._get_json(
                f"{KICK_API_BASE}/livestreams",
                params={"limit": SUGGEST_LIMIT, "sort": "viewer_count"},
                headers={"Authorization": f"Bearer {token}", "Accept": "application/json"})
            if status == 200 and isinstance(body, dict):
                rows = [r for r in (_live_row(i) for i in (body.get("data") or [])
                                    if isinstance(i, dict)) if r]
                if rows:
                    return rows
            log.info("kick_public_livestreams_unusable", status=status)
        except Exception as exc:
            log.info("kick_public_livestreams_failed", error=str(exc))
    try:
        status, body = await p._get_json(KICK_SITE_LIVE,
                                         params={"page": 1, "limit": SUGGEST_LIMIT, "sort": "desc"},
                                         headers=_BROWSER_HEADERS)
        if status == 200 and isinstance(body, dict):
            return [r for r in (_live_row(i) for i in (body.get("data") or [])
                                if isinstance(i, dict)) if r]
        log.info("kick_site_livestreams_unusable", status=status)
    except Exception as exc:
        log.info("kick_site_livestreams_failed", error=str(exc))
    return []


# ── viewers' clips: Kick Highlights ──────────────────────────────────────────
#
# What other people clipped on a Kick channel, for the same Highlights the
# Twitch side has had since August (src/trigger/suggested_clips.py). Kick has
# no clips API, so this is the site's own endpoint, the same door
# search_channels and top_streams already use, with the same headers. Checked
# from production on 2026-12-08: HTTP 200 on four channels, twenty clips each,
# newest first with no parameters, and every clip's video_url an HLS playlist
# on clips.kick.com that ffmpeg copies to an MP4 unchanged (src/clips/fetch.py).
#
# Every value that leaves this function has passed a shape check, because two
# of them go further: the clip id becomes a file name's neighbour in logs and
# dismissals, and the video URL becomes an ffmpeg argument.

KICK_SITE_CLIPS = "https://kick.com/api/v2/channels/{slug}/clips"
# KICK MOVED ITS CLIPS (found 2026-12-19). Kick Highlights stopped arriving
# about 15 December: the address above still answers 200 but lists no clips
# for busy live channels (and only years-old ones for others). The server's
# probe (scripts/kick_clips_probe.py) asked every candidate from production:
# this one, by the channel's numeric id, listed twenty clips from the last
# minutes on all four live channels asked, with the video at `playback_url`
# and the count at `views_count`. Its sibling /api/v1/clips?channel_id=
# returned the same site-wide clips for every channel and is NOT used.
# The old address stays as the fallback, so a hiccup here is no worse than
# before.
KICK_WEB_CLIPS = "https://web.kick.com/api/v1/channels/{cid}/clips"
CLIP_ID_RE = re.compile(r"^clip_[A-Za-z0-9]{10,40}$")
CLIP_VIDEO_RE = re.compile(
    r"^https://clips\.kick\.com/clips/[A-Za-z0-9_-]{1,16}/clip_[A-Za-z0-9]{10,40}"
    r"/[A-Za-z0-9_-]{1,40}\.m3u8$")
_KICK_TS_RE = re.compile(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.\d+)?(?:Z|\+00:00)$")
_SLUG_OK_RE = re.compile(r"^[A-Za-z0-9_-]{1,60}$")


def clip_video_ok(url: str) -> bool:
    """Is this the shape of a Kick clip's video, and nothing else?"""
    return bool(url) and bool(CLIP_VIDEO_RE.match(url))


def _clip_ts(raw) -> str:
    """Kick's time ("2026-12-08T02:15:36.091074Z") in the shape the Twitch
    rows use ("2026-12-08T02:15:36Z"), so the suggestion buffer reads both
    the same way. Anything that is not UTC is refused rather than guessed."""
    m = _KICK_TS_RE.match(str(raw or "").strip())
    return (m.group(1) + "Z") if m else ""


def _clip_row(c: dict, slug: str) -> dict | None:
    """One Kick clip as the row the suggestion buffer takes (Helix's names)."""
    cid = str(c.get("id") or "")
    # playback_url on Kick's newer clips API (2026-12-19), video_url /
    # clip_url on the old one.
    video = str(c.get("playback_url") or c.get("video_url") or c.get("clip_url") or "")
    ts = _clip_ts(c.get("created_at"))
    if not CLIP_ID_RE.match(cid) or not clip_video_ok(video) or not ts:
        return None
    # A clip its maker kept private is not offered to anybody else.
    if "private" in str(c.get("privacy") or "").lower():
        return None
    ch = c.get("channel") if isinstance(c.get("channel"), dict) else {}
    if ch.get("slug") and str(ch["slug"]).lower() != slug:
        return None
    creator = c.get("creator") if isinstance(c.get("creator"), dict) else {}
    thumb = str(c.get("thumbnail_url") or "")
    return {
        "id": cid,
        "creator_id": str(creator.get("id") or ""),
        "created_at": ts,
        "title": str(c.get("title") or ""),
        # No clip page is linked: the clip plays in Highlightz once its video
        # is fetched, and the channel page is the one Kick URL we know opens.
        "url": f"https://kick.com/{slug}",
        # Carried in the buffer's embed slot; it is the playlist the fetcher
        # downloads, never an iframe (stream_worker._land_for_user says so).
        "embed_url": video,
        "thumbnail_url": thumb if thumb.startswith("https://") else "",
        "duration": float(c.get("duration") or 30.0),
        "view_count": int(c.get("views_count") or c.get("views") or c.get("view_count") or 0),
    }


# Only clips made in the last KICK_CLIP_WINDOW_S become Highlights, as the
# Twitch side asks Helix only for the last 7 minutes (viewer_clips
# ._WINDOW_SECS). Kick's list is a channel's newest twenty whatever their age,
# so on a quiet channel they can be hours or days old; without this the first
# poll after a restart would hand people stale moments as new. Wider than
# Twitch's because Kick's listing delay is unmeasured (the server's probe saw
# clips listed within minutes of being made).
KICK_CLIP_WINDOW_S = 900.0


def recent_only(rows: list[dict], now: float | None = None,
                window: float = KICK_CLIP_WINDOW_S) -> list[dict]:
    """The rows whose clip was made in the last `window` seconds."""
    import calendar
    now = time.time() if now is None else now
    out = []
    for r in rows or []:
        try:
            t = calendar.timegm(time.strptime(r.get("created_at", ""), "%Y-%m-%dT%H:%M:%SZ"))
        except (TypeError, ValueError):
            continue
        if now - window <= t <= now + 120:
            out.append(r)
    return out


# slug -> Kick's numeric channel id, for the newer clips address. A channel's
# id never changes, so it is asked for once per process.
_CHANNEL_IDS: dict[str, str] = {}


async def _channel_id(slug: str) -> str:
    """The channel's numeric id from the site's channel endpoint, or ""."""
    if slug in _CHANNEL_IDS:
        return _CHANNEL_IDS[slug]
    try:
        status, body = await _client()._get_json(KICK_SITE_API.format(slug=slug),
                                                 headers=_BROWSER_HEADERS)
    except Exception as exc:
        log.info("kick_channel_id_failed", channel=slug, error=str(exc)[:120])
        return ""
    cid = str((body or {}).get("id") or "") if isinstance(body, dict) else ""
    if status != 200 or not cid.isdigit():
        return ""
    _CHANNEL_IDS[slug] = cid
    return cid


def _clip_list(body) -> list | None:
    """The clips in either address's answer: {"clips": [...]},
    {"clips": {"data": [...]}}, {"data": [...]} or {"data": {"clips": [...]}}."""
    if not isinstance(body, dict):
        return None
    for key in ("clips", "data"):
        v = body.get(key)
        if isinstance(v, dict):
            v = v.get("clips") if isinstance(v.get("clips"), list) else v.get("data")
        if isinstance(v, list):
            return v
    return None


async def fetch_clip_list(slug: str) -> tuple[int, list | None, str]:
    """(HTTP status, Kick's raw clip objects or None, which address answered)
    for a channel: Kick's newer clips API first, the old site address if that
    fails. The check script reads this too, so it tests what the poller does."""
    cid = await _channel_id(slug)
    if cid:
        try:
            status, body = await _client()._get_json(KICK_WEB_CLIPS.format(cid=cid),
                                                     headers=_BROWSER_HEADERS)
            raw = _clip_list(body) if status == 200 else None
            if raw is not None:
                return status, raw, "web"
            log.info("kick_web_clips_unusable", channel=slug, status=status)
        except Exception as exc:
            log.info("kick_web_clips_failed", channel=slug, error=str(exc)[:120])
    status, body = await _client()._get_json(KICK_SITE_CLIPS.format(slug=slug),
                                             headers=_BROWSER_HEADERS)
    return status, (_clip_list(body) if status == 200 else None), "site"


async def recent_clips(slug: str) -> list[dict] | None:
    """A Kick channel's newest viewer clips, as suggestion-buffer rows.
    None when Kick could not be asked or did not answer usefully, [] when it
    answered with nothing."""
    slug = (slug or "").strip().lower()
    if not _SLUG_OK_RE.match(slug):
        return None
    status, raw, _src = await fetch_clip_list(slug)
    if raw is None:
        log.info("kick_clips_unusable", channel=slug, status=status)
        return None
    return [r for r in (_clip_row(c, slug) for c in raw if isinstance(c, dict)) if r]
