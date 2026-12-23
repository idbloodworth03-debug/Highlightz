"""Who is offered YouTube Live moments (2026-12-23).

A switch the owner sets from the admin page's YouTube tab, in three steps:
nobody, staff and early-access accounts (so it can be tried on prod before
anybody else sees it), everyone. It is a file in the storage folder rather
than a line in `.env` so that changing it needs no terminal and no restart,
and so that the open dashboards can be told the moment it changes.

It starts at "off": YouTube is offered to nobody until the owner turns it on.

What is being offered is MOMENTS, not clips. YouTube refuses this server the
video even signed in (checked on prod, 2026-12-23), so nothing is recorded: a
YouTube moment is a second in the broadcast, played in YouTube's own player.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import structlog

log = structlog.get_logger(__name__)

MODES = ("off", "staff", "everyone")
LABELS = {"off": "Nobody", "staff": "Staff and early access", "everyone": "Everyone"}

_cache: dict = {"key": None, "mode": "off"}


def _path() -> Path:
    from config.settings import settings
    return Path(settings.local_storage_path) / "youtube_live.json"


def mode() -> str:
    """The switch as saved, re-read when the file changes. Anything missing or
    unreadable is "off": a broken file must never open the feature."""
    p = _path()
    try:
        st = p.stat()
    except OSError:
        return "off"
    key = (str(p), st.st_mtime, st.st_size)
    if _cache["key"] != key:
        try:
            saved = json.loads(p.read_text()).get("mode")
        except (OSError, ValueError, AttributeError):
            saved = "off"
        _cache["mode"] = saved if saved in MODES else "off"
        _cache["key"] = key
    return _cache["mode"]


def set_mode(new: str) -> str:
    """Save the switch. Refuses anything that is not one of MODES, and writes
    in one step so a half-written file is never read."""
    if new not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps({"mode": new}))
    os.replace(tmp, p)
    _cache["key"] = None
    log.info("youtube_live_mode_set", mode=new)
    return new


def allowed(user: dict | None, at: str | None = None) -> bool:
    """May this account watch YouTube channels? `at` is the switch position to
    judge by (the current one when not given), so the caller can ask who
    would lose it before saving a change."""
    m = mode() if at is None else at
    if m == "everyone":
        return bool(user)
    if m == "staff":
        return bool(user and (user.get("is_admin") or user.get("early_access")))
    return False
