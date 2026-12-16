"""The streamer growth hub, the admin Growth tab (owner, 2026-12-04: "a hub for
the streamer we are clipping in the campaign ... a tracker for all their
socials that we will update manually ... so we can really show the streamers
how much they grew before and after running the campaign").

What these defend:
  1. numbers are read the way they are copied off a profile (12,400, 12.4K,
     1.2M), and anything else is refused naming the number;
  2. who is in it: every streamer a campaign names, by themselves, and anyone
     added by hand; a channel cannot be added twice;
  3. readings: one platform of theirs per reading, at least one number, a
     real date, only that platform's numbers; changed and deleted;
  4. before and after: the last reading on or before the campaign's start
     against the latest, flagged when nothing was read that early; the
     change and percentage; the phase of each reading (the grace period
     counts as during); another campaign can be picked; the testimony text
     says all of it; the page's one form saves every platform for a date at
     once, a correction on the same date replacing only what was typed;
  5. the CSV, with notes that can never be a spreadsheet formula;
  6. the API is admins only, and the admin page has the hub under Growth with
     invite links, affiliates, referrals and promo codes kept under Referrals.
"""

import base64
import json
import re
import time
from datetime import datetime, timezone

import pytest
from itsdangerous import TimestampSigner

from src import campaigns as camp
from src.campaigns import growth as g

NOW = time.time()
DAY = 86400
PEOPLE = {
    "boss": {"id": "boss", "username": "boss", "is_admin": True, "subscription_status": "active"},
    "ann": {"id": "ann", "username": "ann", "plan": "pro", "subscription_status": "active"},
}


def day(ts):
    return datetime.fromtimestamp(ts, timezone.utc).date().isoformat()


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    from src.auth import users as user_store
    monkeypatch.setattr(camp, "_INDEX", tmp_path / "campaigns.json")
    monkeypatch.setattr(camp, "_IMAGES", tmp_path / "campaign_images")
    monkeypatch.setattr(g, "_INDEX", tmp_path / "streamer_growth.json")
    monkeypatch.setattr(user_store, "get_by_id", lambda uid: PEOPLE.get(uid))
    for m, store in ((camp, camp._campaigns), (g, g._rows)):
        store.clear()
        m._loaded = True
    yield
    for m, store in ((camp, camp._campaigns), (g, g._rows)):
        store.clear()
        m._loaded = False


def campaign(name="DogStreamer", platform="twitch", start=-10 * DAY, end=-3 * DAY, grace=0, title="Clip Cup"):
    return camp.create({"title": title, "summary": "s", "rules": "r", "start_at": NOW + start, "end_at": NOW + end,
                        "views_until": NOW + end + grace if grace else 0,
                        "streamers": [{"name": name, "platform": platform}], "prize_pool": 500, "payouts": [250],
                        "judging": "top_clip_views", "platforms": ["tiktok"], "published": True})


SID = "twitch:dogstreamer"


def read(plat, when, **m):
    return g.add_snapshot(SID, {"platform": plat, "date": day(when), "metrics": m}, "boss")


# ── 1. numbers ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("raw,want", [("12,400", 12400), ("12.4K", 12400), ("12.4k", 12400), ("1.2M", 1200000),
                                      ("3B", 3e9), (" 950 ", 950), (85, 85), ("0", 0), ("", None), (None, None)])
def test_numbers_as_they_are_copied(raw, want):
    assert g.parse_number(raw, "Followers") == want


@pytest.mark.parametrize("raw", ["abc", "-5", "12.4KK", "1e999", True])
def test_anything_else_is_refused_naming_the_number(raw):
    with pytest.raises(g.GrowthError, match="Followers"):
        g.parse_number(raw, "Followers")


# ── 2. who is in it ──────────────────────────────────────────────────────────

def test_every_streamer_a_campaign_names_is_listed_by_themselves():
    campaign()
    rows = g.listing()["streamers"]
    assert [(r["id"], r["name"], r["stored"], r["campaign"]["title"]) for r in rows] == \
        [(SID, "DogStreamer", False, "Clip Cup")]
    assert rows[0]["stream_url"] == "https://www.twitch.tv/DogStreamer"


def test_one_can_be_added_by_hand_once():
    v = g.save_profile({"stream_platform": "kick", "name": "@NewOne"}, "boss")
    assert (v["id"], v["name"], v["stored"], v["campaign"]) == ("kick:newone", "NewOne", True, None)
    assert v["stream_url"] == "https://kick.com/NewOne"
    with pytest.raises(g.GrowthError, match="already in the hub"):
        g.save_profile({"stream_platform": "kick", "name": "newone"}, "boss")
    with pytest.raises(g.GrowthError, match="Twitch or Kick"):
        g.save_profile({"stream_platform": "youtube", "name": "x"}, "boss")
    with pytest.raises(g.GrowthError, match="channel name"):
        g.save_profile({"stream_platform": "twitch", "name": "has spaces"}, "boss")
    # A campaign that names them later is matched by the same channel.
    campaign(name="NewOne", platform="kick")
    assert g.view("kick:newone")["campaign"]["title"] == "Clip Cup"


def test_their_accounts_notes_and_campaign_are_kept():
    old = campaign(title="Old Cup", start=-40 * DAY, end=-30 * DAY)
    campaign()
    v = g.save_profile({"id": SID, "accounts": {"tiktok": " https://www.tiktok.com/@dog ", "youtube": "", "x": "no"},
                        "notes": "Met at the meetup.", "campaign_id": old["id"]}, "boss")
    assert v["accounts"] == {"tiktok": "https://www.tiktok.com/@dog"} and v["notes"] == "Met at the meetup."
    assert v["campaign"]["title"] == "Old Cup" and len(v["campaigns"]) == 2
    with pytest.raises(g.GrowthError, match="no longer exists"):
        g.save_profile({"id": SID, "campaign_id": "f" * 32}, "boss")
    with pytest.raises(g.GrowthError, match="no such streamer"):
        g.save_profile({"id": "twitch:nobody"}, "boss")


# ── 3. readings ──────────────────────────────────────────────────────────────

def test_a_reading_is_checked():
    campaign()
    ok = read("tiktok", NOW, followers="12.4K")
    assert ok["stored"] and ok["snapshots"][0]["m"] == {"followers": 12400}
    bad = [({"platform": "kick", "date": day(NOW), "metrics": {"followers": 1}}, "one of their platforms"),
           ({"platform": "tiktok", "date": "12/04/2026", "metrics": {"followers": 1}}, "date"),
           ({"platform": "tiktok", "date": day(NOW + 5 * DAY), "metrics": {"followers": 1}}, "future"),
           ({"platform": "tiktok", "date": day(NOW), "metrics": {"followers": ""}}, "at least one"),
           ({"platform": "tiktok", "date": day(NOW), "metrics": {"avg_viewers": 5}}, "Not a TikTok number"),
           ({"platform": "tiktok", "date": day(NOW), "metrics": {"avg_likes": 5}}, "Not a TikTok number"),
           ({"platform": "youtube", "date": day(NOW), "metrics": {"avg_views": "lots"}}, "Average views")]
    for raw, why in bad:
        with pytest.raises(g.GrowthError, match=why):
            g.add_snapshot(SID, raw, "boss")


def test_a_reading_is_changed_and_deleted():
    campaign()
    v = read("tiktok", NOW - DAY, followers=100)
    sid = v["snapshots"][0]["id"]
    v = g.update_snapshot(SID, sid, {"platform": "tiktok", "date": day(NOW - DAY), "metrics": {"followers": "150"},
                                     "note": "typo fixed"}, "boss")
    assert v["snapshots"][0]["m"] == {"followers": 150} and v["snapshots"][0]["note"] == "typo fixed"
    assert g.delete_snapshot(SID, sid)["snapshots"] == []
    with pytest.raises(g.GrowthError, match="not there"):
        g.delete_snapshot(SID, sid)


# ── 4. before and after ──────────────────────────────────────────────────────

def test_before_is_the_last_reading_at_the_start_and_now_the_latest():
    campaign(start=-10 * DAY, end=-3 * DAY)
    read("tiktok", NOW - 20 * DAY, followers=10000)
    read("tiktok", NOW - 12 * DAY, followers="12.4K", avg_views="3,100")
    read("tiktok", NOW - 5 * DAY, followers=15000)
    v = read("tiktok", NOW, followers="18.9K", avg_views="9.8K")
    x = v["compare"]["tiktok"]
    assert (x["before"]["date"], x["now"]["date"], x["true_baseline"], x["same"]) == \
        (day(NOW - 12 * DAY), day(NOW), True, False)
    rows = {r["key"]: r for r in x["rows"]}
    assert (rows["followers"]["before"], rows["followers"]["now"], rows["followers"]["change"], rows["followers"]["pct"]) == \
        (12400, 18900, 6500, 52.4)
    assert rows["avg_views"]["pct"] == 216.1
    assert list(rows) == ["followers", "avg_views"]
    assert [s["phase"] for s in v["snapshots"]] == ["before", "before", "during", "after"]


def test_without_an_early_reading_the_first_is_flagged():
    campaign(start=-10 * DAY, end=-3 * DAY)
    read("twitch", NOW - 8 * DAY, followers=4200, avg_viewers=85)
    v = read("twitch", NOW, followers=5100, avg_viewers=120)
    x = v["compare"]["twitch"]
    assert x["true_baseline"] is False and x["before"]["date"] == day(NOW - 8 * DAY)
    assert "the first numbers were read after it started" in v["testimony"]


def test_one_reading_has_nothing_to_compare_yet():
    campaign()
    v = read("youtube", NOW, followers=2100)
    assert v["compare"]["youtube"]["same"] is True
    assert "Add numbers from two different dates" in v["testimony"]


def test_the_one_form_saves_every_platform_for_a_date():
    campaign()
    v = g.add_readings(SID, {"date": day(NOW - 12 * DAY), "rows": {
        "twitch": {"followers": "4,200", "avg_viewers": "85"}, "tiktok": {"followers": "12.4K", "avg_views": "3.1K"},
        "youtube": {"followers": "", "avg_views": ""}, "instagram": {"followers": "8100"}}}, "boss")
    got = {s["platform"]: s["m"] for s in v["snapshots"]}
    assert got == {"twitch": {"followers": 4200, "avg_viewers": 85}, "tiktok": {"followers": 12400, "avg_views": 3100},
                   "instagram": {"followers": 8100}}, "a blank row became a reading"
    # A correction on the same date: replaces only what was typed, no new reading.
    v = g.add_readings(SID, {"date": day(NOW - 12 * DAY), "rows": {"instagram": {"avg_views": "2.2K"}}}, "boss")
    assert len(v["snapshots"]) == 3
    assert [s["m"] for s in v["snapshots"] if s["platform"] == "instagram"] == [{"followers": 8100, "avg_views": 2200}]
    # Nothing saved when one box is wrong, or when nothing was typed.
    with pytest.raises(g.GrowthError, match="Average views"):
        g.add_readings(SID, {"date": day(NOW), "rows": {"tiktok": {"followers": "13K"}, "youtube": {"avg_views": "lots"}}}, "boss")
    with pytest.raises(g.GrowthError, match="at least one"):
        g.add_readings(SID, {"date": day(NOW), "rows": {"tiktok": {"followers": ""}}}, "boss")
    assert len(g.view(SID)["snapshots"]) == 3
    # Only their own streaming platform counts.
    v = g.add_readings(SID, {"date": day(NOW), "rows": {"kick": {"followers": "1"}, "tiktok": {"followers": "13K"}}}, "boss")
    assert {s["platform"] for s in v["snapshots"]} == {"twitch", "tiktok", "instagram"}


def test_the_grace_period_counts_as_during():
    c = campaign(start=-10 * DAY, end=-5 * DAY, grace=3 * DAY)
    assert g.phase(day(NOW - 4 * DAY), c) == "during" and g.phase(day(NOW - 1 * DAY), c) == "after"
    assert g.phase(day(NOW - 11 * DAY), c) == "before" and g.phase(day(NOW), None) == ""


def test_the_testimony_says_it_plainly():
    campaign(title="Clip Cup", start=-10 * DAY, end=-3 * DAY)
    read("tiktok", NOW - 12 * DAY, followers=12400, avg_views=3100)
    read("twitch", NOW - 12 * DAY, followers=4200, avg_viewers=85)
    read("tiktok", NOW, followers=18900, avg_views=9800)
    v = read("twitch", NOW, followers=5100, avg_viewers=120)
    t = v["testimony"]
    assert t.splitlines()[0].startswith("DogStreamer ran a Highlightz clipping campaign, “Clip Cup”, from ")
    assert "TikTok, " in t and "followers 12,400 to 18,900 (+52.4%)" in t and "average views 3,100 to 9,800 (+216.1%)" in t
    assert "Twitch, " in t and "average viewers 85 to 120 (+41.2%)" in t
    assert t.index("Twitch, ") < t.index("TikTok, "), "not in the page's order"
    assert "—" not in t


# ── 5. the CSV ───────────────────────────────────────────────────────────────

def test_the_csv_has_every_reading_and_no_formulas():
    campaign()
    read("tiktok", NOW - DAY, followers=12400, avg_views=3100)
    g.add_snapshot(SID, {"platform": "twitch", "date": day(NOW), "metrics": {"followers": 4200},
                         "note": "=HYPERLINK(\"x\")"}, "boss")
    lines = g.csv_text(SID).strip().splitlines()
    assert lines[0].startswith("streamer,platform,measured on,campaign phase,followers,")
    assert lines[0] == "streamer,platform,measured on,campaign phase,followers,avg_views,avg_viewers,note"
    assert lines[1] == f"DogStreamer,TikTok,{day(NOW - DAY)},after,12400,3100,,"
    assert "'=HYPERLINK" in lines[2], "a note opened as a formula"


# ── 6. the API and the page ──────────────────────────────────────────────────

@pytest.fixture
def client(monkeypatch):
    from fastapi.testclient import TestClient
    from src.auth import users as user_store
    from src.dashboard import api
    monkeypatch.setattr(user_store, "_load", lambda: [dict(u) for u in PEOPLE.values()])
    monkeypatch.setattr(user_store, "_save", lambda u: None)
    c = TestClient(api.app, base_url="https://testserver")
    signer = TimestampSigner(api.settings.dashboard_secret_key)

    def login(uid):
        c.cookies.clear()
        c.cookies.set("session", signer.sign(base64.b64encode(json.dumps(
            {"auth": True, "user_id": uid, "username": uid, "is_admin": PEOPLE[uid].get("is_admin", False),
             "subscription_status": "active"}).encode())).decode())
        return c
    c.login = login
    return c


def test_admins_only(client):
    campaign()
    for method, path in (("get", "/admin/growth"), ("post", "/admin/growth/streamers"),
                         ("post", f"/admin/growth/streamers/{SID}/snapshots"),
                         ("get", f"/admin/growth/streamers/{SID}/growth.csv"),
                         ("delete", f"/admin/growth/streamers/{SID}")):
        r = getattr(client.login("ann"), method)(path, **({"json": {}} if method == "post" else {}))
        assert r.status_code == 403, (method, path, r.status_code)


def test_the_whole_flow_through_the_api(client):
    campaign()
    c = client.login("boss")
    d = c.get("/admin/growth").json()
    assert [s["id"] for s in d["streamers"]] == [SID]
    assert d["social"] == ["youtube", "instagram", "tiktok"] and d["stream"] == ["twitch", "kick"]
    # Followers and average views, nothing else (owner: "just give me 4 simple
    # text boxes ... and then the average views and following").
    for plat in ("tiktok", "youtube", "instagram"):
        assert d["metrics"][plat] == [["followers", "Followers"], ["avg_views", "Average views"]]
    assert d["metrics"]["kick"] == [["followers", "Followers"], ["avg_viewers", "Average viewers"]]
    r = c.post(f"/admin/growth/streamers/{SID}/readings",
               json={"date": day(NOW - 20 * DAY), "rows": {"twitch": {"followers": "4.2K"}, "tiktok": {"avg_views": "3K"}}})
    assert r.status_code == 200 and len(r.json()["snapshots"]) == 2
    bad = c.post(f"/admin/growth/streamers/{SID}/readings", json={"date": day(NOW), "rows": {"tiktok": {"followers": "x"}}})
    assert bad.status_code == 400 and "Followers" in bad.json()["detail"]
    r = c.post("/admin/growth/streamers", json={"id": SID, "accounts": {"tiktok": "@dog"}})
    assert r.status_code == 200 and r.json()["accounts"] == {"tiktok": "@dog"}
    r = c.post(f"/admin/growth/streamers/{SID}/snapshots",
               json={"platform": "tiktok", "date": day(NOW), "metrics": {"followers": "abc"}})
    assert r.status_code == 400 and "is not a number" in r.json()["detail"]
    r = c.post(f"/admin/growth/streamers/{SID}/snapshots",
               json={"platform": "tiktok", "date": day(NOW - 12 * DAY), "metrics": {"followers": "12.4K"}})
    snap = next(s["id"] for s in r.json()["snapshots"] if s["date"] == day(NOW - 12 * DAY))
    r = c.put(f"/admin/growth/streamers/{SID}/snapshots/{snap}",
              json={"platform": "tiktok", "date": day(NOW - 12 * DAY), "metrics": {"followers": "12.5K"}})
    assert [s["m"] for s in r.json()["snapshots"] if s["id"] == snap] == [{"followers": 12500}]
    csv = c.get(f"/admin/growth/streamers/{SID}/growth.csv")
    assert csv.status_code == 200 and csv.headers["content-type"].startswith("text/csv")
    assert 'filename="growth-dogstreamer.csv"' in csv.headers["content-disposition"]
    assert snap not in [s["id"] for s in c.delete(f"/admin/growth/streamers/{SID}/snapshots/{snap}").json()["snapshots"]]
    assert c.delete(f"/admin/growth/streamers/{SID}").status_code == 200
    assert c.delete(f"/admin/growth/streamers/{SID}").status_code == 404


def test_the_admin_page_has_the_hub_under_growth_and_affiliates_beside_it():
    from src.dashboard import api
    html = api.ADMIN_HTML
    tabs = html[html.index('<div class="tabs" id="tabs">'):]
    tabs = tabs[:tabs.index("</div>")]
    assert 'data-tab="growth">Growth' in tabs and 'data-tab="affiliates">Affiliates' in tabs
    assert 'data-tab="referrals"' not in html
    hub = html[html.index('id="panel-growth"'):html.index('id="panel-affiliates"')]
    assert 'id="gh-wrap"' in hub and 'id="gh-pick"' in hub and 'id="gh-new"' in hub and "Streamer growth" in hub
    # One form: a date and a row per platform with two boxes; details folded away.
    assert "function ghAddForm(v)" in html and "GH.details = !GH.details" in html
    assert "function ghPlats(v){ return [v.stream_platform, 'tiktok', 'youtube', 'instagram']; }" in html
    assert "'<table class=\"gh-in\"><thead><tr><th></th><th>Followers</th><th>Average views</th></tr></thead><tbody>'" in html
    assert "/readings', 'POST'" in html
    # The Referrals tab became Affiliates (2026-12-16); invite links and promo
    # codes moved to the Users tab, so nothing was lost.
    aff = html[html.index('id="panel-affiliates"'):html.index('id="panel-clips"')]
    for kept in ("Ready to pay", "Every affiliate", "Payouts sent", "Referral links with no account"):
        assert kept in aff, kept
    users = html[html.index('id="panel-users"'):html.index('id="panel-funnel"')]
    for kept in ("Invite links", "Promo codes"):
        assert kept in users, kept
    assert "document.getElementById('tc-affiliates').textContent = AFFILIATES.length;" in html
    assert "if(b.dataset.tab === 'growth') loadGrowth();" in html
    script = [b for b in re.findall(r"<script>(.*?)</script>", html, re.S) if "rvEsc" in b][0]
    hubjs = script[script.index("// ── growth: the streamer growth hub"):script.index("// ── announcements")]
    assert chr(92) not in hubjs, "a backslash in the admin page's JS (a Python string eats it)"
    assert "fetch('/admin/growth" not in hubjs and "api('/admin/growth')" in hubjs
