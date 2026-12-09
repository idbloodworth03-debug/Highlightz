"""Can production read Vyro's public campaign list, and in what shape?

Owner, 2026-12-09: "lets try vyro and if you can do it put it right below
reach". Vyro (vyro.com, MrBeast's clipping marketplace) has no public feed;
third-party write-ups say its homepage lists live campaigns, while app.vyro.com
is the signed-in app. The dev container cannot reach it, so this asks the
server, as scripts/reach_campaigns_check.py and clipt_campaigns_check.py did:

  1. Which page, if any, shows the campaigns to a signed-out visitor, and
     where in it they sit (embedded JSON, the Next.js payload, or links)?
  2. What do robots.txt and the terms say about automated reading? If they
     say no, the marketplace does not show Vyro.
  3. Does a campaign have a picture of its own?

Read-only; it changes nothing and prints only public page facts. One run,
from the fetched branch, with no deploy:

    cd /opt/highlightz && git fetch origin && git show origin/claude/handoff-context-n4badl:scripts/vyro_campaigns_check.py | venv/bin/python -
"""

from __future__ import annotations

import gzip
import json
import re
import urllib.error
import urllib.request

PAGES = (
    "https://vyro.com/",
    "https://vyro.com/campaigns",
    "https://www.vyro.com/campaigns",
    "https://vyro.com/explore",
    "https://app.vyro.com/campaigns",
    "https://app.vyro.com/",
)
ROBOTS = ("https://vyro.com/robots.txt", "https://app.vyro.com/robots.txt")
TERMS = ("https://vyro.com/terms", "https://vyro.com/terms-of-service", "https://vyro.com/legal/terms",
         "https://vyro.com/tos")
# The same name the Reach and Clipt readers send.
UA = "Mozilla/5.0 (compatible; HighlightzCampaigns/1.0; +https://highlightz.app)"


def get(url: str) -> tuple[int, dict, str, str]:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,*/*",
                                               "Accept-Encoding": "gzip"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            body = r.read(6_000_000)
            if r.headers.get("Content-Encoding") == "gzip":
                body = gzip.decompress(body)
            return r.status, dict(r.headers), body.decode("utf-8", "replace"), r.geturl()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), (e.read(20_000) or b"").decode("utf-8", "replace"), url
    except Exception as e:                                   # noqa: BLE001
        return 0, {}, f"(could not fetch: {type(e).__name__}: {e})", url


def find_lists(node, path="$", out=None):
    """Lists of objects that look like campaigns, anywhere in a JSON tree."""
    out = [] if out is None else out
    if isinstance(node, list):
        objs = [x for x in node if isinstance(x, dict)]
        if len(objs) >= 2:
            keys = set().union(*(o.keys() for o in objs[:5]))
            text = " ".join(keys).lower()
            if any(k in text for k in ("title", "name")) and any(
                    k in text for k in ("reward", "budget", "cpm", "pool", "rate", "payout", "amount", "price")):
                out.append((path, len(node), objs[0]))
        for i, x in enumerate(node[:50]):
            find_lists(x, f"{path}[{i}]", out)
    elif isinstance(node, dict):
        for k, v in node.items():
            find_lists(v, f"{path}.{k}", out)
    return out


def text_of(html: str) -> str:
    body = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body)).strip()


def show(url: str) -> list[str]:
    """Prints what the page holds; returns links that look like campaign pages."""
    print("\n==", url)
    status, headers, html, final = get(url)
    h = {k.lower(): v for k, v in headers.items()}
    print("status", status, "| type", h.get("content-type", "?"), "| bytes", len(html),
          "| server", h.get("server", "?"), "| cf-ray" if "cf-ray" in h else "",
          "| ended at " + final if final != url else "")
    if status != 200:
        print("body starts:", re.sub(r"\s+", " ", html[:300]))
        return []
    title = re.search(r"<title>(.*?)</title>", html, re.S)
    print("title:", (title.group(1).strip() if title else "?")[:140])
    if re.search(r"sign[ -]?in|log[ -]?in", (title.group(1) if title else ""), re.I):
        print("(looks like a sign-in page)")
    nd = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if nd:
        try:
            lists = find_lists(json.loads(nd.group(1)))
            print("__NEXT_DATA__: yes,", len(lists), "campaign-like lists")
            for path, n, first in lists[:3]:
                print("  ", path, "items:", n)
                print("   first:", json.dumps(first)[:1500])
        except ValueError:
            print("__NEXT_DATA__: present but not JSON")
    chunks = html.count("self.__next_f.push")
    print("app-router payload chunks:", chunks)
    if chunks:
        # Campaign-looking objects in the payload: around words a campaign has.
        shown, last = 0, -10_000
        for m in re.finditer(r'(?:cpm|budget|payout|rewardRate|ratePer|perThousand|campaign)', html, re.I):
            if m.start() - last < 700:
                continue                         # the same stretch of the page
            last, shown = m.start(), shown + 1
            print("   ...", re.sub(r"\s+", " ", html[max(0, m.start() - 250):m.start() + 450]).replace('\\"', '"')[:700])
            if shown == 4:
                break
    apis = sorted(set(re.findall(r'https?://[a-z0-9.-]+/[^"\'\s<>]*api[^"\'\s<>]*|"/api/[^"\'\s<>]+', html)))
    print("API-looking addresses in the page:", len(apis))
    for a in apis[:8]:
        print("  ", a.strip('"')[:140])
    links = re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', html, re.S)
    camp = []
    for h_, t in links:
        if "campaign" in h_.lower() or re.search(r"/c/|/brief|/bount", h_):
            camp.append((h_, re.sub(r"<[^>]+>|\s+", " ", t).strip()))
    print("links that look like campaigns:", len(camp))
    for h_, t in camp[:12]:
        print("  ", h_[:110], "|", t[:150])
    words = text_of(html)
    money = re.findall(r".{0,70}(?:\$[0-9][0-9,.]*[KkMm]?|per (?:1,?000|thousand|million|1k|1m)|/ ?1[kKmM]\b|CPM|RPM).{0,70}",
                       words, re.I)
    print("money mentions in the page text:", len(money))
    for m in money[:10]:
        print("   ", m.strip())
    if not nd and not camp and not money:
        print("page text starts:", words[:600])
    base = re.match(r"https?://[^/]+", final or url).group(0)
    return [h_ if h_.startswith("http") else base + h_ for h_, _ in camp]


def show_rules() -> None:
    for url in ROBOTS:
        status, _, body, _ = get(url)
        print("\n==", url, "status", status)
        if status == 200:
            for line in body.splitlines():
                if re.match(r"\s*(user-agent|disallow|allow|crawl-delay)\s*:", line, re.I):
                    print("  ", line.strip()[:140])
    for url in TERMS:
        status, _, html, final = get(url)
        if status != 200:
            print("\n==", url, "status", status)
            continue
        print("\n==", url, "status 200" + (" (ended at " + final + ")" if final != url else ""))
        words = text_of(html)
        said = re.findall(r"[^.]{0,220}(?:scrap|crawl|automated|robot|spider|harvest|bot\b|reproduc)[^.]{0,220}\.",
                          words, re.I)
        print("sentences about automated access:", len(said))
        for s in said[:10]:
            print("   -", s.strip()[:440])
        break


def show_campaign(url: str) -> None:
    status, _, page, _ = get(url)
    print("\n== one campaign page:", url, "status", status, "bytes", len(page))
    t = re.search(r"<title>(.*?)</title>", page, re.S)
    print("   title:", (t.group(1).strip() if t else "?")[:160])
    og = (re.search(r'<meta[^>]+(?:property|name)="og:image"[^>]+content="([^"]+)"', page)
          or re.search(r'<meta[^>]+content="([^"]+)"[^>]+(?:property|name)="og:image"', page))
    print("   og:image:", og.group(1) if og else "none")
    print("   <img>:", ", ".join(re.findall(r'<img[^>]+src="([^"]+)"', page)[:6])[:600] or "none")
    print("   text:", text_of(page)[:900])


if __name__ == "__main__":
    found: list[str] = []
    for u in PAGES:
        found += show(u)
    show_rules()
    seen = [u for u in dict.fromkeys(found) if not u.rstrip("/").endswith("/campaigns")]
    if seen:
        show_campaign(seen[0])
    print("\nNOTHING WAS CHANGED.")
