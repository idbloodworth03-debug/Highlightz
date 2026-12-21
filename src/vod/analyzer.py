"""
Twitch VOD analyzer: fetches VOD chat, replays it through a time-aware
scoring pass, and surfaces highlight moments as VOD timestamp links.

Chat is fetched via the Twitch v5 /videos/{id}/comments endpoint (still
functional). Moments are scored using a sliding-window variant of the same
chat-velocity + keyword + sentiment logic as the live trigger engine, but
anchored to VOD-relative timestamps rather than wall-clock time so a 3-hour
VOD scans in seconds.
"""

import asyncio
import json as _json
import re as _re
import time
import uuid
import structlog
from collections import defaultdict, deque
from pathlib import Path

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

from config.settings import settings
from src.chat.metrics import (
    HIGH_ENERGY_KEYWORDS, CLIP_TRIGGER_PHRASES,
    emote_weight, emote_homogeneity_of, fold, keyword_hit,
)
from src.trigger.rules import get_rules
from src.trigger import scoring

log = structlog.get_logger(__name__)

_DURATION_RE = _re.compile(r'(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?')
_VOD_URL_RE  = _re.compile(r'(?:twitch\.tv/videos/|^)(\d{6,})')


def parse_vod_id(url_or_id: str) -> str | None:
    """Extract numeric VOD id from a URL or bare id string."""
    m = _VOD_URL_RE.search(url_or_id.strip())
    return m.group(1) if m else None


# ── A re-scan finds what the first scan found ────────────────────────────────
# Owner, 2026-12-21: a pasted link and a picked stream "produces different
# results ... I need them to be consistent". Production's logs that day: one
# VOD scanned twice, 50 minutes apart, read the same chat (25,647 and 25,640
# messages), but the learned bar had moved from 52.2 to 56.5 (the user had
# judged the first scan's clips) and viewers had made 18 more clips (287 ->
# 305; 4 Highlights -> 10), so 393 candidates became 344 and a different 60
# were kept. Neither was the link. So the first scan of a VOD pins what it
# was judged by, per user: the bar, the spike multiplier, and the viewer
# clips it read. A re-scan within PIN_TTL_S uses them, and its moments get the
# same ids (`moment_id`), so they are the clips already in the queue rather
# than a second copy of each (api's on_moment keeps the user's clip).
PIN_TTL_S = 30 * 86400
MAX_PINS = 300
_PINS_FILE = Path(settings.local_storage_path) / "vod_pins.json"


def _pin_key(user_id: str, platform: str, vod_id: str) -> str:
    return f"{user_id}:{platform}:{vod_id}"


def _read_pins() -> dict:
    try:
        d = _json.loads(_PINS_FILE.read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def load_pin(user_id: str, platform: str, vod_id: str, now: float | None = None) -> dict | None:
    """What the first scan of this VOD by this user was judged by, while fresh."""
    now = time.time() if now is None else now
    p = _read_pins().get(_pin_key(user_id, platform, vod_id))
    if not isinstance(p, dict) or now - float(p.get("at") or 0) > PIN_TTL_S:
        return None
    return p


def save_pin(user_id: str, platform: str, vod_id: str, pin: dict) -> None:
    """Keep a VOD's pin (its first `at` kept); the oldest go past MAX_PINS.
    A pin that cannot be written costs consistency, never a scan."""
    from src.auth._jsonstore import atomic_write_json
    pins = _read_pins()
    key = _pin_key(user_id, platform, vod_id)
    old = pins.get(key) if isinstance(pins.get(key), dict) else {}
    pins[key] = {**pin, "at": float(old.get("at") or pin.get("at") or time.time())}
    if len(pins) > MAX_PINS:
        for k in sorted(pins, key=lambda k: float((pins[k] or {}).get("at") or 0))[:len(pins) - MAX_PINS]:
            pins.pop(k, None)
    try:
        _PINS_FILE.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(_PINS_FILE, pins)
    except Exception as exc:
        log.warning("vod_pin_unsaved", vod_id=vod_id, error=str(exc)[:120])


def moment_id(user_id: str, platform: str, vod_id: str, second: float) -> str:
    """The same moment of the same VOD for the same user: the same id."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL,
                          f"highlightz:vod:{user_id}:{platform}:{vod_id}:{int(round(second))}"))


def chat_note(report: dict, duration: float, kick: bool) -> str:
    """What a scan could not read of a VOD's chat, in a sentence, or ""."""
    if not kick and report.get("complete") is False:
        at = float(report.get("stopped_at") or 0)
        return (f"Twitch stopped sending this stream's chat at {_fmt_offset(at)} of "
                f"{_fmt_offset(duration)}, so the part after that was not scanned. "
                "Scan it again to read the rest.")
    missed = float(report.get("missed_s") or 0)
    if kick and missed >= 30:
        mins = max(1, round(missed / 60))
        return (f"Kick did not send about {mins} minute{'s' if mins != 1 else ''} of this "
                "stream's chat, so a moment or two may be missing. Scan it again to read the rest.")
    return ""


def _parse_duration(s: str) -> float:
    m = _DURATION_RE.fullmatch(s or "")
    if not m:
        return 0.0
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)


def _fmt_offset(offset: float) -> str:
    offset = max(0, int(offset))
    h, rem = divmod(offset, 3600)
    m, s   = divmod(rem, 60)
    return f"{h}h{m:02d}m{s:02d}s" if h else f"{m}m{s:02d}s"


async def _get_app_token() -> str:
    import aiohttp
    from src.output.twitch_clips import _get_app_token as _tok
    async with aiohttp.ClientSession() as s:
        return await _tok(s)


async def fetch_vod_info(vod_id: str, token: str) -> dict:
    """Fetch VOD metadata via Helix. Returns {} if not found."""
    import aiohttp
    async with aiohttp.ClientSession() as session:
        hdrs = {
            "Client-ID":     settings.twitch_client_id,
            "Authorization": f"Bearer {token}",
        }
        async with session.get(
            "https://api.twitch.tv/helix/videos",
            headers=hdrs, params={"id": vod_id},
        ) as resp:
            if resp.status != 200:
                return {}
            data = (await resp.json()).get("data", [])
    if not data:
        return {}
    v     = data[0]
    thumb = v.get("thumbnail_url", "").replace("%{width}", "1280").replace("%{height}", "720")
    return {
        "id":            v["id"],
        "title":         v.get("title", ""),
        "channel":       v.get("user_login", ""),
        "game":          v.get("game_name", ""),
        "duration":      _parse_duration(v.get("duration", "0s")),
        "thumbnail_url": thumb,
        "url":           f"https://www.twitch.tv/videos/{vod_id}",
        # When the broadcast began: the window the viewer-clip lookup asks for.
        "created_at":    v.get("created_at", ""),
    }


async def latest_twitch_vod(login: str) -> dict:
    """The channel's newest past broadcast as {url, title, duration}, or {}
    when it has none (or keeps none). For the one-tap "scan their last
    stream" (owner, 2026-12-16)."""
    import aiohttp
    login = (login or "").strip().lower()
    if not login:
        return {}
    try:
        token = await _get_app_token()
        hdrs = {"Client-ID": settings.twitch_client_id, "Authorization": f"Bearer {token}"}
        async with aiohttp.ClientSession() as session:
            async with session.get("https://api.twitch.tv/helix/users", headers=hdrs,
                                   params={"login": login}) as resp:
                if resp.status != 200:
                    return {}
                users = (await resp.json()).get("data", [])
            if not users:
                return {}
            async with session.get("https://api.twitch.tv/helix/videos", headers=hdrs,
                                   params={"user_id": users[0]["id"], "type": "archive", "first": "1"}) as resp:
                if resp.status != 200:
                    return {}
                vids = (await resp.json()).get("data", [])
    except Exception as exc:
        log.warning("latest_twitch_vod_failed", login=login, error=str(exc))
        return {}
    if not vids:
        return {}
    v = vids[0]
    return {"url": f"https://www.twitch.tv/videos/{v['id']}", "title": v.get("title", ""),
            "duration": _parse_duration(v.get("duration", "0s"))}



def twitch_vod_row(v: dict) -> dict:
    """One Helix /videos entry as the past-stream picker shows it. Pure, for
    tests. A VOD still processing has a placeholder thumbnail; it is kept."""
    from datetime import datetime
    thumb = str(v.get("thumbnail_url") or "")
    thumb = thumb.replace("%{width}", "320").replace("%{height}", "180")
    try:
        made = datetime.fromisoformat(str(v.get("created_at") or "").replace("Z", "+00:00")).timestamp()
    except ValueError:
        made = 0.0
    return {"id": str(v.get("id") or ""), "url": f"https://www.twitch.tv/videos/{v.get('id')}",
            "title": str(v.get("title") or ""), "duration": _parse_duration(v.get("duration", "0s")),
            "created_at": made, "thumbnail_url": thumb if thumb.startswith("https://") else "",
            "views": int(v.get("view_count") or 0)}


async def list_twitch_vods(login: str, limit: int = 20) -> list[dict]:
    """A channel's most recent past broadcasts, newest first, for picking one
    to scan (owner, 2026-12-18: "can we build in VODs to the site so people
    can just select past VODs"). [] when it has none, keeps none, or Twitch
    does not answer."""
    import aiohttp
    login = (login or "").strip().lower()
    if not login:
        return []
    try:
        token = await _get_app_token()
        hdrs = {"Client-ID": settings.twitch_client_id, "Authorization": f"Bearer {token}"}
        async with aiohttp.ClientSession() as session:
            async with session.get("https://api.twitch.tv/helix/users", headers=hdrs,
                                   params={"login": login}) as resp:
                if resp.status != 200:
                    return []
                users = (await resp.json()).get("data", [])
            if not users:
                return []
            async with session.get("https://api.twitch.tv/helix/videos", headers=hdrs,
                                   params={"user_id": users[0]["id"], "type": "archive",
                                           "first": str(max(1, min(limit, 50)))}) as resp:
                if resp.status != 200:
                    return []
                vids = (await resp.json()).get("data", [])
    except Exception as exc:
        log.warning("list_twitch_vods_failed", login=login, error=str(exc))
        return []
    return [twitch_vod_row(v) for v in vids if v.get("id")]

_GQL_URL        = "https://gql.twitch.tv/gql"
# Twitch's web-app client ID — used by every public Twitch VOD tool (yt-dlp,
# streamlink, TwitchDownloaderCLI) since there's no official Helix endpoint
# for VOD chat replay.
_GQL_CLIENT_ID  = "kimne78kx3ncx6brgo4mv6wki5h1ko"
_GQL_HASH       = "b70a3591ff0f4e0313d126c6a1502d79a1c02baebb288227c582044aa76adf6a"


# A page of chat Twitch would not give is asked for again (owner, 2026-12-21:
# a pasted link and a picked stream gave different results, "I need them to
# be consistent"). Before this, the first failed page ended the fetch and the
# scan scored whatever came before it, so two scans of one VOD could read
# different amounts of chat. Tried 6 times over about 30 seconds.
_PAGE_TRIES   = 6
_PAGE_BACKOFF = (1.0, 2.0, 4.0, 8.0, 15.0)


async def _comments_page(session, hdrs: dict, vod_id: str, offset: int,
                         duration: float) -> tuple[list, bool]:
    """(edges, failed) for one page of a VOD's chat, asked up to _PAGE_TRIES
    times. Twitch answers past the END of a VOD with comments: null and a
    "service error" (read 2026-12-21: VOD 2964372854, 14742 s long, answered
    57 messages at 14741 and that error at 14745, 14800 and 20000). The same
    answer before the end is a hiccup, so it is asked again; past the end it
    is the end, as it always was."""
    import aiohttp
    payload = [{
        "operationName": "VideoCommentsByOffsetOrCursor",
        "variables":     {"videoID": vod_id, "contentOffsetSeconds": int(offset)},
        "extensions":    {"persistedQuery": {"version": 1, "sha256Hash": _GQL_HASH}},
    }]
    why = ""
    for attempt in range(_PAGE_TRIES):
        if attempt:
            await asyncio.sleep(_PAGE_BACKOFF[min(attempt - 1, len(_PAGE_BACKOFF) - 1)])
        try:
            async with session.post(_GQL_URL, headers=hdrs, json=payload,
                                    timeout=aiohttp.ClientTimeout(total=30)) as resp:
                if resp.status != 200:
                    why = f"status {resp.status}"
                    continue
                body = await resp.json(content_type=None)
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as exc:
            why = type(exc).__name__
            continue
        try:
            video = body[0]["data"]["video"]
        except (IndexError, KeyError, TypeError):
            why = "unreadable answer"
            continue
        if video is None:
            return [], False                 # no such VOD (deleted, private): nothing to read
        comments = video.get("comments") if isinstance(video, dict) else None
        if comments is not None:
            return comments.get("edges") or [], False
        if duration <= 0 or offset >= duration - 1:
            return [], False                 # past the end: the end of chat
        why = "service error"
    log.warning("vod_gql_failed", vod_id=vod_id, offset=int(offset), why=why, tries=_PAGE_TRIES)
    return [], True


async def fetch_vod_chat(
    vod_id: str,
    duration: float = 0.0,
    on_progress=None,
    report: dict | None = None,
) -> list[dict]:
    """
    Fetch all VOD chat via Twitch GQL, paginating by contentOffsetSeconds.
    Cursor-based pagination is unreliable with this persisted query (the cursor
    field is not returned in edges and pageInfo has no endCursor), so we advance
    by re-requesting from the last message's timestamp and deduplicating.
    on_progress(pct, data) is called with 5–50% during fetch if provided.
    `report`, if given, gets {"complete": False, "stopped_at": offset} when a
    page could not be read after every try, so the scan can say how much of
    the VOD it saw.
    """
    import aiohttp
    messages: list[dict] = []
    seen:  set[tuple]    = set()   # (int_offset, text_prefix) dedup keys
    next_offset          = 0
    page                 = 0
    hdrs = {
        "Client-ID":    _GQL_CLIENT_ID,
        "Content-Type": "application/json",
    }

    stuck_since: int | None = None  # offset where new_count first hit 0
    last_reported_pct = 5.0

    async with aiohttp.ClientSession() as session:
        while True:
            edges, failed = await _comments_page(session, hdrs, vod_id, next_offset, duration)
            if failed:
                # Every try failed: stop here, and say so, rather than scan a
                # part of the VOD as if it were all of it.
                if report is not None:
                    report.update(complete=False, stopped_at=float(next_offset))
                break
            if not edges:
                # Genuinely no more chat at or after this offset
                break

            new_count   = 0
            last_offset = next_offset
            for edge in edges:
                node   = edge.get("node") or {}
                offset = float(node.get("contentOffsetSeconds", 0))
                author = (node.get("commenter") or {}).get("displayName", "")
                frags  = (node.get("message") or {}).get("fragments") or []
                text   = "".join(f.get("text", "") for f in frags).strip()
                if not text:
                    continue
                key = (int(offset), text[:40])
                if key not in seen:
                    seen.add(key)
                    messages.append({"offset": offset, "text": text, "author": author})
                    new_count += 1
                if offset > last_offset:
                    last_offset = offset

            log.info("vod_gql_page", vod_id=vod_id, page=page,
                     edges=len(edges), new=new_count,
                     from_offset=next_offset, last_offset=last_offset,
                     total=len(messages))

            if new_count > 0:
                # Got new messages — always advance past this second
                stuck_since = None
                next_offset = int(last_offset) + 1
            else:
                # All messages at this offset already seen — step forward 1s.
                # Track how long we've gone with zero new messages so we can
                # stop at a genuine end-of-chat rather than looping forever.
                if stuck_since is None:
                    stuck_since = int(next_offset)
                elif int(next_offset) - stuck_since >= 300:
                    log.info("vod_gql_chat_ended", vod_id=vod_id,
                             offset=next_offset, stuck_since=stuck_since)
                    break
                next_offset = int(next_offset) + 1

            page += 1
            if page % 50 == 0:
                log.info("vod_chat_progress", vod_id=vod_id, page=page,
                         messages=len(messages))

            # Send fetch-phase progress: 5% → 50% proportional to VOD time covered
            if on_progress and duration > 0:
                fetch_pct = 5.0 + 45.0 * min(next_offset / duration, 1.0)
                if fetch_pct - last_reported_pct >= 3.0:
                    last_reported_pct = fetch_pct
                    await on_progress(fetch_pct, {"phase": "fetch",
                                                  "messages": len(messages)})

            await asyncio.sleep(0.05)

    log.info("vod_chat_fetched", vod_id=vod_id, pages=page + 1,
             total_messages=len(messages))
    return sorted(messages, key=lambda m: m["offset"])


_vader = SentimentIntensityAnalyzer()


async def _load_profile(user_id: str, channel: str):
    """The requesting user's learned profile for this channel — the same
    threshold/spike calibration the live engine uses. None on any failure so a
    VOD scan can never break on profile I/O."""
    try:
        from src.profiles.manager import get_profile_manager
        pm = get_profile_manager(user_id)
        return await pm.load(channel)
    except Exception:
        return None


# Ceiling on the threshold a VOD scan may inherit, and the minimum number of
# moments a scan should return when the VOD has any scoreable chat at all.
_VOD_MAX_BASE      = 65.0
_MIN_VOD_MOMENTS   = 3
# Percentile gate: a moment must be in the top _VOD_PCTL of THIS VOD's own
# score distribution. Self-normalising — it yields the same handful of
# genuinely-exceptional moments on a 200-viewer stream and on xQc, and it
# cannot be mis-anchored the way the absolute bar was (that bar was derived
# from a theoretical 72-point ceiling real scans never approach; measured peak
# on a 28,886-message VOD was 37.8). Applied as a FLOOR alongside the absolute
# threshold: a moment must clear the percentile, and the absolute bar only
# applies when it is the stricter of the two.
_VOD_PCTL          = 0.97
# Below this many scored seconds the distribution is too thin for a percentile
# to mean anything, so the absolute threshold is used alone.
_VOD_PCTL_MIN_N    = 120


def _percentile(values: list[float], pctl: float) -> float:
    """Value at `pctl` (0-1) of `values`, nearest-rank. Empty list -> 0.0."""
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round(pctl * (len(ordered) - 1)))))
    return ordered[idx]


# AUDIO_SPIKE's weight in the live engine (engine.py base_weights). Mirrored
# rather than imported because the live table is built inside evaluate() with
# per-profile multipliers applied; a test asserts the two stay equal.
VOD_AUDIO_WEIGHT = 22

# Fraction of the live threshold a scan demands, by how much of the pool it can
# actually score. See _threshold_scale for the derivation.
_CHAT_ONLY_SCALE = 0.62
_AUDIO_SCALE     = 0.87


def _threshold_scale(with_audio: bool) -> float:
    """How much of the live threshold a VOD scan should demand.

    The live bar is calibrated against the full 110-point pool. A scan that
    scores a smaller pool has to lower the bar by the same proportion or it can
    never trigger — the anchor, unchanged since the original design, is
    scale = 0.50 x (this scan's ceiling / 57.6), where the ceiling is the pool
    times the multi-signal bonus.

      chat only   : (38+5+5+10) x 1.25 = 72.5  -> 0.50 x 72.5/57.6  = 0.63
      with audio  : (58+22)     x 1.25 = 100.0 -> 0.50 x 100.0/57.6 = 0.87

    RAISING THE BAR ALONGSIDE THE POOL IS THE POINT, not a side effect. Audio
    lifts every loud moment's score; if the bar stayed at 0.63 the scan would
    simply trigger on everything and the extra signal would buy nothing but
    noise. Moving both together means audio changes WHICH moments win, not how
    many. And a scan can still not come back empty: the percentile floor
    (_VOD_PCTL) is applied as min(absolute, percentile), so it can only ever add
    candidates back.

    Both values are the tuned constants, not the formula's raw output. The
    chat-only scale stays at exactly the 0.62 that shipped and was calibrated
    against real scans; recomputing it would land on 0.629 and quietly raise the
    bar on every chat-only scan, which is the wrong direction and not a change
    anyone asked for. test_vod_audio.py checks both against the anchor.
    """
    return _AUDIO_SCALE if with_audio else _CHAT_ONLY_SCALE


def _vod_threshold(profile, rules, with_audio: bool = False) -> tuple[float, float]:
    """(score threshold, spike multiplier) for a VOD scan.

    Uses the channel's LEARNED values when a profile exists — the user's
    approve/reject history moves profile.trigger_threshold (e.g. a heavily-
    rejected channel sits at 80), and calibration derives an adaptive spike
    multiplier from the channel's own variance. The preset is only the
    cold-start fallback. The ×0.62 scale maps the full-signal threshold
    (chat=57 + audio=24 + viewer=15 + silence=14 ≈ 110 ceiling) onto VOD's
    chat-only ceiling (~71 with the ×1.25 multi-signal bonus). History: the
    original design was chat=48/bonus 1.2 → ceiling 57.6 at scale 0.50; each
    reweighting re-anchors to that equivalence so VOD sensitivity never
    silently drifts: scale = 0.50 × (new chat ceiling / 57.6). July 2026
    volume rebalance: chat pool 40 → 57, bonus 1.2 → 1.25, so
    0.50 × (57 × 1.25) / 57.6 ≈ 0.62."""
    base = profile.trigger_threshold if profile is not None else rules.trigger_threshold
    # Cap the inherited base. profile.trigger_threshold climbs to 80 on a
    # heavily-rejected channel, which is correct for the LIVE gate ("should I
    # clip right now?") but wrong for a VOD scan ("show me this stream's best
    # moments") — at 80 the VOD bar lands at 49.6 against real peak scores that
    # top out near 38, so the scanner returns nothing on exactly the channels
    # users care about. Measured 2026-07-28: 28,886-message VOD, peak 37.8,
    # bar 49.6, zero moments.
    base = min(base, _VOD_MAX_BASE)
    spike_mult = (
        profile.velocity_spike_multiplier
        if profile is not None and profile.velocity_samples >= 30
        else rules.velocity_multiplier
    )
    return base * _threshold_scale(with_audio), spike_mult


# How many moments a scan may keep. Raised 2026-08 from 3/hour (max 12) after a
# side-by-side run: the live bot on the same stream produced several times more
# clips than a scan of its VOD, and this cap — not the score bar and not the
# cooldown — was doing almost all of that cutting. On a 3-hour VOD the 90s
# cooldown already allows up to 120 moments and the old cap kept 9, so the
# ranking step was discarding ~90% of qualifying moments before the user ever
# saw them. The live path has no equivalent cap at all; it is bounded by the
# cooldown and by the plan's pending-clip queue.
#
# The cap is kept (a VOD scan is a search, so ranking still matters and an
# unbounded scan of an 8-hour stream would bury the good moments), just set
# where it stops being the binding constraint. VOD is Pro-only, and Pro's
# review queue holds 200, so even a long scan at this rate fits comfortably.
_VOD_MOMENTS_PER_HOUR = 12
_VOD_MOMENTS_MAX      = 60


def _moment_cap(duration_secs: float) -> int:
    """Ceiling on kept moments for a VOD of this length.

    One definition, used by both the mid-scan percentile top-up and the final
    trim. It used to be written out twice with the same magic numbers, which is
    one edit away from the top-up and the trim disagreeing about how many
    moments are allowed.
    """
    per_hour = (duration_secs / 3600.0) * _VOD_MOMENTS_PER_HOUR
    return int(min(_VOD_MOMENTS_MAX, max(_MIN_VOD_MOMENTS, per_hour)))


def _top_moments(moments: list[dict], duration_secs: float) -> list[dict]:
    """Keep the best moments of a scan: rank by score, cap by duration, and
    return in chronological order. Emitting every above-threshold run buries the
    good moments under mediocre ones — but the cap has to sit well above what a
    normal stream produces, or it becomes the thing deciding how many clips a
    user gets rather than the scoring does."""
    cap = _moment_cap(duration_secs)
    if len(moments) <= cap:
        return moments
    best = sorted(moments, key=lambda m: m["score"], reverse=True)[:cap]
    return sorted(best, key=lambda m: m["offset_seconds"])


def _score_window(
    window: list[dict],
    lt_count: int,
    lt_secs: float,
    window_secs: float,
    clip_it_senders: int,
    rules,
    acceleration: float = 1.0,
    spike_multiplier: float | None = None,
    audio_score: float | None = None,
) -> tuple[float, dict]:
    """
    Score a sliding window of chat messages relative to a long-term baseline,
    using the exact same chat-signal formula as the live trigger engine
    (src/trigger/scoring.py): emote-weighted velocity, unique-sender diversity,
    emote homogeneity (crowdspeak), keyword density, and sentiment — including
    the v2 velocity boosts (chat acceleration + message-length collapse) so this
    path stays in lockstep with the live engine. `acceleration` is the recent-vs-
    older-half rate ratio for this window (mirrors ChatMetrics.velocity_acceleration);
    avg message length is derived from the window here.

    `window` is a list of {"text", "author"} dicts. Audio / viewer / silence
    signals don't exist for VOD replay, so only the chat signals contribute and
    the caller scales the threshold to compensate for the missing headroom.
    Returns (score 0-100, breakdown dict).
    """
    texts = [m["text"] for m in window]
    msg_count = len(texts)

    cur_vel = msg_count / max(window_secs, 1.0)
    lt_vel  = lt_count / max(lt_secs, 1.0)
    spike   = cur_vel / max(lt_vel, 0.01)

    weighted_vel   = sum(emote_weight(t) for t in texts) / max(window_secs, 1.0)
    unique_senders = len({m["author"] for m in window if m["author"]})

    # Message-length collapse: short, frantic bursts during real hype. Mirrors
    # ChatMetrics.avg_message_length (None when empty → no length boost).
    avg_len = (sum(len(t) for t in texts) / len(texts)) if texts else None

    vel_score = scoring.velocity_score(
        spike, spike_multiplier if spike_multiplier is not None else rules.velocity_multiplier,
        cur_vel, weighted_vel, unique_senders,
        acceleration=acceleration,
        avg_message_length=avg_len)
    homo_score = scoring.emote_homogeneity_score(emote_homogeneity_of(texts))

    # Folded, then matched exactly the way ChatMetrics.ingest does it. This
    # used to be an inline .lower() plus a set intersection, which silently
    # could not match Japanese or Chinese (one token per sentence) and did not
    # fold accents — so scanning a Spanish or Japanese VOD scored lower than
    # the live engine did on the same stream.
    _folded      = [fold(t) for t in texts]
    kw_hits      = sum(1 for f in _folded
                       if keyword_hit(f, set(_re.findall(r"\w+", f)),
                                      HIGH_ENERGY_KEYWORDS))
    trigger_hits = sum(1 for f in _folded if CLIP_TRIGGER_PHRASES.search(f))
    kw_score     = scoring.keyword_score(kw_hits, msg_count, trigger_hits)

    if texts:
        recent    = texts[-20:]
        compounds = [abs(_vader.polarity_scores(t)["compound"]) for t in recent]
        sent_score = scoring.sentiment_score(sum(compounds) / len(compounds))
    else:
        sent_score = 0.0

    W = scoring.CHAT_WEIGHTS
    raw = (
        vel_score  * W["CHAT_VELOCITY"] +
        kw_score   * W["KEYWORD"] +
        sent_score * W["SENTIMENT"] +
        homo_score * W["EMOTE_HOMOGENEITY"]
    )
    # Audio joins the multi-signal count as well as the sum: a loud reaction
    # with moderate chat is exactly the case this whole pass exists to catch,
    # and leaving it out of `active` would deny it the bonus that a chat-only
    # moment of the same strength receives.
    if audio_score is not None:
        raw += audio_score * VOD_AUDIO_WEIGHT
    contributors = [vel_score, kw_score, sent_score, homo_score]
    if audio_score is not None:
        contributors.append(audio_score)
    active = sum(1 for v in contributors if v > 0.5)
    if active >= scoring.MULTI_SIGNAL_MIN_ACTIVE:
        raw *= scoring.MULTI_SIGNAL_BONUS
    score = min(raw, 100)

    # Clip-it community trip-wire — same as live: enough unique users explicitly
    # asking for a clip forces the score to the floor.
    if clip_it_senders >= scoring.CLIP_IT_MIN_SENDERS:
        score = max(score, scoring.CLIP_IT_FLOOR)

    breakdown = {
        "CHAT_VELOCITY":     round(vel_score, 3),
        "KEYWORD":           round(kw_score, 3),
        "SENTIMENT":         round(sent_score, 3),
        "EMOTE_HOMOGENEITY": round(homo_score, 3),
    }
    if audio_score is not None:
        breakdown["AUDIO_SPIKE"] = round(audio_score, 3)
    return score, breakdown


_CLIP_SLUG = _re.compile(r"^[A-Za-z0-9_-]{1,120}$")


def _as_highlight(moment: dict, vc: dict, vod_id: str) -> None:
    """A moment viewers already clipped IS that Twitch clip (2026-12-08: "make
    sure the VOD scanner is up to date ... including the highlight clips").

    Until now it stayed a VOD timestamp: no clip id, so no Download, no Edit,
    no Post, while every live Highlight has all three. With the clip's id it
    is fetchable like any Twitch clip (src/clips/fetch.py, on demand), plays
    the clip itself, and is a Highlight like the live ones: `suggested`, which
    also keeps a reject from teaching the channel's detector about a moment
    the formula never picked (api._excluded_from_learning). The VOD link
    stays on the moment as `vod_url`."""
    slug = str(vc.get("id") or "")
    if not _CLIP_SLUG.match(slug):
        return
    moment["vod_url"] = moment.get("twitch_url", "")
    moment["twitch_clip_id"] = slug
    moment["twitch_url"] = vc.get("url") or f"https://clips.twitch.tv/{slug}"
    moment["embed_url"] = vc.get("embed_url") or f"https://clips.twitch.tv/embed?clip={slug}"
    if vc.get("thumbnail_url"):
        moment["thumbnail_url"] = vc["thumbnail_url"]
    moment["duration_seconds"] = float(vc.get("duration") or 30.0)
    moment["suggested"] = True
    moment["suggested_views"] = int(vc.get("view_count") or 0)


def _as_kick_highlight(moment: dict, vc: dict) -> None:
    """A Kick VOD moment viewers clipped IS that Kick clip: a Kick Highlight
    exactly like the live ones (kick_clip_id + kick_video_url), fetched on
    demand and then played, downloaded, edited and posted like any clip."""
    from src.ingestion.platform import kick
    cid, video = str(vc.get("id") or ""), str(vc.get("video_url") or "")
    if not kick.CLIP_ID_RE.match(cid) or not kick.clip_video_ok(video):
        return
    moment["kick_clip_id"] = cid
    moment["kick_video_url"] = video
    if vc.get("thumbnail_url"):
        moment["thumbnail_url"] = vc["thumbnail_url"]
    moment["duration_seconds"] = float(vc.get("duration") or 30.0)
    moment["suggested"] = True
    moment["suggested_views"] = int(vc.get("view_count") or 0)


# ── A REAL CLIP FOR EVERY MOMENT (owner, 2026-12-18) ─────────────────────────
# "I want it to send an actual clip not just send the part of the stream it
# came from", and of the Highlights: "some are literally 5 seconds long with
# no context those have to be better and more accurate". So each moment gets
# a window here, and the scan cuts that window out of the VOD as an MP4
# (src/clips/fetch.py, `vod_cut`) before the moment reaches the queue.
#
# THE WINDOW OF A DETECTED MOMENT mirrors a live clip (30 s before the
# trigger, 10 s after): from CLIP_PRE_S before the chat first crossed the bar
# (what made chat react happened just before it did) to CLIP_POST_S after the
# excitement settled, 30 to 60 s long.
CLIP_PRE_S  = 25.0
CLIP_POST_S = 8.0
CLIP_MIN_S  = 30.0
CLIP_MAX_S  = 60.0
# A viewer's clip this long already has its context: a person framed it, so
# it is kept as that clip (fetched as a file). Shorter ones are cut again from
# the VOD with context around them.
HL_OWN_CLIP_S = 25.0
HL_LEAD_S     = 15.0
HL_TAIL_S     = 8.0
# WHICH VIEWER CLIPS ARE HIGHLIGHTS. A lone clip with a couple of views and no
# reaction in chat is somebody trying the clip button, and it used to score
# 55 or more by existing. Clips within HL_CLUSTER_S of each other are one
# moment (several people clipping the same play is the strongest sign there
# is); a moment is kept when several people clipped it, when chat reacted
# there, or when its clip drew a real share of this VOD's views.
HL_CLUSTER_S   = 45.0
HL_MIN_VIEWS   = 3
HL_MIN_SHARE   = 0.15
HL_CHAT_LOOK_S = 20.0


def _fit_window(start: float, end: float, vod_len: float) -> tuple[float, float]:
    """(start, duration), CLIP_MIN_S to CLIP_MAX_S long, inside the VOD."""
    if end - start < CLIP_MIN_S:
        end = start + CLIP_MIN_S
    if end - start > CLIP_MAX_S:
        start = end - CLIP_MAX_S
    if start < 0.0:
        start, end = 0.0, min(max(end, CLIP_MIN_S), CLIP_MAX_S)
    if vod_len > 0 and end > vod_len:
        end = vod_len
        start = max(0.0, min(start, end - CLIP_MIN_S))
    return round(start, 1), round(max(0.0, end - start), 1)


def _detected_window(trigger: float, peak: float, settled: float,
                     vod_len: float, lag: float = 2.0) -> tuple[float, float]:
    """The clip for a moment the formula found. `trigger` and `peak` are chat
    seconds (chat trails the picture by `lag`); `settled` is a picture second.
    A long run is held to the peak with 40 s of lead-up rather than to its
    start, so the clip never cuts off the moment it exists for."""
    start = trigger - lag - CLIP_PRE_S
    end = max(peak - lag, settled) + CLIP_POST_S
    if end - start > CLIP_MAX_S:
        start = max(start, (peak - lag) - 40.0)
        end = min(end, start + CLIP_MAX_S)
    return _fit_window(start, end, vod_len)


def _highlight_window(offset: float, dur: float, vod_len: float) -> tuple[float, float]:
    """The clip for a short viewer clip, cut again from the VOD with context.
    Twitch documents a clip's offset as its start and has been seen giving
    the moment the button was pressed (its end); `offset` here reads it as
    the end (get_clips_for_vod), so the stretch [offset, offset + 2 x dur]
    holds the clip either way, with lead-up before and a beat after."""
    end = offset + 2.0 * dur + HL_TAIL_S
    return _fit_window(offset - HL_LEAD_S, end, vod_len)


def _viewer_clip_groups(clips: list[dict]) -> list[dict]:
    """Viewer clips within HL_CLUSTER_S of each other, as one moment each:
    {"rep": the most-viewed (earliest on a tie), "n": clips, "views": total}."""
    out: list[dict] = []
    for c in sorted(clips, key=lambda c: float(c.get("offset") or 0.0)):
        off = float(c.get("offset") or 0.0)
        if out and off - out[-1]["last"] <= HL_CLUSTER_S:
            g = out[-1]
            g["n"] += 1
            g["views"] += int(c.get("view_count") or 0)
            g["last"] = off
            if int(c.get("view_count") or 0) > int(g["rep"].get("view_count") or 0):
                g["rep"] = c
        else:
            out.append({"rep": c, "n": 1, "views": int(c.get("view_count") or 0), "last": off})
    for g in out:
        g.pop("last", None)
    return out


def _chat_near(score_timeline: dict, offset: float, dur: float) -> float:
    """The best chat score around a viewer clip (either reading of its offset)."""
    lo = int(offset - HL_CHAT_LOOK_S)
    hi = int(offset + 2.0 * dur + HL_CHAT_LOOK_S)
    return max((score_timeline.get(t, 0.0) for t in range(lo, hi + 1)), default=0.0)


def _highlight_kept(group: dict, top_views: int, chat: float, bar: float) -> bool:
    if group["n"] >= 2 or chat >= bar:
        return True
    views = int(group["views"])
    return views >= HL_MIN_VIEWS and views / max(1, top_views) >= HL_MIN_SHARE


def _highlight_score(group: dict, top_views: int, chat: float, bar: float) -> float:
    """50-100: views on this VOD's own scale (logarithmic, so the second-best
    clip is not scored as nothing), plus corroboration by more viewers and by
    chat."""
    import math
    share = math.log1p(max(0, int(group["views"]))) / math.log1p(max(1, top_views))
    score = 50.0 + 30.0 * min(1.0, share)
    score += 8.0 if group["n"] >= 2 else 0.0
    score += 12.0 if chat >= bar else 0.0
    return round(min(100.0, score), 1)


def _mark_highlight(moment: dict, vc: dict) -> None:
    """A Highlight, whatever its video ends up being."""
    moment["suggested"] = True
    moment["suggested_views"] = int(vc.get("view_count") or 0)


async def _make_clip(moment: dict) -> bool:
    """Turn a moment into a clip: its video on our disk (cut from the VOD, or
    the viewer's clip fetched), and its picture a frame of that video at the
    moment. False, leaving the moment as it was, when that cannot be done;
    a moment with a `vod_cut` stays fetchable, so opening it tries again."""
    from src.clips import fetch as clip_fetch
    from src.clips import thumbs as clip_thumbs
    try:
        if not clip_fetch.fetchable(moment):
            return False
        await clip_fetch.fetch_clip(moment)
    except (clip_fetch.FetchDisabled, clip_fetch.FetchFailed):
        return False
    except Exception as exc:
        log.warning("vod_clip_failed", clip_id=moment.get("id"), error=str(exc))
        return False
    # It plays as the file from here on, and its picture is its own frame,
    # never the whole stream's thumbnail. The VOD link stays, as `vod_url`.
    moment["vod_url"] = moment.get("vod_url") or moment.get("twitch_url") or ""
    moment["thumbnail_url"] = ""
    if moment.get("vod_cut"):
        moment["embed_url"] = ""
        moment["duration_seconds"] = float(moment["vod_cut"]["duration"])
    try:
        await clip_thumbs.ensure(moment["id"], float(moment.get("thumb_at") or
                                                     float(moment.get("duration_seconds") or 0) / 2))
    except Exception:
        pass                    # the card asks for it again on first view
    return True


async def run_vod_analysis(
    vod_id: str,
    channel: str,
    preset: str,
    user_id: str,
    on_progress,
    on_moment,
    on_done,
    on_error,
    platform: str = "twitch",
) -> None:
    """
    Full VOD analysis pipeline.
    Calls async callbacks as it progresses; safe to cancel.

    `platform="kick"` (2026-12-08): `vod_id` is the video's uuid and `channel`
    its slug (src/vod/kick_vod.py). Same scoring, same ranking and the same
    Highlights; the details, the chat, the viewer clips and the links come
    from Kick, and there is no audio pass. Its moments are cut from the VOD's
    video like Twitch's (by `video_uuid`, through streamlink's Kick plugin)
    since 2026-12-18.
    """
    kick = platform == "kick"
    try:
        if kick:
            from src.vod import kick_vod
            info = await kick_vod.fetch_kick_vod_info(channel, vod_id)
            if not info:
                await on_error("Couldn't find that VOD on Kick. Check the link; the VOD "
                               "may have been deleted or be too old for Kick to list.")
                return
        else:
            token = await _get_app_token()
            info  = await fetch_vod_info(vod_id, token)
            if not info:
                await on_error(f"VOD {vod_id} not found or is private")
                return

        chan      = channel or info["channel"]
        duration  = info["duration"] or 0.0
        # What a cut of this VOD is asked for by (fetch.vod_page): Twitch's
        # numeric id, or the uuid in Kick's video list. Empty: nothing to cut.
        cut_id    = str(info.get("video_uuid") or "") if kick else vod_id
        # Kick's newer VOD API is asked by channel too (fetch.vod_playlist).
        cut_extra = {"channel_id": str(info.get("channel_id") or "")} if kick else {}
        thumb     = info["thumbnail_url"]
        game      = info["game"]
        vod_title = info["title"]

        await on_progress(0.0, {
            "vod_title": vod_title, "channel": chan,
            "duration": duration, "game": game, "thumbnail_url": thumb,
        })

        await on_progress(5.0, {"phase": "fetch", "messages": 0})
        chat_report: dict = {}
        if kick:
            try:
                messages = await kick_vod.fetch_kick_vod_chat(
                    info["channel_id"], info["start"], duration, on_progress=on_progress,
                    report=chat_report)
            except kick_vod.KickRefused as exc:
                await on_error(str(exc))
                return
        else:
            messages = await fetch_vod_chat(vod_id, duration=duration,
                                            on_progress=on_progress, report=chat_report)
        if not messages:
            await on_error(
                f"No chat messages found for VOD {vod_id}. "
                "The VOD may be subscriber-only, deleted, or too old."
            )
            return
        # What the scan could not read, said on the scan itself (2026-12-21):
        # a scan of part of the chat finds different moments from a scan of
        # all of it, and the user should know which one they got.
        note = chat_note(chat_report, duration, kick)
        if note:
            log.warning("vod_chat_incomplete", vod_id=vod_id, platform=platform, **chat_report)
            await on_progress(50.0, {"phase": "fetch", "messages": len(messages), "chat_note": note})

        rules = get_rules(chan, preset)
        # Score with the channel's LEARNED calibration (same as live): the
        # user's approve/reject history sets the threshold, and the profile's
        # variance sets the spike multiplier. Preset values are cold-start only.
        profile = await _load_profile(user_id, chan)

        # ── audio pass ────────────────────────────────────────────────────────
        # The heaviest non-chat signal the live engine has, and the reason a scan
        # used to miss moments where the streamer reacted loudly over calm chat.
        # Decoding is the slow part of a scan (minutes, not seconds), so it runs
        # before scoring and reports progress of its own. Off by default: it is a
        # real change in what a scan costs on a small box, so it is switched on
        # deliberately rather than inherited.
        audio_scores: dict[int, float] = {}
        if settings.vod_audio_enabled and not kick:
            from src.vod import vod_audio
            await on_progress(12.0, {"phase": "audio", "audio_seconds": 0})

            def _audio_tick(secs: int) -> None:
                # Fire-and-forget: on_progress is async and this is called from
                # the decode loop, which must not await the websocket.
                pct = 12.0 + min(28.0, (secs / max(duration, 1.0)) * 28.0)
                asyncio.create_task(
                    on_progress(pct, {"phase": "audio", "audio_seconds": secs}))

            # Rebuilt from vod_id, which is the only identifier this function
            # receives — the caller parses the user's input down to the numeric
            # id before dispatching, so the original URL never arrives here.
            # This line referenced a bare `vod_url` that was never a parameter
            # and never assigned, so every scan raised NameError the moment the
            # audio pass was switched on.
            # info["url"] rather than a second f-string: fetch_vod_info already
            # builds the canonical VOD URL, and duplicating that construction
            # here is how the two drift apart. The original line referenced a
            # bare `vod_url` that was never a parameter and never assigned, so
            # every scan raised NameError once the audio pass was switched on.
            db_timeline = await vod_audio.extract_db_timeline(
                info["url"], on_progress=_audio_tick)
            audio_scores = vod_audio.score_timeline(db_timeline)
            log.info("vod_audio_ready", vod_id=vod_id,
                     seconds=len(audio_scores),
                     covered=round(len(audio_scores) / max(duration, 1.0), 2))

        # Only claim the audio pool if audio actually arrived. A failed decode
        # must leave the bar exactly where a chat-only scan expects it, or a
        # missing binary would quietly halve the moments a user gets.
        with_audio = bool(audio_scores)
        threshold, spike_mult = _vod_threshold(profile, rules, with_audio=with_audio)
        # A re-scan is judged as the first scan was (see PIN_TTL_S).
        pin = load_pin(user_id, platform, vod_id)
        pinned = bool(pin and pin.get("with_audio") == with_audio
                      and isinstance(pin.get("threshold"), (int, float)))
        if pinned:
            threshold, spike_mult = float(pin["threshold"]), float(pin["spike_mult"])
        else:
            pin = {"with_audio": with_audio, "threshold": round(threshold, 4),
                   "spike_mult": round(spike_mult, 4)}

        WINDOW    = 15.0    # scoring window in seconds
        LT_WIN    = 300.0   # long-term baseline window
        COOLDOWN  = 90.0    # min gap between moments (was 60s — raised to reduce
                            # back-to-back clips from the same extended highlight)
        STEP      = 1.0     # evaluation granularity
        CLIP_IT_W = 10.0    # clip-it trip-wire window (matches live _CLIP_IT_WINDOW)
        CHAT_LAG  = 2.0     # chat trails the on-screen event by ~2s (live lag correction)

        total_msgs = len(messages)
        duration   = max(duration, messages[-1]["offset"] + 30)
        from src.clips import fetch as _clip_fetch
        cutting    = _clip_fetch.enabled()
        score_span = 35.0 if cutting else 50.0

        log.info("vod_analysis_scanning", vod_id=vod_id, messages=total_msgs,
                 duration_s=int(duration), threshold=round(threshold, 1),
                 spike_multiplier=round(spike_mult, 2),
                 calibration="pinned" if pinned else ("profile" if profile is not None else "preset"))

        # Index messages into 1-second buckets for O(1) lookup. Each entry keeps the
        # author so weighted velocity, unique-sender diversity and the clip-it
        # trip-wire can be computed exactly like the live path.
        msg_by_sec: dict[int, list[dict]] = defaultdict(list)
        for m in messages:
            msg_by_sec[int(m["offset"])].append(m)

        recent_deq:  deque = deque()   # (offset, msg) within WINDOW
        lt_deq:      deque = deque()   # (offset, msg) within LT_WIN
        clip_it_deq: deque = deque()   # (offset, author) of clip-it requests within CLIP_IT_W

        last_moment_offset = -9999.0
        moments: list[dict] = []
        last_pct     = -1.0
        peak_score   = 0.0   # track for diagnostics
        offset       = 0.0
        score_timeline: dict[int, float] = {}   # second → score for end-offset detection
        bd_timeline: dict[int, dict]     = {}   # second → signal breakdown (ranked fallback)
        trigger_offsets: dict[str, int]  = {}   # moment_id → raw trigger offset (pre CHAT_LAG)
        run_starts: dict[str, int]       = {}   # moment_id → when chat first crossed the bar

        # Run-tracking: a "moment" is one contiguous stretch where score stays at
        # or above threshold, emitted once at the stretch's peak. Without this a
        # long sustained-hype segment fires a near-identical clip every COOLDOWN
        # seconds (e.g. a 15-min run → 15 dupes with the same VOD thumbnail).
        in_run         = False
        run_peak_score = 0.0
        run_peak_off   = 0.0
        run_start_off  = 0.0
        run_peak_bd: dict = {}

        async def _emit_moment(peak_off: float, peak_sc: float, breakdown: dict,
                               below_bar: bool = False, start_off: float | None = None) -> None:
            # Collects a candidate moment. Emission to the user happens AFTER the
            # scan, once _top_moments has ranked candidates and kept the best —
            # otherwise mediocre above-threshold runs reach the queue before we
            # know whether better ones exist later in the VOD.
            # Chat lag correction: chat trails the on-screen event, so seek the
            # VOD link a couple seconds earlier than the chat spike.
            link_offset = max(0.0, peak_off - CHAT_LAG)
            ts = _fmt_offset(link_offset)
            sig_list = [{"type": k, "value": v} for k, v in breakdown.items()]
            mid = moment_id(user_id, platform, vod_id, link_offset)
            while mid in trigger_offsets:            # two in one second: never one id
                mid = str(uuid.uuid4())
            # Where the moment plays. A Kick VOD has no embeddable player and
            # no address for a point in it that has been checked, so the
            # moment links the VOD page and says the time.
            links = ({"twitch_url": "", "embed_url": "", "platform": "kick",
                      "platform_url": info["url"], "vod_url": info["url"]}
                     if kick else
                     {"twitch_url": f"https://www.twitch.tv/videos/{vod_id}?t={ts}",
                      "embed_url": f"https://player.twitch.tv/?video={vod_id}&t={ts}",
                      "platform": "twitch"})
            moment = {
                "id":              mid,
                "offset_seconds":  link_offset,
                "timestamp":       ts,
                "score":           round(peak_sc, 1),
                "trigger_score":   round(peak_sc, 1),   # 0-100, same scale as live clips
                "trigger_signals": sig_list,
                "clip_title":      f"{chan} — {ts}",
                "stream_title":    vod_title,
                "virality_score":  round(peak_sc * 0.7, 1),
                **links,
                "thumbnail_url":   thumb,
                "channel":         chan,
                "game":            game,
                "vod_id":          vod_id,
                "vod_title":       vod_title,
                "status":          "pending",
                "created_at":      time.time(),
                "user_id":         user_id,
                "is_vod_moment":   True,
                # True when surfaced by the ranked fallback rather than by
                # clearing the bar — the card's score badge shows the number,
                # this flags it for later analysis.
                "below_threshold": below_bar,
            }
            trigger_offsets[mid] = int(peak_off)  # stored separately, never in the clip dict
            run_starts[mid] = int(peak_off if start_off is None else start_off)
            moments.append(moment)

        while offset <= duration:
            sec = int(offset)
            for msg in msg_by_sec.get(sec, []):
                recent_deq.append((offset, msg))
                lt_deq.append((offset, msg))
                if msg["author"] and CLIP_TRIGGER_PHRASES.search(fold(msg["text"])):
                    clip_it_deq.append((offset, msg["author"]))

            # Prune sliding windows
            while recent_deq and recent_deq[0][0] < offset - WINDOW:
                recent_deq.popleft()
            while lt_deq and lt_deq[0][0] < offset - LT_WIN:
                lt_deq.popleft()
            while clip_it_deq and clip_it_deq[0][0] < offset - CLIP_IT_W:
                clip_it_deq.popleft()

            # Score every eligible second regardless of cooldown so score_timeline
            # is fully populated — the post-scan end-offset pass needs scores for
            # the seconds immediately after each trigger (which are in cooldown).
            score = None
            if (offset >= WINDOW
                    and len(recent_deq) >= 3
                    and len(lt_deq) >= 10):
                window = [m for _, m in recent_deq]
                clip_it_senders = len({a for _, a in clip_it_deq})
                # Use actual elapsed time so baseline isn't artificially low
                # during the first 300 seconds.
                lt_actual = min(offset, LT_WIN)
                # Chat acceleration: recent-half vs older-half message rate within
                # the window. Mirrors ChatMetrics.velocity_acceleration (neutral
                # 1.0 on thin data) so VOD and live apply the identical v2 boost.
                half  = WINDOW / 2.0
                offs  = [o for o, _ in recent_deq]
                if len(offs) >= 6:
                    mid      = offset - half
                    recent_n = sum(1 for o in offs if o >= mid)
                    older_n  = len(offs) - recent_n
                    accel    = (recent_n / half) / max(older_n / half, 1e-6) if older_n > 0 else 1.0
                else:
                    accel = 1.0
                # Peak over the window, not the mean: a scream is a transient,
                # and averaging it across 15s of ordinary talking erases exactly
                # the thing being measured. Mirrors the live engine, which reads
                # a rolling peak rather than an average level.
                win_audio = None
                if with_audio:
                    lo = int(offset - WINDOW)
                    win_audio = max(
                        (audio_scores.get(t, 0.0) for t in range(lo, int(offset) + 1)),
                        default=0.0)
                score, breakdown = _score_window(
                    window, len(lt_deq), lt_actual, WINDOW, clip_it_senders, rules,
                    acceleration=accel, spike_multiplier=spike_mult,
                    audio_score=win_audio)

                if score > peak_score:
                    peak_score = score

                score_timeline[sec] = score
                bd_timeline[sec]    = breakdown

            # One moment per contiguous above-threshold run, anchored at its peak.
            # While the run holds, only track the peak; emit a single clip when the
            # run ends (score drops below threshold, or chat goes quiet so this
            # second is unscored). The COOLDOWN floor still separates back-to-back
            # runs so a brief dip-and-recover can't double-clip the same moment.
            if score is not None and score >= threshold:
                if not in_run:
                    in_run = True
                    run_peak_score = -1.0
                    run_start_off = offset
                if score > run_peak_score:
                    run_peak_score = score
                    run_peak_off   = offset
                    run_peak_bd    = breakdown
            elif in_run:
                in_run = False
                if run_peak_off - last_moment_offset >= COOLDOWN:
                    last_moment_offset = run_peak_off
                    await _emit_moment(run_peak_off, run_peak_score, run_peak_bd,
                                       start_off=run_start_off)

            # Scoring occupies 50–100% of the progress bar, or 50-85% when the
            # clips are cut afterwards (the cut takes the rest).
            pct = 50.0 + (min(offset / duration, 1.0) * score_span) if duration > 0 else 100.0
            if pct - last_pct >= 3.0:
                last_pct = pct
                await on_progress(pct, {"phase": "score"})
                await asyncio.sleep(0)  # yield event loop

            offset += STEP

        # Flush a run still open at the final second (hype that ran to the end of
        # the VOD) so its peak isn't lost.
        if in_run and run_peak_off - last_moment_offset >= COOLDOWN:
            last_moment_offset = run_peak_off
            await _emit_moment(run_peak_off, run_peak_score, run_peak_bd,
                               start_off=run_start_off)

        # ── Viewer clips: crowd-sourced ground truth ─────────────────────
        # Clips real viewers made from THIS VOD are the strongest highlight
        # signal available — a human already decided the moment was worth
        # keeping, and view_count ranks them. Chat-only detection sees 58 of
        # the formula's 110 points, so this fills a gap inference cannot.
        # Merged as first-class moments, deduped against detected ones by
        # COOLDOWN. Fails soft: an API hiccup leaves the scan untouched.
        # This VOD's own bar (see the top-up below), worked out first: a
        # viewer clip with chat reacting above it is corroborated.
        if score_timeline:
            _all = list(score_timeline.values())
            pctl_bar = (_percentile(_all, _VOD_PCTL)
                        if len(_all) >= _VOD_PCTL_MIN_N else threshold)
        else:
            pctl_bar = threshold
        eff_bar = min(threshold, pctl_bar)

        viewer_clips: list[dict] = []
        # The first scan's viewer clips, on a re-scan (see PIN_TTL_S): views
        # and new clips keep arriving after a stream, and they would change
        # which moments are kept.
        pinned_clips = pin.get("viewer_clips") if pinned else None
        if isinstance(pinned_clips, list) and pinned_clips:
            viewer_clips = [dict(v) for v in pinned_clips if isinstance(v, dict)]
        # Read twice when the first read gives nothing (2026-12-21): both
        # readers answer [] on any failure, so one hiccup used to drop every
        # Highlight from that scan and not from the next.
        for attempt in range(0 if viewer_clips else 2):
            try:
                if kick:
                    viewer_clips = await kick_vod.kick_vod_clips(
                        chan, info["livestream_id"], info["start"], duration)
                else:
                    from src.output import twitch_clips as _tc
                    _bid = await _tc.resolve_broadcaster_id(chan)
                    if _bid:
                        viewer_clips = await _tc.get_clips_for_vod(
                            _bid, vod_id, started_at=info.get("created_at", ""))
            except Exception as exc:
                log.warning("vod_viewer_clips_skipped", vod_id=vod_id, error=str(exc))
            if viewer_clips or attempt:
                break
            await asyncio.sleep(2.0)
        # Pinned before anything is cut, so a scan cancelled while cutting
        # still pins what it was judged by.
        if not pinned or (viewer_clips and not pinned_clips):
            save_pin(user_id, platform, vod_id,
                     {**pin, "viewer_clips": [dict(v) for v in viewer_clips]})
        if viewer_clips:
            taken_v = [trigger_offsets[m["id"]] for m in moments]
            groups = _viewer_clip_groups(viewer_clips)
            top_views = max(g["views"] for g in groups) or 1
            merged = dropped = 0
            for g in sorted(groups, key=lambda g: -g["views"]):
                vc = g["rep"]
                off = vc["offset"]
                if any(abs(off - t) < COOLDOWN for t in taken_v):
                    continue
                chat = _chat_near(score_timeline, off, float(vc.get("duration") or 30.0))
                # A lone clip with a couple of views and nothing in chat is
                # not a highlight (2026-12-18: "those have to be better and
                # more accurate").
                if not _highlight_kept(g, top_views, chat, eff_bar):
                    dropped += 1
                    continue
                vscore = _highlight_score(g, top_views, chat, eff_bar)
                bd = dict(score_timeline and bd_timeline.get(int(off), {}) or {})
                bd["VIEWER_CLIPPED"] = round(g["views"] / top_views, 3)
                await _emit_moment(off + CHAT_LAG, vscore, bd)
                # The fallback title is USER-FACING and used to read "clipped
                # by viewers", which credited the audience for a moment the
                # scan surfaced. The product describes what it found, not who
                # else noticed; the viewer clip's own title is still preferred
                # when it has one.
                m = moments[-1]
                m["clip_title"] = vc["title"] or f"{chan} - high interest moment"
                m["viewer_clipped"] = True
                m["viewer_clip_views"] = vc["view_count"]
                m["viewer_clip_url"] = vc["url"]
                dur_vc = float(vc.get("duration") or 30.0)
                if kick and (dur_vc >= HL_OWN_CLIP_S or not cut_id):
                    _as_kick_highlight(m, vc)
                    m["thumb_at"] = round(dur_vc / 2, 1)
                elif not kick and dur_vc >= HL_OWN_CLIP_S:
                    # Long enough to carry its own context: the viewer's clip.
                    _as_highlight(m, vc, vod_id)
                    m["thumb_at"] = round(dur_vc / 2, 1)
                else:
                    # Too short to stand alone: cut again from the VOD with
                    # the lead-up and the beat after it.
                    _mark_highlight(m, vc)
                    start, length = _highlight_window(off, dur_vc, duration)
                    m["vod_cut"] = {"vod_id": cut_id, "start": start, "duration": length,
                                    **cut_extra}
                    m["thumb_at"] = round(min(length, max(0.0, off + dur_vc - start)), 1)
                taken_v.append(off)
                merged += 1
            log.info("vod_viewer_clips_merged", vod_id=vod_id,
                     available=len(viewer_clips), groups=len(groups),
                     merged=merged, dropped=dropped)

        # ── Percentile top-up ────────────────────────────────────────────
        # A VOD scan is a SEARCH ("show me this stream's best moments"), not a
        # live gate ("should I clip right now?"). The absolute bar is derived
        # from a theoretical ceiling real scans never approach, so on some
        # channels nothing could ever clear it. Re-select against THIS VOD's
        # own score distribution: anything in the top _VOD_PCTL is a candidate.
        # score_timeline already holds every scored second, so no rescan.
        # Effective bar = min(absolute, percentile): it can only ADD candidates,
        # and _top_moments still ranks and caps them, so a healthy scan keeps
        # exactly the moments it already had.
        cap = _moment_cap(duration)
        if score_timeline:
            if eff_bar < threshold:
                taken = [trigger_offsets[m["id"]] for m in moments]
                added = 0
                for sec, sc in sorted(score_timeline.items(), key=lambda kv: -kv[1]):
                    if len(moments) >= cap or sc < eff_bar:
                        break
                    if any(abs(sec - t) < COOLDOWN for t in taken):
                        continue
                    await _emit_moment(float(sec), sc, bd_timeline.get(sec, {}),
                                       below_bar=True)
                    taken.append(sec)
                    added += 1
                if added:
                    log.info("vod_percentile_topup", vod_id=vod_id, added=added,
                             abs_bar=round(threshold, 1), pctl_bar=round(pctl_bar, 1),
                             peak_score=round(peak_score, 1))

        # Rank & trim: keep only the VOD's best moments (~3/hour, max 12) so the
        # queue gets highlights, not the stream's entire pulse.
        found_total = len(moments)
        moments = _top_moments(moments, duration)
        if found_total > len(moments):
            log.info("vod_moments_trimmed", vod_id=vod_id,
                     found=found_total, kept=len(moments))

        # Post-scan: find when excitement dulled for each moment (score < 40 % of peak).
        # Uses the collected score_timeline so no extra API calls are needed.
        DECAY_FACTOR = 0.40
        MAX_LOOK_AHEAD = 60  # seconds
        for m in moments:
            trig_sec = trigger_offsets.get(m["id"], int(m["offset_seconds"]))
            peak_s   = m["score"]
            end_sec  = trig_sec  # default: excitement ends immediately at trigger
            for s in range(trig_sec, min(trig_sec + MAX_LOOK_AHEAD, int(duration) + 1)):
                if score_timeline.get(s, 0) >= peak_s * DECAY_FACTOR:
                    end_sec = s
                else:
                    break
            excitement_secs = max(1, end_sec - trig_sec)
            m["end_offset_seconds"]       = max(0.0, end_sec - CHAT_LAG)
            m["excitement_duration_seconds"] = excitement_secs
            m["end_timestamp"]            = _fmt_offset(m["end_offset_seconds"])

        # Each detected moment's clip: where to cut it from the VOD.
        # (Highlights got theirs above.) Kick too since 2026-12-18 ("make
        # the kick vod moments real clips too"), by its video's uuid.
        if cut_id:
            for m in moments:
                if m.get("suggested"):
                    continue
                trig = float(run_starts.get(m["id"], trigger_offsets.get(m["id"], 0)))
                peak = float(trigger_offsets.get(m["id"], trig))
                start, length = _detected_window(trig, peak,
                                                 float(m.get("end_offset_seconds") or 0.0),
                                                 duration, lag=CHAT_LAG)
                m["vod_cut"] = {"vod_id": cut_id, "start": start, "duration": length,
                                **cut_extra}
                m["thumb_at"] = round(min(length, max(0.0, peak - CHAT_LAG - start)), 1)

        # Emit only the survivors (chronological), now fully annotated, and
        # each as a clip: cut (or fetched) and given its own picture first,
        # then sent, so the queue receives clips rather than timestamps. One
        # at a time (fetch.py's slot), so a long scan's clips arrive one by
        # one; each is in the queue the moment its file is.
        clipped = 0
        from src.clips import files as _clip_files
        for i, m in enumerate(moments):
            if cutting:
                await on_progress(85.0 + 15.0 * i / max(1, len(moments)),
                                  {"phase": "cut", "cut_done": i, "cut_total": len(moments)})
                # A re-scan's moment whose clip is already cut: it is that clip.
                if _clip_files.exists(m["id"]) or await _make_clip(m):
                    clipped += 1
            await on_moment(m)
        if cutting:
            log.info("vod_clips_made", vod_id=vod_id, moments=len(moments), clipped=clipped)

        log.info("vod_analysis_complete", vod_id=vod_id, moments=len(moments),
                 found=found_total,
                 peak_score=round(peak_score, 1), threshold=round(threshold, 1),
                 total_messages=total_msgs)
        await on_done(moments)

    except asyncio.CancelledError:
        raise
    except Exception as exc:
        log.error("vod_analysis_error", vod_id=vod_id, error=str(exc))
        await on_error(str(exc))
