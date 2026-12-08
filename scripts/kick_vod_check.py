"""Read-only: why a Kick VOD link is not found by the scanner (2026-12-08).
Changes nothing. Run on the server with the link:
    venv/bin/python scripts/kick_vod_check.py https://kick.com/<channel>/videos/<id>
"""
import asyncio
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from src.ingestion.platform import kick as k  # noqa: E402
from src.vod import kick_vod  # noqa: E402


def where(obj, needle, path="$"):
    """Every place in the answer the id appears, as a path."""
    out = []
    if isinstance(obj, dict):
        for key, val in obj.items():
            out += where(val, needle, f"{path}.{key}")
    elif isinstance(obj, list):
        for i, val in enumerate(obj):
            out += where(val, needle, f"{path}[{i}]")
    elif isinstance(obj, str) and needle in obj.lower():
        out.append(path)
    return out


async def main(link: str) -> None:
    ref = kick_vod.parse_kick_vod(link)
    print("link parses as:", ref)
    if not ref:
        return
    slug, uuid = ref
    p = k._client()
    for params in (None, {"page": 2}):
        st, body = await p._get_json(f"https://kick.com/api/v2/channels/{slug}/videos",
                                     headers=k._BROWSER_HEADERS, params=params)
        rows = body if isinstance(body, list) else (body or {}).get("data") if isinstance(body, dict) else None
        print(f"\nvideos {params or ''}: HTTP {st}, {len(rows) if isinstance(rows, list) else 'no'} rows,"
              f" answer type {type(body).__name__}")
        if isinstance(body, dict):
            print("  top keys:", sorted(body.keys())[:20])
        print("  the id appears at:", where(body, uuid)[:5] or "nowhere")
        for r in (rows or [])[:12]:
            if isinstance(r, dict):
                v = r.get("video") if isinstance(r.get("video"), dict) else {}
                print("  row:", r.get("id"), "| video.uuid", v.get("uuid"), "| video.id", v.get("id"),
                      "| start", r.get("start_time"), "| live", r.get("is_live"),
                      "| dur", r.get("duration"), "| ch", r.get("channel_id"))
    for url in (f"https://kick.com/api/v1/video/{uuid}", f"https://kick.com/api/v2/video/{uuid}"):
        st, body = await p._get_json(url, headers=k._BROWSER_HEADERS)
        keys = sorted(body.keys())[:25] if isinstance(body, dict) else type(body).__name__
        print(f"\n{url}: HTTP {st}, keys {keys}")
        if isinstance(body, dict):
            ls = body.get("livestream") if isinstance(body.get("livestream"), dict) else {}
            print("  livestream:", json.dumps({x: ls.get(x) for x in ("id", "start_time", "duration",
                  "channel_id", "session_title")}, default=str)[:300])
    print("\nwhat the scanner gets:", {key: v for key, v in
          (await kick_vod.fetch_kick_vod_info(slug, uuid)).items() if key != "start"} or "nothing")
    await p.close()


asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else ""))
