"""Why will a VOD scan's clip not play? Run it ON THE SERVER (2026-12-23).

    cd /opt/highlightz && venv/bin/python scripts/vod_clips_check.py

Owner: "3 clips I got from a VOD scan are not playable at all" (the clip
window showed a dead player at 0:00, with Download, Edit and Post offered).

A real Twitch clip's file was put through the app on a dev machine and it
plays, so what is wrong is in the files on the server, and only the server
can say what. This reads, and changes nothing: for every clip a VOD scan made
in the last two days it prints whether the video file is there and whether a
browser can play it (ffprobe: a video track, H.264, more than a second
long). It prints no account, no email and no address.
"""

import json
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

HOURS = 48
MB = 1024 * 1024


def say(msg=""):
    print(msg, flush=True)


def ffprobe_path() -> str:
    from config.settings import settings
    ff = settings.ffmpeg_path
    return ff[:-6] + "ffprobe" if ff.endswith("ffmpeg") else "ffprobe"


def probe(path: pathlib.Path) -> dict:
    """What a browser would find in the file."""
    try:
        r = subprocess.run(
            [ffprobe_path(), "-v", "error", "-show_entries",
             "stream=codec_type,codec_name,width,height:format=duration,format_name",
             "-of", "json", str(path)],
            capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"error": f"ffprobe could not run: {exc}"}
    try:
        data = json.loads(r.stdout or "{}")
    except ValueError:
        data = {}
    streams = data.get("streams") or []
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    try:
        duration = float((data.get("format") or {}).get("duration") or 0)
    except (TypeError, ValueError):
        duration = 0.0
    said = (r.stderr or "").strip().splitlines()
    return {"error": said[-1].replace(str(path), "the file")[:120] if (r.returncode and said) else "",
            "video": video, "audio": audio, "duration": duration}


def verdict(info: dict) -> str:
    """"" when a browser can play it, else the reason it cannot."""
    if info.get("error") and not info.get("video"):
        return "not a readable video (" + info["error"] + ")"
    v = info.get("video")
    if not v:
        return "no video track"
    if (v.get("codec_name") or "") != "h264":
        return f"video is {v.get('codec_name')}, which most browsers will not play"
    if info.get("duration", 0) < 1.0:
        return f"only {info.get('duration', 0):.2f} s long"
    return ""


def kind_of(clip: dict) -> str:
    if clip.get("vod_cut"):
        return "cut from the VOD"
    if clip.get("twitch_clip_id") or clip.get("kick_clip_id"):
        return "a viewer's clip, fetched"
    return "no video expected"


def main():
    from config.settings import settings
    from src.clips import files as clip_files
    store = pathlib.Path(settings.local_storage_path)
    try:
        clips = json.loads((store / "clips.json").read_text())
    except (OSError, ValueError) as exc:
        say(f"Could not read the clips: {exc}")
        sys.exit(1)
    now = time.time()
    recent = sorted((c for c in clips if c.get("is_vod_moment")
                     and now - float(c.get("created_at") or 0) < HOURS * 3600),
                    key=lambda c: -float(c.get("created_at") or 0))
    say(f"VOD scan clips from the last {HOURS} hours: {len(recent)}")
    say()
    missing = broken = fine = none_expected = 0
    for c in recent[:80]:
        cid = str(c.get("id") or "")
        path = clip_files.path_for(cid)
        kind = kind_of(c)
        age_min = int((now - float(c.get("created_at") or 0)) / 60)
        head = (f"{cid[:8]}  {age_min:>4} min ago  {str(c.get('status') or ''):8}  "
                f"{str(c.get('channel') or '')[:16]:16}  {kind:25}")
        if path is None or not path.is_file():
            if kind == "no video expected":
                none_expected += 1
                continue
            missing += 1
            say(head + "  FILE MISSING")
            continue
        size = path.stat().st_size
        info = probe(path)
        why = verdict(info)
        v = info.get("video") or {}
        facts = (f"{size / MB:6.1f} MB  {v.get('codec_name', '?')} {v.get('width', '?')}x{v.get('height', '?')}"
                 f"  {info.get('duration', 0):5.1f} s  audio {'yes' if info.get('audio') else 'NO'}")
        if why:
            broken += 1
            say(head + "  NOT PLAYABLE: " + why + "  [" + facts + "]")
        else:
            fine += 1
            say(head + "  plays  [" + facts + "]")
    say()
    cap = settings.clip_file_max_total_mb
    try:
        total = clip_files.total_bytes() / MB
    except Exception:
        total = -1
    say(f"RESULT: {fine} play, {broken} have a file that will not play, {missing} have no file, "
        f"{none_expected} were never going to have one.")
    say(f"Clip store: {total:.0f} MB used of {cap} MB allowed.")
    say("Paste all of this to Claude.")


if __name__ == "__main__":
    main()
