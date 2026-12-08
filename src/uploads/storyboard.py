"""The Clip Editor's scrub preview: small frames, one a second, cut on the server.

Owner, 2026-12-08: "the biggest thing is you have to wait so long for the
video to load each time you try to move the hook or try to move any of the
other bars". Every drag on the timeline is a seek, and on a big file a seek
waits for the browser to fetch and decode that part of the video, so the
picture lagged the finger by seconds. This is the YouTube "storyboard" answer:
the whole clip as a few sprite sheets of small frames, fetched once when the
editor opens, so the stage can show roughly the right picture the instant the
finger moves, and the exact frame replaces it when the seek lands.

ONE CHEAP PASS. Keyframes only (-skip_frame nokey): a 3-minute clip has ~90 of
them, decoded in about a second, and the fps filter repeats each one to fill a
frame per second. That is as close as a scrub preview needs to be (Twitch and
Kick put a keyframe every two seconds), and it costs one small ffmpeg run per
file, ever: the sheets are cached beside the file and deleted with it.

Each tile keeps the source's shape (160 px wide), so the editor can lay one
out with the same framing code it uses for the video itself.
"""

from __future__ import annotations

import asyncio
import base64
import json
import math
import tempfile
from pathlib import Path

import structlog

log = structlog.get_logger(__name__)

TILE_W = 160                 # px; the height follows the source's shape
COLS = ROWS = 10             # 100 frames to a sheet
MAX_FRAMES = 1200            # a long upload gets fewer than one a second
_locks: dict[str, asyncio.Lock] = {}


def cache_path(src: Path) -> Path:
    return src.with_name(src.name + ".storyboard.json")


async def _probe(src: Path) -> tuple[float, int, int]:
    proc = await asyncio.create_subprocess_exec(
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height:format=duration", "-of", "json", str(src),
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    out, _ = await asyncio.wait_for(proc.communicate(), timeout=30)
    try:
        d = json.loads(out or b"{}")
        st = (d.get("streams") or [{}])[0]
        return (float((d.get("format") or {}).get("duration") or 0),
                int(st.get("width") or 0), int(st.get("height") or 0))
    except (ValueError, TypeError):
        return 0.0, 0, 0


def plan(duration: float, width: int, height: int) -> dict:
    """Frame rate and tile size for a clip: one frame a second up to
    MAX_FRAMES, fewer for a longer upload; tiles TILE_W wide in the source's
    shape (even heights, as the encoder wants)."""
    fps = 1.0 if duration <= MAX_FRAMES else MAX_FRAMES / duration
    th = max(2, int(round(TILE_W * height / width / 2)) * 2) if width and height else 90
    return {"fps": fps, "tw": TILE_W, "th": th, "cols": COLS, "rows": ROWS,
            "count": max(1, math.ceil(duration * fps))}


def command(src: Path, p: dict, out_pattern: str) -> list[str]:
    """Keyframes only, repeated to `fps`, scaled to the tile, tiled into sheets."""
    return ["ffmpeg", "-v", "error", "-threads", "2", "-skip_frame", "nokey",
            "-i", str(src), "-an",
            "-vf", f"fps={p['fps']:.6f},scale={p['tw']}:{p['th']},tile={p['cols']}x{p['rows']}",
            "-q:v", "7", "-start_number", "0", out_pattern]


async def build(src: Path) -> dict:
    """{fps, tw, th, cols, rows, count, sheets: [data URL, ...]}, or {} when
    the file cannot be read. Cached beside the file and reused until it
    changes."""
    cache = cache_path(src)
    try:
        if cache.exists() and cache.stat().st_mtime >= src.stat().st_mtime:
            return json.loads(cache.read_text())
    except Exception:
        pass
    lock = _locks.setdefault(str(src), asyncio.Lock())
    async with lock:
        if cache.exists():
            try:
                return json.loads(cache.read_text())
            except Exception:
                pass
        dur, w, h = await _probe(src)
        if dur <= 0:
            return {}
        p = plan(dur, w, h)
        with tempfile.TemporaryDirectory(prefix="hz-sb-") as tmp:
            proc = None
            try:
                proc = await asyncio.create_subprocess_exec(
                    *command(src, p, str(Path(tmp) / "s%03d.jpg")),
                    stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
                await asyncio.wait_for(proc.wait(), timeout=120)
            except Exception as exc:                # noqa: BLE001
                if proc is not None and proc.returncode is None:
                    try:
                        proc.kill()
                    except ProcessLookupError:
                        pass
                log.warning("storyboard_failed", path=str(src), error=str(exc))
                return {}
            sheets = ["data:image/jpeg;base64," + base64.b64encode(f.read_bytes()).decode()
                      for f in sorted(Path(tmp).glob("s*.jpg"))]
        if not sheets:
            return {}
        out = {**p, "sheets": sheets}
        try:
            cache.write_text(json.dumps(out))
        except OSError:
            log.warning("storyboard_cache_write_failed", path=str(cache))
        return out
