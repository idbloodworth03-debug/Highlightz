"""Campaigns advertised on the landing page (owner, 2026-10-25: "make it so
that its advertised on the landing page now as well").

What these defend:
  1. the line above the first headline and the block in Pricing appear only while
     streamers can ask for a campaign (the nav tab's switch), and the half
     for clippers only while the marketplace is open to them;
  2. they keep the page's shape: still eight sections in the same order on
     the same grounds, every anchor resolves, and the copy keeps the page's
     cadence rules (no em dashes, no "no X, no Y", no AI claims);
  3. the fee and the budget range are the campaign settings', as on /promote;
  4. the copy says how clippers enter (post it yourself and add its link, or
     post it from Highlightz on Pro), and the campaign page offers both;
  5. "Browse the campaigns" signs a clipper in and lands on Campaigns.
"""

import re

import pytest
from fastapi.testclient import TestClient

from src.dashboard import api


@pytest.fixture
def flags(monkeypatch):
    def set_(requests=True, campaigns=True, uploads=True, pct=5.0, flat=0.0):
        monkeypatch.setattr(api.settings, "campaign_requests_enabled", requests)
        monkeypatch.setattr(api.settings, "campaigns_enabled", campaigns)
        monkeypatch.setattr(api.settings, "uploads_enabled", uploads)
        monkeypatch.setattr(api.settings, "campaign_fee_pct", pct)
        monkeypatch.setattr(api.settings, "campaign_flat_fee_usd", flat)
        monkeypatch.setattr(api.settings, "campaign_min_budget_usd", 100.0)
        monkeypatch.setattr(api.settings, "campaign_max_budget_usd", 50000.0)
        return api.render_landing()
    return set_


def _block(html: str) -> str:
    return re.search(r'<div class="edit" id="campaigns">.*?<p class="edit-cta">.*?</p></div>',
                     html, re.S).group(0)


def test_nothing_shows_while_streamers_cannot_ask(flags):
    html = flags(requests=False, campaigns=True)
    # The campaigns line, not every line above the headline: the past-streams
    # one (2026-12-18) is there whatever the campaigns switch says.
    assert 'id="campaigns"' not in html and 'class="proof-new" href="#campaigns"' not in html
    assert 'href="#campaigns"' not in html
    assert "<!--CAMPAIGNS-->" not in html and "<!--PROOF_CAMPAIGNS-->" not in html


def test_the_top_line_leads_to_the_block_in_pricing(flags):
    """The line sat on the cover under the name; with the cover gone
    (2026-10-26) it sits in the first screen, just above the headline."""
    html = flags()
    assert html.count('href="#campaigns"') == 1 and html.count('id="campaigns"') == 1
    pricing = html[html.index('<section class="light pricing" id="pricing"'):html.index('id="faq"')]
    assert 'id="campaigns"' in pricing, "the block left Pricing"
    line = html.index('href="#campaigns"')
    assert html.index('id="proof"') < line < html.index('<h1 '), \
        "the line is not in the first screen above the headline"


def test_the_page_keeps_its_shape(flags):
    html = flags()
    secs = re.findall(r'<section class="([^"]*)" id="([^"]+)"', html)
    assert [i for _, i in secs] == ["proof", "numbers", "catches", "score", "watch", "pricing", "faq", "start"]
    assert ["light" in c.split() for c, _ in secs] == [False, False, True, True, False, True, True, False]
    ids = set(re.findall(r'id="([^"]+)"', html))
    for href in set(re.findall(r'href="#([^"]+)"', html)):
        assert href in ids, href


def test_the_copy_keeps_the_pages_rules(flags):
    text = re.sub(r"<[^>]+>", " ", _block(flags()) + api._proof_campaigns())
    assert "—" not in text and "&mdash;" not in text
    assert not re.search(r"[Nn]ot a |[Nn]o [a-z]+, no [a-z]+", text)
    low = text.lower()
    for phrase in ("ai-powered", "powered by ai", "our ai", "machine learning", "guarantee"):
        assert phrase not in low, phrase


def test_the_fee_and_range_come_from_the_settings(flags):
    block = _block(flags(pct=7.5, flat=25.0))
    assert "our fee of $25 per campaign plus 7.5% of the budget is added on top" in block
    assert "$100 to $50,000" in block
    block = _block(flags(pct=5.0))
    assert "our fee of 5% of the budget is added on top" in block


def test_the_clippers_half_follows_the_marketplace_switch(flags):
    block = _block(flags(campaigns=True))
    assert 'href="/login?next=campaigns"' in block and "Clippers play for the pool" in block
    assert ("post each clip, yourself or straight from Highlightz on Pro, and add its link: "
            "a clip counts once its link is there") in block
    block = _block(flags(campaigns=False))
    assert "next=campaigns" not in block and "Clippers play" not in block
    assert 'href="/promote"' in block
    held = _block(flags(uploads=False))
    assert "then post each clip yourself and add its link: a clip counts once its link is there." in held


def test_browse_the_campaigns_signs_in_and_lands_on_campaigns(monkeypatch):
    assert api._after_sign_in("campaigns") == "/?view=campaigns"
    from src.dashboard.aurora_html import DASHBOARD_HTML as page
    deep = page[page.index("_params.get('view') === 'campaigns'"):][:300]
    assert "goMarket('campaigns')" in deep and "history.replaceState" in deep
    assert "const promoting = route === 'marketplace'" in page


def test_the_campaign_page_offers_both_ways_in():
    """Owner, 2026-10-25: "let them post their entry links if they want ...
    dont make it forced". Post it yourself and add the link, or post it from
    Highlightz with Pro."""
    from src.dashboard.aurora_html import DASHBOARD_HTML as page
    camp_page = page[page.index("function CampaignPage("):page.index("function CampaignsScreen(")]
    assert "Post your clip yourself and add its link under Your entries" in camp_page
    assert "straight from Highlightz with Pro." in camp_page
    assert 'href="/billing/paywall"' in camp_page
    assert "postingOpen={uploadsOn}" in page and "postingOpen={postingOpen}" in page


def test_the_landing_route_serves_it(flags):
    flags()
    html = TestClient(api.app, base_url="https://testserver").get("/").text
    assert 'id="campaigns"' in html and "Get your stream clipped." in html


# ── a campaign running now, named above the headline (owner, 2026-12-04:
#    "put it on the landing page that it is currently being run") ──────────

@pytest.fixture
def store(tmp_path, monkeypatch):
    import time
    from src import campaigns as camp
    monkeypatch.setattr(camp, "_INDEX", tmp_path / "campaigns.json")
    monkeypatch.setattr(camp, "_IMAGES", tmp_path / "campaign_images")
    camp._campaigns.clear()
    camp._loaded = True
    now = time.time()

    def make(title="DogzzHouse Clipping Campaign", start=-86400, end=13 * 86400, pool=500, published=True):
        return camp.create({"title": title, "summary": "s", "rules": "r", "start_at": now + start,
                            "end_at": now + end, "streamers": [{"name": "streamr", "platform": "twitch"}],
                            "prize_pool": pool, "payouts": [250, 150, 100] if pool >= 500 else [],
                            "judging": "top_clip_views", "platforms": ["tiktok"], "published": published})
    yield make
    camp._campaigns.clear()
    camp._loaded = False


def _first_screen(html):
    return html[html.index('id="proof"'):html.index("<h1 ")]


def test_a_live_campaign_takes_the_line_above_the_headline(flags, store):
    store()
    top = _first_screen(flags())
    assert '<a class="proof-new proof-live" href="/login?next=campaigns"><b>Live now</b>' in top
    assert '<span class="proof-live-t">DogzzHouse Clipping Campaign</span>' in top
    assert '<span class="proof-new-k">$500 prize pool</span>' in top
    assert 'href="#campaigns"' not in top, "two campaigns lines above the headline"
    # The block for streamers in Pricing stays.
    assert 'id="campaigns"' in flags()
    # Clippers' marketplace open, streamers' requests off: the live line still shows.
    assert "proof-live" in _first_screen(flags(requests=False))


def test_only_a_published_campaign_that_is_live_now(flags, store):
    store(title="Draft one", published=False)
    store(title="Soon one", start=86400, end=8 * 86400)
    store(title="Over one", start=-9 * 86400, end=-3600)
    top = _first_screen(flags())
    assert "proof-live" not in top and 'href="#campaigns"' in top, "the usual line, not a live one"
    store(title="Now one")
    assert "Now one" in _first_screen(flags())
    assert "proof-live" not in _first_screen(flags(campaigns=False)), "shown while the marketplace is closed"


def test_the_live_line_is_escaped_and_reads_well(flags, store):
    store(title='<script>alert(1)</script> & "Cup"', pool=1250.5)
    top = _first_screen(flags())
    assert "<script>alert(1)" not in top and "&lt;script&gt;alert(1)&lt;/script&gt; &amp; &quot;Cup&quot;" in top
    assert "$1,250.50 prize pool" in top
    css = api.render_landing()
    assert ".proof-live .proof-live-t{flex-shrink:1;min-width:0;overflow:hidden;text-overflow:ellipsis;" in css
    text = re.sub(r"<[^>]+>", " ", api._live_campaign_line())
    assert "—" not in text and "&mdash;" not in text
