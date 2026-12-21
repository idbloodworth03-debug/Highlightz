"""Reach's live clipping campaigns, for the Campaigns marketplace.

Owner, 2026-12-08: "is there a way we can show people in the clipping
marketplace current clipping campaigns that are going on in reach so people can
clip them. This would help with showing people how they can earn money
clipping".

Reach (reachclipping.com, the marketplace the blog calls the strongest fit for
streamer clips) has no feed or API, but publishes its live campaigns on two
public pages, both read from production on 2026-12-08 as a signed-out visitor
(scripts/reach_campaigns_check.py):

  - reachclipping.com/campaigns, Reach's own site: one link per campaign
    (/Ohnepixel, /ClixmasJBL ...) whose text is "Live", the streamer or brand,
    the title, a figure Reach calls "MVR", and "$10,000 budget";
  - reachclipping.whop.site/campaigns, its storefront on Whop: one link per
    campaign to its Content Rewards page, whose text has the title, the pay
    ("$1 / 1K views", or "Prize pool") and the budget used ("$90 of $15K").

So: read both every REFRESH_S, take the live campaigns from Reach's own list,
add the pay and budget used from the storefront by title, and keep what was
read with the time it was read. Facts, the campaign's picture and a link out,
in our own layout, none of Reach's wording beyond the campaign's own title.
The picture (owner, 2026-12-08: "they all have pictures on the site is it
possible to get those pictures?") is the one Reach's list shows on the card,
else the campaign page's own share image (og:image, published for exactly
this: a link to the page shown with its picture). Loaded by the browser from
Reach with no referrer; never copied to our server. MVR is
not shown: nothing published says what it stands for.

MISSING THE NEWEST (owner, 2026-12-21: "our marketplace is missing a lot of
the new campaigns I need this to be fixed so we are constantly covering the
newest reach clipping campaigns"). Read that day from this box: Reach's own
list (37 live) lagged its campaigns on Content Rewards. The six newest, among
them the $20,000 TFUE Tournament campaign launched the day before, were only
on the storefront and on Content Rewards' Reach page, and merge() used the
storefront for pay figures alone, so a campaign Reach had not yet put on its
own list never showed. Now three lists are read and joined, nothing dropped:

  - contentrewards.com/c/reach, Reach's profile on Content Rewards: every
    live campaign as data in the page (id, title, launch time, budget, spent,
    rate or pool, picture), newest first, `nextCursor` null when that is all
    (CR_LIST, parse_cr);
  - the storefront, whose cards link the same Content Rewards ids;
  - Reach's own list, which names the streamer and has the Reach page.

One row per campaign (the Content Rewards id where there is one, else the
same words in the title and the same budget: `same_campaign`), newest first
(the launch time; a campaign with none counts from when it first appeared
here, unless it was there on the first read), read every REFRESH_S.

Never wrong rather than always full: a page that stops parsing leaves the last
good list in place, and a list older than STALE_S is not shown at all, so an
ended campaign is never advertised as live. Fetch failures are logged at INFO:
an outside site being down is not something to email the owner about
(src/alerts turns a repeating warning into email).
"""

from __future__ import annotations

import asyncio
import html as _html
import json
import re
import time
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import httpx
import structlog

from config.settings import settings
from src.auth._jsonstore import atomic_write_json

log = structlog.get_logger(__name__)

REACH_LIST = "https://reachclipping.com/campaigns"
STORE_LIST = "https://reachclipping.whop.site/campaigns"
CR_LIST = "https://contentrewards.com/c/reach"
CR_CAMPAIGN = "https://contentrewards.com/c/campaigns/"
# Every ten minutes (2026-12-21, was 30): three small page reads, so a new
# campaign is on the marketplace within minutes of Reach launching it.
REFRESH_S = 10 * 60
STALE_S = 6 * 3600
MAX_ROWS = 80
UA = "Mozilla/5.0 (compatible; HighlightzCampaigns/1.0; +https://highlightz.app)"
# Where a card may send someone: Reach's own pages and the campaign pages on
# Content Rewards, which Reach's storefront links to. Nothing else, whatever a
# page says.
_HOSTS = {"reachclipping.com", "www.reachclipping.com", "contentrewards.com", "www.contentrewards.com"}

_FILE = Path(settings.local_storage_path) / "reach_campaigns.json"
# `pages`: {campaign page URL: {"at": when read, "ch": [[platform, login], ...]}}
_state: dict = {"rows": [], "checked_at": 0.0, "pages": {}}

# ── The streamer behind a campaign (owner, 2026-12-08: "add a button under
# them for people to queue up the correct streamer connected to the
# campaign"). Reach's list names a streamer or a brand ("Ohnepixel", "CORE",
# "Hunter Vess"), not a channel, and a name search would hand "CORE" to
# whoever owns twitch.tv/core. So the channel comes from the campaign's own
# page: the Twitch and Kick channels it links. A channel linked from most of
# the pages is the site's own (its socials, a footer), not a campaign's, and
# is dropped. Read once per campaign and again every day (owner, 2026-12-08:
# "everyday or certain amount of time we check the current campaigns and
# update them"; the list itself is read every REFRESH_S); no channel found
# means the card offers a search by name instead, which the user confirms.
CHANNEL_TTL_S = 24 * 3600
MAX_CHANNELS = 3
PAGE_READS_AT_ONCE = 3
_TW = re.compile(r"(?<![A-Za-z0-9.-])(?:www\.|m\.)?twitch\.tv\\?/([A-Za-z0-9_]{3,25})(?![A-Za-z0-9_])", re.I)
_KICK = re.compile(r"(?<![A-Za-z0-9.-])(?:www\.)?kick\.com\\?/([A-Za-z0-9_-]{2,25})(?![A-Za-z0-9_-])", re.I)
_TW_SKIP = {"videos", "directory", "p", "settings", "subscriptions", "downloads", "jobs", "turbo", "prime",
            "login", "signup", "search", "wallet", "inventory", "drops", "friends", "messages", "broadcast",
            "creatorcamp", "store", "legal", "embed", "popout", "team", "collections", "moderator", "help",
            "privacy", "terms", "dashboard", "bits", "following", "clips", "about", "products", "user"}
_KICK_SKIP = {"categories", "category", "browse", "following", "terms-of-service", "privacy-policy",
              "community-guidelines", "dmca-policy", "signup", "login", "video", "videos", "clips", "search",
              "legal", "careers", "about", "help", "dashboard", "settings", "subscriptions", "contact", "api",
              "app", "download", "faq", "press", "brand", "affiliate", "creator-program", "kick"}
_OWN = {"reachclipping", "reach", "contentrewards", "whop"}


def _texts(inner: str) -> list[str]:
    """The text pieces of a link's markup, in order, one per element."""
    return [t for t in (re.sub(r"\s+", " ", _html.unescape(p)).strip()
                        for p in re.split(r"<[^>]+>", inner)) if t]


def _money(s: str) -> float | None:
    """"$10,000" -> 10000; "$15K" -> 15000; "$1.8K" -> 1800."""
    m = re.fullmatch(r"\$\s*([\d,]+(?:\.\d+)?)\s*([KkMm]?)", s.strip())
    if not m:
        return None
    n = float(m.group(1).replace(",", ""))
    return n * {"k": 1e3, "m": 1e6}.get(m.group(2).lower(), 1)


def _key(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def _safe_url(href: str, base: str) -> str:
    u = urljoin(base, _html.unescape(href))
    p = urlsplit(u)
    if p.scheme != "https" or p.hostname not in _HOSTS:
        return ""
    return f"https://{p.hostname}{p.path}"          # no query: no tracking tags carried over


def _attrs(tag: str) -> dict:
    return {k.lower(): _html.unescape(v) for k, v in re.findall(r'([A-Za-z_:-]+)\s*=\s*"([^"]*)"', tag)}


def _img_url(src: str, base: str) -> str:
    """An https picture URL, made absolute; anything else is no picture."""
    if not src or src.startswith("data:"):
        return ""
    u = urljoin(base, src.strip())
    return u if urlsplit(u).scheme == "https" and len(u) <= 800 else ""


def card_image(inner: str, base: str) -> str:
    """The picture on a campaign's card in the list: the widest one, and not
    an avatar or a logo when there is anything else."""
    best, score = "", None
    for i, tag in enumerate(re.findall(r"<img\b([^>]*)>", inner, re.I)):
        a = _attrs(tag)
        url = _img_url(a.get("src") or a.get("data-src") or "", base)
        if not url:
            continue
        small = any(w in (a.get("alt", "") + " " + url).lower() for w in ("avatar", "pfp", "profile", "logo", "icon"))
        try:
            width = int(a.get("width") or 0)
        except ValueError:
            width = 0
        s_ = (0 if small else 1, width, -i)
        if score is None or s_ > score:
            best, score = url, s_
    return best


def share_image(page: str, base: str) -> str:
    """A page's og:image (or twitter:image)."""
    for tag in re.findall(r"<meta\b([^>]*)>", page, re.I):
        a = _attrs(tag)
        if (a.get("property") or a.get("name") or "").lower() in ("og:image", "twitter:image"):
            url = _img_url(a.get("content", ""), base)
            if url:
                return url
    return ""


def _links(page: str) -> list[tuple[str, str]]:
    return re.findall(r'<a\b[^>]*\bhref="([^"]+)"[^>]*>(.*?)</a>', page, re.S | re.I)


def parse_reach(page: str) -> list[dict]:
    """Reach's own list: [{title, name, budget, url}] for the live campaigns."""
    out = []
    for href, inner in _links(page):
        if not re.fullmatch(r"/[A-Za-z0-9_-]{2,60}", href):
            continue
        t = _texts(inner)
        if len(t) < 3 or t[0].lower() != "live":
            continue
        budget = next((_money(x[:-len(" budget")]) for x in t if x.lower().endswith(" budget")), None)
        title = t[2]
        if not budget or not title or len(title) > 140:
            continue
        url = _safe_url(href, REACH_LIST)
        if url:
            out.append({"title": title, "name": t[1][:60], "budget": budget, "url": url,
                        "card_img": card_image(inner, REACH_LIST)})
    return out


def _rsc_text(page: str) -> str:
    """The data a Next.js page streams into itself (self.__next_f.push), as
    one string."""
    out = []
    for chunk in re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', page, re.S):
        try:
            out.append(json.loads('"' + chunk + '"'))
        except ValueError:
            continue
    return "".join(out)


def _rsc_str(v) -> str:
    """A string from that data: "$$" is how it writes a leading "$", and the
    labels carry direction marks (U+2066..U+2069) around amounts."""
    v = str(v or "")
    if v.startswith("$$"):
        v = v[1:]
    return re.sub(r"[\u2066-\u2069\u200e\u200f]", "", v).strip()


def _rate(label: str) -> tuple[float | None, float | None]:
    """"$1" -> (1, None); "$0.75–$1" -> (0.75, 1)."""
    nums = [float(x.replace(",", "")) for x in re.findall(r"\$\s*([\d.,]+)", _rsc_str(label))]
    if not nums:
        return None, None
    return nums[0], (nums[1] if len(nums) > 1 and nums[1] != nums[0] else None)


def parse_cr(page: str, now: float | None = None) -> list[dict]:
    """Reach's profile on Content Rewards: [{title, budget, paid, rate,
    rate_to, pool, join, launched, card_img, cr_id}] for every campaign that
    is open now, newest first. [] when the page is not that shape."""
    now = time.time() if now is None else now
    data = _rsc_text(page)
    i = data.find('"initialPage":')
    if i < 0:
        return []
    try:
        ip, _ = json.JSONDecoder().raw_decode(data[data.index("{", i):])
    except ValueError:
        return []
    if ip.get("nextCursor"):
        # More than one page: the first is the newest, which is what matters
        # most; say so, so a growing list is noticed.
        log.info("reach_campaigns_more", source="contentrewards")
    out = []
    for c in ip.get("campaigns") or []:
        if not isinstance(c, dict):
            continue
        cid = str(c.get("id") or "")
        title = _rsc_str(c.get("title"))
        if not re.fullmatch(r"[0-9a-f-]{8,64}", cid) or not title or len(title) > 140:
            continue
        pool = c.get("type") == "pool"
        budget = (c.get("poolCents") or 0) / 100 if pool and c.get("poolCents") else c.get("budgetTotalRaw")
        try:
            budget = float(budget or 0)
            left = float(c.get("availableBudgetRaw") if c.get("availableBudgetRaw") is not None else budget)
            launched = float(c.get("launchedAtMs") or 0) / 1000
        except (TypeError, ValueError):
            continue
        if budget <= 0 or (not pool and left <= 0):
            continue                                  # spent: over, whatever the list says
        opens = _iso_ts(c.get("opensAt"))
        closes = _iso_ts(c.get("closesAt"))
        if (opens and opens > now) or (closes and closes <= now):
            continue                                  # not open yet, or closed
        rate, rate_to = (None, None) if pool else _rate(c.get("ratePer1kLabel"))
        spent = c.get("budgetSpentRaw")
        out.append({"title": title, "name": "", "budget": budget,
                    "paid": float(spent) if (not pool and isinstance(spent, (int, float))) else None,
                    "rate": rate, "rate_to": rate_to, "pool": pool,
                    "join": CR_CAMPAIGN + cid, "url": CR_CAMPAIGN + cid,
                    "launched": launched, "card_img": _img_url(str(c.get("thumbnail") or ""), CR_LIST),
                    "cr_id": cid})
    out.sort(key=lambda r: -r["launched"])
    return out


def _iso_ts(v) -> float | None:
    """"2027-01-10T09:00:00.000Z" -> its time, or None."""
    from datetime import datetime
    if not v:
        return None
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def parse_store(page: str) -> dict[str, dict]:
    """Reach's storefront: {title key: {rate, pool, paid, join}}."""
    out: dict[str, dict] = {}
    for href, inner in _links(page):
        if "/c/campaigns/" not in href:
            continue
        t = _texts(inner)
        if not t:
            continue
        txt = " ".join(t)
        rate = re.search(r"\$\s*([\d.,]+)\s*/\s*1K views", txt)
        used = re.search(r"(\$[\d.,]+[KkMm]?) of (\$[\d.,]+[KkMm]?)", txt)
        pool = re.search(r"(\$[\d.,]+[KkMm]?) pool", txt)
        out[_key(t[0])] = {
            "title": t[0],
            "rate": float(rate.group(1).replace(",", "")) if rate else None,
            "pool": "prize pool" in txt.lower(),
            "paid": _money(used.group(1)) if used else None,
            "budget": _money(used.group(2)) if used else (_money(pool.group(1)) if pool else None),
            "join": _safe_url(href, STORE_LIST),
        }
    return out


# Words that say nothing about which campaign it is.
_FILLER = {"campaign", "clipping", "clip", "the", "x", "and", "of", "a", "for", "with"}


def _words(title: str) -> frozenset:
    """A title's distinctive words: no amounts, no numbers, no filler. The
    two lists write one campaign as "Yusuf7n $2,500 Clipping Campaign" and
    "$2,500 Yusuf7n Clipping Campaign", or with and without "Clipping
    Campaign" on the end."""
    t = re.sub(r"\$\s*[\d.,]+\s*[KkMm]?", " ", title.lower())
    return frozenset(w for w in re.findall(r"[a-z0-9]+", t) if not w.isdigit() and w not in _FILLER)


def same_campaign(a: dict, b: dict) -> bool:
    """One campaign on two lists: the same Content Rewards page, or the same
    distinctive words (one list may add a word) and the same budget. The
    budget is what tells "$20,000 CORE Pool Campaign" from "$30,000 CORE Pool
    Campaign"."""
    ja, jb = a.get("join") or "", b.get("join") or ""
    if ja and jb and CR_CAMPAIGN in ja and CR_CAMPAIGN in jb:
        return ja == jb
    wa, wb = _words(a.get("title") or ""), _words(b.get("title") or "")
    if not wa or not wb or not (wa <= wb or wb <= wa):
        return False
    # The amount in the title, else the budget: a budget that was topped up
    # ("$15,000 CORE GAMING Campaign", $19.4K on the storefront) keeps its
    # title.
    ta, tb = _title_amount(a.get("title") or ""), _title_amount(b.get("title") or "")
    if ta and tb:
        return ta == tb
    ba, bb = a.get("budget") or 0, b.get("budget") or 0
    return bool(ba and bb and abs(ba - bb) <= 0.05 * max(ba, bb))


def _title_amount(title: str) -> float | None:
    m = re.search(r"\$\s*[\d.,]+\s*[KkMm]?(?![\w.,])", title)
    return _money(m.group(0)) if m else None


def _name_from(title: str) -> str:
    """A name to search for, from a title alone ("$10,000 TimTheTatMan Gaming
    Campaign" -> "TimTheTatMan"), or "" when the title is not that simple."""
    t = re.sub(r"\$\s*[\d.,]+\s*[KkMm]?|\(.*?\)|\|", " ", title)
    words = [w for w in re.findall(r"[A-Za-z0-9&'_.]+", t)
             if w.lower() not in {"campaign", "clipping", "clip", "gaming", "tournament", "pool",
                                  "dedicated", "account", "weekly", "day", "days"} and not w.isdigit()]
    # "Nalopia & Jacque" is two people; "Read The Room x CLIX" is a show and a
    # guest, and searching it would find nobody.
    return " ".join(words) if 1 <= len(words) <= 3 and words[0].lower() not in _FILLER else ""


def merge(reach: list[dict], store: dict[str, dict], cr: list[dict] | tuple = ()) -> list[dict]:
    """Every live campaign on any of the three lists, once each: Content
    Rewards' rows first (they carry the launch time and the exact figures),
    then the storefront's that Content Rewards did not list, then Reach's own
    that neither did. A row seen on Reach's own list takes its streamer name
    and its Reach page from it; one seen on the storefront, its pay where
    Content Rewards gave none."""
    rows: list[dict] = [dict(r) for r in cr]
    for s in store.values():
        if not (s["budget"] and s["join"]):
            continue
        row = {"title": s["title"], "name": "", "budget": s["budget"], "url": s["join"],
               "rate": s["rate"], "rate_to": None, "pool": s["pool"], "paid": s["paid"], "join": s["join"]}
        hit = next((x for x in rows if same_campaign(x, row)), None)
        if hit is None:
            rows.append(row)
        else:
            for k in ("rate", "paid"):
                if hit.get(k) is None and row[k] is not None:
                    hit[k] = row[k]
    for r in reach:
        hit = next((x for x in rows if same_campaign(x, r)), None)
        if hit is None:
            rows.append({"rate": None, "rate_to": None, "pool": False, "paid": None, "join": "", **r})
        else:
            # Reach's own page and the streamer's name are Reach's to give.
            hit.update(name=r["name"], url=r["url"], card_img=hit.get("card_img") or r.get("card_img", ""))
            hit.setdefault("join", "")
    for r in rows:
        r.setdefault("rate_to", None)
        r.setdefault("card_img", "")
        if not r.get("name"):
            r["name"] = _name_from(r["title"])
        if r["paid"] is not None and r["paid"] > r["budget"]:
            r["paid"] = None                      # a misread, not a negative balance
    return rows[:MAX_ROWS]


def _row_key(r: dict) -> str:
    return r.get("join") or r["url"]


def newest_first(rows_: list[dict], seen: dict, since: float, now: float) -> list[dict]:
    """Newest first: by launch time; a row with none, from when it first
    appeared here, unless it was already there when reading began (then it
    is not new, and goes after the dated ones, in its list's order). `seen`
    ({key: first seen}) is updated."""
    for r in rows_:
        seen.setdefault(_row_key(r), now)
    live = {_row_key(r) for r in rows_}
    for k in [k for k in seen if k not in live]:
        seen.pop(k, None)

    def when(r: dict) -> float:
        if r.get("launched"):
            return r["launched"]
        first = seen.get(_row_key(r), now)
        return first if first - since > REFRESH_S else 0.0
    order = sorted(range(len(rows_)), key=lambda i: (-when(rows_[i]), i))
    return [rows_[i] for i in order]


def channels_in(page: str) -> list[list[str]]:
    """The Twitch and Kick channels a page links, in order, once each."""
    out: list[list[str]] = []
    for plat, rx, skip in (("twitch", _TW, _TW_SKIP), ("kick", _KICK, _KICK_SKIP)):
        for m in rx.finditer(page):
            login = m.group(1).lower()
            if login in skip or login in _OWN or [plat, login] in out:
                continue
            out.append([plat, login])
    return out


def _site_chrome(pages: dict) -> set[tuple[str, str]]:
    """Channels linked from most campaign pages: the site's, not a campaign's."""
    seen = [{tuple(c) for c in p.get("ch") or []} for p in pages.values()]
    if len(seen) < 4:
        return set()
    counts: dict = {}
    for s in seen:
        for c in s:
            counts[c] = counts.get(c, 0) + 1
    return {c for c, n in counts.items() if n >= max(3, len(seen) / 2)}


# Words in a title that name nobody.
_GENERIC = {"campaign", "clipping", "clip", "clips", "pool", "dedicated", "account", "weekly", "the",
            "and", "for", "with", "youtube", "tiktok", "shorts", "reels", "prize", "budget", "live"}


def related(login: str, r: dict) -> bool:
    """Whether a channel is the campaign's own: its login holds the streamer's
    name or a word of the title, or sits inside one. PRODUCTION, 2026-12-08
    (scripts/reach_campaigns_check.py channels): Content Rewards' campaign
    pages carry a promotion for TJR's $100,000 campaign, so kick/tjr was
    offered on 12 of 34 cards (Ohnepixel, Emiru, SypherPK ...), and right on
    one. Every correct match that run (yugi2x, jasontheween, yourragegaming,
    laurenhamdenn, jshock9nine ...) was the name in the title; a channel that
    is not is left to "Find", where the user picks."""
    lg = re.sub(r"[^a-z0-9]", "", login.lower())
    if len(lg) < 3:
        return False
    name = re.sub(r"[^a-z0-9]", "", (r.get("name") or "").lower())
    if len(name) >= 3 and (name in lg or lg in name):
        return True
    words = {w for w in re.findall(r"[a-z0-9]+", ((r.get("name") or "") + " " + (r.get("title") or "")).lower())
             if len(w) >= 3 and not w.isdigit() and w not in _GENERIC}
    return any(w in lg or lg in w for w in words)


def _site_default_images(pages: dict) -> set[str]:
    """A share image on most campaign pages is the site's default, not a
    campaign's picture."""
    imgs = [p.get("img") for p in pages.values() if p.get("img")]
    if len(imgs) < 4:
        return set()
    return {u for u in set(imgs) if imgs.count(u) >= max(3, len(pages) / 2)}


def attach_channels(rows_: list[dict], pages: dict) -> list[dict]:
    """Each row with its channels: those its page links that are the
    campaign's own (related), the site's own dropped, at most MAX_CHANNELS;
    the name "Find" searches for when there are none (never Reach itself);
    and its picture (the list card's, else the page's own share image)."""
    chrome = _site_chrome(pages)
    defaults = _site_default_images(pages)
    for r in rows_:
        shared = (pages.get(r["url"]) or {}).get("img") or ""
        r["image"] = r.pop("card_img", "") or (shared if shared not in defaults else "")
        page = pages.get(r["url"]) or pages.get(r.get("join") or "") or {}
        ch = [c for c in page.get("ch") or [] if tuple(c) not in chrome and related(c[1], r)]
        r["channels"] = [{"platform": c[0], "login": c[1]} for c in ch[:MAX_CHANNELS]]
        name = (r.get("name") or "").strip()
        r["find"] = "" if r["channels"] or re.sub(r"[^a-z0-9]", "", name.lower()) in _OWN else name
    return rows_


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
                          pages=d.get("pages") if isinstance(d.get("pages"), dict) else {},
                          seen=d.get("seen") if isinstance(d.get("seen"), dict) else {},
                          since=float(d.get("since") or 0) or 0.0)
    except (OSError, ValueError):
        pass


async def _get(client: httpx.AsyncClient, url: str) -> str:
    try:
        r = await client.get(url)
        if r.status_code == 200 and "html" in r.headers.get("content-type", ""):
            return r.text
        log.info("reach_campaigns_fetch", url=url, status=r.status_code)
    except httpx.HTTPError as exc:
        log.info("reach_campaigns_fetch", url=url, error=type(exc).__name__)
    return ""


async def _read_pages(get, rows_: list[dict]) -> None:
    """Each campaign's page, read when new or a day old, for its channels:
    Reach's own page, then its Content Rewards page if that named none."""
    now = time.time()
    pages = _state.setdefault("pages", {})
    # Read when new, a day old, or read before pictures were kept.
    todo = [r for r in rows_ if now - (pages.get(r["url"]) or {}).get("at", 0) > CHANNEL_TTL_S
            or "img" not in (pages.get(r["url"]) or {})]
    gate = asyncio.Semaphore(PAGE_READS_AT_ONCE)

    async def one(r: dict) -> None:
        async with gate:
            page = await get(r["url"]) if urlsplit(r["url"]).hostname in _HOSTS else ""
            ch, img = channels_in(page), share_image(page, r["url"])
            if (not ch or not img) and r.get("join") and r["join"] != r["url"]:
                other = await get(r["join"])
                ch, img = ch or channels_in(other), img or share_image(other, r["join"])
            if page or ch:                       # an unreadable page is tried again next time
                pages[r["url"]] = {"at": now, "ch": ch, "img": img}
    await asyncio.gather(*(one(r) for r in todo))
    live = {r["url"] for r in rows_}
    for url in [u for u in pages if u not in live and now - pages[u].get("at", 0) > CHANNEL_TTL_S]:
        pages.pop(url, None)                     # ended campaigns, a day after they end


async def refresh(get=None) -> bool:
    """Read the lists (and any new campaign's page) once. True when what the
    marketplace shows changed. `get(url) -> html` stands in for the network
    in tests."""
    if get is None:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True,
                                     headers={"User-Agent": UA}) as client:
            return await _refresh(lambda url: _get(client, url))
    return await _refresh(get)


async def _refresh(get) -> bool:
    reach_page, store_page, cr_page = await asyncio.gather(get(REACH_LIST), get(STORE_LIST), get(CR_LIST))
    cr = parse_cr(cr_page)
    if cr_page and not cr:
        # Content Rewards changed shape: the other two still list them.
        log.info("reach_campaigns_cr_unread", cr_bytes=len(cr_page))
    new = merge(parse_reach(reach_page), parse_store(store_page), cr)
    if not new:
        # Every page down or changed shape: keep the last good list (it goes
        # stale on its own after STALE_S) rather than empty a working section.
        log.info("reach_campaigns_empty", reach_bytes=len(reach_page), store_bytes=len(store_page),
                 cr_bytes=len(cr_page))
        return False
    now = time.time()
    since = _state.setdefault("since", now) or now
    new = newest_first(new, _state.setdefault("seen", {}), since, now)
    await _read_pages(get, new)
    attach_channels(new, _state["pages"])
    for r in new:
        r.pop("cr_id", None)
    before = rows()
    _state.update(rows=new, checked_at=time.time())
    try:
        _FILE.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(_FILE, _state)
    except OSError:
        pass
    log.info("reach_campaigns_read", count=len(new), from_cr=len(cr),
             with_channel=sum(1 for r in new if r["channels"]))
    return before["rows"] != new or not before["checked_at"]
