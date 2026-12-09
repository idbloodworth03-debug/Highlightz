"""Clipt's open clipping campaigns, for the Campaigns marketplace.

Owner, 2026-12-09: "I found a site called clipt.ai that runs some campaigns
they look smaller so it could be a good idea to add the to our marketplace if
possible to give our clippers even more options to pick from", and then "one
problem is there is only a few gamers on here so make sure it is known".

The marketplace is Clipt's (www.cliptai.com; clipt.ai is a different product,
an AI video maker). It has no feed or API for this, but lists its open
campaigns on a public page, read from production on 2026-12-09 as a
signed-out visitor (scripts/clipt_campaigns_check.py):

  - 200 from Vercel, about 9 KB of server-rendered HTML;
  - robots.txt allows it (only /api/, /admin and sign-in paths are not), and
    the terms say nothing about automated access;
  - under <h2>Open campaigns</h2>, one <li> per campaign: a link to the
    campaign's own page (/c/<creator>/<campaign>) whose text is its title,
    then a <p> describing it (its tags, or the start of its brief), then a
    <p> with the pay and the budget ("$1.25 per 1,000 views. Budget $1,000",
    or "Budget $1,600" alone).

So: read it every REFRESH_S and keep what was read with the time it was
read. Facts and a link out, in our own layout.

Pictures (owner, 2026-12-09: "can we get the pictures too or no?"): the list
has none, but each campaign's own page publishes a share image of its own
(og:image, www.cliptai.com/api/og/campaign?id=...: one per campaign on
production that day, `pictures` in the check script). It is what sites
publish for exactly this, a link to the page shown with its picture. Our
server reads each campaign page once a day for that address only; the
picture itself is loaded by the visitor's browser from Clipt with no
referrer, never fetched or copied by our server. One image on most pages
would be the site's default, not a campaign's, and is dropped. `gaming` marks the campaigns
built on streams or games: Clipt's are mostly music, brands and creators'
videos, and the marketplace says so and labels the few that are not.

Never wrong rather than always full, as with Reach (src/campaigns/reach.py):
a page that stops parsing leaves the last good list in place, and a list
older than STALE_S is not shown at all, so an ended campaign is never
advertised as open. Fetch failures are logged at INFO: an outside site being
down is not something to email the owner about.
"""

from __future__ import annotations

import asyncio
import html as _html
import json
import re
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import structlog

from config.settings import settings
from src.auth._jsonstore import atomic_write_json

log = structlog.get_logger(__name__)

SITE = "https://www.cliptai.com"
LIST = SITE + "/marketplace/campaigns"
REFRESH_S = 30 * 60
STALE_S = 6 * 3600
MAX_ROWS = 40
# The same name the Reach reader sends.
UA = "Mozilla/5.0 (compatible; HighlightzCampaigns/1.0; +https://highlightz.app)"
# A campaign's own page on Clipt, and nothing else, whatever the page says.
_PATH = re.compile(r"/c/[A-Za-z0-9_.-]{1,60}/[A-Za-z0-9_.-]{1,120}")
# Built on streams or games: these words in its title or description.
_GAMING = re.compile(
    r"\b(?:streams?|streamers?|streaming|twitch|kick|gameplay|gaming|gamers?|games?|esports?|gta"
    r"|fortnite|valorant|minecraft|warzone|apex|roblox|league of legends|counter-strike|cs2)\b", re.I)

# Each campaign page is read once, then again every day, for its picture.
PAGE_TTL_S = 24 * 3600
PAGE_READS_AT_ONCE = 3
_HOSTS = {"www.cliptai.com", "cliptai.com"}

_FILE = Path(settings.local_storage_path) / "clipt_campaigns.json"
# `pages`: {campaign page URL: {"at": when read, "img": its share image}}
_state: dict = {"rows": [], "checked_at": 0.0, "pages": {}}


def _text(markup: str) -> str:
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", markup))).strip()


def _money(s: str) -> float | None:
    """"$1,000" -> 1000; "$0.50" -> 0.5; "$15K" -> 15000."""
    m = re.fullmatch(r"\$\s*([\d,]+(?:\.\d+)?)\s*([KkMm]?)", s.strip())
    if not m:
        return None
    n = float(m.group(1).replace(",", ""))
    return n * {"k": 1e3, "m": 1e6}.get(m.group(2).lower(), 1)


def parse(page: str) -> list[dict]:
    """The open campaigns on Clipt's list, in its order."""
    start = page.find("Open campaigns")
    if start < 0:
        return []
    end = page.find("</ul>", start)
    block = page[start:end if end > 0 else len(page)]
    out: list[dict] = []
    seen: set[str] = set()
    for item in re.findall(r"<li\b[^>]*>(.*?)</li>", block, re.S):
        a = re.search(r'<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>', item, re.S)
        if not a:
            continue
        path = _html.unescape(a.group(1)).strip()
        if not _PATH.fullmatch(path) or path in seen:
            continue
        title = _text(a.group(2))[:140]
        if not title:
            continue
        paras = [_text(p) for p in re.findall(r"<p\b[^>]*>(.*?)</p>", item, re.S)]
        money = next((p for p in paras if "Budget" in p or "per 1,000" in p), "")
        about = next((p for p in paras if p and p != money), "")[:220]
        rate = re.search(r"(\$\s*[\d,]+(?:\.\d+)?)\s*per 1,000 views", money)
        budget = re.search(r"Budget\s*(\$\s*[\d,]+(?:\.\d+)?\s*[KkMm]?)", money)
        seen.add(path)
        out.append({"title": title, "about": about, "url": SITE + path,
                    "rate": _money(rate.group(1)) if rate else None,
                    "budget": _money(budget.group(1)) if budget else None,
                    "gaming": bool(_GAMING.search(title + " " + about))})
        if len(out) >= MAX_ROWS:
            break
    return out


def share_image(page: str) -> str:
    """A campaign page's own share image, https and on Clipt's site, or ""."""
    m = (re.search(r'<meta[^>]+(?:property|name)="og:image"[^>]+content="([^"]+)"', page)
         or re.search(r'<meta[^>]+content="([^"]+)"[^>]+(?:property|name)="og:image"', page))
    if not m:
        return ""
    url = _html.unescape(m.group(1)).strip()
    p = urlsplit(url)
    return url if p.scheme == "https" and p.hostname in _HOSTS else ""


def _site_default_images(pages: dict) -> set[str]:
    """An image on most of the pages is the site's own, not a campaign's."""
    seen: dict[str, int] = {}
    for v in pages.values():
        if v.get("img"):
            seen[v["img"]] = seen.get(v["img"], 0) + 1
    return {u for u, n in seen.items() if n >= 3 and n * 2 > len(pages)}


def attach_images(rows_: list[dict], pages: dict) -> list[dict]:
    default = _site_default_images(pages)
    for r in rows_:
        img = (pages.get(r["url"]) or {}).get("img", "")
        r["image"] = "" if img in default else img
    return rows_


async def _read_pages(get, rows_: list[dict]) -> None:
    """Each campaign's page, read when new or a day old, for its picture."""
    now = time.time()
    pages = _state.setdefault("pages", {})
    todo = [r for r in rows_ if now - (pages.get(r["url"]) or {}).get("at", 0) > PAGE_TTL_S]
    gate = asyncio.Semaphore(PAGE_READS_AT_ONCE)

    async def one(r: dict) -> None:
        async with gate:
            page = await get(r["url"]) if urlsplit(r["url"]).hostname in _HOSTS else ""
            if page:                             # an unreadable page is tried again next time
                pages[r["url"]] = {"at": now, "img": share_image(page)}
    await asyncio.gather(*(one(r) for r in todo))
    live = {r["url"] for r in rows_}
    for url in [u for u in pages if u not in live and now - pages[u].get("at", 0) > PAGE_TTL_S]:
        pages.pop(url, None)                     # ended campaigns, a day after they end


def rows(now: float | None = None) -> dict:
    """What the marketplace shows: nothing when the last good read is stale."""
    now = time.time() if now is None else now
    fresh = now - _state["checked_at"] < STALE_S
    return {"rows": _state["rows"] if fresh else [], "checked_at": _state["checked_at"] if fresh else 0}


def load() -> None:
    try:
        d = json.loads(_FILE.read_text())
        if isinstance(d.get("rows"), list):
            _state.update(rows=d["rows"], checked_at=float(d.get("checked_at") or 0),
                          pages=d.get("pages") if isinstance(d.get("pages"), dict) else {})
    except (OSError, ValueError):
        pass


async def _get(client: httpx.AsyncClient, url: str) -> str:
    try:
        r = await client.get(url)
        if r.status_code == 200 and "html" in r.headers.get("content-type", ""):
            return r.text
        log.info("clipt_campaigns_fetch", url=url, status=r.status_code)
    except httpx.HTTPError as exc:
        log.info("clipt_campaigns_fetch", url=url, error=type(exc).__name__)
    return ""


async def refresh(get=None) -> bool:
    """Read the list once. True when what the marketplace shows changed.
    `get(url) -> html` stands in for the network in tests."""
    if get is None:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True,
                                     headers={"User-Agent": UA}) as client:
            return await _refresh(lambda url: _get(client, url))
    return await _refresh(get)


async def _refresh(get) -> bool:
    page = await get(LIST)
    new = parse(page)
    if not new:
        # Down or changed shape: keep the last good list (it goes stale on its
        # own after STALE_S) rather than empty a working section.
        log.info("clipt_campaigns_empty", bytes=len(page))
        return False
    await _read_pages(get, new)
    attach_images(new, _state["pages"])
    before = rows()
    _state.update(rows=new, checked_at=time.time())
    try:
        _FILE.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(_FILE, _state)
    except OSError:
        pass
    log.info("clipt_campaigns_read", count=len(new), gaming=sum(1 for r in new if r["gaming"]),
             with_picture=sum(1 for r in new if r.get("image")))
    return before["rows"] != new or not before["checked_at"]
