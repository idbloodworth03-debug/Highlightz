"""Can this server watch YouTube Live? Run it ON THE SERVER (2026-12-16).

    cd /opt/highlightz && venv/bin/python scripts/youtube_live_check.py

YouTube refuses many servers in data centres ("sign in to confirm you're not
a bot"), and whether it refuses THIS one decides how YouTube Live gets built.
So before anything is switched on, this runs the real code against a channel
that is live around the clock:

  1. the live page   src/ingestion/platform/youtube.py: is it live, which video
  2. the video       streamlink, as the clip recorder runs it, for 12 seconds
  3. the chat        src/chat/platform/youtube_chat.py, for 20 seconds

Changes nothing and needs no restart. Takes about a minute. An optional
argument checks a channel of your own (an @handle or a UC... channel id).

Signed in (2026-12-16): when scripts/youtube_signin.py has saved a spare
account's cookies, every step sends them, and the first line says so.
"""

import asyncio
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Public channels that broadcast all day, every day. The first one live is used.
ALWAYS_LIVE = ["LofiGirl", "SkyNews", "aljazeeraenglish", "ABCNews"]


def say(msg=""):
    print(msg, flush=True)


async def step_page(channels):
    from src.ingestion.platform.youtube import YouTubePlatform
    yt = YouTubePlatform()
    failed = 0
    try:
        for ch in channels:
            try:
                page = await yt.read_live_page(ch)
            except Exception as exc:
                failed += 1
                say(f"   @{ch}: could not load the page ({type(exc).__name__}: {exc})")
                continue
            state = page["state"]
            if state == "live":
                say(f"   @{ch}: LIVE, video {page['video_id']}, {page.get('viewers', 0):,} watching")
                say(f"   title: {page.get('title', '')[:80]}")
                return page, None
            say(f"   @{ch}: {state} ({page.get('reason', '')})")
            if state in ("blocked", "unknown"):
                return None, page
        if failed == len(channels):
            return None, {"state": "unreachable"}
        return None, None
    finally:
        await yt.close()


def streamlink_bin():
    from config.settings import settings
    sl = settings.streamlink_path
    if shutil.which(sl):
        return shutil.which(sl)
    beside = pathlib.Path(sys.executable).parent / "streamlink"
    return str(beside) if beside.exists() else None


def step_video(video_id):
    from config.settings import settings
    from src.ingestion.platform.youtube import load_cookies, streamlink_config
    sl = streamlink_bin()
    if not sl:
        say("   streamlink is not installed where the server looks for it")
        return False
    url = f"https://www.youtube.com/watch?v={video_id}"
    work = pathlib.Path(tempfile.mkdtemp())
    out = work / "yt.ts"
    cmd = [sl]
    cookies = load_cookies()
    if cookies:
        # In a file, not on the command line, where `ps` would show them.
        cmd += ["--config", str(streamlink_config(cookies, work / "streamlink.conf"))]
    cmd += ["--loglevel", "warning", "--hls-duration", "00:00:12",
            "-o", str(out), url, settings.clip_capture_quality]
    t0 = time.time()
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
    except subprocess.TimeoutExpired:
        say("   streamlink ran for 90 seconds without finishing")
        return False
    size = out.stat().st_size if out.exists() else 0
    shutil.rmtree(work, ignore_errors=True)
    if size > 100_000:
        say(f"   recorded {size / 1e6:.1f} MB in {time.time() - t0:.0f} s (quality {settings.clip_capture_quality})")
        return True
    say(f"   nothing recorded (exit {r.returncode})")
    for line in (r.stderr or r.stdout or "").strip().splitlines()[-6:]:
        say(f"     {line[:200]}")
    return False


async def step_chat(video_id, seconds=20):
    from src.chat.platform.youtube_chat import YouTubeChatMonitor
    hype = []

    async def on_message(author, text):
        pass

    mon = YouTubeChatMonitor(video_id, on_message, hype_cb=lambda n: hype.append(n))
    task = asyncio.create_task(mon.run())
    for i in range(seconds):
        await asyncio.sleep(1)
        if task.done():
            break
        if i % 5 == 4:
            say(f"   {i + 1:>2} s: {mon.received} messages")
    mon.stop()
    try:
        await asyncio.wait_for(task, timeout=5)
    except (asyncio.TimeoutError, Exception) as exc:
        if not isinstance(exc, asyncio.TimeoutError):
            say(f"   the chat reader stopped with {type(exc).__name__}: {exc}")
    say(f"   {mon.received} messages and {len(hype)} Super Chats or memberships in {seconds} s")
    return mon.received > 0


async def main():
    from src.ingestion.platform.youtube import cookies_path, is_signed_in, load_cookies
    channels = [a.lstrip("@") for a in sys.argv[1:]] or ALWAYS_LIVE
    say("YouTube Live check, run from this server")
    cookies = load_cookies()
    if cookies and is_signed_in(cookies):
        say(f"Signed in: yes, with the spare account's cookies ({len(cookies)} of them)")
    elif cookies:
        say("Signed in: NO. The saved cookies are from a signed-out browser: run youtube_signin.py again")
    else:
        say(f"Signed in: no (no cookies saved at {cookies_path()})")
    say()
    say("1. The live page")
    page, problem = await step_page(channels)
    if not page:
        say()
        if problem and problem["state"] == "unreachable":
            say("RESULT: this server could not reach YouTube at all. Paste this to Claude.")
        elif problem and problem["state"] == "blocked":
            if cookies:
                say("RESULT: YouTube is refusing this server even signed in. Paste this to Claude.")
            else:
                say("RESULT: YouTube is refusing this server (its bot check).")
                say("YouTube Live cannot be watched from here as things stand. Paste this to Claude.")
        elif problem:
            say("RESULT: the page came back in a shape the code does not read. Paste this to Claude.")
        else:
            say("RESULT: none of the channels were live just now. Try again in a few minutes.")
        return
    say()
    say("2. The video (streamlink, 12 seconds)")
    video_ok = step_video(page["video_id"])
    say()
    say("3. The chat (20 seconds)")
    chat_ok = await step_chat(page["video_id"])
    say()
    if video_ok and chat_ok:
        say("RESULT: YouTube Live works from this server: page, video and chat. Paste this to Claude.")
    else:
        parts = [n for n, ok in (("video", video_ok), ("chat", chat_ok)) if not ok]
        say(f"RESULT: the page works, but the {' and '.join(parts)} did not. Paste this to Claude.")


if __name__ == "__main__":
    os.environ.setdefault("PYTHONWARNINGS", "ignore")
    asyncio.run(main())
