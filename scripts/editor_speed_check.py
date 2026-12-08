"""Why is the Clip Editor slow on big videos? Read-only facts from production.

Owner, 2026-12-08: "the editor still works slow is there any way to make it so
its faster for the user". Run on the server, paste the output. It changes
nothing and prints no names: only the machine's load, nginx's buffering
settings, and the technical shape of the newest big editor videos (size,
length, bitrate, frame rate, keyframe spacing, whether the index is at the
front).

    cd /opt/highlightz && venv/bin/python scripts/editor_speed_check.py
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def sh(cmd: list[str], timeout: int = 30) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except Exception as e:                      # noqa: BLE001
        return f"(could not run {cmd[0]}: {e})"


def machine() -> None:
    print("== machine")
    print("cpus:", os.cpu_count(), " load 1/5/15 min:", " ".join(f"{x:.2f}" for x in os.getloadavg()))
    mem = {}
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            k, v = line.split(":", 1)
            mem[k] = int(v.split()[0]) // 1024
        print(f"memory: {mem.get('MemTotal')} MB total, {mem.get('MemAvailable')} MB available")
    except OSError:
        pass
    print("disk free:", shutil.disk_usage("/").free // 2**30, "GB")


def nginx() -> None:
    print("\n== nginx (buffering of proxied responses)")
    conf = sh(["nginx", "-T"])
    if not conf.strip() or conf.startswith("(could not run") or "server" not in conf:
        print("could not read the config (run with sudo, or nginx is not here)")
        return
    keys = ("proxy_buffering", "proxy_max_temp_file_size", "proxy_temp_path", "proxy_pass",
            "sendfile", "gzip ", "http2", "listen 443")
    seen = [ln.strip() for ln in conf.splitlines()
            if any(k in ln for k in keys) and not ln.strip().startswith("#")]
    for ln in dict.fromkeys(seen):
        print("  ", ln)
    if not any("proxy_buffering" in ln for ln in seen):
        print("   proxy_buffering not set: nginx's default (on) applies")
    for d in ("/var/lib/nginx/proxy", "/var/cache/nginx/proxy_temp"):
        if Path(d).exists():
            print("  temp dir", d, sh(["du", "-sh", d]).split("\t")[0])


def probe(path: Path) -> dict:
    out = sh(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
              "stream=width,height,r_frame_rate,bit_rate:format=duration,bit_rate",
              "-of", "json", str(path)])
    try:
        d = json.loads(out)
    except ValueError:
        return {}
    st = (d.get("streams") or [{}])[0]
    fmt = d.get("format") or {}
    keys = sh(["ffprobe", "-v", "error", "-select_streams", "v:0", "-skip_frame", "nokey",
               "-show_entries", "frame=pts_time", "-of", "csv=p=0",
               "-read_intervals", "%+60", str(path)], timeout=60)
    ts = [float(x.strip(",")) for x in keys.split() if x.strip(",").replace(".", "", 1).isdigit()]
    gop = (ts[-1] - ts[0]) / (len(ts) - 1) if len(ts) > 1 else 0
    # Index at the front (moov before mdat) lets a browser start without
    # fetching the end of the file first.
    head = path.open("rb").read(1 << 20)
    m, d_ = head.find(b"moov"), head.find(b"mdat")
    front = m != -1 and (d_ == -1 or m < d_)
    fr = st.get("r_frame_rate", "0/1").split("/")
    fps = float(fr[0]) / float(fr[1] or 1) if len(fr) == 2 and fr[1] != "0" else 0
    return {"size_mb": round(path.stat().st_size / 1e6, 1),
            "seconds": round(float(fmt.get("duration") or 0), 1),
            "mbps": round(float(fmt.get("bit_rate") or 0) / 1e6, 2),
            "res": f"{st.get('width')}x{st.get('height')}", "fps": round(fps, 1),
            "keyframe_every_s": round(gop, 2), "index_at_front": front}


def videos() -> None:
    print("\n== the newest big videos in the Clip Editor library (no names)")
    from config.settings import settings
    root = Path(settings.local_storage_path) / "uploads"
    if not root.exists():
        print("no uploads directory at", root)
        return
    files = [p for p in root.rglob("*") if p.suffix.lower() in (".mp4", ".mov", ".webm")
             and p.is_file() and p.stat().st_size > 20e6]
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    if not files:
        print("none over 20 MB")
    for p in files[:5]:
        print("  ", probe(p))


if __name__ == "__main__":
    machine()
    nginx()
    videos()
    print("\nNOTHING WAS CHANGED.")
