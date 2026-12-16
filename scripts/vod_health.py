"""Read-only: how well the VOD scanner is really doing on this box (2026-12-16).

Owner: "make sure the VOD scanner is working very well before it was not
working the best". Before anything is changed, this collects the facts that
only production has. It changes nothing: it reads the journal, and scans a
short stretch of a real Twitch and a real Kick VOD without saving anything.

    venv/bin/python scripts/vod_health.py            # last 30 days of scans + live checks
    venv/bin/python scripts/vod_health.py --days=7
    venv/bin/python scripts/vod_health.py --no-live  # the journal only

Three parts:
  1. SCANS PEOPLE RAN: from the journal. How many started, finished, failed
     (and why), never finished; how long they took; how many found nothing.
  2. TWITCH, LIVE: the first 20 minutes of a busy channel's latest VOD, through
     scripts/verify_vod_scan.py, and how long a full hour would take.
  3. KICK, LIVE: the first 10 minutes of chat of a busy Kick channel's latest
     VOD: messages, time, refusals.
"""
import asyncio
import json
import pathlib
import statistics
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DAYS = 30
for a in sys.argv[1:]:
    if a.startswith("--days="):
        DAYS = int(a.split("=", 1)[1])
LIVE = "--no-live" not in sys.argv


def _ts(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def journal():
    print("=" * 72)
    print(f"1. SCANS PEOPLE RAN (last {DAYS} days, from the journal)")
    print("=" * 72)
    try:
        out = subprocess.run(["journalctl", "-u", "highlightz", "--since", f"{DAYS} days ago",
                              "-o", "cat", "--no-pager"], capture_output=True, text=True, timeout=300).stdout
    except Exception as exc:
        print(f"  could not read the journal: {exc}")
        return
    want = {"vod_analysis_started", "vod_analysis_complete", "vod_analysis_error", "vod_gql_failed",
            "vod_gql_parse_error", "kick_vod_chat_refused", "kick_vod_list_unusable", "vod_percentile_topup",
            "vod_cancelled", "vod_moments_trimmed"}
    rows = []
    for line in out.splitlines():
        if '"event"' not in line or "vod" not in line:
            continue
        try:
            d = json.loads(line[line.index("{"):])
        except Exception:
            continue
        if d.get("event") in want:
            rows.append(d)
    if not rows:
        print("  no VOD scan lines in the journal for this period (journal may be shorter than that)")
        return
    first = min((_ts(r.get("timestamp")) or 9e18) for r in rows)
    print(f"  journal reaches back to {datetime.fromtimestamp(first).strftime('%Y-%m-%d') if first < 9e18 else '?'}")
    started = [r for r in rows if r["event"] == "vod_analysis_started"]
    done = [r for r in rows if r["event"] == "vod_analysis_complete"]
    errs = [r for r in rows if r["event"] == "vod_analysis_error"]
    kick = lambda v: "-" in str(v or "")
    print(f"  started {len(started)}  (Twitch {sum(1 for r in started if not kick(r.get('vod_id')))}, "
          f"Kick {sum(1 for r in started if kick(r.get('vod_id')))}, free scans {sum(1 for r in started if r.get('free'))})")
    print(f"  finished {len(done)}   failed {len(errs)}   "
          f"never finished (cancelled or cut off by a restart) {max(0, len(started) - len(done) - len(errs))}")
    if errs:
        print("  why they failed:")
        for msg, n in Counter(str(r.get("error", ""))[:90] for r in errs).most_common(8):
            print(f"    {n:3d}x  {msg}")
    # How long: started -> complete, matched by vod id in order.
    t0 = defaultdict(list)
    for r in started:
        t0[str(r.get("vod_id"))].append(_ts(r.get("timestamp")))
    took = []
    for r in done:
        lst = t0.get(str(r.get("vod_id"))) or []
        end = _ts(r.get("timestamp"))
        if lst and end:
            st = lst.pop(0)
            if st and end >= st:
                took.append((end - st, kick(r.get("vod_id"))))
    for name, flag in (("Twitch", False), ("Kick", True)):
        mins = [t / 60 for t, k in took if k == flag]
        if mins:
            print(f"  {name} scan time: median {statistics.median(mins):.1f} min, longest {max(mins):.1f} min ({len(mins)} scans)")
    if done:
        mom = [int(r.get("moments") or 0) for r in done]
        msgs = [int(r.get("total_messages") or 0) for r in done if r.get("total_messages") is not None]
        print(f"  moments per scan: median {statistics.median(mom):.0f}, found NOTHING in {sum(1 for m in mom if m == 0)} of {len(mom)}")
        if msgs:
            print(f"  chat messages read per scan: median {statistics.median(msgs):,.0f}, fewest {min(msgs):,}")
            low = sum(1 for m in msgs if m < 200)
            if low:
                print(f"  {low} scan(s) read under 200 messages (a fetch that stopped early looks like this)")
    for ev, label in (("vod_gql_failed", "Twitch chat requests refused"), ("vod_gql_parse_error", "Twitch chat answers not understood"),
                      ("kick_vod_chat_refused", "Kick chat refusals"), ("kick_vod_list_unusable", "Kick VOD list unusable"),
                      ("vod_percentile_topup", "scans topped up from the VOD's own best seconds")):
        n = sum(1 for r in rows if r["event"] == ev)
        if n:
            print(f"  {label}: {n}")


async def _twitch_vod():
    from src.output import twitch_clips
    from src.vod.analyzer import latest_twitch_vod
    for s in (await twitch_clips.get_top_streams(10)) or []:
        v = await latest_twitch_vod(s["login"])
        if v:
            return s["login"], v
    return None, None


def twitch_live():
    print()
    print("=" * 72)
    print("2. TWITCH, LIVE: the first 20 minutes of a busy channel's latest VOD")
    print("=" * 72)
    login, v = asyncio.run(_twitch_vod())
    if not v:
        print("  could not find a busy channel with a VOD (Twitch credentials?)")
        return
    print(f"  channel {login}: {v['url']}  ({v['duration'] / 3600:.1f} h)")
    t = time.time()
    r = subprocess.run([sys.executable, str(ROOT / "scripts/verify_vod_scan.py"), v["url"], "--minutes=20"],
                       capture_output=True, text=True, timeout=1800)
    took = time.time() - t
    keep = [l for l in r.stdout.splitlines() if l.strip().startswith(("PASS", "FAIL", "..")) or "score=" in l
            or "VOD SCANNER" in l or "VOD:" in l]
    for l in keep:
        print("  " + l.strip())
    if r.returncode != 0 and r.stderr:
        print("  stderr: " + r.stderr.strip().splitlines()[-1][:200])
    print(f"  20 minutes of VOD took {took:.0f} s, so about {took * 3 / 60:.1f} min per hour of a stream this busy")


async def _kick():
    from src.ingestion.platform import kick as k
    from src.vod import kick_vod
    for s in (await k.top_streams())[:6]:
        v = await kick_vod.latest_kick_vod(s["login"])
        ref = kick_vod.parse_kick_vod(v.get("url", "")) if v else None
        if not ref:
            continue
        info = await kick_vod.fetch_kick_vod_info(*ref)
        if not info:
            continue
        print(f"  channel {s['login']}: {v['url']}  ({info['duration'] / 3600:.1f} h)")
        t = time.time()
        try:
            msgs = await kick_vod.fetch_kick_vod_chat(info["channel_id"], info["start"], 600.0)
            took = time.time() - t
            print(f"  PASS  10 minutes of chat: {len(msgs):,} messages in {took:.0f} s, "
                  f"so about {took * 6 / 60:.1f} min per hour of stream")
        except kick_vod.KickRefused as exc:
            print(f"  FAIL  Kick refused the chat after {time.time() - t:.0f} s: {exc}")
        return
    print("  could not find a busy Kick channel with a VOD listed")


def kick_live():
    print()
    print("=" * 72)
    print("3. KICK, LIVE: the first 10 minutes of a busy channel's latest VOD chat")
    print("=" * 72)
    asyncio.run(_kick())


journal()
if LIVE:
    try:
        twitch_live()
    except Exception as exc:
        print(f"  Twitch check failed: {type(exc).__name__}: {exc}")
    try:
        kick_live()
    except Exception as exc:
        print(f"  Kick check failed: {type(exc).__name__}: {exc}")
print("\nNothing was changed.")
