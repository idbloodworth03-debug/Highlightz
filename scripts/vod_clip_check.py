"""Does a VOD scan's clip really get cut on this box? (2026-12-18)

Owner: "I want it to send an actual clip not just send the part of the stream
it came from". The cut (src/clips/fetch.py, `vod_cut`) can only be proven
where Twitch is reachable, so this does one, the same way a scan does, and
tells you what came out:

    venv/bin/python scripts/vod_clip_check.py

  1. Is CLIP_FETCH_ENABLED on? (Scans only cut clips while it is.)
  2. A busy channel's latest VOD: streamlink resolves its playlist, ffmpeg
     copies 40 seconds from minute 10 into a TEMPORARY folder, never the clip
     store, and a frame is taken from it the way a card's picture is.
  3. What the file is (length, size, picture size), then it is deleted.

Changes nothing on the server.
"""
import asyncio
import json
import pathlib
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

START_S, LENGTH_S = 600.0, 40.0


async def _vod():
    from src.output import twitch_clips
    from src.vod.analyzer import latest_twitch_vod
    for s in (await twitch_clips.get_top_streams(10)) or []:
        v = await latest_twitch_vod(s["login"])
        if v and float(v.get("duration") or 0) > START_S + LENGTH_S:
            return s["login"], v
    return None, None


def main() -> int:
    from config.settings import settings
    from src.clips import fetch

    print("=" * 72)
    print("1. THE SWITCH")
    print("=" * 72)
    on = bool(settings.clip_fetch_enabled)
    print(f"  CLIP_FETCH_ENABLED: {'on' if on else 'OFF'}")
    if not on:
        print("  Scans will keep sending timestamps until it is on. The cut below is")
        print("  still tried, so you know whether turning it on would work.")

    print()
    print("=" * 72)
    print("2. ONE REAL CUT, into a temporary folder")
    print("=" * 72)
    login, v = asyncio.run(_vod())
    if not v:
        print("  could not find a busy channel with a long enough VOD (Twitch credentials?)")
        return 1
    vod_id = str(v["url"]).rstrip("/").rsplit("/", 1)[-1]
    page = fetch.vod_page(vod_id)
    print(f"  channel {login}: {page}  ({float(v['duration']) / 3600:.1f} h)")
    t = time.time()
    r = subprocess.run([settings.streamlink_path, "--loglevel", "warning", "--stream-url",
                        page, fetch.VOD_QUALITY], capture_output=True, text=True, timeout=120)
    url = (r.stdout or "").strip()
    if r.returncode != 0 or not fetch._playlist_ok(url):
        print(f"  FAILED: streamlink could not resolve the VOD ({r.returncode})")
        print("  " + ((r.stderr or r.stdout or "").strip()[-400:] or "(no output)"))
        return 1
    print(f"  playlist resolved in {time.time() - t:.1f} s")

    with tempfile.TemporaryDirectory() as tmp:
        out = pathlib.Path(tmp) / "cut.mp4"
        t = time.time()
        r = subprocess.run(fetch.vod_cut_argv(url, START_S, LENGTH_S, out),
                           capture_output=True, text=True, timeout=180)
        took = time.time() - t
        if r.returncode != 0 or not out.is_file() or out.stat().st_size == 0:
            print(f"  FAILED: ffmpeg exited {r.returncode}")
            print("  " + ((r.stderr or "").strip()[-400:] or "(no output)"))
            return 1
        probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                "format=duration:stream=codec_type,width,height",
                                "-of", "json", str(out)], capture_output=True, text=True)
        info = json.loads(probe.stdout or "{}")
        dur = float((info.get("format") or {}).get("duration") or 0)
        vid = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), {})
        has_audio = any(s.get("codec_type") == "audio" for s in info.get("streams", []))
        size_mb = out.stat().st_size / (1024 * 1024)
        from src.clips import thumbs
        pic = pathlib.Path(tmp) / "pic.jpg"
        with open(pic, "wb") as fh:
            subprocess.run(thumbs.command(out, dur / 2), stdout=fh, stderr=subprocess.DEVNULL, timeout=30)
        pic_kb = pic.stat().st_size / 1024 if pic.exists() else 0

        print()
        print("=" * 72)
        print("3. WHAT CAME OUT (deleted now)")
        print("=" * 72)
        print(f"  cut in {took:.1f} s: {dur:.1f} s long, {vid.get('width')}x{vid.get('height')}, "
              f"{'with' if has_audio else 'NO'} sound, {size_mb:.1f} MB")
        print(f"  picture from the clip: {'yes' if pic_kb > 1 else 'NO'} ({pic_kb:.0f} KB)")
        ok = abs(dur - LENGTH_S) <= 3 and vid.get("width") and has_audio and pic_kb > 1
        print()
        print("  RESULT: " + ("VOD clips work on this box." if ok else "something is off, see above."))
        if ok and not on:
            print("  CLIP_FETCH_ENABLED is off, so scans are not cutting them yet.")
        return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
