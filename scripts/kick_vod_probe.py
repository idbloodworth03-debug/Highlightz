"""Read-only probe: what Kick's site answers for a VOD, its chat replay and
its viewer clips (2026-12-08, before building Kick VOD scanning). Changes
nothing. Run on the server:  venv/bin/python scripts/kick_vod_probe.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import asyncio, json
from datetime import datetime, timedelta, timezone
from src.ingestion.platform import kick as k

def keys(x):
    return sorted(x.keys())[:40] if isinstance(x, dict) else type(x).__name__

async def get(p, url, params=None):
    try:
        st, body = await p._get_json(url, headers=k._BROWSER_HEADERS, params=params)
    except Exception as exc:
        print("  FAILED", url, type(exc).__name__, exc); return None, None
    return st, body

async def main():
    p = k._client()
    slugs = ["xqc"] + [r["login"] for r in (await k.top_streams())[:2]]
    for slug in slugs:
        st, ch = await get(p, f"https://kick.com/api/v2/channels/{slug}")
        cid = (ch or {}).get("id") if isinstance(ch, dict) else None
        st, vids = await get(p, f"https://kick.com/api/v2/channels/{slug}/videos")
        lst = vids if isinstance(vids, list) else (vids or {}).get("data") if isinstance(vids, dict) else None
        print(f"{slug}: channel id {cid}, videos HTTP {st}, {len(lst) if isinstance(lst, list) else 0} videos")
        if not lst:
            print("  body:", str(vids)[:200]); continue
        v = lst[0]
        print("  video keys:", keys(v))
        print("  video:", json.dumps({x: v.get(x) for x in ("id", "uuid", "slug", "session_title", "start_time", "created_at", "duration", "source", "is_live", "livestream_id")}, default=str)[:500])
        vid = v.get("video") if isinstance(v.get("video"), dict) else {}
        uuid = v.get("uuid") or vid.get("uuid")
        print("  nested video:", json.dumps({x: vid.get(x) for x in ("id", "uuid", "livestream_id", "created_at")}, default=str)[:300])
        if uuid:
            st, one = await get(p, f"https://kick.com/api/v1/video/{uuid}")
            print(f"  /api/v1/video/{uuid} HTTP {st} keys:", keys(one))
            ls = (one or {}).get("livestream") if isinstance(one, dict) else None
            print("  its livestream:", json.dumps({x: (ls or {}).get(x) for x in ("id", "start_time", "duration", "channel_id")}, default=str)[:300])
            print("  source:", str((one or {}).get("source") if isinstance(one, dict) else "")[:160])
        start = v.get("start_time") or v.get("created_at")
        if cid and start:
            t0 = datetime.fromisoformat(str(start).replace("Z", "+00:00").replace(" ", "T"))
            if t0.tzinfo is None: t0 = t0.replace(tzinfo=timezone.utc)
            at = (t0 + timedelta(minutes=20)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
            st, chat = await get(p, f"https://kick.com/api/v2/channels/{cid}/messages", {"start_time": at})
            msgs = ((chat or {}).get("data") or {}).get("messages") if isinstance(chat, dict) else None
            print(f"  chat at {at}: HTTP {st}, {len(msgs) if isinstance(msgs, list) else 0} messages")
            if msgs:
                ts = sorted(m.get("created_at", "") for m in msgs)
                print("  chat message keys:", keys(msgs[0]), "| span:", ts[0], "->", ts[-1])
            else:
                print("  chat body:", str(chat)[:200])
        st, cl = await get(p, f"https://kick.com/api/v2/channels/{slug}/clips")
        clips = (cl or {}).get("clips") if isinstance(cl, dict) else None
        lsid = str(v.get("id") or v.get("livestream_id") or "")
        same = [c for c in (clips or []) if str(c.get("livestream_id")) == lsid]
        print(f"  clips: {len(clips or [])} recent, {len(same)} from this video's livestream {lsid}")
        if same:
            c = same[0]; print("  clip times:", {x: c.get(x) for x in ("created_at", "started_at", "vod_starts_at", "duration")})
        break
    await p.close()

asyncio.run(main())
