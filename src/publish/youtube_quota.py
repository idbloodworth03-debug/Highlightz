"""YouTube uploads per day, against YouTube's limit (owner, 2026-12-07: "add a
daily counter to track youtube uploads to the admin tab so I can make sure we
dont go over the 100").

THE LIMIT. Google's reply to the YouTube API Services form (2026-12-07):
"Video uploads (videos.insert) cost 1 unit per upload in a separate 100/day
bucket". The bucket is the whole app's, every connected channel together, and
YouTube's quotas reset at midnight Pacific time, so the day here is a Pacific
day, not the server's.

WHAT IS COUNTED.
  * an upload, when YouTube accepts the videos.insert request (it opens the
    upload session). That is the call the bucket charges, so a session whose
    bytes then fail to arrive still counts, the way it does for YouTube;
  * a refusal, when YouTube answers that the quota is used up. Those posts are
    retried every 15 minutes (poster.RETRY_AFTER_S), so one stuck post can
    show several refusals.

STORED in <storage>/youtube_uploads.json, a day per key, the last 35 kept.
Rare writes (at most a few hundred a day), each a whole small file moved into
place, so a crash never leaves it half written. Counting must never break a
post: every failure here is logged and swallowed.
"""
from __future__ import annotations

import json
import os
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import structlog

from config.settings import settings

log = structlog.get_logger()

DAILY_LIMIT = 100
KEEP_DAYS = 35
_TZ = ZoneInfo("America/Los_Angeles")
_INDEX = Path(settings.local_storage_path) / "youtube_uploads.json"


def day_key(now: float | None = None) -> str:
    """The Pacific date `now` falls on, e.g. "2026-12-07"."""
    return datetime.fromtimestamp(time.time() if now is None else now, _TZ).date().isoformat()


def resets_at(now: float | None = None) -> float:
    """The next midnight Pacific, as a Unix time."""
    t = datetime.fromtimestamp(time.time() if now is None else now, _TZ)
    nxt = (t + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return nxt.timestamp()


def _read() -> dict:
    try:
        d = json.loads(_INDEX.read_text())
        return d if isinstance(d, dict) else {}
    except FileNotFoundError:
        return {}
    except Exception as exc:
        log.warning("youtube_quota_read_failed", error=str(exc))
        return {}


def _write(days: dict) -> None:
    _INDEX.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(_INDEX.parent), prefix=".youtube_uploads.")
    with os.fdopen(fd, "w") as f:
        json.dump(days, f)
    os.replace(tmp, _INDEX)


def record(kind: str, now: float | None = None) -> None:
    """Count one `upload` or one `refused` on today's Pacific date."""
    if kind not in ("upload", "refused"):
        return
    try:
        days = _read()
        key = day_key(now)
        row = days.get(key) if isinstance(days.get(key), dict) else {}
        row = {"uploads": int(row.get("uploads", 0)), "refused": int(row.get("refused", 0))}
        row["uploads" if kind == "upload" else "refused"] += 1
        days[key] = row
        for old in sorted(days)[:-KEEP_DAYS]:
            days.pop(old, None)
        _write(days)
    except Exception as exc:                      # never break a post over a tally
        log.warning("youtube_quota_record_failed", kind=kind, error=str(exc))


def today(now: float | None = None) -> dict:
    """Today's figures for the Admin tile."""
    days = _read()
    key = day_key(now)
    row = days.get(key) if isinstance(days.get(key), dict) else {}
    yesterday = day_key((time.time() if now is None else now) - 86400)
    prev = days.get(yesterday) if isinstance(days.get(yesterday), dict) else {}
    return {"day": key, "uploads": int(row.get("uploads", 0)),
            "refused": int(row.get("refused", 0)), "limit": DAILY_LIMIT,
            "resets_at": resets_at(now), "yesterday": int(prev.get("uploads", 0))}
