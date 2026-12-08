"""The Marketplace: the Campaigns and Promote tabs as one (owner, 2026-12-08:
"combine the campaign and promote pages and call it marketplace instead").

One nav item and one route; the two halves inside, switched at the top when
the account can use both; every way in that named either screen still lands
on the right half; a reload in the middle of an old section comes back here.
"""

from pathlib import Path

SRC = Path("src/dashboard/aurora_html.py").read_text()


def test_one_nav_item_one_title():
    nav = SRC[SRC.index("const NAV=["):SRC.index("];", SRC.index("const NAV=["))]
    assert "label:'Marketplace'" in nav
    assert "label:'Campaigns'" not in nav and "label:'Promote'" not in nav
    head = SRC[SRC.index("const HEAD={"):SRC.index("};", SRC.index("const HEAD={"))]
    assert "marketplace:['Marketplace'," in head and "campaigns:[" not in head and "promote:[" not in head


def test_the_halves_switch_at_the_top_when_both_are_open():
    tabs = SRC[SRC.index("function MarketTabs("):SRC.index("function CampaignsScreen(")]
    assert "if (!(canCampaigns && canPromote) || !onGo) return null;" in tabs
    assert "onGo('campaigns')" in tabs and "onGo('promote')" in tabs
    assert "Promote<span className=\"mk-long\">&nbsp;your stream</span>" in tabs   # "Promote" on a phone
    camp = SRC[SRC.index("function CampaignsScreen("):SRC.index("function CampaignsScreen(") + 3000]
    prom = SRC[SRC.index("function PromoteScreen("):SRC.index("function PromoteScreen(") + 4500]
    assert camp.count("{tabs}") == 2 and prom.count("{tabs}") == 2, "a half without the switch on it"


def test_every_old_way_in_lands_on_its_half():
    assert "const goMarket = tab=>{ setMarketTab(tab);" in SRC
    for way in ("goMarket('promote');\n      if (_params.get('new')) setPromoNew(true);",
                "const openCampaign = canCampaigns ? (id=>{ setCampOpen(id); goMarket('campaigns'); }) : null;",
                "onOpenCampaigns={()=>goMarket('campaigns')}"):
        assert way in SRC, way
    assert "setRoute('campaigns')" not in SRC and "setRoute('promote')" not in SRC
    assert "if (r === 'campaigns' || r === 'promote') return 'marketplace';" in SRC, \
        "a reload in an old section falls back to Clip Review"


def test_an_account_sees_only_the_half_it_can_use():
    assert "const mTab = (marketTab === 'promote' && canPromote) || !canCampaigns ? 'promote' : 'campaigns';" in SRC
    assert "(route === 'marketplace' && !canCampaigns && !canPromote) ? 'review'" in SRC


def test_the_words_follow():
    assert "See it in the Marketplace" in SRC and "Live in the Marketplace until" in SRC
    api = Path("src/dashboard/api.py").read_text()
    assert "open it in the Marketplace and press Join." in api
    assert "Listed in the Marketplace inside Highlightz".lower() in Path("src/dashboard/promote_html.py").read_text().lower()
