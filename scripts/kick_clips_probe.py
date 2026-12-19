"""Where does Kick list a channel's clips now? (2026-12-19)

The server's check (scripts/kick_highlights_check.py) showed Kick Highlights
stopped around 15 December: the address the poller reads,
kick.com/api/v2/channels/<slug>/clips, still answers 200 but lists no clips
for busy live channels, and only years-old ones for another. Kick moved its
VODs to a newer API on 18 December; its clips have likely moved too. This
asks each likely address the way the poller asks Kick (same client, same
browser headers), for a few busy live channels, and says which one returns
today's clips and what they look like, so the fix uses an address proven
here, not a guess:

    venv/bin/python scripts/kick_clips_probe.py

Reads only. Changes nothing on the server. Ids and links print masked.
"""
import asyncio
import calendar
import pathlib
import re
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

CHANNELS = 4
CANDIDATES = [
    ("now: kick.com v2", "https://kick.com/api/v2/channels/{slug}/clips"),
    ("v2, newest first", "https://kick.com/api/v2/channels/{slug}/clips?sort=date&time=all"),
    ("v2, today", "https://kick.com/api/v2/channels/{slug}/clips?sort=date&time=day"),
    ("kick.com v1", "https://kick.com/api/v1/channels/{slug}/clips"),
    ("web.kick.com, slug", "https://web.kick.com/api/v1/channels/{slug}/clips"),
    ("web.kick.com, id", "https://web.kick.com/api/v1/channels/{cid}/clips"),
    ("web.kick.com, query", "https://web.kick.com/api/v1/clips?channel_id={cid}"),
    ("api.kick.com private", "https://api.kick.com/private/v1/channels/{slug}/clips"),
]


def _mask(s) -> str:
    return re.sub(r"[A-Za-z0-9]{8,}", lambda m: m.group(0)[:4] + "****", str(s))[:150]


def _mins(ts) -> float | None:
    """Minutes since an ISO time (any precision, Z or an offset), or None."""
    m = re.match(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.\d+)?(Z|[+-]\d\d:?\d\d)?$", str(ts or "").strip())
    if not m:
        return None
    t = calendar.timegm(time.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S"))
    off = m.group(2) or "Z"
    if off != "Z":
        sign = 1 if off[0] == "+" else -1
        hh, mm = int(off[1:3]), int(off[-2:])
        t -= sign * (hh * 3600 + mm * 60)
    return (time.time() - t) / 60


def _age(m) -> str:
    return "?" if m is None else (f"{m:.0f} min" if m < 120 else f"{m / 60:.1f} h" if m < 2880 else f"{m / 1440:.0f} days")


def _clip_list(body, depth=0):
    """The first list of clip-like objects anywhere in the answer."""
    if depth > 4:
        return None
    if isinstance(body, list) and body and all(isinstance(x, dict) for x in body[:3]):
        if any(("id" in x or "uuid" in x) and any(k in x for k in ("created_at", "createdAt", "clip_url", "video_url"))
               for x in body[:3]):
            return body
    if isinstance(body, dict):
        for k in ("clips", "data", "items", "results"):
            if k in body:
                got = _clip_list(body[k], depth + 1)
                if got is not None:
                    return got
        for v in body.values():
            if isinstance(v, (dict, list)):
                got = _clip_list(v, depth + 1)
                if got is not None:
                    return got
    if isinstance(body, list) and not body:
        return []
    return None


def _when(c: dict):
    return c.get("created_at") or c.get("createdAt") or c.get("created")


def _urls(c: dict, prefix="") -> list:
    out = []
    for k, v in c.items():
        if isinstance(v, str) and v.startswith("http"):
            out.append(f"{prefix}{k}={_mask(v)}")
        elif isinstance(v, dict) and len(prefix) < 20:
            out += _urls(v, prefix + k + ".")
    return out


async def main() -> int:
    from src.ingestion.platform import kick as k
    get = lambda url: k._client()._get_json(url, headers=k._BROWSER_HEADERS)
    found = {}
    try:
        tops = [s["login"].lower() for s in (await k.top_streams())[:CHANNELS] if s.get("login")]
        print(f"Busy live Kick channels to ask: {', '.join(tops) or '(none found)'}")
        for slug in tops:
            print(f"\n== {slug}")
            cid = ""
            try:
                st, ch = await get(f"https://kick.com/api/v2/channels/{slug}")
                cid = str((ch or {}).get("id") or "") if isinstance(ch, dict) else ""
                print(f"  channel lookup: HTTP {st}, channel id {'found' if cid else 'missing'}")
            except Exception as exc:
                print(f"  channel lookup failed: {type(exc).__name__}")
            for name, tmpl in CANDIDATES:
                if "{cid}" in tmpl and not cid:
                    print(f"  {name:22} skipped (no channel id)")
                    continue
                url = tmpl.format(slug=slug, cid=cid)
                try:
                    st, body = await get(url)
                except Exception as exc:
                    print(f"  {name:22} failed: {type(exc).__name__}: {str(exc)[:80]}")
                    continue
                clips = _clip_list(body)
                if clips is None:
                    keys = sorted(body.keys())[:6] if isinstance(body, dict) else type(body).__name__
                    print(f"  {name:22} HTTP {st}, no clip list (answer: {keys})")
                    continue
                ages = [m for m in (_mins(_when(c)) for c in clips) if m is not None]
                newest = min(ages) if ages else None
                today = sum(1 for m in ages if m <= 1440)
                print(f"  {name:22} HTTP {st}, {len(clips)} clips, newest {_age(newest)} old, {today} from the last 24 h")
                if clips:
                    c = clips[0]
                    print(f"  {'':22} fields: {sorted(c.keys())[:24]}")
                    print(f"  {'':22} id: {_mask(c.get('id') or c.get('uuid'))}   time: {str(_when(c))[:32]}")
                    for u in _urls(c)[:5]:
                        print(f"  {'':22} {u}")
                if today:
                    found[name] = found.get(name, 0) + 1
    finally:
        try:
            await k._client().close()
        except Exception:
            pass
    print()
    if found:
        best = max(found, key=found.get)
        print(f"RESULT: '{best}' lists clips from the last 24 hours ({found[best]} of {len(tops)} channels). "
              "Paste this to Claude.")
    else:
        print("RESULT: none of these addresses lists recent clips from this server. Paste this to Claude.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
