"""What each account actually DOES on the site, counted per day (owner,
2026-12-18: "make a new tracking thing on the admin page that tells us who
is actually using the site and who has gone silent").

WHY THIS EXISTS. The admin already knew when an account last loaded a page
(`api._user_last_active`) and when it last signed in. Neither says whether
anybody is getting anything out of the product: a tab left open all day
"visits" constantly, and a rejected clip is deleted outright, so a person
working through their queue left no trace at all. This counts the things
that mean somebody is using it.

WHAT IS COUNTED, AND NOTHING ELSE. One number per action per day per account:

    approve, reject      reviewing clips
    add_channel          adding a channel to watch
    vod_scan             starting a VOD scan
    download             pressing Download on a clip
    edit                 opening a clip in the Clip Editor
    post                 posting or scheduling a clip

No clip, channel, title or address is written here: counts and the time of
the latest one. The Privacy Policy says so, and an account's rows go when the
account does (api.delete_account).

CHEAP AND SAFE, like funnel.py next door. Counts live in memory and are
written at most once every `_FLUSH_EVERY_S` (and on the idle reaper's tick);
days older than `KEEP_DAYS` are dropped then; and a failure here is logged
and swallowed, never raised into the request that was being counted.
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import structlog

from config.settings import settings

log = structlog.get_logger(__name__)

ACTIONS: tuple[str, ...] = ("approve", "reject", "add_channel", "vod_scan",
                            "download", "edit", "post")
LABELS = {"approve": "approved a clip", "reject": "rejected a clip",
          "add_channel": "added a channel", "vod_scan": "scanned a VOD",
          "download": "downloaded a clip", "edit": "opened the editor",
          "post": "posted a clip"}
KEEP_DAYS = 60
_FLUSH_EVERY_S = 300.0

_PATH = Path(settings.local_storage_path) / "usage.json"

# {user_id: {"d": {"YYYY-MM-DD": {action: n}}, "last": ts, "what": action},
#  "_since": ts when counting began}
_data: dict = {}
_loaded = False
_dirty = False
_last_flush = 0.0


def _day(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")


def _load() -> None:
    global _data, _loaded
    if _loaded:
        return
    _loaded = True
    try:
        raw = json.loads(_PATH.read_text())
        _data = raw if isinstance(raw, dict) else {}
    except (OSError, ValueError):
        _data = {}
    _data.setdefault("_since", time.time())


def since() -> float:
    """When counting began on this server."""
    _load()
    return float(_data.get("_since") or 0.0)


def record(user_id: str, action: str, now: float | None = None) -> None:
    """Count one action. Never raises."""
    global _dirty
    try:
        if not user_id or action not in ACTIONS:
            return
        _load()
        now = time.time() if now is None else now
        row = _data.setdefault(str(user_id), {"d": {}, "last": 0.0, "what": ""})
        day = row.setdefault("d", {}).setdefault(_day(now), {})
        day[action] = int(day.get(action, 0)) + 1
        if now >= float(row.get("last") or 0):
            row["last"], row["what"] = now, action
        _dirty = True
        flush()
    except Exception as exc:
        log.warning("usage_record_failed", error=str(exc))


def _prune(now: float) -> None:
    cutoff = _day(now - KEEP_DAYS * 86400)
    for key, row in list(_data.items()):
        if key.startswith("_") or not isinstance(row, dict):
            continue
        days = row.get("d") or {}
        for d in [d for d in days if d < cutoff]:
            days.pop(d, None)
        if not days and float(row.get("last") or 0) < now - KEEP_DAYS * 86400:
            _data.pop(key, None)


def flush(force: bool = False) -> None:
    """Write the counts, at most once every _FLUSH_EVERY_S unless forced."""
    global _dirty, _last_flush
    try:
        now = time.time()
        if not _loaded or not _dirty:
            return
        if not force and now - _last_flush < _FLUSH_EVERY_S:
            return
        _prune(now)
        _PATH.parent.mkdir(parents=True, exist_ok=True)
        tmp = _PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(_data))
        os.replace(tmp, _PATH)
        _dirty, _last_flush = False, now
    except Exception as exc:
        log.warning("usage_flush_failed", error=str(exc))


def summary(user_id: str, now: float | None = None) -> dict:
    """{last, what, week, month, by_action (30 days)} for one account."""
    _load()
    now = time.time() if now is None else now
    row = _data.get(str(user_id)) or {}
    week_from, month_from = _day(now - 7 * 86400), _day(now - 30 * 86400)
    week = month = 0
    by: dict[str, int] = {}
    for d, counts in (row.get("d") or {}).items():
        if d < month_from or not isinstance(counts, dict):
            continue
        n = sum(int(v) for v in counts.values())
        month += n
        if d >= week_from:
            week += n
        for a, v in counts.items():
            by[a] = by.get(a, 0) + int(v)
    return {"last": float(row.get("last") or 0.0), "what": str(row.get("what") or ""),
            "week": week, "month": month, "by_action": by}


def delete_user(user_id: str) -> None:
    """Their counts go with the account."""
    global _dirty
    _load()
    if _data.pop(str(user_id), None) is not None:
        _dirty = True
        flush(force=True)
