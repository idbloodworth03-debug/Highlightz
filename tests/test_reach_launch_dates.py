"""The day a Reach campaign went out, on its card, and a visible check that the
three lists are being read (src/campaigns/reach.py).

Owner, 2026-12-24: "also make sure we updating the reach campaigns I see a lot
on there that I dont see on mine that just came", then "can we also put the
date it was put out at if possible also".

Read that day: the reader, run from a dev box, listed every campaign on all
three of Reach's lists, the two launched the day before on top. So the code
was not dropping any; what a dev box cannot show is how the three pages answer
the SERVER, and until now only a log line said. Now each read keeps how every
list answered (`sources`), the marketplace shows that line to admins, and the
check script prints it beside the server's saved list.

The date: Content Rewards' list gives a launch time for the campaigns on it.
The rest (on the storefront or Reach's own list alone) are dated from the
campaign's own Content Rewards page, whose description carries
`datePublished`, the same moment. Reach's own campaign pages carry no date
but link that page.

And a wrong name found on the newest campaign: "$5,300 Kazlic Clipping
Campaign" was read as "$5,300 K" and "azlic".
"""

import asyncio
import base64
import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from itsdangerous import TimestampSigner

from src.campaigns import reach
from src.dashboard import api

NOW = 1798100000.0            # 2026-12-24
DAY = 86400
TIM = "https://contentrewards.com/c/campaigns/4e8f7d3a-4582-4323-a4e9-56b8a5403ab5"
ABS = "https://contentrewards.com/c/campaigns/4f0a64cd-3751-45cd-bb68-5e6fa74b07d6"
KAZ = "7703e40f-53f5-4a86-bc35-82c9014e418c"


def _iso(ts: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(ts))


def cr_campaign_page(url: str, published: float) -> str:
    """A campaign's page on Content Rewards, the part that is read."""
    ld = {"@context": "https://schema.org", "@graph": [
        {"@id": url, "@type": "WebPage", "datePublished": _iso(published), "name": "x", "url": url}]}
    return ('<html><head><meta property="og:image" content="https://img.example/pic.jpg">'
            '<script type="application/ld+json">' + json.dumps(ld) + "</script></head><body>campaign</body></html>")


def cr_list(campaigns: list) -> str:
    data = "5:" + json.dumps({"initialPage": {"campaigns": campaigns, "nextCursor": None}})
    return "<html><script>self.__next_f.push([1," + json.dumps(data) + "])</script></html>"


KAZLIC = {"id": KAZ, "title": "$$5,300 Kazlic Clipping Campaign", "type": "cpm", "budgetTotalRaw": 5320,
          "availableBudgetRaw": 5320, "budgetSpentRaw": 0, "launchedAtMs": int((NOW - DAY) * 1000),
          "ratePer1kLabel": "$$0.75", "thumbnail": "https://img.example/k.jpg"}
CR = cr_list([KAZLIC])

# Reach's own list: Absorber, on no other list.
REACH = """<html><body>
<a href="/Absorber"><span>Live</span><span>Absorber</span><h3>$8,500 Absorber Fortnite Campaign</h3>
  <span>10,000 MVR</span><span>·</span><span>$8,500 budget</span></a>
<a href="/REACH"><span>Live</span><span>REACH</span><h3>$1,000 REACH Clipping Campaign</h3>
  <span>5,000 MVR</span><span>·</span><span>$1,000 budget</span></a>
</body></html>"""
# Its page: no date of its own, one link to its Content Rewards page.
ABSORBER_PAGE = ('<html><body><a href="/campaigns">Campaigns</a><a href="/REACH">More</a>'
                 f'<a href="{ABS}?src=share">Join</a></body></html>')
# This one links no Content Rewards page at all.
REACH_OWN_PAGE = '<html><body><a href="https://whop.com/reachclipping/products/x/">Join</a></body></html>'

# The storefront: Kazlic (also on Content Rewards) and TimTheTatMan (only here).
STORE = f"""<html><body>
<a href="https://contentrewards.com/c/campaigns/{KAZ}?src=share">
  <h3>$5,300 Kazlic Clipping Campaign</h3><span>0</span><span>submissions</span><span>$0.75</span><span>/ 1K views</span><span>$0 of $5.3K</span></a>
<a href="{TIM}?src=share">
  <h3>$10,000 TimTheTatMan Gaming Campaign</h3><span>197</span><span>submissions</span><span>$1</span><span>/ 1K views</span><span>$4.5K of $10K</span></a>
</body></html>"""

PAGES = {reach.REACH_LIST: REACH, reach.STORE_LIST: STORE, reach.CR_LIST: CR,
         TIM: cr_campaign_page(TIM, NOW - 6 * DAY),
         "https://reachclipping.com/Absorber": ABSORBER_PAGE,
         ABS: cr_campaign_page(ABS, NOW - 12 * DAY),
         "https://reachclipping.com/REACH": REACH_OWN_PAGE,
         reach.CR_CAMPAIGN + KAZ: cr_campaign_page(reach.CR_CAMPAIGN + KAZ, NOW - DAY)}


@pytest.fixture(autouse=True)
def fresh_state(tmp_path, monkeypatch):
    monkeypatch.setattr(reach, "_FILE", tmp_path / "reach_campaigns.json")
    monkeypatch.setattr(reach, "_state", {"rows": [], "checked_at": 0.0})
    monkeypatch.setattr(reach, "_fetch_note", {})
    monkeypatch.setattr(reach.time, "time", lambda: NOW)


def _fetch(pages, log=None):
    async def get(url):
        if log is not None:
            log.append(url)
        return pages.get(url, "")
    return get


def _by_title(rows):
    return {r["title"]: r for r in rows}


# ── the date on a campaign's own page ────────────────────────────────────────

def test_a_campaign_page_gives_the_day_it_was_published():
    assert reach.published_at(cr_campaign_page(TIM, NOW - 6 * DAY), NOW) == NOW - 6 * DAY


def test_no_date_a_future_date_or_nonsense_is_no_date():
    assert reach.published_at("<html><body>nothing</body></html>", NOW) == 0
    assert reach.published_at(cr_campaign_page(TIM, NOW + 30 * DAY), NOW) == 0, "a campaign launched next month"
    bad = '<script type="application/ld+json">{"datePublished":"last tuesday"}</script>'
    assert reach.published_at(bad, NOW) == 0
    # The same words outside the page's own description are not it.
    assert reach.published_at('<p>"datePublished":"2026-12-01T00:00:00.000Z"</p>', NOW) == 0


def test_reachs_page_gives_its_content_rewards_page_only_when_it_links_one():
    assert reach.cr_link(ABSORBER_PAGE) == ABS
    assert reach.cr_link(REACH_OWN_PAGE) == ""
    two = ABSORBER_PAGE + f'<a href="{TIM}">another campaign</a>'
    assert reach.cr_link(two) == "", "two campaigns linked: which is this page's is a guess"


# ── every campaign dated where its date is published ─────────────────────────

def test_a_campaign_no_list_dates_takes_its_date_from_its_page_and_is_sorted_by_it():
    asyncio.run(reach.refresh(_fetch(PAGES)))
    shown = reach.rows(now=NOW)["rows"]
    by = _by_title(shown)
    assert by["$5,300 Kazlic Clipping Campaign"]["launched"] == NOW - DAY, "the list's own launch time"
    assert by["$10,000 TimTheTatMan Gaming Campaign"]["launched"] == NOW - 6 * DAY, "the storefront's, from its page"
    assert by["$8,500 Absorber Fortnite Campaign"]["launched"] == NOW - 12 * DAY, "Reach's, through the page it links"
    assert not by["$1,000 REACH Clipping Campaign"].get("launched"), "a date was made up"
    assert [r["title"] for r in shown] == ["$5,300 Kazlic Clipping Campaign", "$10,000 TimTheTatMan Gaming Campaign",
                                           "$8,500 Absorber Fortnite Campaign", "$1,000 REACH Clipping Campaign"]
    # Reach's page stays the card's link; the date came from elsewhere.
    assert by["$8,500 Absorber Fortnite Campaign"]["url"] == "https://reachclipping.com/Absorber"


def test_the_pages_are_read_once_not_on_every_ten_minute_read():
    log = []
    asyncio.run(reach.refresh(_fetch(PAGES, log)))
    first = len(log)
    asyncio.run(reach.refresh(_fetch(PAGES, log)))
    assert len(log) - first == 3, f"a second read fetched more than the three lists: {log[first:]}"
    # The undated one is not asked again every time either.
    assert "launched" in reach._state["pages"]["https://reachclipping.com/REACH"]


def test_a_list_saved_before_dates_were_read_gets_them_on_the_next_read():
    """The first read after the deploy: pages read yesterday, with no date."""
    asyncio.run(reach.refresh(_fetch(PAGES)))
    for p in reach._state["pages"].values():
        p.pop("launched", None)
    for r in reach._state["rows"]:
        if r["title"] != "$5,300 Kazlic Clipping Campaign":
            r.pop("launched", None)
    log = []
    asyncio.run(reach.refresh(_fetch(PAGES, log)))
    assert TIM in log and "https://reachclipping.com/Absorber" in log
    assert reach.CR_CAMPAIGN + KAZ not in log, "a campaign the list already dates was read again for its date"
    assert _by_title(reach.rows(now=NOW)["rows"])["$10,000 TimTheTatMan Gaming Campaign"]["launched"] == NOW - 6 * DAY


def test_a_campaign_that_leaves_the_dated_list_keeps_its_date():
    """Kazlic drops off Content Rewards' Reach list but stays on the storefront."""
    asyncio.run(reach.refresh(_fetch(PAGES)))
    gone = {**PAGES, reach.CR_LIST: cr_list([])}
    asyncio.run(reach.refresh(_fetch(gone)))
    assert _by_title(reach.rows(now=NOW)["rows"])["$5,300 Kazlic Clipping Campaign"]["launched"] == NOW - DAY


# ── the K in Kazlic ──────────────────────────────────────────────────────────

def test_a_name_that_starts_with_k_or_m_keeps_its_first_letter():
    assert reach._name_from("$5,300 Kazlic Clipping Campaign") == "Kazlic"
    assert reach._name_from("$2,500 Marlon Clipping Campaign") == "Marlon"
    assert "kazlic" in reach._words("$5,300 Kazlic Clipping Campaign")
    asyncio.run(reach.refresh(_fetch(PAGES)))
    assert _by_title(reach.rows(now=NOW)["rows"])["$5,300 Kazlic Clipping Campaign"]["name"] == "Kazlic"


def test_an_amount_written_with_k_is_still_an_amount():
    assert reach._title_amount("$15K CORE Pool Campaign") == 15000
    assert reach._title_amount("$5,300 Kazlic Clipping Campaign") == 5300
    assert reach._title_amount("$1.8K Pool") == 1800
    assert reach._words("$15K CORE Pool Campaign") == frozenset({"core", "pool"})
    assert reach.same_campaign({"title": "Kazlic $5,300 Clipping Campaign", "budget": 5300},
                               {"title": "$5,300 Kazlic Clipping Campaign", "budget": 5320})


# ── how each list read ───────────────────────────────────────────────────────

def test_a_read_keeps_how_many_campaigns_each_list_gave():
    asyncio.run(reach.refresh(_fetch(PAGES)))
    src = reach.sources()
    assert (src["reach"], src["store"], src["cr"]) == (2, 2, 1) and src["at"] == NOW and src["notes"] == {}
    assert json.loads(reach._FILE.read_text())["sources"]["cr"] == 1, "not kept for the check script"


def test_a_list_that_stops_reading_says_so_and_the_marketplace_is_told():
    asyncio.run(reach.refresh(_fetch(PAGES)))
    assert asyncio.run(reach.refresh(_fetch(PAGES))) is False
    down = {**PAGES, reach.CR_LIST: "", reach.STORE_LIST: ""}
    assert asyncio.run(reach.refresh(_fetch(down))) is True
    src = reach.sources()
    assert (src["reach"], src["store"], src["cr"]) == (2, 0, 0)
    assert src["notes"] == {"store": "not read", "cr": "not read"}
    # Only Reach's own, slower list is left: the two newest are gone, which is
    # exactly what the owner would see.
    assert [r["title"] for r in reach.rows(now=NOW)["rows"]] == ["$8,500 Absorber Fortnite Campaign",
                                                                 "$1,000 REACH Clipping Campaign"]


def test_a_refused_page_is_named_with_its_answer():
    class Answer:
        status_code = 403
        headers = {"content-type": "text/html"}
        text = "<html>denied</html>"

    class Client:
        async def get(self, url):
            return Answer()
    assert asyncio.run(reach._get(Client(), reach.CR_LIST)) == ""
    assert reach._fetch_note[reach.CR_LIST] == "HTTP 403"
    asyncio.run(reach.refresh(_fetch({**PAGES, reach.CR_LIST: ""})))
    assert reach.sources()["notes"] == {"cr": "HTTP 403"}


def test_a_restart_keeps_how_the_lists_read():
    asyncio.run(reach.refresh(_fetch(PAGES)))
    reach._state.update(rows=[], checked_at=0.0, sources={})
    reach.load()
    assert reach.sources()["store"] == 2


# ── the route and the card ───────────────────────────────────────────────────

@pytest.fixture
def client(monkeypatch):
    from src.auth import users as user_store
    people = {"u1": {"id": "u1", "subscription_status": "active", "plan": "pro"},
              "ad": {"id": "ad", "is_admin": True, "subscription_status": "active", "plan": "pro"}}
    monkeypatch.setattr(user_store, "get_by_id", lambda uid: people.get(uid))
    monkeypatch.setattr(api.settings, "campaigns_enabled", True)
    c = TestClient(api.app)

    def login(uid):
        c.cookies.clear()
        signer = TimestampSigner(api.settings.dashboard_secret_key)
        data = base64.b64encode(json.dumps({"auth": True, "user_id": uid, "subscription_status": "active"}).encode())
        c.cookies.set("session", signer.sign(data).decode())
        return c
    c.login = login
    return c


def test_only_an_admin_is_sent_how_the_lists_read(client):
    asyncio.run(reach.refresh(_fetch(PAGES)))
    mine = client.login("ad").get("/campaigns/reach").json()
    assert mine["sources"]["cr"] == 1 and mine["rows"][0]["launched"] == NOW - DAY
    theirs = client.login("u1").get("/campaigns/reach").json()
    assert "sources" not in theirs and theirs["rows"][0]["launched"] == NOW - DAY


def test_the_card_shows_the_launch_day_and_admins_the_read_line():
    from src.dashboard.aurora_html import DASHBOARD_HTML as js
    assert "Launched {reachDay(r.launched)}" in js
    assert "r.launched ?" in js, "a campaign with no date would say Launched Jan 1, 1970"
    assert "{reachSources(data.sources) &&" in js
    # The reconnect path is the one already there: the list is read in refetchAll.
    assert "fetch('/campaigns/reach')" in js and "msg.event==='reach_campaigns_changed'" in js


# ── the check the owner runs on the server ───────────────────────────────────

def test_the_check_says_how_each_page_answered_and_what_the_server_is_missing(monkeypatch, capsys):
    import importlib.util
    spec = importlib.util.spec_from_file_location("reach_check", Path("scripts/reach_campaigns_check.py"))
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)
    # The server's last read got Reach's own list alone.
    asyncio.run(reach.refresh(_fetch({**PAGES, reach.CR_LIST: "", reach.STORE_LIST: ""})))

    def get(url):
        if url == reach.CR_LIST:
            return 403, {}, "<html>Access   denied</html>"
        return (200, {}, PAGES[url]) if url in PAGES else (404, {}, "")
    monkeypatch.setattr(check, "get", get)
    check.listing()
    out = capsys.readouterr().out
    assert "Content Rewards   HTTP 403" in out and "REFUSED OR DOWN" in out and "it said: <html>Access denied</html>" in out
    assert "storefront        HTTP 200" in out
    assert "the server's saved list: 2 campaigns" in out
    assert "storefront 0 (not read)" in out
    assert "NOT ON THE MARKETPLACE: 2 campaigns read just now" in out
    assert "$5,300 Kazlic Clipping Campaign" in out.split("NOT ON THE MARKETPLACE")[1]


# ── how the server's reads went, from its log ────────────────────────────────

def _check():
    import importlib.util
    spec = importlib.util.spec_from_file_location("reach_check_h", Path("scripts/reach_campaigns_check.py"))
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)
    return check


def _line(when, **fields):
    return f"{when}+0000 box highlightz[812]: " + json.dumps({**fields, "level": "info", "timestamp": when})


def test_the_history_counts_the_short_reads_and_names_the_page_that_failed(capsys):
    lines = [_line(f"2026-12-23T10:{m:02d}:00", event="reach_campaigns_read", count=31, from_cr=23, with_channel=11)
             for m in (0, 10, 20, 30)]
    lines += [
        _line("2026-12-23T10:40:00", event="reach_campaigns_fetch", url="https://contentrewards.com/c/reach", status=403),
        _line("2026-12-23T10:40:01", event="reach_campaigns_fetch",
              url="https://reachclipping.whop.site/campaigns", error="ReadTimeout"),
        _line("2026-12-23T10:40:02", event="reach_campaigns_read", count=18, from_cr=0, with_channel=9),
        _line("2026-12-23T10:50:00", event="reach_campaigns_read", count=31, from_cr=23, with_channel=11),
        "2026-12-23T10:51:00+0000 box highlightz[812]: not json reach_campaigns_ at all",
    ]
    _check().history(lines)
    out = capsys.readouterr().out
    assert "2026-12-23  reads:   6   campaigns listed: 18 to 31" in out and "short reads:   1" in out
    assert "not read   1 times: Content Rewards list (HTTP 403)" in out
    assert "not read   1 times: storefront (ReadTimeout)" in out
    assert "2026-12-23 10:40  listed 18  (Content Rewards 0)" in out
    assert "RESULT: 1 of 6 reads listed fewer campaigns than usual." in out


def test_a_clean_history_says_the_server_kept_up(capsys):
    lines = [_line(f"2026-12-24T09:{m:02d}:00", event="reach_campaigns_read", count=30 + (m > 20), from_cr=23,
                   from_store=26, from_reach=18) for m in (0, 10, 20, 30, 40)]
    _check().history(lines)
    out = capsys.readouterr().out
    assert "short reads:   0" in out, "a new campaign arriving was counted as a short read"
    assert "RESULT: all 5 reads listed the full set. The server has been keeping up." in out


def test_no_log_lines_is_said_plainly(capsys):
    _check().history([])
    assert "no Reach reads in the server's log" in capsys.readouterr().out
