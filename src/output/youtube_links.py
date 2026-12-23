"""The links a YouTube moment is made of (2026-12-23).

A YouTube moment is not a file. YouTube refuses this server the video even
signed in (checked on prod, 2026-12-23), so nothing is recorded; what
Highlightz keeps is WHERE in the broadcast the moment is, and it plays in
YouTube's own player. These are the only three addresses involved, built in
one place so the worker, the manual "clip now" and the tests agree on them.

Nothing here talks to YouTube.
"""

from __future__ import annotations

import re

_VIDEO_ID_RE = re.compile(r"[A-Za-z0-9_-]{11}")

# YouTube lets a viewer go back at most twelve hours in a live broadcast, and
# does not keep a recording of one that ran longer. Past that, "seconds from
# the start" is not a place anybody can be sent: a round-the-clock channel
# measured on 2026-12-23 said it began in March 2023. Such a moment links to
# the broadcast itself.
MAX_BROADCAST_S = 12 * 3600

EMBED_HOST = "www.youtube-nocookie.com"


def valid_video_id(video_id: str) -> bool:
    return bool(_VIDEO_ID_RE.fullmatch(video_id or ""))


def window(fired_at: float, started_at: float, behind_s: float,
           pre_roll: float, post_roll: float) -> tuple[float, float]:
    """(start, end) of a moment in seconds from the start of the broadcast,
    or (-1, -1) when YouTube did not say when the broadcast began.

    `fired_at` is the clock time the moment was noticed and `behind_s` is how
    far behind the broadcast that notice runs: viewers see the picture late
    (the broadcast's latency), and chat reaches the engine later still. Pure,
    so the worker's moments and a manual "clip now" are placed the same way."""
    if not started_at or fired_at <= started_at:
        return -1.0, -1.0
    at = fired_at - max(0.0, behind_s) - started_at
    if at > MAX_BROADCAST_S:
        return -1.0, -1.0
    start = max(0.0, at - max(0.0, pre_roll))
    end = max(start + 5.0, at + max(0.0, post_roll))
    return float(round(start, 1)), float(round(end, 1))


def embed(video_id: str, start_s: float = -1.0, end_s: float = -1.0) -> str:
    """YouTube's embedded player for the broadcast, starting (and stopping)
    at the moment when its seconds are known. On youtube-nocookie.com, the
    player's privacy-enhanced address: it sets no cookie until it is played."""
    url = f"https://{EMBED_HOST}/embed/{video_id}?rel=0"
    if start_s >= 0:
        url += f"&start={int(start_s)}"
        if end_s > start_s:
            url += f"&end={int(end_s + 0.999)}"
    return url


def watch(video_id: str, start_s: float = -1.0) -> str:
    """The broadcast on YouTube, at the moment when its second is known."""
    url = f"https://www.youtube.com/watch?v={video_id}"
    if start_s >= 0:
        url += f"&t={int(start_s)}s"
    return url


def thumbnail(video_id: str) -> str:
    """The broadcast's own picture. Of the broadcast, not of the moment:
    YouTube offers no frame at a chosen second."""
    return f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
