"""Can production read Reach's public campaign list, and in what shape?

Owner, 2026-12-08: "is there a way we can show people in the clipping
marketplace current clipping campaigns that are going on in reach so people
can clip them". Reach publishes its live campaigns on public pages but has no
official feed, so showing them means reading one of those pages on a schedule.
Before writing that reader: does this server get the page at all (some sites
refuse servers), and where in it do the campaigns sit (embedded JSON or plain
links)? Read-only; it changes nothing and prints only public page facts.

    cd /opt/highlightz && venv/bin/python scripts/reach_campaigns_check.py

And which channel each live campaign's Watch button will add, and its picture:

    cd /opt/highlightz && venv/bin/python scripts/reach_campaigns_check.py channels

And every live campaign the marketplace will list, newest first, with the
lists each one is on (2026-12-21: Reach's own list lagged its newest). Since
2026-12-24 it starts with how each of the three pages answered THIS box
(a site can serve one box and refuse another) and ends with what the running
server last saved, and which campaigns that is missing:

    cd /opt/highlightz && venv/bin/python scripts/reach_campaigns_check.py list

And how the server's own reads went over the last days, from its log: how
many campaigns each read listed, the reads that listed fewer, and every page
that was refused or timed out (2026-12-25: the pages answered that box and
the saved list was whole, so the question became whether it had dipped):

    cd /opt/highlightz && venv/bin/python scripts/reach_campaigns_check.py history
"""

from __future__ import annotations

import gzip
import json
import re
import urllib.error
import urllib.request

PAGES = (
    "https://reachclipping.com/campaigns",
    "https://contentrewards.com/c/reach",
    "https://contentrewards.com/reach",
    "https://reachclipping.whop.site/campaigns",
)
UA = "Mozilla/5.0 (compatible; HighlightzCampaigns/1.0; +https://highlightz.app)"


def get(url: str) -> tuple[int, dict, str]:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,*/*",
                                               "Accept-Encoding": "gzip"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            body = r.read(4_000_000)
            if r.headers.get("Content-Encoding") == "gzip":
                body = gzip.decompress(body)
            return r.status, dict(r.headers), body.decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), (e.read(20_000) or b"").decode("utf-8", "replace")
    except Exception as e:                                   # noqa: BLE001
        return 0, {}, f"(could not fetch: {type(e).__name__}: {e})"


def find_lists(node, path="$", out=None):
    """Lists of objects that look like campaigns, anywhere in a JSON tree."""
    out = [] if out is None else out
    if isinstance(node, list):
        objs = [x for x in node if isinstance(x, dict)]
        if len(objs) >= 2:
            keys = set().union(*(o.keys() for o in objs[:5]))
            text = " ".join(keys).lower()
            if any(k in text for k in ("title", "name")) and any(
                    k in text for k in ("reward", "budget", "cpm", "pool", "rate", "payout", "amount")):
                out.append((path, len(node), objs[0]))
        for i, x in enumerate(node[:50]):
            find_lists(x, f"{path}[{i}]", out)
    elif isinstance(node, dict):
        for k, v in node.items():
            find_lists(v, f"{path}.{k}", out)
    return out


def show(url: str) -> None:
    print("\n==", url)
    status, headers, html = get(url)
    h = {k.lower(): v for k, v in headers.items()}
    print("status", status, "| type", h.get("content-type", "?"), "| bytes", len(html),
          "| server", h.get("server", "?"), "| cf-ray" if "cf-ray" in h else "")
    if status != 200:
        print("body starts:", re.sub(r"\s+", " ", html[:300]))
        return
    title = re.search(r"<title>(.*?)</title>", html, re.S)
    print("title:", (title.group(1).strip() if title else "?")[:120])
    # 1. Next.js pages-router data
    nd = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if nd:
        try:
            data = json.loads(nd.group(1))
            lists = find_lists(data)
            print("__NEXT_DATA__: yes,", len(lists), "campaign-like lists")
            for path, n, first in lists[:3]:
                print("  ", path, "items:", n)
                print("   first:", json.dumps(first)[:900])
        except ValueError:
            print("__NEXT_DATA__: present but not JSON")
    # 2. JSON-LD
    for blob in re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', html, re.S)[:3]:
        print("ld+json:", re.sub(r"\s+", " ", blob)[:300])
    # 3. Next.js app-router payloads and any "campaign" mentions in scripts
    rsc = html.count("self.__next_f.push")
    print("app-router payload chunks:", rsc)
    for m in list(re.finditer(r'campaign', html, re.I))[:0]:
        pass
    hits = [m.start() for m in re.finditer(r'"(?:title|name)\\?"\s*:\s*\\?"[^"\\]{3,80}\\?"', html)]
    print("title/name fields in the page source:", len(hits))
    for i in hits[:3]:
        print("   ...", re.sub(r"\s+", " ", html[max(0, i - 200):i + 500]).replace("\\\"", '"')[:700])
    # 4. Plain links to campaign pages
    links = re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', html, re.S)
    camp = [(h_, re.sub(r"<[^>]+>|\s+", " ", t).strip()) for h_, t in links
            if re.search(r"campaign|/c/|/[A-Z][A-Za-z0-9]+$", h_)]
    print("links that look like campaigns:", len(camp))
    for h_, t in camp[:8]:
        print("  ", h_[:90], "|", t[:110])
    if not nd and not hits and not camp:
        body = re.sub(r"<script.*?</script>|<style.*?</style>", "", html, flags=re.S)
        print("page text starts:", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body))[:600])


def channels() -> None:
    """Each live campaign and the channel(s) its page links, as the
    marketplace's Watch buttons will offer them (src/campaigns/reach.py).
    Reads only; the saved list is not touched."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from src.campaigns import reach
    rows, _lists = _merged(reach)
    print(f"== {len(rows)} live campaigns")
    pages = {}
    for r in rows:
        page = get(r["url"])[2]
        ch, img = reach.channels_in(page), reach.share_image(page, r["url"])
        if (not ch or not img) and r.get("join") and r["join"] != r["url"]:
            other = get(r["join"])[2]
            ch, img = ch or reach.channels_in(other), img or reach.share_image(other, r["join"])
        pages[r["url"]] = {"at": 0, "ch": ch, "img": img}
    reach.attach_channels(rows, pages)
    for r in rows:
        btn = (", ".join(c["platform"] + "/" + c["login"] for c in r["channels"])
               or ("Find " + r["find"] if r["find"] else "(no button)"))
        print(f"  {r['title'][:60]:60}  ->  {btn}")
        print(f"  {'':60}     picture: {r['image'][:110] or '(none)'}")


def _merged(reach, answers: dict | None = None):
    lists = {}
    for u in (reach.REACH_LIST, reach.STORE_LIST, reach.CR_LIST):
        status, _headers, body = get(u)
        lists[u] = body if status == 200 else ""
        if answers is not None:
            answers[u] = (status, len(body), "" if status == 200 else re.sub(r"\s+", " ", body[:120]))
    return reach.merge(reach.parse_reach(lists[reach.REACH_LIST]), reach.parse_store(lists[reach.STORE_LIST]),
                       reach.parse_cr(lists[reach.CR_LIST])), lists


def listing() -> None:
    """Every live campaign the marketplace will list, newest first, and the
    lists it was found on. Reads only; the saved list is not touched."""
    import sys
    import time
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from src.campaigns import reach
    answers: dict = {}
    rows, lists = _merged(reach, answers)
    own, store, cr = (reach.parse_reach(lists[reach.REACH_LIST]), reach.parse_store(lists[reach.STORE_LIST]),
                      reach.parse_cr(lists[reach.CR_LIST]))
    print("== how each page answered this box")
    for label, u, n in (("Reach's own list", reach.REACH_LIST, len(own)), ("storefront", reach.STORE_LIST, len(store)),
                        ("Content Rewards", reach.CR_LIST, len(cr))):
        status, size, body = answers[u]
        verdict = "ok" if n else ("REFUSED OR DOWN" if status != 200 else "READ, BUT NO CAMPAIGNS FOUND IN IT")
        print(f"  {label:17} HTTP {status or 'none'}  {size:>7} bytes  {n:>3} campaigns  {verdict}")
        if status != 200 and body:
            print(f"  {'':17} it said: {body}")
    now = time.time()
    rows = reach.newest_first(rows, {}, now, now)
    print(f"== the marketplace will list {len(rows)}, newest first")
    for r in rows:
        on = "".join(k for k, hit in (
            ("R", any(reach.same_campaign(r, x) for x in own)),
            ("S", any(reach.same_campaign(r, {**x, "join": x["join"]}) for x in store.values())),
            ("C", any(reach.same_campaign(r, x) for x in cr))) if hit)
        when = time.strftime("%b %d", time.gmtime(r["launched"])) if r.get("launched") else "      "
        print(f"  {when}  {on:3}  {r['title'][:64]}")
    print("  (R = Reach's own list, S = its storefront, C = Content Rewards)")
    _saved(reach, rows, now)


def _saved(reach, rows: list, now: float) -> None:
    """What the running server last saved, against what was just read."""
    try:
        saved = json.loads(reach._FILE.read_text())
    except (OSError, ValueError):
        print(f"== the server has saved no list yet ({reach._FILE})")
        return
    have = saved.get("rows") or []
    at = float(saved.get("checked_at") or 0)
    ago = f"{int((now - at) / 60)} min ago" if at else "never"
    print(f"== the server's saved list: {len(have)} campaigns, last good read {ago}")
    src = saved.get("sources") or {}
    if src:
        notes = src.get("notes") or {}
        print("   its last read: " + ", ".join(
            f"{label} {src.get(k, 0)}" + (f" ({notes[k]})" if notes.get(k) else "")
            for k, label in (("reach", "Reach's own"), ("store", "storefront"), ("cr", "Content Rewards"))))
    missing = [r for r in rows if not any(reach.same_campaign(r, h) for h in have)]
    if not rows:
        print("   nothing was read just now, so there is nothing to compare it with")
    elif missing:
        print(f"   NOT ON THE MARKETPLACE: {len(missing)} campaigns read just now")
        for r in missing:
            print(f"     {r['title'][:70]}")
    else:
        print("   every campaign read just now is on it")


HISTORY_DAYS = 6
_LIST_NAMES = (("reachclipping.com/campaigns", "Reach's own list"), ("whop.site/campaigns", "storefront"),
               ("contentrewards.com/c/reach", "Content Rewards list"))


def _journal() -> list[str]:
    """The server's log lines about Reach reads, oldest first."""
    import subprocess
    try:
        out = subprocess.run(["journalctl", "-u", "highlightz", "--since", f"{HISTORY_DAYS} days ago",
                              "--no-pager", "-o", "short-iso"], capture_output=True, text=True, timeout=120).stdout
    except (OSError, subprocess.SubprocessError) as e:
        print(f"(could not read the log: {type(e).__name__}: {e})")
        return []
    return [ln for ln in out.splitlines() if "reach_campaigns_" in ln]


def history(lines: list[str] | None = None) -> None:
    """Every read the server logged: per day, how many, how many campaigns
    they listed, the short ones, and the pages that failed. Reads only."""
    lines = _journal() if lines is None else lines
    days: dict = {}
    short: list = []
    for ln in lines:
        i = ln.find("{")
        if i < 0:
            continue
        try:
            d = json.loads(ln[i:])
        except ValueError:
            continue
        when = ln.split(" ", 1)[0]
        day = days.setdefault(when[:10], {"reads": [], "empty": 0, "fails": {}, "errors": 0})
        ev = d.get("event")
        if ev == "reach_campaigns_read":
            day["reads"].append((when, int(d.get("count") or 0), d.get("from_cr"), d.get("from_store"), d.get("from_reach")))
        elif ev == "reach_campaigns_empty":
            day["empty"] += 1
        elif ev == "reach_campaigns_error":
            day["errors"] += 1
        elif ev == "reach_campaigns_fetch":
            url = str(d.get("url") or "")
            name = next((n for part, n in _LIST_NAMES if part in url), "a campaign's page")
            why = f"HTTP {d['status']}" if d.get("status") else str(d.get("error") or "?")
            key = (name, why)
            day["fails"][key] = day["fails"].get(key, 0) + 1
    if not days:
        print(f"== no Reach reads in the server's log for the last {HISTORY_DAYS} days")
        return
    print(f"== the server's Reach reads, last {HISTORY_DAYS} days (one read every 10 minutes is 144 a day)")
    total = bad = 0
    for name in sorted(days):
        day = days[name]
        counts = sorted(c for _w, c, *_ in day["reads"])
        usual = counts[len(counts) // 2] if counts else 0
        # Short: a read that listed clearly fewer than that day's usual, or
        # one that got nothing from Content Rewards, where the newest are.
        low = [r for r in day["reads"] if r[1] < usual - 3 or r[2] == 0]
        total += len(day["reads"]) + day["empty"]
        bad += len(low) + day["empty"]
        short += low
        span = f"{counts[0]} to {counts[-1]}" if counts and counts[0] != counts[-1] else (str(usual) if counts else "none")
        print(f"  {name}  reads: {len(day['reads']):>3}   campaigns listed: {span:9}  short reads: {len(low):>3}"
              f"   reads with every page down: {day['empty']}" + (f"   crashes: {day['errors']}" if day["errors"] else ""))
        for (who, why), n in sorted(day["fails"].items(), key=lambda kv: -kv[1]):
            print(f"  {'':10}  not read {n:>3} times: {who} ({why})")
    if short:
        print(f"== the last short reads (of {len(short)})")
        for when, count, cr, store, own in short[-8:]:
            parts = [f"Content Rewards {cr}"] if cr is not None else []
            parts += [f"storefront {store}"] if store is not None else []
            parts += [f"Reach's own {own}"] if own is not None else []
            print(f"  {when[:16].replace('T', ' ')}  listed {count}" + (f"  ({', '.join(parts)})" if parts else ""))
    if bad:
        print(f"RESULT: {bad} of {total} reads listed fewer campaigns than usual. For the ten minutes after each,")
        print("        the marketplace showed fewer, the newest ones first to go.")
    else:
        print(f"RESULT: all {total} reads listed the full set. The server has been keeping up.")


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["channels"]:
        channels()
    elif sys.argv[1:] == ["list"]:
        listing()
    elif sys.argv[1:] == ["history"]:
        history()
    else:
        for u in PAGES:
            show(u)
    print("\nNOTHING WAS CHANGED.")
