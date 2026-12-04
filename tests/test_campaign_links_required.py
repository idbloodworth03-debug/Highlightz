"""Every clip needs its link (owner, 2026-12-04, launching a streamer's
campaign: "make it in the rules also that every clip needs to have a link
submitted in order for it to count").

What these defend:
  1. the setting: on for every campaign made from now on (a streamer's
     request included), the admin form can turn it off, an edit that does not
     send it keeps it; a campaign stored before it existed has it on only if
     it starts on or after the day it came in, so a running one keeps its rules;
  2. counting: a post made from Highlightz waits as "link not added" and is
     on no leaderboard until its clipper adds that post's link, which then
     enters it once, keeping the post's time and any counts typed for it;
     nobody else can enter it; taking the link back leaves it waiting again;
     a post made anywhere else counts by its link as before;
  3. campaigns without the rule are untouched (a post from Highlightz enters
     by itself, and its link cannot be added on top);
  4. the API and realtime: adding the link of your own post from Highlightz
     goes through the same endpoint and tells your tabs at once;
  5. the pages: the rule is the first rule on the campaign page and in the
     side box, Your entries asks for every clip's link with a one-press "Add
     its link" for a post from Highlightz, the posting banner says so, and the
     admin editor has the setting.
"""

import base64
import json
import time

import pytest
from itsdangerous import TimestampSigner

from src import campaigns as camp
from src.campaigns import joins
from src.campaigns import requests as creq
from src.campaigns import results as res
from src.publish import schedule as sched

NOW = time.time()
DAY = 86400
PEOPLE = {
    "boss": {"id": "boss", "username": "boss", "is_admin": True, "subscription_status": "active"},
    "ann": {"id": "ann", "username": "ann", "twitch_login": "ann_clips", "plan": "pro", "subscription_status": "active"},
    "fred": {"id": "fred", "username": "fred", "twitch_login": "fredclips", "plan": "free", "subscription_status": "none"},
}
ANN_POST = "https://www.tiktok.com/@ann_clips/video/7309999999999999999"
TT = "https://www.tiktok.com/@fredclips/video/7301234567890123456"


def form(**kw):
    base = {"title": "Streamer's Campaign", "summary": "s", "rules": "r", "start_at": NOW - DAY, "end_at": NOW + 6 * DAY,
            "streamers": [{"name": "streamr", "platform": "twitch"}], "prize_pool": 500, "payouts": [250, 150, 100],
            "judging": "top_clip_views", "platforms": ["tiktok", "instagram"], "hashtags": "#streamr",
            "published": True}
    base.update(kw)
    return base


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    from src.auth import users as user_store
    monkeypatch.setattr(camp, "_INDEX", tmp_path / "campaigns.json")
    monkeypatch.setattr(camp, "_IMAGES", tmp_path / "campaign_images")
    monkeypatch.setattr(creq, "_INDEX", tmp_path / "campaign_requests.json")
    monkeypatch.setattr(res, "_INDEX", tmp_path / "campaign_results.json")
    monkeypatch.setattr(joins, "_INDEX", tmp_path / "campaign_joins.json")
    monkeypatch.setattr(sched, "_INDEX", tmp_path / "schedule.json")
    monkeypatch.setattr(user_store, "get_by_id", lambda uid: PEOPLE.get(uid))
    monkeypatch.setattr(user_store, "display_names", lambda ids: {
        i: PEOPLE[i].get("twitch_login") or PEOPLE[i]["username"] for i in ids if i in PEOPLE})
    monkeypatch.setattr(user_store, "version", lambda: 1)
    monkeypatch.setattr(user_store, "admin_ids", lambda: frozenset(i for i, p in PEOPLE.items() if p.get("is_admin")))
    stores = ((camp, camp._campaigns), (creq, creq._requests), (res, res._results), (sched, sched._items),
              (res, res._memo), (joins, joins._joins))
    for m, store in stores:
        store.clear()
        m._loaded = True
    yield
    for m, store in stores:
        store.clear()
        m._loaded = False


@pytest.fixture
def client(monkeypatch):
    from fastapi.testclient import TestClient
    from src.auth import users as user_store
    from src.dashboard import api
    monkeypatch.setattr(user_store, "_load", lambda: [dict(u) for u in PEOPLE.values()])
    monkeypatch.setattr(user_store, "_save", lambda u: None)
    monkeypatch.setattr(api.settings, "campaigns_enabled", True)
    sent, soon = [], []

    async def _bcast(msg, user_id=None):
        sent.append((msg.get("event"), user_id))
    monkeypatch.setattr(api, "broadcast", _bcast)
    monkeypatch.setattr(api, "_campaigns_changed_soon", lambda: soon.append(1))
    c = TestClient(api.app, base_url="https://testserver")
    signer = TimestampSigner(api.settings.dashboard_secret_key)

    def login(uid):
        c.cookies.clear()
        c.cookies.set("session", signer.sign(base64.b64encode(json.dumps(
            {"auth": True, "user_id": uid, "username": uid, "is_admin": PEOPLE[uid].get("is_admin", False),
             "subscription_status": "active"}).encode())).decode())
        return c
    c.login, c.sent, c.soon = login, sent, soon
    return c


def post_from_highlightz(c, user="ann", url=ANN_POST, at=None):
    """A clip posted for the campaign through Highlightz, landed."""
    it = sched.Item(id=f"it{len(sched._items) + 1:04d}", user_id=user, upload_id="u", filename="f.mp4",
                    caption="#streamr", platforms=["tiktok"], status="posted", campaign_id=c["id"])
    it.results = {"tiktok": {"status": "posted", "url": url, "at": NOW - 3600 if at is None else at}}
    sched._items[it.id] = it
    sched._save()
    return f"{it.id}:tiktok"


def board(client, who, cid):
    return next(r for r in client.login(who).get("/campaigns").json()["rows"] if r["id"] == cid)["board"]


# ── 1. the setting ───────────────────────────────────────────────────────────

def test_on_for_every_new_campaign_and_the_admin_can_turn_it_off():
    c = camp.create(form())
    assert c["links_required"] is True and camp.public(c)["links_required"] is True
    off = camp.create(form(links_required=False))
    assert off["links_required"] is False and camp.public(off)["links_required"] is False
    # An edit that does not send it (a form from before) keeps what it had.
    assert camp.update(off["id"], form())["links_required"] is False
    assert camp.update(c["id"], form())["links_required"] is True
    assert camp.update(off["id"], form(links_required=True))["links_required"] is True


def test_a_streamers_request_becomes_a_campaign_with_it_on(monkeypatch):
    from config.settings import settings
    monkeypatch.setattr(settings, "campaign_requests_enabled", True)
    monkeypatch.setattr(settings, "campaign_flat_fee_usd", 0.0)
    PEOPLE["streamr"] = {"id": "streamr", "username": "streamr", "twitch_login": "streamr", "subscription_status": "none"}
    try:
        r = creq.submit(PEOPLE["streamr"], {
            "streamers": [{"name": "streamr", "platform": "twitch"}], "title": "Streamr week",
            "summary": "s", "brief": "Funny moments and clutch plays, under a minute.", "budget": 300,
            "payouts": [200, 100], "judging": "top_clip_views", "duration_days": 7, "platforms": ["tiktok"],
            "agree": True, "contact_email": "s@example.com"})
        creq.approve(r["id"], "boss")
        _r, c = creq.publish(r["id"], payment="stripe", amount_cents=31500)
    finally:
        PEOPLE.pop("streamr", None)
    assert camp.get(c["id"])["links_required"] is True


def test_a_campaign_stored_before_the_rule_keeps_the_rules_it_ran_under():
    running = {**camp.clean(form(start_at=camp.LINKS_RULE_FROM - 5 * DAY))}
    running.pop("links_required")
    upcoming = {**camp.clean(form(start_at=camp.LINKS_RULE_FROM + DAY, end_at=camp.LINKS_RULE_FROM + 8 * DAY))}
    upcoming.pop("links_required")
    assert camp.links_required(running) is False, "a campaign already running changed its rules"
    assert camp.links_required(upcoming) is True
    # Edited in the admin form without the box, it keeps the same.
    assert camp.clean(form(start_at=camp.LINKS_RULE_FROM - 5 * DAY), existing=running)["links_required"] is False


# ── 2. counting ──────────────────────────────────────────────────────────────

def test_a_post_from_highlightz_waits_for_its_link():
    c = camp.create(form())
    k = post_from_highlightz(c)
    e = res.entries(c)[0]
    assert (e["key"], e["source"], e["eligible"], e["why_not"], e["needs_link"]) == \
        (k, "highlightz", False, "link not added", True)
    res.save_stats(c, [{"key": k, "views": 500}], "boss")
    assert res.standings(c) == [], "a clip without its link is on the leaderboard"
    mine = res.board(c, "ann")["mine"]
    assert [(m["url"], m["needs_link"], m["why_not"], m["removable"]) for m in mine] == \
        [(ANN_POST, True, "link not added", False)]


def test_adding_its_link_enters_it_once_with_its_time_and_its_counts():
    c = camp.create(form())
    k = post_from_highlightz(c, at=NOW - 7200)
    res.save_stats(c, [{"key": k, "views": 500}], "boss")
    added = res.add_link_entry(c, "ann", ANN_POST + "?is_from_webapp=1")
    ents = res.entries(c)
    assert len(ents) == 1, "the post is on the list twice"
    e = ents[0]
    assert (e["key"], e["source"], e["eligible"], e["views"]) == (added["key"], "link", True, 500)
    assert abs(e["posted_at"] - (NOW - 7200)) < 1, "the link took the time it was added, not the post's"
    assert [(r["name"], r["score"]) for r in res.standings(c)] == [("ann_clips", 500)]


def test_nobody_else_can_enter_your_post():
    c = camp.create(form())
    post_from_highlightz(c)
    with pytest.raises(res.ResultsError, match="already an entry"):
        res.add_link_entry(c, "fred", ANN_POST)


def test_taking_the_link_back_leaves_it_waiting_again():
    c = camp.create(form())
    post_from_highlightz(c)
    key = res.add_link_entry(c, "ann", ANN_POST)["key"]
    res.remove_link_entry(c, "ann", key)
    assert [(e["source"], e["why_not"]) for e in res.entries(c)] == [("highlightz", "link not added")]


def test_a_post_made_elsewhere_counts_by_its_link_as_before():
    c = camp.create(form())
    k = res.add_link_entry(c, "fred", TT)["key"]
    e = res.entries(c)[0]
    assert e["eligible"] and not e["needs_link"]
    res.save_stats(c, [{"key": k, "views": 42}], "boss")
    assert [(r["name"], r["score"]) for r in res.standings(c)] == [("fredclips", 42)]


def test_admins_see_why_it_does_not_count():
    c = camp.create(form())
    post_from_highlightz(c)
    assert [e["why_not"] for e in res.admin_view(c)["entries"]] == ["link not added"]
    assert "link not added" in res.csv_text(c)


# ── 3. campaigns without the rule ────────────────────────────────────────────

def test_a_campaign_without_it_counts_posts_from_highlightz_by_themselves():
    c = camp.create(form(links_required=False))
    k = post_from_highlightz(c)
    e = res.entries(c)[0]
    assert e["eligible"] and not e["needs_link"] and e["why_not"] == ""
    res.save_stats(c, [{"key": k, "views": 9}], "boss")
    assert [r["score"] for r in res.standings(c)] == [9]
    with pytest.raises(res.ResultsError, match="already an entry"):
        res.add_link_entry(c, "ann", ANN_POST)


# ── 4. the API and realtime ──────────────────────────────────────────────────

def test_adding_the_link_of_your_post_from_highlightz(client):
    c = camp.create(form())
    joins.join(c["id"], "ann")
    post_from_highlightz(c)
    b = board(client, "ann", c["id"])
    assert [(m["needs_link"], m["url"]) for m in b["mine"]] == [(True, ANN_POST)] and b["rows"] == []
    client.sent.clear()
    r = client.login("ann").post(f"/campaigns/{c['id']}/entries", json={"url": ANN_POST})
    assert r.status_code == 200, r.text
    assert client.sent == [("campaigns_changed", "ann")] and client.soon == [1], \
        "their tabs at once, everyone's leaderboard a moment later"
    b = board(client, "ann", c["id"])
    assert [(m["source"], m["needs_link"], m["eligible"]) for m in b["mine"]] == [("link", False, True)]
    assert [r["name"] for r in b["rows"]] == ["ann_clips"]


def test_the_admin_form_saves_the_setting_and_tells_every_tab(client):
    c = camp.create(form())
    client.sent.clear()
    r = client.login("boss").put(f"/admin/campaigns/{c['id']}", json=form(links_required=False))
    assert r.status_code == 200, r.text
    assert camp.get(c["id"])["links_required"] is False
    assert ("campaigns_changed", None) in client.sent
    row = next(x for x in client.login("ann").get("/campaigns").json()["rows"] if x["id"] == c["id"])
    assert row["links_required"] is False


# ── 5. the pages ─────────────────────────────────────────────────────────────

def test_the_campaign_page_states_the_rule_and_asks_for_every_link():
    from src.dashboard.aurora_html import DASHBOARD_HTML as page
    mine = page[page.index("function CampaignMyEntries("):page.index("function CampaignPage(")]
    assert "const need = !!c.links_required;" in mine
    assert "const waiting = e => e.needs_link && e.why_not === 'link not added';" in mine
    assert "{live && waiting(e) && e.url && <button" in mine and ">Add its link</button>" in mine
    assert "send('POST', '/campaigns/' + c.id + '/entries', {url: en.url})" in mine
    assert "'Add the link to every clip'" in mine
    assert "'Every clip needs its link added here to count, clips posted from Highlightz included. '" in mine
    pg = page[page.index("function CampaignPage("):page.index("function CampaignsScreen(")]
    rules = pg[pg.index("<h3>Rules</h3>"):]
    assert rules.index("c.links_required && <p className=\"cmp-rule-key\">") < rules.index("cmp-rules\">{c.rules}")
    assert "Every clip needs its link added under Your entries to count." in rules
    assert "<b>Every clip needs its link</b>" in pg
    banner = page[page.index("function CampaignPostBanner("):][:600]
    assert "c.links_required ? ' Then add its link on the campaign page: every clip needs its link to count.'" in banner
    assert ".cmp-rule-key{" in page
    empty = page[page.index("function CampaignBoard("):page.index("function CampaignMyEntries(")]
    assert "add its link under Your entries, and you are on the board." in empty


def test_the_compiled_dashboard_has_it():
    from pathlib import Path
    js = (Path(__file__).resolve().parent.parent / "src/dashboard/static/dashboard.js").read_text(encoding="utf-8")
    assert "Add the link to every clip" in js and "Add its link" in js and "links_required" in js


def test_the_admin_editor_has_the_setting():
    from src.dashboard import api
    html = api.ADMIN_HTML
    box = html[html.index('name="links_required"') - 200:html.index('name="links_required"') + 300]
    assert "(c.links_required === false ? '' : ' checked')" in box, "a new campaign starts with it on"
    assert "Every clip needs its link added on the campaign page to count" in box
    assert "links_required: f.elements.links_required.checked," in html
