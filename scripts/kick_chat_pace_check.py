"""Read-only: how fast Kick's VOD chat replay may be asked before it refuses,
and what the refusal is (2026-12-08). At most 30 requests, slow first, and it
stops a round at the first refusal. Changes nothing. Run on the server:
    venv/bin/python scripts/kick_chat_pace_check.py https://kick.com/<channel>/videos/<id>
"""
import asyncio
import pathlib
import sys
import time
from datetime import timedelta

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import aiohttp  # noqa: E402

from src.ingestion.platform import kick as k  # noqa: E402
from src.vod import kick_vod  # noqa: E402


async def main(link: str) -> None:
    ref = kick_vod.parse_kick_vod(link)
    info = await kick_vod.fetch_kick_vod_info(*ref) if ref else {}
    await k._client().close()
    if not info:
        print("VOD not found:", link)
        return
    print(f"VOD found: livestream {info['livestream_id']}, channel {info['channel_id']}, "
          f"{info['duration'] / 60:.0f} min")
    url = f"https://kick.com/api/v2/channels/{info['channel_id']}/messages"
    at = 600.0
    async with aiohttp.ClientSession() as s:
        for per_second in (1, 2, 4):
            gap = 1.0 / per_second
            print(f"\n{per_second} a second:")
            codes = []
            for i in range(10):
                t0 = time.monotonic()
                params = {"start_time": kick_vod._iso(info["start"] + timedelta(seconds=at))}
                async with s.get(url, headers=k._BROWSER_HEADERS, params=params,
                                 timeout=aiohttp.ClientTimeout(total=20)) as r:
                    body = await r.text()
                    codes.append(r.status)
                    if r.status != 200:
                        h = r.headers
                        print(f"  request {i + 1}: HTTP {r.status} | retry-after {h.get('Retry-After')}"
                              f" | server {h.get('Server')} | cf-mitigated {h.get('cf-mitigated')}"
                              f" | content-type {h.get('Content-Type')}")
                        print("  body:", " ".join(body.split())[:200])
                        break
                at += 5.0
                await asyncio.sleep(max(0.0, gap - (time.monotonic() - t0)))
            print(f"  answers: {codes}")
            await asyncio.sleep(15)


asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else ""))
