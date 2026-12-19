"""Are Kick Highlights reaching Clip Review? (2026-12-18)

Owner: "are kick highlight clips working I dont see it working". Kick
Highlights are viewer clips read from Kick's own clips list
(`kick.recent_clips`, polled by `stream_worker._record_kick_clips` every 90 s
per live Kick channel). Kick has no official clips API and changed its VOD
API on this same day, so every step is checked here, on the box that polls:

    venv/bin/python scripts/kick_highlights_check.py

  1. Is CLIP_FETCH_ENABLED on? (Kick Highlights are only offered while it is.)
  2. What has been delivered: Kick Highlights stored, newest, last 24 h and
     7 days (Twitch's beside them for comparison), and which Kick channels
     are being watched.
  3. The poller's own log lines in the last 24 h (`kick_clips_unusable`).
  4. Kick's clips list, asked exactly as the poller asks, for the watched
     Kick channels first, then busy live ones: the HTTP status, how many
     clips, how many pass the shape check, how old the newest is, and for a
     refused clip which check refused it (ids and links shown masked).
  5. One accepted clip's video, copied with the exact command a Kick
     Highlight's video is fetched with (fetch._argv) into a TEMPORARY folder,
     never the clip store: its length and size are printed, then it is
     deleted. A pass here means the whole path works on this server.

Reads only. Changes nothing on the server, and prints no account names.
"""
import asyncio
import json
import pathlib
import re
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

MAX_CHANNELS = 6


def _mask(s: str) -> str:
    """Long ids and tokens as stars, so the shape shows and nothing else."""
    return re.sub(r"[A-Za-z0-9]{8,}", lambda m: m.group(0)[:4] + "*" * 4, str(s))[:140]


def _mins(ts) -> float | None:
    """How many minutes ago a Kick clip time was, or None if unreadable."""
    import calendar
    from src.ingestion.platform import kick as k
    norm = k._clip_ts(ts)
    if not norm:
        return None
    return (time.time() - calendar.timegm(time.strptime(norm, "%Y-%m-%dT%H:%M:%SZ"))) / 60


def _age(ts) -> str:
    m = _mins(ts)
    return "?" if m is None else (f"{m:.0f} min" if m < 120 else f"{m / 60:.1f} h")


def _why_refused(c: dict, slug: str) -> str:
    """Which of _clip_row's checks a clip fails, in its order."""
    from src.ingestion.platform import kick as k
    cid = str(c.get("id") or "")
    video = str(c.get("video_url") or c.get("clip_url") or "")
    if not k.CLIP_ID_RE.match(cid):
        return f"id shape: {_mask(cid) or '(none)'} (expected clip_ + 10 to 40 letters/digits)"
    if not k.clip_video_ok(video):
        return f"video link shape: {_mask(video) or '(none)'} (expected clips.kick.com/clips/.../clip_.../*.m3u8)"
    if not k._clip_ts(c.get("created_at")):
        return f"time shape: {str(c.get('created_at'))[:40]!r} (expected UTC ending Z or +00:00)"
    if "private" in str(c.get("privacy") or "").lower():
        return "private clip (dropped on purpose)"
    ch = c.get("channel") if isinstance(c.get("channel"), dict) else {}
    if ch.get("slug") and str(ch["slug"]).lower() != slug:
        return f"another channel's clip ({ch.get('slug')})"
    return "accepted"


def delivered() -> list[str]:
    """Kick Highlights already in the clip store, and the Kick channels watched."""
    from config.settings import settings
    store = pathlib.Path(settings.local_storage_path)
    out = []
    try:
        clips = json.loads((store / "clips.json").read_text())
    except Exception as exc:
        print(f"  could not read clips.json ({exc})")
        clips = []
    now = time.time()

    def summary(rows, name):
        ts = sorted(float(c.get("created_at") or 0) for c in rows)
        day = sum(1 for t in ts if now - t < 86400)
        week = sum(1 for t in ts if now - t < 7 * 86400)
        newest = (f"{(now - ts[-1]) / 3600:.1f} h ago" if ts and ts[-1] else "never")
        print(f"  {name}: {len(rows)} stored, {day} in the last 24 h, {week} in 7 days, newest {newest}")
    kick_h = [c for c in clips if c.get("platform") == "kick" and c.get("suggested")]
    twitch_h = [c for c in clips if c.get("platform", "twitch") == "twitch" and c.get("suggested")]
    summary(kick_h, "Kick Highlights")
    summary(twitch_h, "Twitch Highlights")
    try:
        streams = json.loads((store / "streams.json").read_text())
    except Exception:
        streams = []
    kick_ch = sorted({str(s.get("channel") or "").lower() for s in streams
                      if s.get("platform") == "kick" and s.get("channel")})
    print(f"  Kick channels being watched: {len(kick_ch)}"
          + (f" ({', '.join(kick_ch[:10])}{' ...' if len(kick_ch) > 10 else ''})" if kick_ch else ""))
    out.extend(kick_ch)
    return out


def journal() -> None:
    try:
        r = subprocess.run(["journalctl", "-u", "highlightz", "--since", "-24h", "-o", "cat", "--no-pager"],
                           capture_output=True, text=True, timeout=60)
    except Exception as exc:
        print(f"  could not read the journal ({exc})")
        return
    lines = [ln for ln in (r.stdout or "").splitlines() if "kick_clips_unusable" in ln]
    print(f"  'kick_clips_unusable' lines in the last 24 h: {len(lines)}")
    statuses = {}
    for ln in lines:
        m = re.search(r"status[=\": ]+(\w+)", ln)
        statuses[m.group(1) if m else "?"] = statuses.get(m.group(1) if m else "?", 0) + 1
    if statuses:
        print("  by HTTP status: " + ", ".join(f"{k} x{v}" for k, v in sorted(statuses.items())))


async def ask_kick(watched: list[str]) -> dict:
    from src.ingestion.platform import kick as k
    seen = {"asked": 0, "ok": 0, "clips": 0, "accepted": 0, "fresh": 0, "reasons": {}, "statuses": {}, "sample": None, "day": 0}
    try:
        chans = list(watched)
        try:
            for s in (await k.top_streams())[:MAX_CHANNELS]:
                if s.get("login") and s["login"].lower() not in chans:
                    chans.append(s["login"].lower())
        except Exception as exc:
            print(f"  (could not list busy Kick channels: {exc})")
        for slug in chans[:MAX_CHANNELS]:
            seen["asked"] += 1
            try:
                st, body = await k._client()._get_json(k.KICK_SITE_CLIPS.format(slug=slug),
                                                       headers=k._BROWSER_HEADERS)
            except Exception as exc:
                print(f"  {slug}: request failed ({type(exc).__name__}: {exc})")
                seen["statuses"]["error"] = seen["statuses"].get("error", 0) + 1
                continue
            seen["statuses"][str(st)] = seen["statuses"].get(str(st), 0) + 1
            raw = body.get("clips") if isinstance(body, dict) else None
            if isinstance(raw, dict):
                raw = raw.get("data")
            if st != 200 or not isinstance(raw, list):
                keys = sorted(body.keys())[:8] if isinstance(body, dict) else type(body).__name__
                print(f"  {slug}: HTTP {st}, no clip list (answer: {keys})")
                continue
            seen["ok"] += 1
            raw = [c for c in raw if isinstance(c, dict)]
            rows = [r for r in (k._clip_row(c, slug) for c in raw) if r]
            seen["clips"] += len(raw)
            seen["accepted"] += len(rows)
            if rows and not seen["sample"]:
                seen["sample"] = (slug, rows[0]["embed_url"])
            newest = _age(raw[0].get("created_at")) if raw else "-"
            fresh = sum(1 for c in raw if (_mins(c.get("created_at")) or 1e9) <= 30)
            seen["fresh"] += fresh
            # Fresh, not just present: on 2026-12-19 this list answered with
            # years-old clips and the old check called that working.
            seen["day"] += sum(1 for c in raw if (_mins(c.get("created_at")) or 1e9) <= 1440)
            print(f"  {slug}: HTTP 200, {len(raw)} clips listed, {len(rows)} pass the check, "
                  f"newest {newest} old, {fresh} from the last 30 min")
            for c in raw:
                why = _why_refused(c, slug)
                if why != "accepted":
                    seen["reasons"][why.split(":")[0]] = seen["reasons"].get(why.split(":")[0], 0) + 1
            first_bad = next((c for c in raw if _why_refused(c, slug) != "accepted"), None)
            if first_bad is not None:
                print(f"    refused, e.g.: {_why_refused(first_bad, slug)}")
                print(f"    a clip's fields: {sorted(first_bad.keys())[:20]}")
        return seen
    finally:
        try:
            await k._client().close()
        except Exception:
            pass


def fetch_one(sample) -> str:
    """Copy one Kick clip's video the way a Highlight's is fetched. Returns
    "ok" or why not."""
    import tempfile
    from config.settings import settings
    from src.clips import fetch
    slug, url = sample
    with tempfile.TemporaryDirectory() as tmp:
        part = pathlib.Path(tmp) / "clip.mp4"
        t = time.time()
        try:
            r = subprocess.run(fetch._argv(url, part, True), capture_output=True, text=True,
                               timeout=settings.clip_fetch_timeout_s)
        except subprocess.TimeoutExpired:
            return f"timed out after {settings.clip_fetch_timeout_s} s"
        took = time.time() - t
        if r.returncode != 0 or not part.is_file() or part.stat().st_size == 0:
            return f"ffmpeg exited {r.returncode}: " + ((r.stderr or "").strip()[-300:] or "(no output)")
        p = subprocess.run([getattr(settings, "ffprobe_path", "ffprobe"), "-v", "error", "-show_entries",
                            "format=duration:stream=codec_type,width,height", "-of", "compact", str(part)],
                           capture_output=True, text=True, timeout=60)
        info = " ".join(ln for ln in p.stdout.splitlines() if ln)
        print(f"  {slug}: copied in {took:.1f} s, {part.stat().st_size / 1e6:.1f} MB ({info})")
        return "ok"


def main() -> int:
    from src.clips import fetch
    print("1. The switch")
    on = fetch.enabled()
    print(f"  CLIP_FETCH_ENABLED: {'on' if on else 'OFF'}")
    print()
    print("2. What has been delivered")
    watched = delivered()
    print()
    print("3. The poller's errors")
    journal()
    print()
    print("4. Kick's clips list, asked the way the poller asks")
    seen = asyncio.run(ask_kick(watched))
    print()
    print("5. One clip's video, fetched the way a Highlight's is")
    got = fetch_one(seen["sample"]) if seen["sample"] else "no clip passed the check, so none was tried"
    if got != "ok":
        print(f"  not fetched: {got}")
    print()
    if not on:
        print("RESULT: Kick Highlights are off because CLIP_FETCH_ENABLED is off. Nothing is broken; it is switched off.")
    elif seen["ok"] == 0:
        print(f"RESULT: Kick refuses the clips list from this server (answers: {seen['statuses']}). "
              "Kick changed or blocked that endpoint. Paste this to Claude.")
    elif seen["clips"] and seen["accepted"] == 0:
        print(f"RESULT: Kick answers, but every clip is refused by our check ({seen['reasons']}). "
              "Kick changed its clip format. Paste this to Claude.")
    elif seen["day"] == 0:
        print("RESULT: NOT WORKING. Kick's clips list answers, but nothing in it is from the last 24 hours, even for "
              "busy live channels. Kick has moved its clips. Run venv/bin/python scripts/kick_clips_probe.py and "
              "paste it to Claude.")
    elif got != "ok":
        print(f"RESULT: Kick's list works, but the clip video could not be fetched ({got[:120]}). "
              "Highlights would arrive without a video. Paste this to Claude.")
    elif not watched:
        print("RESULT: Kick's list works, but no account is watching a Kick channel, so there is nothing to deliver.")
    else:
        print("RESULT: Kick Highlights work on this server: the list answers, clips pass the check and the video "
              "copies. If none show up, the Kick channel was not live (a Highlight lands about 3 minutes after someone "
              "clips it, only while the channel is live). Paste this to Claude.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
