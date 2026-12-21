"""Every live Reach campaign, newest first (src/campaigns/reach.py).

Owner, 2026-12-21: "our marketplace is missing a lot of the new campaigns I
need this to be fixed so we are constantly covering the newest reach clipping
campaigns". Read that day: Reach's own list (37) lagged its campaigns on
Content Rewards; the newest (the $20,000 TFUE Tournament campaign, launched
the day before, and four more) were only on the storefront and on Content
Rewards' Reach page, and the storefront was used for pay figures alone.

The Content Rewards fixture copies the shape of contentrewards.com/c/reach that
day: the campaigns as data streamed into the page (self.__next_f.push), "$$"
for a leading "$", direction marks around a rate range.
"""

import asyncio
import json
import time

import pytest

from src.campaigns import reach

NOW = 1797800000.0            # 2026-12-21
DAY = 86400


def _cr_campaign(cid, title, launched_days_ago, *, kind="cpm", total=5000, spent=0, rate="$$1",
                 opens=None, closes=None, thumb="https://crusercontent.com/x/thumb.webp"):
    c = {"id": cid, "title": title, "type": kind, "budgetTotalRaw": total, "budgetSpentRaw": spent,
         "availableBudgetRaw": total - spent, "launchedAtMs": int((NOW - launched_days_ago * DAY) * 1000),
         "opensAt": opens, "thumbnail": thumb, "brand": "Reach", "organizationProfileHandle": "reach",
         "platforms": ["instagram", "tiktok", "x", "youtube"]}
    if kind == "pool":
        c.update(poolCents=total * 100, closesAt=closes)
    else:
        c["ratePer1kLabel"] = rate
    return c


def cr_page(campaigns, cursor=None) -> str:
    data = "5:" + json.dumps({"profile": {"campaignsLaunched": 131},
                              "initialPage": {"campaigns": campaigns, "nextCursor": cursor, "pageIndex": 0}})
    chunk = json.dumps(data)[1:-1]
    return ('<html><head><title>Reach Clipping Campaigns | Content Rewards</title></head><body>'
            f'<script>self.__next_f.push([1,"{chunk}"])</script></body></html>')


TFUE = _cr_campaign("cf35a4d1-bc1b-4806-9ea3-4562328254a4", "$$20,000 TFUE Tournament Campaign", 1,
                    total=20000, spent=4964.03)
GIRLIES = _cr_campaign("0a1b2c3d-1111-2222-3333-444455556666", "$$10,000 Girlies Cup Clipping Campaign", 5,
                       total=10000, spent=3620.61, rate="\u2066$0.75\u2013$1\u2069")
CORE_POOL = _cr_campaign("f61f31ed-09bf-4394-8309-4533cbebcabe", "$$30,000 CORE Pool Campaign", 10,
                         kind="pool", total=30000, closes="2027-01-10T09:00:00.000Z")
SPENT = _cr_campaign("aaaaaaaa-0000-0000-0000-000000000001", "$$5,000 Gone Campaign", 20,
                     total=5000, spent=5000)
CLOSED = _cr_campaign("aaaaaaaa-0000-0000-0000-000000000002", "$$3,000 Closed Pool", 30,
                      kind="pool", total=3000, closes="2026-12-01T00:00:00.000Z")
NOT_YET = _cr_campaign("aaaaaaaa-0000-0000-0000-000000000003", "$$4,000 Soon Campaign", 0,
                       opens="2027-02-01T00:00:00.000Z")
CR = cr_page([TFUE, GIRLIES, CORE_POOL, SPENT, CLOSED, NOT_YET])

# Reach's own list, the shape src/campaigns/reach.py reads: no TFUE yet, the
# other two by name, and an older CORE pool of a different size.
REACH = """<html><body>
<a href="/GirliesCup"><span>Live</span><span>Girlies Squad</span><h3>$10,000 Girlies Cup Clipping Campaign</h3>
  <span>10,000 MVR</span><span>·</span><span>$10,000 budget</span></a>
<a href="/CORE30k"><span>Live</span><span>CORE</span><h3>$30,000 CORE Pool Campaign</h3>
  <span>2,000,000 MVR</span><span>·</span><span>$30,000 budget</span></a>
<a href="/CORE"><span>Live</span><span>CORE</span><h3>$20,000 CORE Pool Campaign</h3>
  <span>2,000,000 MVR</span><span>·</span><span>$20,000 budget</span></a>
<a href="/COREGAMING"><span>Live</span><span>CORE</span><h3>$15,000 CORE GAMING Campaign</h3>
  <span>10,000 MVR</span><span>·</span><span>$15,000 budget</span></a>
<a href="/Yusuf"><span>Live</span><span>Yusuf</span><h3>Yusuf7n $2,500 Clipping Campaign</h3>
  <span>10,000 MVR</span><span>·</span><span>$2,500 budget</span></a>
</body></html>"""

# The storefront: TFUE (also on Content Rewards), CORE GAMING topped up to
# $19.4K, Yusuf7n with its words in another order, and Emiru on neither of the
# others.
STORE = """<html><body>
<a href="https://contentrewards.com/c/campaigns/cf35a4d1-bc1b-4806-9ea3-4562328254a4?src=share">
  <h3>$20,000 TFUE Tournament Campaign</h3><span>0</span><span>submissions</span><span>$1</span><span>/ 1K views</span><span>$0 of $20K</span></a>
<a href="https://contentrewards.com/c/campaigns/b0614c00-0000-0000-0000-000000000009">
  <h3>$15,000 CORE GAMING Campaign</h3><span>709</span><span>submissions</span><span>$1</span><span>/ 1K views</span><span>$18K of $19.4K</span></a>
<a href="https://contentrewards.com/c/campaigns/09901f8e-e4e2-4115-97bc-9d41e6ee73f6">
  <h3>$2,500 Yusuf7n Clipping Campaign</h3><span>182</span><span>submissions</span><span>$0.50</span><span>/ 1K views</span><span>$1K of $2.5K</span></a>
<a href="https://contentrewards.com/c/campaigns/e1e1e1e1-0000-0000-0000-000000000007">
  <h3>$7,500 Emiru Clipping Campaign</h3><span>105</span><span>submissions</span><span>$2</span><span>/ 1K views</span><span>$6.3K of $7.5K</span></a>
</body></html>"""


@pytest.fixture(autouse=True)
def fresh_state(tmp_path, monkeypatch):
    monkeypatch.setattr(reach, "_FILE", tmp_path / "reach_campaigns.json")
    monkeypatch.setattr(reach, "_state", {"rows": [], "checked_at": 0.0})


def _fetch(pages):
    async def get(url):
        return pages.get(url, "")
    return get


# ── Content Rewards' Reach page ──────────────────────────────────────────────

def test_content_rewards_gives_every_open_campaign_newest_first():
    rows = reach.parse_cr(CR, now=NOW)
    assert [r["title"] for r in rows] == ["$20,000 TFUE Tournament Campaign",
                                         "$10,000 Girlies Cup Clipping Campaign", "$30,000 CORE Pool Campaign"]
    tfue = rows[0]
    assert tfue["join"] == tfue["url"] == "https://contentrewards.com/c/campaigns/" + TFUE["id"]
    assert (tfue["budget"], tfue["paid"], tfue["rate"], tfue["pool"]) == (20000, 4964.03, 1.0, False)
    assert tfue["card_img"] == "https://crusercontent.com/x/thumb.webp"
    assert rows[1]["rate"] == 0.75 and rows[1]["rate_to"] == 1.0, "the rate range was misread"
    assert rows[2]["pool"] and rows[2]["budget"] == 30000 and rows[2]["rate"] is None


def test_spent_closed_and_not_yet_open_campaigns_are_left_out():
    titles = {r["title"] for r in reach.parse_cr(CR, now=NOW)}
    assert not titles & {"$5,000 Gone Campaign", "$3,000 Closed Pool", "$4,000 Soon Campaign"}


def test_a_page_that_is_not_that_shape_gives_nothing():
    for page in ("", "<html>changed</html>", '<script>self.__next_f.push([1,"{oops"])</script>'):
        assert reach.parse_cr(page, now=NOW) == []


# ── one row per campaign, from three lists ───────────────────────────────────

def _merged():
    return reach.merge(reach.parse_reach(REACH), reach.parse_store(STORE), reach.parse_cr(CR, now=NOW))


def test_a_campaign_reachs_own_list_does_not_have_yet_is_listed():
    rows = _merged()
    tfue = [r for r in rows if "TFUE" in r["title"]]
    assert len(tfue) == 1, "the newest campaign is missing or listed twice"
    assert tfue[0]["name"] == "TFUE", "no name to find the streamer by"


def test_each_campaign_once_whichever_lists_it_is_on():
    titles = [r["title"] for r in _merged()]
    assert titles.count("$10,000 Girlies Cup Clipping Campaign") == 1
    assert titles.count("$15,000 CORE GAMING Campaign") == 1, "a topped-up budget split it in two"
    assert sum("Yusuf7n" in t for t in titles) == 1, "the same words in another order split it"
    # Same words, different size: two campaigns.
    assert titles.count("$30,000 CORE Pool Campaign") == 1 and titles.count("$20,000 CORE Pool Campaign") == 1
    assert "$7,500 Emiru Clipping Campaign" in titles, "a storefront-only campaign was dropped"


def test_reachs_own_list_gives_the_streamer_and_its_page():
    girlies = next(r for r in _merged() if "Girlies" in r["title"])
    assert girlies["name"] == "Girlies Squad" and girlies["url"] == "https://reachclipping.com/GirliesCup"
    assert girlies["join"] == "https://contentrewards.com/c/campaigns/" + GIRLIES["id"]
    assert girlies["rate"] == 0.75 and girlies["paid"] == 3620.61, "Content Rewards' figures were lost"


def test_the_storefront_fills_pay_content_rewards_did_not_give():
    yusuf = next(r for r in _merged() if "Yusuf7n" in r["title"])
    assert yusuf["rate"] == 0.5 and yusuf["url"] == "https://reachclipping.com/Yusuf"


def test_names_are_only_guessed_from_simple_titles():
    assert reach._name_from("$10,000 TimTheTatMan Gaming Campaign") == "TimTheTatMan"
    assert reach._name_from("$4,000 Nalopia & Jacque Gaming Campaign") == "Nalopia & Jacque"
    assert reach._name_from("$5,000 Lacy 30 Day Campaign (Twitter/X)") == "Lacy"
    assert reach._name_from("$5,000 Read The Room x CLIX Campaign") == ""
    assert reach._name_from("Double Coverage x Brez Podcast | $5,000") == ""


# ── newest first ─────────────────────────────────────────────────────────────

def test_newest_first_and_a_new_undated_one_goes_on_top():
    rows = _merged()
    seen = {}
    first = reach.newest_first(rows, seen, since=NOW, now=NOW)
    assert first[0]["title"] == "$20,000 TFUE Tournament Campaign"
    dated = [r for r in first if r.get("launched")]
    assert first[:len(dated)] == dated, "an undated campaign from the first read jumped the dated ones"
    # A campaign that appears later, on Reach's list alone, is new as of then.
    later = NOW + 3600
    new = {"title": "$9,000 Brand New Campaign", "name": "New", "budget": 9000,
           "url": "https://reachclipping.com/New", "rate": None, "rate_to": None, "pool": False,
           "paid": None, "join": "", "card_img": ""}
    again = reach.newest_first(rows + [new], seen, since=NOW, now=later)
    assert again[0]["title"] == "$9,000 Brand New Campaign"


def test_a_read_puts_the_newest_on_the_marketplace_and_keeps_it_over_a_restart(monkeypatch):
    monkeypatch.setattr(reach.time, "time", lambda: NOW)
    pages = {reach.REACH_LIST: REACH, reach.STORE_LIST: STORE, reach.CR_LIST: CR}
    assert asyncio.run(reach.refresh(_fetch(pages))) is True
    shown = reach.rows(now=NOW)["rows"]
    assert shown[0]["title"] == "$20,000 TFUE Tournament Campaign"
    assert all("cr_id" not in r for r in shown)
    saved = json.loads(reach._FILE.read_text())
    assert saved["since"] == NOW and saved["seen"], "first-seen times were not kept for a restart"
    reach._state.update(rows=[], checked_at=0.0, seen={}, since=0.0)
    reach.load()
    assert reach.rows(now=NOW)["rows"][0]["title"] == "$20,000 TFUE Tournament Campaign"


def test_content_rewards_down_still_lists_the_other_two():
    pages = {reach.REACH_LIST: REACH, reach.STORE_LIST: STORE, reach.CR_LIST: ""}
    asyncio.run(reach.refresh(_fetch(pages)))
    titles = [r["title"] for r in reach.rows()["rows"]]
    assert "$20,000 TFUE Tournament Campaign" in titles, "the storefront alone no longer lists it"
    assert "$10,000 Girlies Cup Clipping Campaign" in titles


def test_the_app_shows_a_rate_range_and_where_the_link_goes():
    from src.dashboard.aurora_html import DASHBOARD_HTML
    assert "(r.rate_to ? '–' + campMoney(r.rate_to) : '')" in DASHBOARD_HTML
    assert "'Rules & join on Content Rewards'" in DASHBOARD_HTML
