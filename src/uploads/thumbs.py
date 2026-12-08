"""The Clip Editor's filmstrip, cut on the server.

Owner, 2026-09-24: "The bottom bar on the clip editor is just a black screen.
Nothing renders I need this fixed." The strip was built in the BROWSER: a
hidden <video> seeked to sixteen points and drawn to a canvas after each
`seeked`. Reproduced in Chromium it works — but only for codecs that browser
software-decodes; the uploads here are H.264, which a user's Chrome decodes
in HARDWARE, and a hardware-decoded frame from a video that is not on the
page can come back to drawImage as black. The code also painted black first
and drew after a 1.5s timeout whether or not a frame had arrived, so "no
frame yet" and "black frame" looked the same.

The server has ffmpeg and the file on local disk, so it cuts the sixteen
frames itself: one short ffmpeg run per frame, never sixteen at once — one
process with sixteen inputs would hold sixteen 1080p decoders at once on a
2 GB box. Then cached beside the file.

KEYFRAMES ONLY, FOUR AT A TIME (owner, 2026-12-08: "the editor still works
slow"). An exact seek decodes every frame from the keyframe before `t` up to
it, a whole GOP per tile: 4.2s for a 3-minute clip, measured. A filmstrip
does not need the exact frame, so each run takes the nearest keyframe at or
before `t` and decodes that one frame (-skip_frame nokey -noaccurate_seek),
and four small runs go at once: about 0.5s for the same clip. A tile that
comes back empty (a file whose keyframes ffmpeg cannot single out) is cut
again the exact way, so nothing is lost but time.
"""

from __future__ import annotations

import asyncio
import base64
import json
from pathlib import Path

import structlog

log = structlog.get_logger(__name__)

THUMB_N = 16                 # must match THUMB_N in aurora_html.py
TW, TH = 128, 72             # the same size the browser strip draws at
_locks: dict[str, asyncio.Lock] = {}
AT_ONCE = 4                  # small keyframe decodes in parallel, never sixteen


def cache_path(src: Path) -> Path:
    return src.with_name(src.name + ".thumbs.json")


async def _duration(src: Path) -> float:
    proc = await asyncio.create_subprocess_exec(
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=nw=1:nk=1", str(src),
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    out, _ = await asyncio.wait_for(proc.communicate(), timeout=30)
    try:
        return float((out or b"0").decode().strip() or 0)
    except ValueError:
        return 0.0


def command(src: Path, t: float, exact: bool = False) -> list[str]:
    """One frame at `t`, cover-cropped to the strip's tile, as a JPEG on
    stdout: the keyframe at or before `t`, or with `exact` the frame at `t`."""
    fast = [] if exact else ["-skip_frame", "nokey", "-noaccurate_seek"]
    return ["ffmpeg", "-v", "error", "-threads", "1", *fast,
            "-ss", f"{t:.3f}", "-i", str(src), "-frames:v", "1",
            "-vf", f"scale={TW}:{TH}:force_original_aspect_ratio=increase,crop={TW}:{TH}",
            "-f", "image2pipe", "-c:v", "mjpeg", "-q:v", "5", "-"]


def times(duration: float) -> list[float]:
    """The same sixteen points the browser strip used: each tile's middle."""
    return [min(duration - 0.05, (i + 0.5) / THUMB_N * duration) for i in range(THUMB_N)]


async def strip(src: Path) -> list[str]:
    """Sixteen data: URLs, "" for any frame that could not be cut. Cached
    beside the file and reused until the file changes."""
    cache = cache_path(src)
    try:
        if cache.exists() and cache.stat().st_mtime >= src.stat().st_mtime:
            return json.loads(cache.read_text())["thumbs"]
    except Exception:
        pass
    lock = _locks.setdefault(str(src), asyncio.Lock())
    async with lock:
        if cache.exists():
            try:
                return json.loads(cache.read_text())["thumbs"]
            except Exception:
                pass
        dur = await _duration(src)
        if dur <= 0:
            return []
        gate = asyncio.Semaphore(AT_ONCE)

        async def cut(t: float, exact: bool) -> str:
            async with gate:
                proc = None
                try:
                    proc = await asyncio.create_subprocess_exec(
                        *command(src, t, exact), stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.DEVNULL)
                    jpg, _ = await asyncio.wait_for(proc.communicate(), timeout=20)
                    return ("data:image/jpeg;base64," + base64.b64encode(jpg).decode()
                            if proc.returncode == 0 and jpg else "")
                except Exception:
                    if proc is not None and proc.returncode is None:
                        try:
                            proc.kill()
                        except ProcessLookupError:
                            pass
                    return ""

        async def tile(t: float) -> str:
            return await cut(t, False) or await cut(t, True)

        out: list[str] = list(await asyncio.gather(*(tile(t) for t in times(dur))))
        if any(out):
            try:
                cache.write_text(json.dumps({"thumbs": out}))
            except OSError:
                log.warning("thumbs_cache_write_failed", path=str(cache))
        return out
