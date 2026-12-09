"""Clipt's open campaigns in the Campaigns marketplace (src/campaigns/clipt.py).

Owner, 2026-12-09: "add the to our marketplace if possible to give our
clippers even more options to pick from", then "one problem is there is only
a few gamers on here so make sure it is known". PROD_PAGE below is the markup
production read from www.cliptai.com/marketplace/campaigns that day
(scripts/clipt_campaigns_check.py detail), byte for byte inside <main>.
"""

import asyncio
import base64
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from itsdangerous import TimestampSigner

from src.campaigns import clipt
from src.dashboard import api

PROD_PAGE = """<html><head><title>Browse Clip Campaigns on Clipt</title></head><body> <a href="#main-content">Skip to main content</a> <main id="root" role="main"><article><h1>Clipt Marketplace — browse clip campaigns</h1><h2>Open campaigns</h2><ul><li><a href="/c/maestro/gta-6">CLIP MAESTRO HARRELL GTA 6 STREAMS</a><p>gameplay-highlights, funny-moments, hype-clips</p><p>$1.25 per 1,000 views. Budget $1,000</p></li><li><a href="/c/vvv/medicine">Lil Witchy &quot;Medicine&quot; Song Clipping - Edits/Looksmaxxing</a><p>Lil Witchy Song Clipping</p><p>Budget $1,600</p></li><li><a href="/c/tylerferdfan1/blueprint-episode-3">Blueprint: Episode 3 (With Ryan Serhant)</a><p>Traveling around the world and showing what it's like to be an aspiring teen entrepreneur. From La, to the Hamptons, the video has many...</p><p>$0.50 per 1,000 views. Budget $300</p></li><li><a href="/c/zlarpofficial/larp-apps">Zlarp larp apps clipping</a><p>Repost ready-made videos of Zlarp's larp apps on TikTok, Instagram Reels and YouTube Shorts. These are working copies of apps like Phantom...</p><p>$0.50 per 1,000 views. Budget $500</p></li><li><a href="/c/vickyderosa/eternal-glow-body">Eternal Glow Body Oil — Skin Benefits Series</a><p>lifestyle, edits, educational</p><p>$1 per 1,000 views. Budget $40</p></li></ul></article></main> <nav id="static-seo-footer" aria-label="Site"> <a href="/marketplace">Clip marketplace</a> <a href="/pricing">Pricing</a> <a href="/terms">Terms of Service</a> </nav> </body> </html>"""


@pytest.fixture(autouse=True)
def fresh_state(tmp_path, monkeypatch):
    monkeypatch.setattr(clipt, "_FILE", tmp_path / "clipt_campaigns.json")
    monkeypatch.setattr(clipt, "_state", {"rows": [], "checked_at": 0.0})


def _fetch(page):
    async def get(url):
        return page if url == clipt.LIST else ""
    return get


def test_the_production_page_gives_every_open_campaign_with_its_facts():
    rows = clipt.parse(PROD_PAGE)
    assert [r["title"] for r in rows] == [
        "CLIP MAESTRO HARRELL GTA 6 STREAMS",
        'Lil Witchy "Medicine" Song Clipping - Edits/Looksmaxxing',
        "Blueprint: Episode 3 (With Ryan Serhant)",
        "Zlarp larp apps clipping",
        "Eternal Glow Body Oil — Skin Benefits Series"]
    gta = rows[0]
    assert gta == {"title": "CLIP MAESTRO HARRELL GTA 6 STREAMS",
                   "about": "gameplay-highlights, funny-moments, hype-clips",
                   "url": "https://www.cliptai.com/c/maestro/gta-6",
                   "rate": 1.25, "budget": 1000.0, "gaming": True}
    # A budget with no pay per view is shown as just that, not as $0.
    assert rows[1]["rate"] is None and rows[1]["budget"] == 1600.0
    assert rows[2]["rate"] == 0.5 and rows[2]["budget"] == 300.0
    assert rows[4]["rate"] == 1.0 and rows[4]["budget"] == 40.0
    assert rows[2]["about"].startswith("Traveling around the world")


def test_only_the_stream_and_game_campaigns_are_marked_gaming():
    """'only a few gamers on here so make sure it is known'."""
    rows = clipt.parse(PROD_PAGE)
    assert [r["gaming"] for r in rows] == [True, False, False, False, False]


def test_a_card_can_only_link_to_a_campaign_page_on_clipt():
    page = PROD_PAGE.replace('href="/c/vvv/medicine"', 'href="https://evil.example/c/x/y"') \
                    .replace('href="/c/vickyderosa/eternal-glow-body"', 'href="javascript:alert(1)"')
    urls = [r["url"] for r in clipt.parse(page)]
    assert len(urls) == 3
    assert all(u.startswith("https://www.cliptai.com/c/") for u in urls)
    # Footer and nav links are never campaigns.
    assert not any("/pricing" in u or "/marketplace" in u for u in urls)


def test_a_page_without_the_list_parses_to_nothing():
    assert clipt.parse("") == []
    assert clipt.parse("<html><h1>Maintenance</h1><ul><li><a href='/c/a/b'>x</a></li></ul></html>") == []


def test_a_read_saves_the_list_and_says_whether_it_changed():
    assert asyncio.run(clipt.refresh(_fetch(PROD_PAGE))) is True
    assert len(clipt.rows()["rows"]) == 5
    assert json.loads(clipt._FILE.read_text())["rows"][0]["url"] == "https://www.cliptai.com/c/maestro/gta-6"
    assert asyncio.run(clipt.refresh(_fetch(PROD_PAGE))) is False, "an unchanged list re-broadcast"


def test_a_broken_read_keeps_the_last_good_list_and_a_stale_one_is_not_shown():
    asyncio.run(clipt.refresh(_fetch(PROD_PAGE)))
    assert asyncio.run(clipt.refresh(_fetch("<html>changed</html>"))) is False
    assert len(clipt.rows()["rows"]) == 5, "a changed page emptied a working list"
    later = clipt._state["checked_at"] + clipt.STALE_S + 1
    assert clipt.rows(now=later) == {"rows": [], "checked_at": 0}, "an old list could advertise ended campaigns"


def test_a_restart_shows_the_saved_list():
    asyncio.run(clipt.refresh(_fetch(PROD_PAGE)))
    clipt._state.update(rows=[], checked_at=0.0)
    clipt.load()
    assert len(clipt.rows()["rows"]) == 5


# ── the route, the loop, the dashboard ───────────────────────────────────────

@pytest.fixture
def client(monkeypatch):
    from src.auth import users as user_store
    people = {"u1": {"id": "u1", "subscription_status": "active", "plan": "pro"},
              "ad": {"id": "ad", "is_admin": True, "subscription_status": "active", "plan": "pro"}}
    monkeypatch.setattr(user_store, "get_by_id", lambda uid: people.get(uid))
    c = TestClient(api.app)

    def login(uid):
        c.cookies.clear()
        signer = TimestampSigner(api.settings.dashboard_secret_key)
        data = base64.b64encode(json.dumps({"auth": True, "user_id": uid, "subscription_status": "active"}).encode())
        c.cookies.set("session", signer.sign(data).decode())
        return c
    c.login = login
    return c


def test_the_route_follows_the_marketplace_switch_and_is_not_taken_for_an_id(client, monkeypatch):
    asyncio.run(clipt.refresh(_fetch(PROD_PAGE)))
    monkeypatch.setattr(api.settings, "campaigns_enabled", False)
    assert client.login("u1").get("/campaigns/clipt", headers={"accept": "application/json"}).status_code == 404
    r = client.login("ad").get("/campaigns/clipt")
    assert r.status_code == 200 and len(r.json()["rows"]) == 5
    monkeypatch.setattr(api.settings, "campaigns_enabled", True)
    assert client.login("u1").get("/campaigns/clipt").json()["rows"][0]["gaming"] is True


def test_the_loop_starts_with_the_server_and_broadcasts_to_everyone_on_a_change():
    main = Path("src/main.py").read_text()
    assert "dashboard_api.clipt_campaigns_task()" in main
    src = Path("src/dashboard/api.py").read_text()
    loop = src[src.index("async def clipt_campaigns_task"):src.index('@app.get("/campaigns/{campaign_id}")')]
    assert 'await broadcast({"event": "clipt_campaigns_changed"}, user_id=None)' in loop
    assert "log.info(" in loop and "log.warning(" not in loop, "a site being down would email the owner"
    assert src.index('@app.get("/campaigns/clipt")') < src.index('@app.get("/campaigns/{campaign_id}")')
    reader = Path("src/campaigns/clipt.py").read_text()
    assert "log.warning(" not in reader and "log.error(" not in reader


def test_the_dashboard_shows_them_says_few_are_gaming_and_keeps_them_live():
    js = Path("src/dashboard/aurora_html.py").read_text()
    assert "fetch('/campaigns/clipt')" in js
    assert "if(canCampaignsFor(data)) { refetchCampaigns(); refetchReach(); refetchClipt(); }" in js, "not in refetchAll"
    assert "msg.event==='clipt_campaigns_changed'" in js
    assert "<CliptCampaigns data={clipt}/>" in js and "clipt={cliptCamps}" in js
    card = js[js.index("function CliptCampaigns("):js.index("function CampaignPostBanner(")]
    assert 'target="_blank" rel="noopener noreferrer"' in card and "Rules &amp; join on Clipt" in card
    # Few of them are about streams or games: the section says so, and those
    # few are labelled and listed first.
    assert "Most of these are not gaming or streams" in card
    assert "None of these are gaming or stream campaigns right now" in card
    assert '<span className="cmp-chip clp-game">Gaming</span>' in card
    assert "(b.gaming ? 1 : 0) - (a.gaming ? 1 : 0)" in card
    # Rates in cents the way Clipt writes them ("$0.50", not "$0.5").
    assert "const cliptRate = n => '$' + (n % 1 ? Number(n).toFixed(2) : String(n));" in js
    # The page lives in a Python string: no backslashes.
    assert "\\" not in card
