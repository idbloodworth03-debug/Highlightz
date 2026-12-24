"""Reach's live campaigns in the Campaigns marketplace (src/campaigns/reach.py).

Owner, 2026-12-08: "is there a way we can show people in the clipping
marketplace current clipping campaigns that are going on in reach so people
can clip them". The fixtures below copy the shape production read from both of
Reach's public pages that day (scripts/reach_campaigns_check.py): one element
per piece of text, the campaign's whole card inside its link.
"""

import asyncio
import base64
import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from itsdangerous import TimestampSigner

from src.campaigns import reach
from src.dashboard import api

REACH_PAGE = """<html><body><nav><a href="/campaigns">Campaigns</a><a href="/">Reach</a></nav>
<a class="card" href="/Ohnepixel"><div><span>Live</span></div><div><img src="x.png" alt=""><span>Ohnepixel</span></div>
  <h3>$10,000 Ohnepixel x Caedrel Campaign</h3><div><span>10,000 MVR</span><span>·</span><span>$10,000 budget</span></div></a>
<a class="card" href="/Yugi"><div><span>Live</span></div><div><span>Yugi</span></div>
  <h3>Yugi $3,000 Pool Campaign</h3><div><span>250,000 MVR</span><span>·</span><span>$3,000 budget</span></div></a>
<a class="card" href="/OldOne"><div><span>Ended</span></div><div><span>Old</span></div>
  <h3>$1,000 Old Campaign</h3><div><span>$1,000 budget</span></div></a>
<a class="card" href="https://evil.example/x"><span>Live</span><span>X</span><span>$9 Bad</span><span>$9 budget</span></a>
</body></html>"""

STORE_PAGE = """<html><body><a href="/api/auth/login?return_to=%2Fcampaigns">Log in</a>
<a href="/campaigns/prod_DqYIWl3FtTmow">Join campaign  →</a>
<a href="https://contentrewards.com/c/campaigns/27dc87fe-37d7-41d9-ada0-80d475175c53?src=share&amp;ref=x">
  <h3>$10,000 Ohnepixel x Caedrel Campaign</h3><span>0</span><span>submissions</span>
  <span>$1</span><span>/ 1K views</span><span>$450 of $10K</span><span>Join campaign</span></a>
<a href="https://contentrewards.com/c/campaigns/ed654eb8-7204-4e57-9a9d-e3c9f1f8a67d?src=share&amp;">
  <h3>Yugi $3,000 Pool Campaign</h3><span>0</span><span>submissions</span>
  <span>Prize pool</span><span>$3K pool</span><span>Join campaign</span></a>
</body></html>"""


@pytest.fixture(autouse=True)
def fresh_state(tmp_path, monkeypatch):
    monkeypatch.setattr(reach, "_FILE", tmp_path / "reach_campaigns.json")
    monkeypatch.setattr(reach, "_state", {"rows": [], "checked_at": 0.0})


def test_reachs_own_list_gives_the_live_campaigns_and_nothing_else():
    rows = reach.parse_reach(REACH_PAGE)
    assert [r["title"] for r in rows] == ["$10,000 Ohnepixel x Caedrel Campaign", "Yugi $3,000 Pool Campaign"]
    assert rows[0] == {"title": "$10,000 Ohnepixel x Caedrel Campaign", "name": "Ohnepixel",
                       "budget": 10000, "url": "https://reachclipping.com/Ohnepixel",
                       "card_img": "https://reachclipping.com/x.png"}
    assert all("MVR" not in json.dumps(r) for r in rows), "MVR is shown: nothing says what it means"


def test_the_storefront_adds_the_pay_and_what_has_been_paid():
    store = reach.parse_store(STORE_PAGE)
    ohne = store[reach._key("$10,000 Ohnepixel x Caedrel Campaign")]
    assert (ohne["rate"], ohne["paid"], ohne["budget"], ohne["pool"]) == (1.0, 450, 10000, False)
    assert ohne["join"] == "https://contentrewards.com/c/campaigns/27dc87fe-37d7-41d9-ada0-80d475175c53", \
        "the share query (tracking) was carried over"
    yugi = store[reach._key("Yugi $3,000 Pool Campaign")]
    assert yugi["pool"] and yugi["budget"] == 3000 and yugi["rate"] is None


def test_the_two_lists_merge_by_title():
    rows = reach.merge(reach.parse_reach(REACH_PAGE), reach.parse_store(STORE_PAGE))
    assert rows[0]["rate"] == 1.0 and rows[0]["paid"] == 450 and rows[0]["url"].startswith("https://reachclipping.com/")
    assert rows[1]["pool"] is True


def test_the_storefront_alone_still_lists_them_when_reachs_page_gives_nothing():
    rows = reach.merge([], reach.parse_store(STORE_PAGE))
    assert len(rows) == 2 and all(r["url"].startswith("https://contentrewards.com/c/campaigns/") for r in rows)


def test_a_card_can_only_link_to_reach_or_content_rewards():
    for bad in ("https://evil.example/x", "javascript:alert(1)", "http://reachclipping.com/x", "//evil.example/y"):
        assert reach._safe_url(bad, reach.REACH_LIST) == "", bad
    assert reach._safe_url("/Lacy", reach.REACH_LIST) == "https://reachclipping.com/Lacy"


def test_money_reads_the_shapes_on_the_pages():
    assert [reach._money(s) for s in ("$10,000", "$15K", "$1.8K", "$0", "ten")] == [10000, 15000, 1800, 0, None]


def _fetch(a, b, pages=None, log=None):
    """get(url) for reach.refresh: the two lists, and any campaign page."""
    known = {reach.REACH_LIST: a, reach.STORE_LIST: b, **(pages or {})}

    async def get(url):
        if log is not None:
            log.append(url)
        return known.get(url, "")
    return get


def test_a_read_saves_the_list_and_says_whether_it_changed():
    assert asyncio.run(reach.refresh(_fetch(REACH_PAGE, STORE_PAGE))) is True
    assert len(reach.rows()["rows"]) == 2
    assert json.loads(reach._FILE.read_text())["rows"][0]["name"] == "Ohnepixel", "not saved for a restart"
    assert asyncio.run(reach.refresh(_fetch(REACH_PAGE, STORE_PAGE))) is False, "an unchanged list re-broadcast"


def test_a_broken_read_keeps_the_last_good_list_and_a_stale_one_is_not_shown():
    asyncio.run(reach.refresh(_fetch(REACH_PAGE, STORE_PAGE)))
    # It says "changed" once, for the admin's line of what each list read
    # (2026-12-24), and not again while it stays broken.
    assert asyncio.run(reach.refresh(_fetch("", "<html>changed</html>"))) is True
    assert asyncio.run(reach.refresh(_fetch("", "<html>changed</html>"))) is False
    assert len(reach.rows()["rows"]) == 2, "a changed page emptied a working list"
    assert reach.sources()["reach"] == 0 and reach.sources()["notes"]["reach"] == "not read"
    later = reach._state["checked_at"] + reach.STALE_S + 1
    assert reach.rows(now=later) == {"rows": [], "checked_at": 0}, "an old list could advertise ended campaigns"


def test_a_restart_shows_the_saved_list():
    asyncio.run(reach.refresh(_fetch(REACH_PAGE, STORE_PAGE)))
    reach._state.update(rows=[], checked_at=0.0)
    reach.load()
    assert len(reach.rows()["rows"]) == 2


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
    asyncio.run(reach.refresh(_fetch(REACH_PAGE, STORE_PAGE)))
    monkeypatch.setattr(api.settings, "campaigns_enabled", False)
    assert client.login("u1").get("/campaigns/reach", headers={"accept": "application/json"}).status_code == 404
    r = client.login("ad").get("/campaigns/reach")
    assert r.status_code == 200 and len(r.json()["rows"]) == 2
    monkeypatch.setattr(api.settings, "campaigns_enabled", True)
    assert client.login("u1").get("/campaigns/reach").json()["rows"][0]["name"] == "Ohnepixel"


def test_the_loop_starts_with_the_server_and_broadcasts_to_everyone_on_a_change():
    main = Path("src/main.py").read_text()
    assert "dashboard_api.reach_campaigns_task()" in main
    src = Path("src/dashboard/api.py").read_text()
    loop = src[src.index("async def reach_campaigns_task"):src.index('@app.get("/campaigns/{campaign_id}")')]
    assert 'await broadcast({"event": "reach_campaigns_changed"}, user_id=None)' in loop
    assert "log.info(" in loop and "log.warning(" not in loop, "a site being down would email the owner"
    assert src.index('@app.get("/campaigns/reach")') < src.index('@app.get("/campaigns/{campaign_id}")')


def test_the_dashboard_shows_them_and_keeps_them_live():
    js = Path("src/dashboard/aurora_html.py").read_text()
    assert "fetch('/campaigns/reach')" in js
    assert "if(canCampaignsFor(data)) { refetchCampaigns(); refetchReach(); }" in js, "not in refetchAll"
    assert "msg.event==='reach_campaigns_changed'" in js
    assert "<ReachCampaigns data={reach} watching={watching} onWatch={onWatch} onFind={onFind}/>" in js
    assert "reach={reachCamps}" in js
    card = js[js.index("function ReachCampaigns("):js.index("function CampaignPostBanner(")]
    assert 'target="_blank" rel="noopener noreferrer"' in card and "'Rules & join on Reach'" in card
    assert "MVR" not in card


# ── the streamer behind each campaign (owner, 2026-12-08: "add a button under
# them for people to queue up the correct streamer connected to the campaign")

FOOTER = '<footer><a href="https://twitch.tv/reachclipping">Twitch</a><a href="https://x.com/ReachClipping">X</a></footer>'
SITE_CHANNEL = '<a href="https://www.twitch.tv/somesitechannel">our streams</a>'
PAGES = {
    "https://reachclipping.com/Ohnepixel": "<h1>Ohnepixel x Caedrel</h1>"
        '<a href="https://www.twitch.tv/ohnepixel">Ohnepixel</a> and <a href="https://twitch.tv/caedrel/videos">Caedrel</a>'
        '<a href="https://clips.twitch.tv/SomeClip">example</a>' + SITE_CHANNEL + FOOTER,
    "https://reachclipping.com/Yugi": '<h1>Yugi</h1><a href="https://kick.com/yugi2x">kick</a>' + SITE_CHANNEL + FOOTER,
    "https://reachclipping.com/COREGAMING": "<h1>CORE</h1><p>brand campaign</p>" + SITE_CHANNEL + FOOTER,
    "https://reachclipping.com/TapCap": "<h1>TapCap</h1>" + SITE_CHANNEL + FOOTER,
}
BIG_REACH = REACH_PAGE.replace("</body>", """
<a href="/COREGAMING"><span>Live</span><span>CORE</span><h3>$15,000 CORE GAMING Campaign</h3><span>$15,000 budget</span></a>
<a href="/TapCap"><span>Live</span><span>TapCap</span><h3>$5,000 TapCap Clipping Campaign</h3><span>$5,000 budget</span></a>
</body>""")


def _by_title(title):
    return next(r for r in reach.rows()["rows"] if r["title"] == title)


def test_each_campaign_gets_the_channels_its_own_page_links():
    asyncio.run(reach.refresh(_fetch(BIG_REACH, STORE_PAGE, PAGES)))
    assert _by_title("$10,000 Ohnepixel x Caedrel Campaign")["channels"] == [
        {"platform": "twitch", "login": "ohnepixel"}, {"platform": "twitch", "login": "caedrel"}]
    assert _by_title("Yugi $3,000 Pool Campaign")["channels"] == [{"platform": "kick", "login": "yugi2x"}]


def test_a_brand_with_no_channel_gets_none_and_the_sites_own_channel_is_dropped():
    asyncio.run(reach.refresh(_fetch(BIG_REACH, STORE_PAGE, PAGES)))
    assert _by_title("$15,000 CORE GAMING Campaign")["channels"] == [], \
        "a channel on every page (the site's own) was handed to a brand campaign"
    assert all("somesitechannel" not in str(r["channels"]) for r in reach.rows()["rows"])
    assert all("reachclipping" not in str(r["channels"]) for r in reach.rows()["rows"])


def test_the_content_rewards_page_is_read_when_reachs_names_nobody():
    pages = dict(PAGES)
    pages["https://reachclipping.com/Yugi"] = "<h1>Yugi</h1>"
    pages["https://contentrewards.com/c/campaigns/ed654eb8-7204-4e57-9a9d-e3c9f1f8a67d"] = \
        '<p>Clip from <a href="https://kick.com/yugi2x">kick.com/yugi2x</a></p>'
    asyncio.run(reach.refresh(_fetch(BIG_REACH, STORE_PAGE, pages)))
    assert _by_title("Yugi $3,000 Pool Campaign")["channels"] == [{"platform": "kick", "login": "yugi2x"}]


def test_a_campaign_page_is_read_once_a_day_not_every_refresh():
    seen = []
    asyncio.run(reach.refresh(_fetch(BIG_REACH, STORE_PAGE, PAGES, seen)))
    first = [u for u in seen if u not in (reach.REACH_LIST, reach.STORE_LIST, reach.CR_LIST)]
    assert len(first) >= 4
    seen.clear()
    asyncio.run(reach.refresh(_fetch(BIG_REACH, STORE_PAGE, PAGES, seen)))
    assert seen == [reach.REACH_LIST, reach.STORE_LIST, reach.CR_LIST], "every campaign page read again"
    assert _by_title("$10,000 Ohnepixel x Caedrel Campaign")["channels"], "the cached channels were lost"


def test_channel_links_that_are_not_channels_are_ignored():
    page = ('<a href="https://clips.twitch.tv/AbcDef">c</a><a href="https://player.twitch.tv/?channel=x">p</a>'
            '<a href="https://www.twitch.tv/directory/game/x">d</a><a href="https://kick.com/categories/slots">k</a>'
            '<a href="https://files.kick.com/abc">f</a><a href="https://twitch.tv/videos/123">v</a>'
            '"url":"https:\\/\\/www.twitch.tv\\/realone"')
    assert reach.channels_in(page) == [["twitch", "realone"]]


def test_the_buttons_add_through_the_normal_add_and_find_hands_the_name_to_live_streams():
    js = Path("src/dashboard/aurora_html.py").read_text()
    card = js[js.index("function ReachCampaigns("):js.index("// Above the Clip Library while someone is posting")]
    assert "onClick={() => watch(c)}" in card and "'Watch ' + c.login" in card
    assert "watching.has(k)" in card and "Watching {c.login}" in card
    assert "onClick={() => onFind(r.find)}" in card and "Find {r.find}" in card
    assert "<a " in card and "<button" in card and '<a key={r.url} className="cmp-card' not in card, \
        "buttons inside a link: the card must not be one big <a>"
    assert "onWatch={watchChannel}" in js and "await addStream(login," in js, \
        "the add skipped the normal path (limits, opt-outs)"
    assert "onFind={name=>{ setAddPrefill({q: name, at: Date.now()}); setRoute('streams'); }}" in js
    assert "prefill:addPrefill,onPrefillUsed:()=>setAddPrefill(null)," in js
    panel = js[js.index("function AddStreamPanel("):js.index("const addChannel = async (login) => {")]
    assert "onChInput(prefill.q);" in panel and "inputRef.current.focus()" in panel


# PRODUCTION, 2026-12-08 (`scripts/reach_campaigns_check.py channels`): the
# Content Rewards fallback page carries a promotion for TJR's campaign, and
# kick/tjr landed on 12 of 34 cards. Rows and pages below are that run's shape.
PROD = [
    ("$10,000 Ohnepixel x Caedrel Campaign", "Ohnepixel", [["kick", "tjr"]], []),
    ("$7,500 Emiru Clipping Campaign", "Emiru", [["kick", "tjr"]], []),
    ("SypherPK $7,500 Clipping Campaign", "SypherPK", [["kick", "tjr"]], []),
    ("TJR $100,000 Clipping Campaign", "TJR", [["kick", "tjr"]], [("kick", "tjr")]),
    ("Yugi $3,000 Pool Campaign", "Yugi", [["twitch", "yugi2x"]], [("twitch", "yugi2x")]),
    ("$9,000 Jason Pool Campaign", "Jason", [["twitch", "jasontheween"]], [("twitch", "jasontheween")]),
    ("YourRAGE $7,500 Pool Campaign", "YourRAGE", [["twitch", "yourragegaming"]], [("twitch", "yourragegaming")]),
    ("$5,000 Lauren Hamden GTA 6 Clipping Campaign", "Lauren Hamden", [["twitch", "laurenhamdenn"]],
     [("twitch", "laurenhamdenn")]),
    ("$3,000 JShock Pool Campaign", "JShock", [["twitch", "jshock9nine"]], [("twitch", "jshock9nine")]),
    ("$5,000 Clix Pool Campaign [November]", "Clix", [["twitch", "clix"]], [("twitch", "clix")]),
    ("$15,000 CORE GAMING Campaign", "CORE", [["kick", "tjr"]], []),
]


def _prod_rows():
    rows = [{"title": t, "name": n, "url": f"https://reachclipping.com/x{i}", "join": ""}
            for i, (t, n, _, _) in enumerate(PROD)]
    pages = {r["url"]: {"at": 0, "ch": ch} for r, (_, _, ch, _) in zip(rows, PROD)}
    return reach.attach_channels(rows, pages)


@pytest.mark.parametrize("i", range(len(PROD)))
def test_only_the_campaigns_own_streamer_gets_a_watch_button(i):
    r = _prod_rows()[i]
    want = PROD[i][3]
    assert [(c["platform"], c["login"]) for c in r["channels"]] == want, r["title"]
    assert r["find"] == ("" if want else r["name"]), "no Watch and no Find, or both"


def test_reachs_own_campaign_offers_no_find():
    r = reach.attach_channels([{"title": "$1,000 REACH Clipping Campaign", "name": "REACH",
                                "url": "https://reachclipping.com/REACH", "join": ""}], {})[0]
    assert r["channels"] == [] and r["find"] == ""


# ── pictures (owner, 2026-12-08: "they all have pictures on the site is it
# possible to get those pictures?") ─────────────────────────────────────────

def test_the_card_picture_is_the_wide_one_not_the_avatar():
    inner = ('<img alt="Ohnepixel avatar" src="https://cdn.example/pfp.png" width="40">'
             '<img alt="" width="1200" height="675" src="/_next/image?url=%2Fb.png&amp;w=1200&amp;q=75">')
    assert reach.card_image(inner, reach.REACH_LIST) == "https://reachclipping.com/_next/image?url=%2Fb.png&w=1200&q=75"


def test_only_https_pictures_are_kept():
    assert reach.card_image('<img src="data:image/png;base64,AAA"><img src="http://x.example/a.png">',
                            reach.REACH_LIST) == ""
    assert reach.share_image('<meta property="og:image" content="javascript:alert(1)">', reach.REACH_LIST) == ""


def test_the_share_image_stands_in_and_the_sites_default_does_not():
    pages = {f"https://reachclipping.com/c{i}": {"at": 0, "ch": [], "img": "https://reach.example/default.png"}
             for i in range(5)}
    pages["https://reachclipping.com/c0"]["img"] = "https://reach.example/lacy.jpg"
    rows = [{"title": f"Campaign {i}", "name": f"N{i}", "url": f"https://reachclipping.com/c{i}", "join": "",
             "card_img": ""} for i in range(5)]
    rows[1]["card_img"] = "https://reach.example/card1.jpg"
    reach.attach_channels(rows, pages)
    assert rows[0]["image"] == "https://reach.example/lacy.jpg"          # its own share image
    assert rows[1]["image"] == "https://reach.example/card1.jpg"         # the list's card first
    assert rows[2]["image"] == "", "the site's default share image shown as a campaign's picture"
    assert all("card_img" not in r for r in rows)


def test_a_read_keeps_the_pictures_and_pages_read_before_pictures_are_read_again():
    pages = {k: v.replace("<h1>", '<meta property="og:image" content="https://cdn.reach.example/' + k.rsplit("/", 1)[1] + '.jpg"><h1>', 1)
             for k, v in PAGES.items()}
    reach._state["pages"] = {u: {"at": 9e12, "ch": []} for u in pages}    # cached before pictures
    asyncio.run(reach.refresh(_fetch(BIG_REACH, STORE_PAGE, pages)))
    assert _by_title("Yugi $3,000 Pool Campaign")["image"] == "https://cdn.reach.example/Yugi.jpg"


def test_the_card_shows_it_without_telling_reach_who_is_looking():
    js = Path("src/dashboard/aurora_html.py").read_text()
    card = js[js.index("function ReachCampaigns("):js.index("// Above the Clip Library while someone is posting")]
    assert 'referrerPolicy="no-referrer"' in card and "onError={e => { e.currentTarget.style.display = 'none'; }}" in card
    assert 'className="cmp-img rch-img"' in card


# Owner, 2026-12-08: "some of the streamers stream on kick so make sure that
# redirects the user correctly to the kick side of the site if that is the
# case". Live Streams lists only the side you are on, so a Kick channel added
# from the Twitch side was added out of sight (TJR is kick/tjr on production).

def test_watch_goes_to_the_channels_own_side_and_opens_it():
    js = Path("src/dashboard/aurora_html.py").read_text()
    w = js[js.index("const watchChannel = async(login, platform)=>{"):]
    w = w[:w.index("\n  };") + 4]
    assert "if(platform!==activePlatform) switchPlatform(platform);" in w
    assert "setStreamFocus(ch);" in w and "setRoute('streams');" in w
    assert "if(!have && !(await addStream(" in w, "an already-watched channel would be added again"
    assert "return false;" in w, "a failed add (plan limit, opt-out) still switched screens"
    assert "onWatch={watchChannel}" in js
    add = js[js.index("const addStream = async(channel,preset,platform='twitch')=>{"):js.index("const watchChannel")]
    assert "return false;}" in add and "return true;" in add
    screen = js[js.index("function StreamsScreen("):js.index("function StreamsScreen(") + 1600]
    assert "useEffect(()=>{ if(focus && streams[focus]){ setSel(focus);" in screen
    assert "focus:streamFocus,onFocusUsed:()=>setStreamFocus(null)," in js


def test_watching_opens_the_channel_on_its_side_too():
    js = Path("src/dashboard/aurora_html.py").read_text()
    card = js[js.index("function ReachCampaigns("):js.index("// Above the Clip Library while someone is posting")]
    assert '<button key={k} className="rch-watching" onClick={() => onWatch && onWatch(c.login, c.platform)}' in card



# Owner, 2026-12-08: "make it known on the top that people have to join these
# campaigns on reach and then view the rules because each one has different
# rules and regulations. Make the highlightz campaign shiny and pop more. Also
# can we make it so that everyday or certain amount of time we check the
# current campaigns and update them."

def test_the_reach_section_has_a_small_plain_rules_line_on_top():
    """First a highlighted box; then "That warning is too big I need it to be
    a small disclaimer ... dont highlight it or anything"."""
    js = Path("src/dashboard/aurora_html.py").read_text()
    card = js[js.index("function ReachCampaigns("):js.index("// Above the Clip Library while someone is posting")]
    assert "<p className=\"rch-note\">Make sure to check each campaign's rules on Reach before you post to it.</p>" in card
    assert card.index("rch-note") < card.index("rows.map(r =>"), "the line is not above the campaigns"
    css = js[js.index(".rch-note{"):]
    css = css[:css.index("}") + 1]
    assert css == ".rch-note{margin:-8px 0 0;font-size:12px;color:var(--fg-3)}", css
    assert 'role="note"' not in card and "rgba(255,190,90" not in js[js.index(".rch{"):js.index(".rch-go{")]


def test_highlightz_campaigns_shine_on_the_badge_only():
    js = Path("src/dashboard/aurora_html.py").read_text()
    cc = js[js.index("function CampaignCard("):js.index("function CampaignCard(") + 1400]
    assert '<button className="cmp-card hz"' in cc and '<span className="cmp-hz-badge">' in cc
    css = js[js.index(".cmp-card.hz{"):js.index(".cmp-card.hz{") + 2200]
    assert "animation:hlShimmer" in css and "animation:hlTwinkle" in css
    assert ".cmp-card.hz{" in css and "animation" not in css[:css.index(".cmp-hz-badge{")], \
        "the whole card animates; only the badge may (the VOD rows' rule)"
    assert "@media(prefers-reduced-motion:reduce){\n  .cmp-hz-badge{animation:none" in css


def test_the_lists_every_10_minutes_and_each_page_every_day():
    # Every 10 minutes since 2026-12-21 (owner: "constantly covering the
    # newest reach clipping campaigns"); was 30.
    assert reach.REFRESH_S == 10 * 60 and reach.CHANNEL_TTL_S == 24 * 3600
