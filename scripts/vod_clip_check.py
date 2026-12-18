"""Does a VOD scan's clip really get cut on this box? (2026-12-18)

Owner: "I want it to send an actual clip not just send the part of the stream
it came from", then "make the kick vod moments real clips too". The cut
(src/clips/fetch.py, `vod_cut`) can only be proven where Twitch and Kick are
reachable, so this does one of each, the same way a scan does:

    venv/bin/python scripts/vod_clip_check.py            # Twitch and Kick
    venv/bin/python scripts/vod_clip_check.py --kick     # Kick only

  1. Is CLIP_FETCH_ENABLED on? (Scans only cut clips while it is.)
  2. A busy channel's latest VOD on each platform: streamlink resolves its
     playlist, ffmpeg copies 40 seconds from minute 10 into a TEMPORARY
     folder, never the clip store, and a frame is taken from it the way a
     card's picture is. What came out is printed, then deleted.
  3. Kick only, if that is refused: each way to the VOD's video (Kick's
     newer VOD API, the old one, the `source` on its video list) asked on its
     own and reported, so the next step is known.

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
KICK_ONLY = "--kick" in sys.argv


def _resolve(page: str) -> tuple[str, str]:
    """(playlist, error) from streamlink, exactly as fetch._run_vod asks."""
    from config.settings import settings
    from src.clips import fetch
    r = subprocess.run([settings.streamlink_path, "--loglevel", "warning", "--stream-url",
                        page, fetch.VOD_QUALITY], capture_output=True, text=True, timeout=120)
    url = (r.stdout or "").strip()
    if r.returncode != 0 or not fetch._playlist_ok(url):
        return "", f"exit {r.returncode}: " + ((r.stderr or r.stdout or "").strip()[-400:] or "(no output)")
    return url, ""


def _cut(url: str) -> bool:
    """Cut 40 s of this playlist into a temp folder and say what came out."""
    from src.clips import fetch, thumbs
    with tempfile.TemporaryDirectory() as tmp:
        out = pathlib.Path(tmp) / "cut.mp4"
        t = time.time()
        r = subprocess.run(fetch.vod_cut_argv(url, START_S, LENGTH_S, out),
                           capture_output=True, text=True, timeout=180)
        took = time.time() - t
        if r.returncode != 0 or not out.is_file() or out.stat().st_size == 0:
            print(f"  FAILED: ffmpeg exited {r.returncode}")
            print("  " + ((r.stderr or "").strip()[-400:] or "(no output)"))
            return False
        probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                "format=duration:stream=codec_type,width,height",
                                "-of", "json", str(out)], capture_output=True, text=True)
        info = json.loads(probe.stdout or "{}")
        dur = float((info.get("format") or {}).get("duration") or 0)
        vid = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), {})
        has_audio = any(s.get("codec_type") == "audio" for s in info.get("streams", []))
        size_mb = out.stat().st_size / (1024 * 1024)
        pic = pathlib.Path(tmp) / "pic.jpg"
        with open(pic, "wb") as fh:
            subprocess.run(thumbs.command(out, dur / 2), stdout=fh, stderr=subprocess.DEVNULL, timeout=30)
        pic_kb = pic.stat().st_size / 1024 if pic.exists() else 0
        print(f"  cut in {took:.1f} s: {dur:.1f} s long, {vid.get('width')}x{vid.get('height')}, "
              f"{'with' if has_audio else 'NO'} sound, {size_mb:.1f} MB")
        print(f"  picture from the clip: {'yes' if pic_kb > 1 else 'NO'} ({pic_kb:.0f} KB)")
        return bool(abs(dur - LENGTH_S) <= 3 and vid.get("width") and has_audio and pic_kb > 1)


async def _twitch_vod():
    from src.output import twitch_clips
    from src.vod.analyzer import latest_twitch_vod
    for s in (await twitch_clips.get_top_streams(10)) or []:
        v = await latest_twitch_vod(s["login"])
        if v and float(v.get("duration") or 0) > START_S + LENGTH_S:
            return s["login"], v
    return None, None


async def _kick_alternatives(slug: str, uuid: str) -> list[tuple[str, str]]:
    """Other doors to a Kick VOD's playlist: (what, playlist or why not)."""
    from src.vod import kick_vod
    found = []
    try:
        cid = ""
        st, body = await kick_vod._get(f"{kick_vod.SITE}/{slug}/videos")
        rows = body if isinstance(body, list) else (body or {}).get("data") if isinstance(body, dict) else []
        row = next((r for r in rows or [] if isinstance(r, dict) and kick_vod._video_uuid(r) == uuid), None)
        cid = str((row or {}).get("channel_id") or "")
        st, body = await kick_vod._get(kick_vod.WEB_VOD_API.format(cid=cid, uuid=uuid))
        data = (body or {}).get("data") if isinstance(body, dict) else None
        keys = sorted(data.keys())[:20] if isinstance(data, dict) else type(body).__name__
        src = str((data or {}).get("recording_url") or "") if isinstance(data, dict) else ""
        found.append((f"Kick's newer VOD API: HTTP {st}, keys {keys}", src))
    except Exception as exc:
        found.append((f"Kick's newer VOD API: {type(exc).__name__}", ""))
    try:
        st, body = await kick_vod._get(f"https://kick.com/api/v1/video/{uuid}")
        src = str((body or {}).get("source") or "") if isinstance(body, dict) else ""
        found.append((f"Kick's video API asked directly: HTTP {st}", src))
    except Exception as exc:
        found.append((f"Kick's video API asked directly: {type(exc).__name__}", ""))
    try:
        st, body = await kick_vod._get(f"{kick_vod.SITE}/{slug}/videos")
        rows = body if isinstance(body, list) else (body or {}).get("data") if isinstance(body, dict) else []
        row = next((r for r in rows or [] if isinstance(r, dict)
                    and kick_vod._video_uuid(r) == uuid), None)
        src = ""
        if row:
            src = str(row.get("source") or (row.get("video") or {}).get("source") or "")
        found.append((f"the video list's source field: HTTP {st}, "
                      f"{'row found' if row else 'row NOT found'}", src))
    except Exception as exc:
        found.append((f"the video list: {type(exc).__name__}", ""))
    return found


def twitch() -> bool:
    from src.clips import fetch
    print()
    print("=" * 72)
    print("2. TWITCH: one real cut, into a temporary folder")
    print("=" * 72)
    login, v = asyncio.run(_twitch_vod())
    if not v:
        print("  could not find a busy channel with a long enough VOD (Twitch credentials?)")
        return False
    page = fetch.vod_page(str(v["url"]).rstrip("/").rsplit("/", 1)[-1])
    print(f"  channel {login}: {page}  ({float(v['duration']) / 3600:.1f} h)")
    t = time.time()
    url, err = _resolve(page)
    if not url:
        print(f"  FAILED: streamlink could not resolve the VOD, {err}")
        return False
    print(f"  playlist resolved in {time.time() - t:.1f} s")
    ok = _cut(url)
    print("  RESULT: " + ("Twitch VOD clips work." if ok else "something is off, see above."))
    return ok


async def _kick_main() -> bool:
    """Everything Kick in ONE event loop: the Kick client keeps one HTTP
    session, which belongs to the loop that opened it, and is closed here."""
    from src.clips import fetch
    from src.ingestion.platform import kick as k
    from src.vod import kick_vod
    try:
        tops = (await k.top_streams())[:8]
        print(f"  {len(tops)} busy Kick channels to try")
        for s in tops:
            slug = s["login"]
            st, body = await kick_vod._get(f"{kick_vod.SITE}/{slug}/videos")
            rows = body if isinstance(body, list) else (body or {}).get("data") if isinstance(body, dict) else None
            if st != 200 or not isinstance(rows, list):
                print(f"  {slug}: video list HTTP {st}, not usable")
                continue
            live = sum(1 for r in rows if isinstance(r, dict) and r.get("is_live"))
            done = [v for v in kick_vod.kick_vod_rows(rows, slug)
                    if v["duration"] > START_S + LENGTH_S]
            print(f"  {slug}: {len(rows)} listed, {live} live now, {len(done)} finished and long enough")
            if not done:
                continue
            info = await kick_vod.fetch_kick_vod_info(slug, done[0]["id"])
            if not info or not info.get("video_uuid"):
                print(f"    could not read {done[0]['url']}")
                continue
            print(f"  using {info['url']}  ({info['duration'] / 3600:.1f} h)")
            print(f"  asking Kick's VOD API for channel {info['channel_id']}, video {info['video_uuid']}")
            t = time.time()
            # Exactly what a scan's cut does (fetch.vod_playlist).
            url, err = await fetch.vod_playlist(info["video_uuid"], info["channel_id"])
            if url:
                print(f"  playlist resolved in {time.time() - t:.1f} s (on {url.split('/')[2]})")
                ok = _cut(url)
                print("  RESULT: " + ("Kick VOD clips work." if ok else "something is off, see above."))
                return ok
            print(f"  refused: {err}")
            print()
            print("  Other ways to the video:")
            for what, src in await _kick_alternatives(slug, info["video_uuid"]):
                good = fetch._playlist_ok(src)
                print(f"  - {what}: {'a playlist on ' + src.split('/')[2] if good else 'nothing usable'}")
                if good:
                    print("    trying a cut from it ...")
                    if _cut(src):
                        print("    That door works: tell Claude which one, and Kick clips can use it.")
                        return False
            print("  RESULT: no way to a Kick VOD's video from this box yet; Kick moments stay links.")
            return False
        print("  RESULT: no busy Kick channel had a finished VOD to test with; run it again later.")
        return False
    finally:
        try:
            await k._client().close()
        except Exception:
            pass


def kick() -> bool:
    print()
    print("=" * 72)
    print("3. KICK: one real cut, into a temporary folder")
    print("=" * 72)
    return asyncio.run(_kick_main())


def main() -> int:
    from config.settings import settings
    print("=" * 72)
    print("1. THE SWITCH")
    print("=" * 72)
    on = bool(settings.clip_fetch_enabled)
    print(f"  CLIP_FETCH_ENABLED: {'on' if on else 'OFF'}")
    if not on:
        print("  Scans will keep sending timestamps until it is on. The cuts below are")
        print("  still tried, so you know whether turning it on would work.")
    results = []
    if not KICK_ONLY:
        results.append(twitch())
    results.append(kick())
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
