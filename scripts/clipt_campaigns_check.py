"""Can production read Clipt's public campaign list, and in what shape?

Owner, 2026-12-09: "I found a site called clipt.ai that runs some campaigns
they look smaller so it could be a good idea to add the to our marketplace if
possible to give our clippers even more options to pick from". The site is
Clipt (www.cliptai.com, "Browse Clip Campaigns on Clipt" at
/marketplace/campaigns). The dev container cannot reach it, so this asks the
server, the way scripts/reach_campaigns_check.py did before Reach was added:

  1. Does this server get the campaign list at all, signed out (some sites
     refuse servers)? Where in the page do the campaigns sit (embedded JSON,
     an API the page calls, or plain links)?
  2. What do robots.txt and the terms say about automated reading? If they
     say no, the marketplace does not show Clipt.

Read-only; it changes nothing and prints only public page facts. Run it from
the fetched branch without deploying anything:

    cd /opt/highlightz && git fetch origin && git show origin/claude/handoff-context-n4badl:scripts/clipt_campaigns_check.py | venv/bin/python -

First run on production (2026-12-09): the list answers the server signed out
(200, Vercel, about 9 KB of server-rendered HTML), robots.txt allows it (only
/api/, /admin and sign-in paths are disallowed), and the terms say nothing
about automated access. clipt.ai itself is a different product (an AI video
maker). The campaigns are plain text in the page, with no embedded JSON and
no link whose address says "campaign". So the second question is the page's
own markup: every link, the cards, and what a campaign's own page holds:

    cd /opt/highlightz && git fetch origin && git show origin/claude/handoff-context-n4badl:scripts/clipt_campaigns_check.py | venv/bin/python - detail

The list has no pictures (owner, 2026-12-09: "can we get the pictures too or
no?"). `pictures` reads each open campaign's own page (/c/<creator>/<slug>)
and prints the pictures it offers: its share image (og:image, which sites
publish for link previews) and any <img>:

    cd /opt/highlightz && git fetch origin && git show origin/claude/handoff-context-n4badl:scripts/clipt_campaigns_check.py | venv/bin/python - pictures
"""

from __future__ import annotations

import gzip
import json
import re
import urllib.error
import urllib.request

LISTS = (
    "https://www.cliptai.com/marketplace/campaigns",
    "https://www.cliptai.com/marketplace",
    "https://clipt.ai/",
)
ROBOTS = "https://www.cliptai.com/robots.txt"
TERMS = ("https://www.cliptai.com/terms", "https://www.cliptai.com/tos",
         "https://www.cliptai.com/terms-of-service", "https://www.cliptai.com/legal/terms")
# The same name the Reach reader sends (src/campaigns/reach.py).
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


def show_list(url: str) -> None:
    print("\n==", url)
    status, headers, html, final = get(url)
    h = {k.lower(): v for k, v in headers.items()}
    print("status", status, "| type", h.get("content-type", "?"), "| bytes", len(html),
          "| server", h.get("server", "?"), "| cf-ray" if "cf-ray" in h else "",
          "| ended at " + final if final != url else "")
    if status != 200:
        print("body starts:", re.sub(r"\s+", " ", html[:300]))
        return
    title = re.search(r"<title>(.*?)</title>", html, re.S)
    print("title:", (title.group(1).strip() if title else "?")[:120])
    # 1. Next.js pages-router data
    nd = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if nd:
        try:
            lists = find_lists(json.loads(nd.group(1)))
            print("__NEXT_DATA__: yes,", len(lists), "campaign-like lists")
            for path, n, first in lists[:3]:
                print("  ", path, "items:", n)
                print("   first:", json.dumps(first)[:1200])
        except ValueError:
            print("__NEXT_DATA__: present but not JSON")
    # 2. Next.js app-router payloads, and fields inside the page source
    print("app-router payload chunks:", html.count("self.__next_f.push"))
    hits = [m.start() for m in re.finditer(r'\\?"(?:title|name)\\?"\s*:\s*\\?"[^"\\]{3,80}\\?"', html)]
    print("title/name fields in the page source:", len(hits))
    for i in hits[:3]:
        print("   ...", re.sub(r"\s+", " ", html[max(0, i - 200):i + 600]).replace('\\"', '"')[:800])
    # 3. API addresses the page might load the list from
    apis = sorted(set(re.findall(r'https?://[a-z0-9.-]+/[^"\'\s<>]*api[^"\'\s<>]*|"/api/[^"\'\s<>]+', html)))
    print("API-looking addresses in the page:", len(apis))
    for a in apis[:10]:
        print("  ", a.strip('"')[:140])
    # 4. Plain links to campaign pages
    links = re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', html, re.S)
    camp = [(h_, re.sub(r"<[^>]+>|\s+", " ", t).strip()) for h_, t in links if "campaign" in h_.lower()]
    print("links that look like campaigns:", len(camp))
    for h_, t in camp[:10]:
        print("  ", h_[:100], "|", t[:140])
    # 5. What a visitor reads: pay rates and money on the page
    words = text_of(html)
    money = re.findall(r".{0,60}(?:\$[0-9][0-9,.]*|per 1,?0{3}|/ ?1k|CPM).{0,60}", words, re.I)
    print("money mentions in the page text:", len(money))
    for m in money[:8]:
        print("   ", m.strip())
    if not nd and not hits and not camp:
        print("page text starts:", words[:700])


def show_rules() -> None:
    print("\n==", ROBOTS)
    status, _, body, _ = get(ROBOTS)
    print("status", status)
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


def detail() -> None:
    """The campaign list's own markup, its links, the sitemap's campaign
    pages, and one campaign page: what a reader has to parse."""
    url = LISTS[0]
    status, _, html, _ = get(url)
    print("==", url, "status", status, "bytes", len(html))
    if status != 200:
        return
    body = html[html.find("<body"):] if "<body" in html else html
    body = re.sub(r"<script.*?</script>|<style.*?</style>|<svg.*?</svg>|<!--.*?-->", "", body, flags=re.S)
    print("\n-- every link on the page (address | text)")
    seen = set()
    for h_, t in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', body, re.S):
        t = re.sub(r"<[^>]+>|\s+", " ", t).strip()
        if (h_, t) not in seen:
            seen.add((h_, t))
            print("  ", h_[:120], "|", t[:120])
    print("\n-- images:", ", ".join(sorted(set(re.findall(r'<img[^>]+src="([^"]+)"', body))))[:1500] or "none")
    print("\n-- the page's markup, scripts and styles removed (first 9000 characters)")
    print(re.sub(r"\s+", " ", body)[:9000])
    # Where each campaign lives: the sitemap usually lists them.
    for sm in ("https://www.cliptai.com/sitemap.xml",):
        st, _, xml, _ = get(sm)
        locs = re.findall(r"<loc>([^<]+)</loc>", xml)
        print("\n==", sm, "status", st, "| addresses", len(locs))
        nested = [u for u in locs if u.endswith(".xml")]
        for n in nested[:5]:
            locs += re.findall(r"<loc>([^<]+)</loc>", get(n)[2])
        camp = [u for u in locs if re.search(r"campaign|marketplace|/c/|job", u, re.I)]
        print("   campaign-like addresses:", len(camp))
        for u in camp[:25]:
            print("    ", u)
        page = next((u for u in camp if u.rstrip("/") not in (LISTS[0], LISTS[1])), "")
        if page:
            st, _, ph, _ = get(page)
            print("\n== one campaign page:", page, "status", st, "bytes", len(ph))
            t = re.search(r"<title>(.*?)</title>", ph, re.S)
            print("   title:", (t.group(1).strip() if t else "?")[:160])
            og = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', ph)
            print("   og:image:", og.group(1) if og else "none")
            chans = sorted(set(re.findall(r"https?://(?:www\.)?(?:twitch\.tv|kick\.com|youtube\.com|tiktok\.com)/[^\"'\s<>]+", ph)))
            print("   stream/social links:", ", ".join(chans[:12]) or "none")
            print("   text:", text_of(ph)[:1500])


def pictures() -> None:
    """Each open campaign's own page: its share image and its <img>s."""
    status, _, html, _ = get(LISTS[0])
    paths = re.findall(r'<li><a href="(/c/[^"]+)">', html)
    print("==", LISTS[0], "status", status, "| campaigns", len(paths))
    shares: dict[str, int] = {}
    for path in paths[:12]:
        url = "https://www.cliptai.com" + path
        st, _, page, _ = get(url)
        title = re.search(r"<title>(.*?)</title>", page, re.S)
        print("\n--", url, "status", st, "bytes", len(page))
        print("   title:", (title.group(1).strip() if title else "?")[:140])
        for prop in ("og:image", "twitter:image"):
            m = re.search(r'<meta[^>]+(?:property|name)="' + prop + r'"[^>]+content="([^"]+)"', page) or \
                re.search(r'<meta[^>]+content="([^"]+)"[^>]+(?:property|name)="' + prop + r'"', page)
            print("  ", prop + ":", m.group(1) if m else "none")
            if m and prop == "og:image":
                shares[m.group(1)] = shares.get(m.group(1), 0) + 1
        imgs = re.findall(r'<img[^>]+src="([^"]+)"', page)
        print("   <img>:", len(imgs), "|", ", ".join(imgs[:6])[:600] or "none")
        # Pictures can also sit in JSON inside the page.
        js_imgs = sorted(set(re.findall(r'https://[^"\'\s<>]+?\.(?:png|jpe?g|webp|gif)', page)))
        print("   picture addresses anywhere in the page:", len(js_imgs), "|", ", ".join(js_imgs[:6])[:600])
    print("\n== the share images, and how many pages carry each (one on every page is the site's default):")
    for u, n in sorted(shares.items(), key=lambda x: -x[1]):
        print("  ", n, u)


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["detail"]:
        detail()
    elif sys.argv[1:] == ["pictures"]:
        pictures()
    else:
        for u in LISTS:
            show_list(u)
        show_rules()
    print("\nNOTHING WAS CHANGED.")
