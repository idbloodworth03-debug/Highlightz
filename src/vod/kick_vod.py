"""
Kick VODs for the VOD scanner (owner, 2026-12-08: "can we make it so you can
scan kick vods").

Kick has no public API for any of this, so it is the site's own endpoints, the
door src/ingestion/platform/kick.py already uses, with its browser headers.
What they answered from production that day (scripts/kick_vod_probe.py):

  * /api/v2/channels/<slug>/videos: the channel's past broadcasts, each with
    its livestream id, start_time ("2026-12-06 23:39:24", UTC), duration in
    MILLISECONDS, session_title, channel_id, and `video.uuid`, which is the id
    in the VOD's page address kick.com/<slug>/videos/<uuid>. `source` is
    empty, and /api/v1/video/<uuid> answers 405, so there is no video to pull
    audio from: Kick scans are chat only, as Twitch scans are by default.
  * /api/v2/channels/<channel_id>/messages?start_time=<ISO>: the chat replay,
    about five seconds of it per request (13 messages, 23:59:24 -> 23:59:28 on
    xqc). A 3-hour VOD is ~2,200 requests, so this pages steadily and slowly.
  * /api/v2/channels/<slug>/clips: viewers' clips, each with its livestream_id
    (15 of 20 recent matched the VOD). Their place in the VOD is not given
    (vod_starts_at 0), so a clip is placed by when it was made, which works
    for clips made while the stream was live and not for ones cut from the
    VOD afterwards; those are left out rather than put in the wrong place.

THE PACE FOLLOWS KICK. This box also watches every Kick channel our users
add, through the same site and the same address, so a scan must never push
Kick into blocking it. Measured from production (scripts/
kick_chat_pace_check.py): 10 requests at 1, 2 and 4 a second all answered
200, yet a first scan at 6 a second, sustained, was refused within the VOD,
so the limit is on volume over time, not on bursts. So the scan starts at
START_RATE, halves its pace on every refusal (down to FLOOR_RATE), waits and
asks for the same five seconds again, creeps back up after a run of answers,
and gives up with a plain sentence only when Kick keeps refusing at the
slowest pace (MAX_FLOOR_REFUSALS in a row) or too often overall
(MAX_REFUSALS). A refusal is a signal to slow down, not a failure.
"""

from __future__ import annotations

import asyncio
import re
import time
from datetime import datetime, timedelta, timezone

import structlog

log = structlog.get_logger(__name__)

SITE = "https://kick.com/api/v2/channels"
_URL_RE = re.compile(r"kick\.com/([A-Za-z0-9_-]{1,60})/videos/"
                     r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})")
_TS_RE = re.compile(r"^(\d{4}-\d\d-\d\d)[T ](\d\d:\d\d:\d\d)(?:\.\d+)?(?:Z|[+-]00:?00)?$")
_EMOTE_RE = re.compile(r"\[emote:\d+:([^\]]{1,60})\]")

WINDOW_SECS = 5.0            # what one chat request covers (measured)
START_RATE = 2.5             # requests a second, across the whole scan
FLOOR_RATE = 0.5             # the slowest it backs down to
RECOVER_AFTER = 25           # answers in a row before it speeds up a step
WORKERS = 3                  # stretches of the VOD paged side by side
MAX_REFUSALS = 15            # refusals in a whole scan before it gives up
MAX_FLOOR_REFUSALS = 4       # refusals in a row at FLOOR_RATE before it gives up
REQUESTS_PER_SECOND = START_RATE   # the name the tests and the probe know


class KickRefused(RuntimeError):
    """Kick would not hand over the chat replay. The message is for the user."""


def parse_kick_vod(url: str) -> tuple[str, str] | None:
    """(channel slug, video uuid) from kick.com/<slug>/videos/<uuid>, or None."""
    m = _URL_RE.search((url or "").strip())
    return (m.group(1).lower(), m.group(2).lower()) if m else None


def _ts(raw) -> datetime | None:
    """Kick's times ("2026-12-06 23:39:24", "...T...Z", with or without a
    fraction) as UTC. Anything else is None, never a guess."""
    m = _TS_RE.match(str(raw or "").strip())
    if not m:
        return None
    return datetime.fromisoformat(f"{m.group(1)}T{m.group(2)}").replace(tzinfo=timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _text(content: str) -> str:
    """Kick writes emotes as [emote:123:name]; the scorer reads the name,
    exactly as it reads an emote's name in Twitch chat."""
    return _EMOTE_RE.sub(r"\1", str(content or ""))


async def _get(url: str, params: dict | None = None):
    from src.ingestion.platform import kick
    return await kick._client()._get_json(url, headers=kick._BROWSER_HEADERS, params=params)


def _uuid7_time(uuid: str) -> datetime | None:
    """When a version-7 id was made, or None for any other id.

    KICK'S PAGE ADDRESSES MOVED TO THESE (seen 2026-12-08): the link
    kick.com/tjr/videos/01a2532b-5b00-747a-... is not in the channel's video
    list, which still carries the old ids; but a v7 id's first 48 bits are a
    Unix time in milliseconds, and this one's is 2026-12-08 01:01:20, the
    start_time of tjr's latest broadcast in that list to the second. So a v7
    link is matched by when its broadcast started."""
    parts = uuid.split("-")
    if len(parts) != 5 or not parts[2].startswith("7"):
        return None
    try:
        ms = int(parts[0] + parts[1], 16)
    except ValueError:
        return None
    return datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc)


# How far a v7 id's time may sit from the broadcast's start_time and still
# be that broadcast (they matched to the second; broadcasts are hours apart).
_V7_TOLERANCE_S = 120.0


def _thumb(raw) -> str:
    if isinstance(raw, dict):
        raw = raw.get("src") or raw.get("url") or ""
    raw = str(raw or "")
    return raw if raw.startswith("https://") else ""


_UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


def _video_uuid(row: dict) -> str:
    video = row.get("video") if isinstance(row.get("video"), dict) else {}
    u = str(video.get("uuid") or "").lower()
    return u if _UUID_RE.match(u) else ""


# Kick's newer VOD API (2026-12-18). The server's check found Kick's list now
# carries v7 ids that the old /api/v1/video/<uuid> answers 404 for, and an
# empty `source`; streamlink 8.6.3's Kick plugin reads this address instead
# (`data.recording_url`, the VOD's HLS playlist). Asked the way this file
# asks Kick's site for the video list and the clips, with the same headers.
WEB_VOD_API = "https://web.kick.com/api/v1/channels/{cid}/videos/{uuid}"


def _recording_ok(url: str) -> bool:
    """One https playlist address on a named host, and nothing else: it
    becomes an argument to streamlink and ffmpeg."""
    from urllib.parse import urlsplit
    if not (isinstance(url, str) and url.startswith("https://") and ".m3u8" in url
            and len(url) < 4096 and not any(c.isspace() for c in url)):
        return False
    host = (urlsplit(url).hostname or "").lower()
    return "." in host and host != "localhost" and not host.replace(".", "").isdigit() \
        and ":" not in host


async def kick_vod_recording(channel_id: str, uuid: str) -> str:
    """The VOD's recording playlist from Kick's newer VOD API, or "" when it
    gives none (any failure: the caller tries streamlink next)."""
    cid, uuid = str(channel_id or ""), str(uuid or "").lower()
    if not cid.isdigit() or not _UUID_RE.match(uuid):
        return ""
    try:
        status, body = await _get(WEB_VOD_API.format(cid=cid, uuid=uuid))
    except Exception as exc:
        log.info("kick_vod_recording_failed", channel_id=cid, error=str(exc)[:120])
        return ""
    data = (body or {}).get("data") if isinstance(body, dict) else None
    url = str((data or {}).get("recording_url") or "") if isinstance(data, dict) else ""
    if status != 200 or not _recording_ok(url):
        log.info("kick_vod_recording_missing", channel_id=cid, status=status)
        return ""
    return url


async def fetch_kick_vod_info(slug: str, uuid: str) -> dict:
    """The VOD as the scanner needs it, or {} when the channel's video list
    does not have it (deleted, too old, or a mistyped address)."""
    status, body = await _get(f"{SITE}/{slug}/videos")
    rows = body if isinstance(body, list) else (body or {}).get("data") if isinstance(body, dict) else None
    if status != 200 or not isinstance(rows, list):
        log.info("kick_vod_list_unusable", channel=slug, status=status)
        return {}
    picked = None
    for row in rows:
        if not isinstance(row, dict):
            continue
        video = row.get("video") if isinstance(row.get("video"), dict) else {}
        if str(video.get("uuid") or "").lower() == uuid:
            picked = row
            break
    if picked is None:
        # The newer page addresses: matched by when the broadcast started.
        made = _uuid7_time(uuid)
        if made is not None:
            near = [(abs(((_ts(r.get("start_time")) or made) - made).total_seconds()), r)
                    for r in rows if isinstance(r, dict) and _ts(r.get("start_time"))]
            near.sort(key=lambda pair: pair[0])
            if near and near[0][0] <= _V7_TOLERANCE_S:
                picked = near[0][1]
    for row in ([picked] if picked else []):
        start = _ts(row.get("start_time")) or _ts(row.get("created_at"))
        cid = str(row.get("channel_id") or "")
        if not start or not cid.isdigit():
            return {}
        cats = row.get("categories") or []
        game = cats[0].get("name", "") if cats and isinstance(cats[0], dict) else ""
        return {
            "id":            uuid,
            "livestream_id": str(row.get("id") or ""),
            "title":         str(row.get("session_title") or ""),
            "channel":       slug,
            "channel_id":    cid,
            "game":          str(game or ""),
            # Milliseconds on this endpoint (33,848,000 for a 9.4 h stream).
            "duration":      float(row.get("duration") or 0) / 1000.0,
            "thumbnail_url": _thumb(row.get("thumbnail")),
            "url":           f"https://kick.com/{slug}/videos/{uuid}",
            "start":         start,
            # The id streamlink's Kick plugin plays the VOD's video by
            # (kick.com/video/<uuid>): the list's own uuid, which is not the
            # newer v7 id some page addresses carry (2026-12-18).
            "video_uuid":    _video_uuid(row),
        }
    return {}


async def latest_kick_vod(slug: str) -> dict:
    """The channel's newest past stream as {url, title, duration}, or {} when
    it has none listed. For the one-tap "scan their last stream" (owner,
    2026-12-16), so a new user need not go and find a VOD link."""
    slug = (slug or "").strip().lower()
    if not slug:
        return {}
    status, body = await _get(f"{SITE}/{slug}/videos")
    rows = body if isinstance(body, list) else (body or {}).get("data") if isinstance(body, dict) else None
    if status != 200 or not isinstance(rows, list):
        return {}
    for row in rows:
        if not isinstance(row, dict) or not _finished(row):
            continue
        video = row.get("video") if isinstance(row.get("video"), dict) else {}
        uuid = str(video.get("uuid") or "").lower()
        if uuid and parse_kick_vod(f"https://kick.com/{slug}/videos/{uuid}"):
            return {"url": f"https://kick.com/{slug}/videos/{uuid}",
                    "title": str(row.get("session_title") or ""),
                    "duration": float(row.get("duration") or 0) / 1000.0}
    return {}



def _finished(row: dict) -> bool:
    """A broadcast that has ended. A live channel's list starts with the one
    still running (is_live, no length yet), which cannot be scanned until it
    ends (2026-12-18: the server check found no busy channel's newest row
    finished)."""
    return not row.get("is_live") and float(row.get("duration") or 0) > 0


def kick_vod_rows(rows, slug: str, limit: int = 20) -> list[dict]:
    """Kick's /channels/<slug>/videos list as the past-stream picker shows it,
    newest first as Kick lists them. Pure, for tests. A row whose address the
    scanner could not read is left out rather than offered and refused."""
    out = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        video = row.get("video") if isinstance(row.get("video"), dict) else {}
        uuid = str(video.get("uuid") or "").lower()
        url = f"https://kick.com/{slug}/videos/{uuid}"
        if not uuid or not parse_kick_vod(url) or not _finished(row):
            continue
        made = _ts(row.get("start_time")) or _ts(row.get("created_at"))
        out.append({"id": uuid, "url": url, "title": str(row.get("session_title") or ""),
                    "duration": float(row.get("duration") or 0) / 1000.0,
                    "created_at": made.timestamp() if made else 0.0,
                    "thumbnail_url": _thumb(row.get("thumbnail")),
                    "views": int(video.get("views") or row.get("views") or row.get("viewer_count") or 0)})
        if len(out) >= limit:
            break
    return out


async def list_kick_vods(slug: str, limit: int = 20) -> list[dict]:
    """A channel's recent past streams for the picker (owner, 2026-12-18).
    [] when it has none listed or Kick does not answer."""
    slug = (slug or "").strip().lower()
    if not slug:
        return []
    status, body = await _get(f"{SITE}/{slug}/videos")
    rows = body if isinstance(body, list) else (body or {}).get("data") if isinstance(body, dict) else None
    if status != 200 or not isinstance(rows, list):
        return []
    return kick_vod_rows(rows, slug, limit)

class _Pace:
    """At most `rate` requests a second, however many workers ask; slower
    after a refusal, a step faster after a run of answers."""

    def __init__(self, per_second: float, floor: float | None = None):
        self.top = max(per_second, 0.1)
        self.floor = min(self.top, FLOOR_RATE if floor is None else floor)
        self.rate = self.top
        self._next = 0.0
        self._ok = 0
        self._lock = asyncio.Lock()

    async def wait(self) -> None:
        async with self._lock:
            now = time.monotonic()
            delay = self._next - now
            self._next = max(now, self._next) + 1.0 / self.rate
        if delay > 0:
            await asyncio.sleep(delay)

    def refused(self) -> None:
        self.rate = max(self.floor, self.rate / 2.0)
        self._ok = 0

    def answered(self) -> None:
        self._ok += 1
        if self._ok >= RECOVER_AFTER and self.rate < self.top:
            self.rate = min(self.top, self.rate + 0.25)
            self._ok = 0

    @property
    def at_floor(self) -> bool:
        return self.rate <= self.floor


# A window Kick would not answer is asked for again (2026-12-21, "I need them
# to be consistent"): before, a failed request left its five seconds out
# silently, so two scans of one VOD read different chat.
WINDOW_TRIES = 5


async def fetch_kick_vod_chat(channel_id: str, start: datetime, duration: float,
                              on_progress=None, report: dict | None = None) -> list[dict]:
    """Every chat message of the VOD as {offset, text, author}, offset in
    seconds from the broadcast's start, sorted. Raises KickRefused when Kick
    keeps saying no. `report`, if given, gets {"missed_s": seconds} for the
    windows Kick never answered after every try."""
    pace = _Pace(REQUESTS_PER_SECOND)
    seen: set[str] = set()
    found: list[dict] = []
    refusals = 0
    in_a_row = 0
    covered = 0.0
    last_report = 0.0
    missed = 0.0

    async def page(at: float) -> tuple[list[dict], bool]:
        nonlocal refusals, in_a_row
        errors = 0
        while True:
            await pace.wait()
            try:
                status, body = await _get(f"{SITE}/{channel_id}/messages",
                                          {"start_time": _iso(start + timedelta(seconds=at))})
            except Exception as exc:
                errors += 1
                log.debug("kick_vod_chat_page_failed", error=str(exc)[:120])
                if errors >= WINDOW_TRIES:
                    return [], False
                await asyncio.sleep(1.0 + errors)
                continue
            if status in (403, 429):
                refusals += 1
                in_a_row += 1
                was_floor = pace.at_floor
                pace.refused()
                log.warning("kick_vod_chat_refused", status=status, refusals=refusals,
                            in_a_row=in_a_row, rate=round(pace.rate, 2))
                if refusals >= MAX_REFUSALS or (was_floor and in_a_row >= MAX_FLOOR_REFUSALS):
                    raise KickRefused(
                        "Kick kept refusing this VOD's chat even at the slowest pace, so "
                        "the scan was stopped rather than pushed. Try again later.")
                # Back off, then ask for the same five seconds again.
                await asyncio.sleep(min(60.0, 10.0 * in_a_row))
                continue
            in_a_row = 0
            pace.answered()
            if status >= 500 or (status == 200 and not isinstance(body, dict)):
                # A server hiccup: ask again, a little later.
                errors += 1
                if errors >= WINDOW_TRIES:
                    return [], False
                await asyncio.sleep(1.0 + errors)
                continue
            if status != 200 or not isinstance(body, dict):
                # Any other answer (a 404 for a quiet window, say) is an
                # answer, as it always was: nothing there, nothing missed.
                return [], True
            msgs = (body.get("data") or {}).get("messages") if isinstance(body.get("data"), dict) else None
            return (msgs if isinstance(msgs, list) else []), True

    async def worker(lo: float, hi: float) -> None:
        nonlocal covered, last_report, missed
        at = lo
        while at < hi:
            msgs, ok = await page(at)
            if not ok:
                missed += WINDOW_SECS
            latest = None
            for m in msgs:
                if not isinstance(m, dict):
                    continue
                mid = str(m.get("id") or "")
                when = _ts(m.get("created_at"))
                if not when or (mid and mid in seen):
                    continue
                if mid:
                    seen.add(mid)
                off = (when - start).total_seconds()
                latest = off if latest is None else max(latest, off)
                if 0 <= off <= hi + WINDOW_SECS:
                    sender = m.get("sender") if isinstance(m.get("sender"), dict) else {}
                    found.append({"offset": off, "text": _text(m.get("content")),
                                  "author": str(sender.get("username") or m.get("user_id") or "")})
            # Five seconds on, unless the answer stopped short of that (a
            # busy chat cut at a count): then on from its last message.
            step = WINDOW_SECS
            if latest is not None and at < latest + 1.0 < at + WINDOW_SECS:
                step = latest + 1.0 - at
            at += step
            covered += step
            if on_progress and duration > 0 and covered - last_report >= duration / 40:
                last_report = covered
                await on_progress(5.0 + 45.0 * min(1.0, covered / duration),
                                  {"phase": "fetch", "messages": len(found)})

    span = duration / WORKERS
    await asyncio.gather(*(worker(i * span, (i + 1) * span if i < WORKERS - 1 else duration)
                           for i in range(WORKERS)))
    found.sort(key=lambda m: m["offset"])
    log.info("kick_vod_chat_fetched", channel_id=channel_id, messages=len(found),
             duration_s=int(duration), refusals=refusals, missed_s=int(missed))
    if report is not None:
        report["missed_s"] = missed
    return found


async def kick_vod_clips(slug: str, livestream_id: str, start: datetime,
                         duration: float) -> list[dict]:
    """Viewers' clips from this broadcast that can be placed in it: made
    while it was live, so their place is when they were made, less their
    length. Same shape as twitch_clips.get_clips_for_vod plus what a Kick
    Highlight needs (video_url, thumbnail_url). [] on any failure."""
    from src.ingestion.platform import kick
    rows: dict[str, dict] = {}
    for params in (None, {"sort": "view", "time": "week"}, {"sort": "view", "time": "month"}):
        try:
            status, body = await _get(f"{SITE}/{slug}/clips", params)
        except Exception as exc:
            log.debug("kick_vod_clips_failed", channel=slug, error=str(exc)[:120])
            continue
        raw = (body or {}).get("clips") if isinstance(body, dict) else None
        if isinstance(raw, dict):
            raw = raw.get("data")
        if status != 200 or not isinstance(raw, list):
            continue
        for c in raw:
            if isinstance(c, dict) and str(c.get("livestream_id") or "") == livestream_id:
                rows.setdefault(str(c.get("id") or ""), c)
    out = []
    for cid, c in rows.items():
        video = str(c.get("video_url") or c.get("clip_url") or "")
        made = _ts(c.get("created_at"))
        if not kick.CLIP_ID_RE.match(cid) or not kick.clip_video_ok(video) or not made:
            continue
        dur = float(c.get("duration") or 30.0)
        made_at = (made - start).total_seconds()
        if not 0 <= made_at <= duration + 60:
            continue                     # cut from the VOD later: its place is unknown
        thumb = str(c.get("thumbnail_url") or "")
        out.append({"id": cid, "offset": max(0.0, made_at - dur), "duration": dur,
                    "view_count": int(c.get("views") or c.get("view_count") or 0),
                    "title": str(c.get("title") or "").strip(),
                    "url": f"https://kick.com/{slug}", "video_url": video,
                    "thumbnail_url": thumb if thumb.startswith("https://") else ""})
    out.sort(key=lambda c: c["offset"])
    log.info("kick_vod_clips_found", channel=slug, livestream_id=livestream_id,
             matched=len(rows), placed=len(out))
    return out
