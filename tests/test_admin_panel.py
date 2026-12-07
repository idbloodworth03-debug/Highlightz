"""The admin panel's numbers, and where the old ones were wrong.

THE BUG THIS EXISTS FOR. The header's "Total Clips" was computed in the browser
as `sum(u.clip_count)` over the user list, where `clip_count` is how many rows
that user currently has in `_clips`. That silently excluded:

  * every rejected clip — /clips/{id}/reject DELETES the row
  * every clip that aged out of the queue
  * every clip dropped because the queue was full
  * every clip belonging to an admin account, because the sum filtered admins
    out to keep the user counts clean

So a system that had caught five figures of clips reported a few hundred, and
the figure went DOWN whenever anyone tidied their queue. The accurate numbers
already existed in two places — the persisted clip counter (the same one the
landing page prints) and the stream_stats ledger, which records events and
therefore survives the clip being deleted. Neither was being read.

Membership had the same shape of problem: the table showed the raw stored
`plan`, which disagrees with what the user actually has in four separate cases.
"""

import asyncio
import base64
import json as _j
import time

import pytest
from itsdangerous import TimestampSigner


NOW = time.time()

PEOPLE = {
    # the operator
    "boss":   {"id": "boss", "username": "boss", "is_admin": True,
               "created_at": NOW - 400 * 86400},
    # a paying Pro subscriber. The stripe_customer_id is not decoration: it is
    # what separates revenue from generosity now that an admin can comp a
    # specific tier, so every genuinely paying fixture must carry one exactly
    # as the Stripe webhook would set it.
    "nova":   {"id": "nova", "username": "nova", "subscription_status": "active",
               "plan": "pro", "stripe_customer_id": "cus_nova",
               "created_at": NOW - 60 * 86400},
    # a paying Starter subscriber
    "kat":    {"id": "kat", "username": "kat", "subscription_status": "active",
               "plan": "starter", "stripe_customer_id": "cus_kat",
               "created_at": NOW - 3 * 86400},
    # comped Starter by an admin: active and on a priced tier, but nobody is
    # paying for it. Reads identically to `kat` apart from plan_source.
    "gifted": {"id": "gifted", "username": "gifted", "subscription_status": "active",
               "plan": "starter", "plan_source": "granted",
               "created_at": NOW - 10 * 86400},
    # an admin-granted trial: reads as Pro, pays nothing
    "moon":   {"id": "moon", "username": "moon", "subscription_status": "trialing",
               "created_at": NOW - 2 * 86400},
    # cancelled: stored plan still says pro, but they are on free now
    "drift":  {"id": "drift", "username": "drift", "subscription_status": "inactive",
               "grandfathered": True,
               "plan": "pro", "created_at": NOW - 200 * 86400},
    # a $15-era subscriber with NO stored plan — grandfathered to pro
    "legacy": {"id": "legacy", "username": "legacy", "subscription_status": "active",
               "stripe_customer_id": "cus_legacy", "created_at": NOW - 500 * 86400},
    # signed up, never subscribed. The `grandfathered` flag used to be what kept
    # them on free rather than `locked`; with free reopened it decides nothing,
    # and it is kept here precisely so the fixture proves that.
    "lurker": {"id": "lurker", "username": "lurker", "grandfathered": True,
               "created_at": NOW - 1 * 86400},
    # first payment never confirmed — Stripe is still trying. Neither paying nor
    # free, and the segment that a nudge actually recovers money from.
    "pending": {"id": "pending", "username": "pending", "subscription_status": "incomplete",
                "stripe_customer_id": "cus_pending", "created_at": NOW - 1 * 86400},
}


@pytest.fixture
def client(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from src.dashboard import api
    from src.auth import users as user_store
    from src.stats import stream_stats as ss

    monkeypatch.setattr(user_store, "get_all", lambda: [dict(u) for u in PEOPLE.values()])
    monkeypatch.setattr(user_store, "get_by_id", lambda uid: PEOPLE.get(uid))
    monkeypatch.setattr(ss, "_LOG_FILE", tmp_path / "stats.jsonl")
    monkeypatch.setattr(api, "_CLIP_COUNTER_FILE", tmp_path / "counter.json")
    monkeypatch.setattr(api, "_clip_counter", None, raising=False)

    # The ledger: 100 caught on nova's channel, of which only a handful are
    # still sitting in _clips. This is the gap the old header could not see.
    ss.record(ss.CAUGHT, {"user_id": "nova", "channel": "novafps"})
    for _ in range(60):
        ss.record(ss.APPROVED, {"user_id": "nova", "channel": "novafps"})
    for _ in range(30):
        ss.record(ss.REJECTED, {"user_id": "nova", "channel": "novafps"})
    for _ in range(10):
        ss.record(ss.EXPIRED, {"user_id": "nova", "channel": "novafps"})

    api._clips.clear()
    # Two clips still in storage, one of them owned by the ADMIN — the old sum
    # dropped admin-owned clips entirely.
    api._clips["a"] = {"id": "a", "user_id": "nova", "channel": "novafps", "status": "pending"}
    api._clips["b"] = {"id": "b", "user_id": "boss", "channel": "bossch", "status": "approved"}
    api._streams.clear()
    api._streams["nova:novafps"] = {"user_id": "nova", "channel": "novafps", "status": "live"}
    api._streams["nova:other"] = {"user_id": "nova", "channel": "other", "status": "offline"}

    c = TestClient(api.app)
    signer = TimestampSigner(api.settings.dashboard_secret_key)

    def login(uid):
        c.cookies.clear()
        c.cookies.set("session", signer.sign(base64.b64encode(_j.dumps(
            {"auth": True, "user_id": uid, "username": uid,
             "is_admin": PEOPLE[uid].get("is_admin", False),
             "subscription_status": "active"}).encode())).decode())
        return c

    c.login = login
    c.api = api
    yield c
    api._clips.clear()
    api._streams.clear()


def _overview(client, counter=None):
    if counter is not None:
        client.api._clip_counter = counter
    return client.login("boss").get("/admin/overview").json()


# ── the counter ──────────────────────────────────────────────────────────────

def test_the_clip_total_is_the_lifetime_counter_not_what_is_left_in_storage(client):
    """The headline figure must be the all-time count. Storage holds 2 clips."""
    d = _overview(client, counter=13464)
    assert d["clips"]["lifetime"] == 13464
    assert d["clips"]["stored"] == 2
    assert d["clips"]["lifetime"] != d["clips"]["stored"], \
        "the header is reporting storage again"


def test_the_lifetime_total_is_the_same_number_the_landing_page_prints(client):
    """Two surfaces quoting different clip totals is worse than either being
    slightly stale, so both read the same persisted counter."""
    client.api._clip_counter = 777
    d = client.login("boss").get("/admin/overview").json()
    assert d["clips"]["lifetime"] == client.api.get_clip_counter() == 777


def test_rejected_and_aged_out_clips_still_count_as_caught(client):
    """A rejected clip is deleted from _clips, so counting rows makes the total
    fall every time someone tidies their queue. The ledger records events."""
    d = _overview(client, counter=1)
    c = d["clips"]
    assert c["kept"] == 60
    assert c["rejected"] == 30
    assert c["expired"] == 10
    # 60 kept of 90 actually reviewed.
    assert c["keep_rate"] == 67, c["keep_rate"]


def test_admin_owned_clips_are_not_dropped_from_the_clip_figures(client):
    """Admins were filtered out to keep the USER counts honest, and the clip
    counts inherited that filter by accident. An admin's clips are real."""
    d = _overview(client, counter=1)
    assert d["clips"]["stored"] == 2, "the admin's stored clip vanished again"
    assert d["clips"]["approved"] == 1 and d["clips"]["pending"] == 1


def test_streams_report_live_separately_from_registered(client):
    d = _overview(client, counter=1)
    assert d["streams"]["registered"] == 2
    assert d["streams"]["live"] == 1


def test_streams_monitored_out_of_the_max(client, monkeypatch):
    """Owner, 2026-11-04: "33/44 streams monitored". Monitored is exactly what
    the add-channel check counts (paused excluded) and max is its ceiling, so
    the tile reads full at the same moment a customer is refused."""
    from src.dashboard import api
    monkeypatch.setattr(api.settings, "max_registered_streams", 44)
    monkeypatch.setattr(api.settings, "max_concurrent_streams", 11)
    api._streams["gone:idle"] = {"user_id": "gone", "channel": "idle", "status": "paused"}
    st = _overview(client, counter=1)["streams"]
    assert (st["monitored"], st["max"], st["paused"], st["live_max"]) == (2, 44, 1, 11)
    assert st["registered"] == 3
    assert st["monitored"] == len(api._counted_stream_keys())


def test_the_tile_shows_monitored_over_max_and_says_when_full():
    from src.dashboard import api
    js = api.ADMIN_HTML
    assert "n0(s.monitored) + '/' + n0(s.max) + ' streams monitored'" in js
    assert "full, nobody can add a channel" in js
    assert "streams registered'" not in js
    assert "setInterval(function(){ if(!document.hidden) loadOverview(); }, 30000);" in js


# ── revenue and population ───────────────────────────────────────────────────

def test_mrr_counts_only_money_that_actually_arrives(client):
    """Pro (25) + Starter (10). The trial reads as Pro and the admin reads as
    Pro, and neither of them pays anything."""
    d = _overview(client, counter=1)
    assert d["mrr"] == 50, d["mrr"]            # 25 + 10 + the legacy sub's 15
    assert d["users"]["paying"] == 3           # nova, kat and the legacy sub
    assert d["users"]["trialing"] == 1
    assert d["users"]["comped"] == 1, "the comped Starter is being counted as a customer"


def test_a_legacy_subscriber_is_priced_at_the_legacy_rate_not_the_tier_they_were_given(client):
    """ENTITLEMENT is not PRICE. A $15-era subscriber is grandfathered to Pro so
    they keep every feature, but they are not paying $25. Until 2026-09-16
    they were left out of MRR ("a floor"); the owner wants the real figure,
    so they count at plans.LEGACY_PRICE — never at the Pro rate.
    """
    from src.billing import plans
    d = _overview(client, counter=1)
    assert plans.LEGACY_PRICE == 15
    assert d["mrr"] == 35 + plans.LEGACY_PRICE, "the legacy subscriber is not priced at $15"
    assert d["mrr"] != 35 + 25, "the legacy subscriber is being priced at the Pro rate"
    assert d["mrr_unknown"] == 1 and d["legacy_price"] == 15
    # They still count as a subscriber and still resolve to Pro for features.
    assert d["users"]["paying"] == 3
    assert d["users"]["by_plan"]["pro"] == 3


def test_the_legacy_subscriber_is_counted_as_the_plan_they_actually_have(client):
    """A $15-era subscriber has no stored plan and is grandfathered to Pro.
    Counting them as Free would understate both the population and the revenue.
    """
    d = _overview(client, counter=1)
    # nova (pro), legacy (grandfathered pro), moon (trial resolves to pro)
    assert d["users"]["by_plan"]["pro"] == 3, d["users"]["by_plan"]
    assert d["users"]["by_plan"]["starter"] == 2   # kat pays, gifted is comped
    # drift cancelled (back to free), lurker never subscribed, and `pending`
    # whose first payment never confirmed — get_plan sends an unconfirmed
    # checkout to free rather than granting Pro to anyone who opens one.
    assert d["users"]["by_plan"]["free"] == 3


def test_staff_are_excluded_from_the_population_but_counted_separately(client):
    d = _overview(client, counter=1)
    assert d["users"]["total"] == len(PEOPLE) - 1
    assert d["users"]["admins"] == 1


def test_new_signups_are_windowed(client):
    d = _overview(client, counter=1)
    assert d["users"]["new_7d"] == 4          # kat, moon, lurker, pending
    assert d["users"]["new_30d"] == 5         # ...plus the comped account at 10 days


# ── membership on the user list ──────────────────────────────────────────────

def _users(client):
    return {u["id"]: u for u in client.login("boss").get("/admin/users").json()}


def test_the_user_list_reports_the_resolved_plan_not_the_stored_one(client):
    """Four cases where the stored field lies, and all four have to be right or
    the operator cannot tell who is paying for what."""
    u = _users(client)
    assert u["nova"]["plan"] == "pro" and u["nova"]["plan_label"] == "Pro"
    assert u["kat"]["plan"] == "starter"
    # admin: no subscription at all, gets the full product
    assert u["boss"]["plan"] == "pro"
    # trial: resolves to pro for the duration
    assert u["moon"]["plan"] == "pro"
    # cancelled: stored plan still says "pro", but they are on free
    assert u["drift"].get("subscription_status") == "inactive"
    assert u["drift"]["plan"] == "free", "a cancelled subscriber still shows as Pro"
    # legacy: no stored plan, grandfathered
    assert u["legacy"]["plan"] == "pro"
    assert u["lurker"]["plan"] == "free"


def test_is_paying_separates_customers_from_comped_and_trialling_accounts(client):
    u = _users(client)
    assert u["nova"]["is_paying"] is True
    assert u["kat"]["is_paying"] is True
    assert u["legacy"]["is_paying"] is True
    assert u["gifted"]["is_paying"] is False, "a comped Starter is being counted as revenue"
    assert u["boss"]["is_paying"] is False, "the admin is being counted as revenue"
    assert u["moon"]["is_paying"] is False, "a granted trial is being counted as revenue"
    assert u["drift"]["is_paying"] is False
    assert u["lurker"]["is_paying"] is False


def test_the_price_travels_with_the_plan(client):
    u = _users(client)
    assert u["nova"]["plan_price"] == 25
    assert u["kat"]["plan_price"] == 10
    assert u["lurker"]["plan_price"] == 0


# ── access ───────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("path", ["/admin/overview", "/admin/users"])
def test_platform_wide_figures_are_admin_only(client, path):
    """Both endpoints span every user on the system."""
    assert client.login("nova").get(path).status_code == 403


# ── the per-user clip list in the details drawer ─────────────────────────────

def _seed_clips(api, n_pending=2, n_approved=2):
    api._clips.clear()
    # Every PENDING clip is newer than every APPROVED one. A chronological sort
    # puts them all on top, which is the behaviour being replaced.
    for i in range(n_approved):
        api._clips[f"ok{i}"] = {"id": f"ok{i}", "user_id": "nova", "channel": "novafps",
                                "status": "approved", "created_at": 1000 + i,
                                "approved_at": 5000 + i}
    for i in range(n_pending):
        api._clips[f"pd{i}"] = {"id": f"pd{i}", "user_id": "nova", "channel": "novafps",
                                "status": "pending", "created_at": 90000 + i}


def test_approved_clips_lead_the_list_even_when_pending_ones_are_newer(client):
    """The drawer answers "what did this user keep", so the kept clips come
    first. Sorting by capture time buried them under an unreviewed queue."""
    _seed_clips(client.api)
    got = client.login("boss").get("/admin/users/nova/clips").json()
    assert [c["status"] for c in got] == ["approved", "approved", "pending", "pending"]


def test_within_each_group_the_most_recent_decision_is_first(client):
    _seed_clips(client.api)
    got = client.login("boss").get("/admin/users/nova/clips").json()
    approved = [c["id"] for c in got if c["status"] == "approved"]
    assert approved == ["ok1", "ok0"], "approved clips are not newest-first"


def test_the_hundred_cap_cannot_starve_the_approved_clips(client):
    """This is why the ordering is on the SERVER. The list is capped at 100, so
    a user with a full pending queue can have 100 unreviewed clips newer than
    every clip they ever kept — order it in the browser and the panel receives a
    page with no approved clips on it at all.
    """
    _seed_clips(client.api, n_pending=150, n_approved=3)
    got = client.login("boss").get("/admin/users/nova/clips").json()
    assert len(got) == 100
    assert sum(1 for c in got if c["status"] == "approved") == 3, \
        "the cap swallowed the approved clips"
    assert [c["status"] for c in got[:3]] == ["approved"] * 3


def test_a_clip_approved_before_approved_at_existed_still_sorts(client):
    """Clips approved before that field shipped fall back to created_at rather
    than collapsing to 0 and sorting below everything.

    The fixture has to make the fallback CHANGE the order or it proves nothing:
    the unstamped clip is the newer one, so dropping the fallback sends it to
    the bottom instead of the top. An earlier version of this test used an
    unstamped clip that was already last, and the mutation passed.
    """
    client.api._clips.clear()
    client.api._clips["unstamped"] = {"id": "unstamped", "user_id": "nova", "channel": "c",
                                      "status": "approved", "created_at": 9000}
    client.api._clips["stamped"] = {"id": "stamped", "user_id": "nova", "channel": "c",
                                    "status": "approved", "created_at": 100,
                                    "approved_at": 4000}
    got = client.login("boss").get("/admin/users/nova/clips").json()
    assert [c["id"] for c in got] == ["unstamped", "stamped"], \
        "a clip with no approved_at fell to the bottom instead of using its capture time"


def test_the_panel_marks_approved_clips_with_more_than_colour(client):
    """Colour alone fails anyone who cannot distinguish the two rules, so the
    row also carries the status as a word."""
    html = client.api.ADMIN_HTML
    assert ".crow.ok{" in html, "approved rows have no distinct treatment"
    assert "var(--good)" in html[html.index(".crow.ok{"):html.index(".crow.ok{") + 200]
    assert "'Approved'" in html and "class=\"st\"" in html, \
        "the status word is gone, leaving colour as the only signal"


# ── clip decisions on the user list ──────────────────────────────────────────
# ASKED FOR: "see the exact amount of accepted, rejected and cleared clips".
#
# These CANNOT come from _clips. Rejecting deletes the record and clearing
# deletes it too, so a count taken there reports only survivors: someone who
# rejected 30 of 40 would read as having taken 10 clips — the opposite of the
# truth. stream_stats is the append-only census that exists for exactly this.

def test_the_user_list_reports_lifetime_clip_decisions(client, monkeypatch):
    from src.stats import stream_stats as ss
    monkeypatch.setattr(
        ss, "totals_by_user",
        lambda: {"nova": {"caught": 40, "approved": 8, "rejected": 30,
                          "cleared": 2, "expired": 0, "kept_pct": 21}})
    u = _users(client)["nova"]
    assert u["clips_approved"] == 8
    assert u["clips_rejected"] == 30
    assert u["clips_cleared"] == 2
    assert u["clips_caught"] == 40


def test_the_decision_counts_do_not_come_from_the_clip_store(client, monkeypatch):
    """The whole point. A user whose clips were all rejected has an empty clip
    store and must still report 30 rejections."""
    from src.stats import stream_stats as ss
    monkeypatch.setattr(
        ss, "totals_by_user",
        lambda: {"nova": {"caught": 30, "approved": 0, "rejected": 30,
                          "cleared": 0, "expired": 0, "kept_pct": 0}})
    u = _users(client)["nova"]
    assert u["clips_rejected"] == 30, \
        "rejections are being counted from _clips, where they no longer exist"


def test_a_user_with_no_history_reports_zeroes_not_missing_keys(client, monkeypatch):
    """The drawer reads these unconditionally; a missing key renders 'undefined'."""
    from src.stats import stream_stats as ss
    monkeypatch.setattr(ss, "totals_by_user", lambda: {})
    for u in _users(client).values():
        for k in ("clips_caught", "clips_approved", "clips_rejected",
                  "clips_cleared", "clips_expired", "clips_kept_pct"):
            assert u[k] == 0, f"{k} is missing for a user with no history"


def test_the_ledger_is_read_once_for_the_whole_table(client, monkeypatch):
    """Per-user reads would re-parse the whole log once per row. At a thousand
    users that is a thousand passes over the same file."""
    from src.stats import stream_stats as ss
    calls = []
    real = ss.totals_by_user
    monkeypatch.setattr(ss, "totals_by_user",
                        lambda: (calls.append(1), real())[1])
    _users(client)
    assert len(calls) == 1, f"the ledger was read {len(calls)} times for one table"


def test_the_admin_table_shows_the_three_counts():
    """The columns exist and are labelled in the operator's words, not the
    ledger's event names."""
    from src.dashboard.api import ADMIN_HTML
    for label in (">Accepted<", ">Rejected<", ">Cleared<"):
        assert label in ADMIN_HTML, f"the admin table has no {label} column"
    for field in ("clips_approved", "clips_rejected", "clips_cleared"):
        assert field in ADMIN_HTML, f"{field} is never rendered"


def test_the_drawer_explains_what_cleared_means():
    """Cleared and rejected are different things and the difference is not
    obvious from the words alone."""
    from src.dashboard.api import ADMIN_HTML
    assert "Clip decisions (all time)" in ADMIN_HTML
    assert "not counted as rejections" in ADMIN_HTML, \
        "nothing tells the operator that cleared clips are not rejections"


# ── the membership breakdown ─────────────────────────────────────────────────
# THE HEADER SAID "N Pro · N Starter · N on trial" under the Paying tile, built
# from by_plan (which is ENTITLEMENT) mixed with the trial count (which is a
# STATUS). A trialing account resolves to pro, so it was inside both figures:
# the parts summed to more than the population and no reading of the line was
# correct. Free was not in it at all, which mattered little while free was
# legacy-only and matters most of all now that it is the front door.

def test_the_population_segments_add_up_to_the_population(client):
    """THE PROPERTY THE OLD LINE DID NOT HAVE. Every customer lands in exactly
    one segment, so the breakdown can be read as a breakdown."""
    u = _overview(client)["users"]
    seg = u["segment"]
    assert sum(seg.values()) == u["total"], \
        f"segments {seg} do not partition {u['total']} customers"


def test_each_kind_of_account_lands_in_the_segment_it_belongs_to(client):
    seg = _overview(client)["users"]["segment"]
    # nova (Pro), kat (Starter) and legacy ($15-era) all pay us.
    assert seg["paying"] == 3, seg
    # moon is an admin-granted trial.
    assert seg["trialing"] == 1, seg
    # gifted is active on a priced tier with no Stripe customer behind it.
    assert seg["comped"] == 1, seg
    # pending's first payment never confirmed.
    assert seg["grace"] == 1, seg
    # drift cancelled, lurker never subscribed. Both are on free now.
    assert seg["free"] == 2, seg


def test_a_trialing_account_is_not_also_counted_as_pro(client):
    """THE DOUBLE COUNT. moon resolves to pro for ENTITLEMENT — that is correct
    and by_plan still says so — but they must appear once in the breakdown."""
    u = _overview(client)["users"]
    assert u["by_plan"]["pro"] >= 1, "entitlement stopped resolving a trial to pro"
    assert u["segment"]["trialing"] == 1
    assert u["segment"]["paying"] + u["segment"]["trialing"] + u["segment"]["comped"] \
        + u["segment"]["grace"] + u["segment"]["free"] == u["total"]


def test_free_users_are_actually_counted(client):
    """The line omitted them entirely. On the current product that is most of
    the platform."""
    assert _overview(client)["users"]["segment"]["free"] > 0


def test_the_paying_tile_breaks_down_only_the_people_paying(client):
    """Its sub-line describes its own number. gifted and moon are not in it."""
    u = _overview(client)["users"]
    tier = u["paying_by_tier"]
    assert sum(tier.values()) == u["paying"] == 3, (tier, u["paying"])
    assert tier["pro"] == 1 and tier["starter"] == 1
    # The $15-era subscriber is counted in their own tier, at LEGACY_PRICE.
    assert tier["legacy"] == 1
    assert u["paying"] == 3 and _overview(client)["mrr"] == 35 + 15, "MRR drifted"


def test_the_breakdown_still_works_with_nobody_paying(client, monkeypatch):
    """A brand-new install is all free users, which is the state this line will
    spend its first weeks in."""
    from src.auth import users as user_store
    monkeypatch.setattr(user_store, "get_all", lambda: [
        {"id": "a", "username": "a", "created_at": NOW},
        {"id": "b", "username": "b", "created_at": NOW},
    ])
    u = _overview(client)["users"]
    assert u["segment"] == {"paying": 0, "trialing": 0, "comped": 0,
                            "grace": 0, "free": 2}
    assert sum(u["paying_by_tier"].values()) == 0


# ── the line the browser actually draws ──────────────────────────────────────
# The tests above prove /admin/overview returns an honest breakdown. They do
# NOT prove the header renders it: the old bug was entirely in the rendering,
# where a correct by_plan was combined with a correct trial count into a line
# that was wrong. So these read the shipped JS.

def _admin_js() -> str:
    from src.dashboard.api import ADMIN_HTML
    import re as _re
    m = _re.search(r"function loadOverview\(\)\{.*?\n\}", ADMIN_HTML, _re.S)
    assert m, "loadOverview moved — this test is no longer reading the renderer"
    return m.group(0)


def test_the_population_line_is_built_from_the_segments():
    """THE FIX, at the layer the bug was in. Building it from by_plan is what
    put a trialing account inside the Pro figure AND inside the trial figure."""
    js = _admin_js()
    assert "u.segment" in js, "the header no longer reads the segment breakdown"
    # The breakdown is assembled into rows (it was one line of `parts` until
    # 2026-11-16). Take the block that builds them: from the row helper to the
    # next tile.
    block = js.split("const orow = ")[1].split("set('ov-paying'")[0]
    assert "seg." in block, "the population line is not built from segments"
    for seg in ("seg.free", "seg.paying", "seg.trialing", "seg.comped", "seg.grace"):
        assert seg in block, f"{seg} is no longer in the breakdown, so the rows cannot sum to the total"
    assert "bp." not in block and "by_plan" not in block, \
        "the population line is mixing entitlement counts back in"
    # The variable that made the mix possible is gone from the renderer.
    assert "by_plan ||" not in js, \
        "the renderer still destructures by_plan, which is how the two got mixed"


def test_the_population_line_names_free():
    """It omitted free entirely. Free is the front door now, so that is most of
    the platform missing from the one line that describes the platform."""
    js = _admin_js()
    assert "seg.free" in js, "free is not counted in the header"
    assert "orow('Free', seg.free)" in js, "the header does not label the free segment"


def test_the_paying_line_describes_only_the_paying():
    """It used to carry the whole population's breakdown under a tile counting
    subscribers, so the tile's number and its own sub-line disagreed."""
    js = _admin_js()
    block = js.split("const pt = []")[1].split("set('ov-paying-s'")[0]
    assert "tier." in block, "the paying line is not built from paying_by_tier"
    assert "u.trialing" not in block and "comped" not in block, \
        "the paying tile's sub-line counts people who are not paying"


def test_the_header_still_reports_entitlement_somewhere():
    """by_plan answers a real question — how many accounts can use the VOD
    scanner — and removing the misuse must not remove the field."""
    from src.dashboard.api import ADMIN_HTML  # noqa: F401
    import inspect
    from src.dashboard import api
    src = inspect.getsource(api.admin_overview)
    assert '"by_plan": by_plan' in src, "entitlement counts were dropped entirely"


# ── the 2026-09-08 restyle: nothing is hidden on a phone ─────────────────────
# The old sheet hid every users-table column past Membership under 660px, so
# the phone view lost streams, clips and last-seen entirely. Now every table
# stacks into cards and each cell carries its column name, copied from the
# header by the page after every render.

def _admin_css() -> str:
    import re
    from src.dashboard.api import ADMIN_HTML
    return "\n".join(re.findall(r"<style>(.*?)</style>", ADMIN_HTML, re.S))


def test_no_table_column_is_hidden_on_a_phone():
    import re
    css = _admin_css()
    assert not re.search(r"nth-child\([^)]*\)[^{]*\{[^}]*display:\s*none", css), \
        "a table column is hidden by a media rule again"
    assert "attr(data-l)" in css, "the stacked cells have no label"


def test_every_table_is_labelled_after_it_renders():
    """The renderers do not know about the phone layout; the observer does."""
    from src.dashboard.api import ADMIN_HTML
    assert "function labelCells(" in ADMIN_HTML
    assert "new MutationObserver(" in ADMIN_HTML
    assert "setAttribute('data-l'" in ADMIN_HTML
    # Every table the page renders sits inside a .tw so the observer sees it.
    for wrap in ("u-wrap", "iv-wrap", "rf-wrap", "pr-wrap", "cr-wrap", "rv-wrap", "refusals-wrap"):
        assert f'<div class="tw"><div id="{wrap}"' in ADMIN_HTML, f"{wrap} is not inside a .tw"


def test_the_clip_record_can_still_be_sorted_on_a_phone():
    """Stacking hides the header row, which is where sorting lives, so the
    clip record's header becomes a row of sort chips instead of vanishing."""
    css = _admin_css()
    i = css.index("#cr-wrap thead")
    assert "display:flex" in css[i:i + 200]


def test_every_custom_property_the_admin_page_uses_is_defined():
    """THE BUG THIS CAUGHT. The old sheet used --dur-fast, --dur-slow, --ease
    and --fg-2 without ever declaring them, so every transition on the page
    was silently instant and one label rendered in the inherited colour."""
    import re
    from src.dashboard.api import ADMIN_HTML
    root = re.search(r":root\{(.*?)\n  \}", ADMIN_HTML, re.S).group(1)
    defined = set(re.findall(r"(--[a-z0-9-]+)\s*:", root))
    used = set(re.findall(r"var\((--[a-z0-9-]+)\)", ADMIN_HTML))
    assert used - defined == set(), f"used but never defined: {sorted(used - defined)}"


def test_the_admin_spacing_is_on_the_site_scale():
    import re
    scale = {0, 4, 8, 12, 16, 24, 32, 48, 64, 96, 128}
    off = []
    for m in re.finditer(r"(?:margin|padding|gap|row-gap|column-gap)(?:-(?:top|right|bottom|left))?\s*:\s*([^;}\n]+)", _admin_css()):
        for tok in m.group(1).split():
            mm = re.fullmatch(r"(-?\d+(?:\.\d+)?)px", tok)
            if mm and abs(float(mm.group(1))) not in scale:
                off.append(tok)
    assert not off, f"off-scale spacing: {sorted(set(off))}"
    assert not re.findall(r"font-size:\s*\d+\.\d+px", _admin_css()), "fractional font size"


# ── the sub-pages wear the same sheet (2026-09-08) ───────────────────────────

def test_the_feedback_and_optout_pages_share_the_admin_sheet_and_bar():
    """Three admin screens used to be three hand-written stylesheets in three
    fonts. Now the two sub-pages are built from one shared sheet and one nav
    function, so a link or a token added to one is on all of them."""
    from src.dashboard.api import _ADMIN_SUB_STYLE, _ADMIN_FEEDBACK_HTML, _ADMIN_OPTOUT_HTML
    for page in (_ADMIN_FEEDBACK_HTML, _ADMIN_OPTOUT_HTML):
        assert _ADMIN_SUB_STYLE in page
        assert '<div class="topbar">' in page and 'href="/admin/optout"' in page \
            and 'href="/admin/feedback-page"' in page and 'href="/admin"' in page
        assert "Inter,system-ui" not in page, "the old font stack is back"
        assert "border-radius:99px" not in page and "border-radius:16px" not in page, \
            "the old pill/rounded-card shapes are back"
    assert 'class="tlink on">Feedback' in _ADMIN_FEEDBACK_HTML
    assert 'class="tlink on">Opt-out registry' in _ADMIN_OPTOUT_HTML


def test_the_sub_pages_define_every_custom_property_they_use():
    import re
    from src.dashboard.api import _ADMIN_FEEDBACK_HTML, _ADMIN_OPTOUT_HTML
    for page in (_ADMIN_FEEDBACK_HTML, _ADMIN_OPTOUT_HTML):
        root = re.search(r":root\{(.*?)\n  \}", page, re.S).group(1)
        defined = set(re.findall(r"(--[a-z0-9-]+)\s*:", root))
        used = set(re.findall(r"var\((--[a-z0-9-]+)\)", page))
        assert used - defined == set(), f"used but never defined: {sorted(used - defined)}"


def test_the_optout_table_stacks_with_labels_on_a_phone():
    from src.dashboard.api import _ADMIN_OPTOUT_HTML as h
    # "Platform" since Kick opt-outs (2026-10-20): the column is "Twitch · id" or "Kick · id".
    assert 'data-l="Platform"' in h and 'data-l="Opted out"' in h
    assert "attr(data-l)" in h
    assert '<div class="tw"><div id="wrap">' in h


# ── active users (owner, 2026-11-11) ─────────────────────────────────────────

def test_active_users_by_window(client, monkeypatch):
    """'how many people have been online in the last hour, couple hours, 24
    hours, etc.' Counted from the persisted last-activity map (or the sign-in
    time), staff excluded, paying called out."""
    from src.dashboard import api
    now = time.time()
    monkeypatch.setattr(api, "_user_last_active", {
        "nova": now - 600,              # paying, 10 min ago
        "kat": now - 3 * 3600,          # paying, 3 h ago
        "lurker": now - 20 * 3600,      # free, 20 h ago
        "drift": now - 5 * 86400,       # free, 5 days ago
        "moon": now - 60 * 86400,       # trial, two months ago: in no window
    })
    monkeypatch.setitem(PEOPLE, "pending", {**PEOPLE["pending"], "last_login_at": now - 1800})
    monkeypatch.setattr(api, "_ws_clients", {"nova": {object()}, "boss": {object()}, "kat": set()})
    rows = {r["key"]: r for r in _overview(client)["active"]}
    assert [r for r in rows] == ["now", "1h", "6h", "24h", "7d", "30d"]
    assert (rows["now"]["users"], rows["now"]["paying"]) == (1, 1), "an open tab is 'now'; staff are not"
    assert (rows["1h"]["users"], rows["1h"]["paying"]) == (2, 1), "nova, and pending by sign-in"
    assert (rows["6h"]["users"], rows["6h"]["paying"]) == (3, 2)
    assert rows["24h"]["users"] == 4 and rows["7d"]["users"] == 5 and rows["30d"]["users"] == 5
    assert "boss" not in api._user_last_active or all(
        r["users"] <= len(PEOPLE) - 1 for r in rows.values()), "the admin's own visit was counted"


def test_the_keepalive_ping_is_not_activity():
    """Otherwise a tab left open overnight reads as somebody online."""
    import inspect
    from src.dashboard import api
    src = inspect.getsource(api)
    ws = src[src.index("msg = await ws.receive_text()"):]
    ws = ws[:ws.index("finally:")]
    assert "_user_last_active[" not in ws


def test_the_admin_page_renders_the_active_tiles():
    from src.dashboard import api
    h = api.ADMIN_HTML
    assert 'id="act-rail"' in h and "Active users" in h and "staff not counted" in h
    assert "d.active.map(function(r){" in h and "' paying'" in h


# ── "joined this week" is a calendar week, Sunday to Sunday (2026-11-12) ─────

def _utc(y, mo, d, h=0, mi=0):
    import calendar
    return float(calendar.timegm((y, mo, d, h, mi, 0)))


def test_the_week_starts_sunday_midnight_where_the_viewer_is():
    """Owner: "starts from Sunday and ends when the next Sunday starts". On a
    Thursday afternoon in New York the week began Sunday 12:00 AM Eastern,
    which is 05:00 UTC; the server's own Sunday began five hours earlier."""
    from src.dashboard import api
    thursday = _utc(2026, 11, 12, 20, 0)                 # Thu Nov 12, 3 PM Eastern
    start, prev, used = api._week_bounds(thursday, "America/New_York")
    assert used == "America/New_York"
    assert start == _utc(2026, 11, 8, 5, 0)              # Sun Nov 8, 12:00 AM EST
    # The week before held the clock change (Nov 1, 2026): it began at
    # 12:00 AM EDT, an hour earlier in UTC, and so was 169 hours long.
    assert prev == _utc(2026, 11, 1, 4, 0)
    assert (start - prev) / 3600 == 169
    ustart, uprev, uused = api._week_bounds(thursday, "")
    assert (ustart, uprev, uused) == (_utc(2026, 11, 8), _utc(2026, 11, 1), "UTC")


@pytest.mark.parametrize("now, expect_start", [
    (_utc(2026, 11, 8, 4, 59), _utc(2026, 11, 1, 4, 0)),   # Sat 11:59 PM Eastern: still last week
    (_utc(2026, 11, 8, 5, 0), _utc(2026, 11, 8, 5, 0)),    # Sun 12:00 AM Eastern: the new week
    (_utc(2026, 11, 15, 4, 59), _utc(2026, 11, 8, 5, 0)),  # the next Sat 11:59 PM: same week
    (_utc(2026, 11, 15, 5, 0), _utc(2026, 11, 15, 5, 0)),  # and it ends when the next Sunday starts
])
def test_the_week_turns_over_exactly_at_sunday_midnight(now, expect_start):
    from src.dashboard import api
    assert api._week_bounds(now, "America/New_York")[0] == expect_start


@pytest.mark.parametrize("bad", ["Not/AZone", "../../etc/passwd", "America/New York", "x" * 80, "<script>"])
def test_an_unknown_time_zone_falls_back_to_utc_and_says_so(bad):
    from src.dashboard import api
    start, prev, used = api._week_bounds(_utc(2026, 11, 12, 20, 0), bad)
    assert used == "UTC" and start == _utc(2026, 11, 8) and prev == _utc(2026, 11, 1)


def test_the_overview_counts_this_week_and_last_week(client, monkeypatch):
    """Sign-ups either side of the viewer's Sunday midnight land in different
    weeks; older ones in neither; staff in none."""
    from src.dashboard import api
    from src.auth import users as user_store
    now = time.time()
    start, prev, _ = api._week_bounds(now, "America/New_York")
    people = [
        dict(PEOPLE["boss"], created_at=start + 1),                       # staff: never counted
        {"id": "w1", "username": "w1", "created_at": start + 1},          # this week, just after midnight
        {"id": "w2", "username": "w2", "created_at": min(now, start + 2)},
        {"id": "l1", "username": "l1", "created_at": start - 1},          # Saturday 11:59:59 PM: last week
        {"id": "l2", "username": "l2", "created_at": prev},               # last week's first second
        {"id": "o1", "username": "o1", "created_at": prev - 1},           # the week before: neither
    ]
    monkeypatch.setattr(user_store, "get_all", lambda: [dict(p) for p in people])
    u = client.login("boss").get("/admin/overview?tz=America/New_York").json()["users"]
    assert (u["new_this_week"], u["new_last_week"]) == (2, 2)
    assert u["week_start"] == start and u["week_tz"] == "America/New_York"
    # No zone sent: the same people, counted against the server's (UTC) Sunday.
    u2 = client.login("boss").get("/admin/overview").json()["users"]
    assert u2["week_tz"] == "UTC"


def test_the_admin_page_asks_in_its_own_time_zone_and_shows_the_week():
    from src.dashboard import api
    h = api.ADMIN_HTML
    assert "Intl.DateTimeFormat().resolvedOptions().timeZone" in h
    assert "api('/admin/overview?tz=' + encodeURIComponent(tzName))" in h
    assert "prow('week', 'This week', u.new_this_week)" in h and "prow('last_week', 'Last week', u.new_last_week)" in h
    assert "'Week began Sun, ' + wk" in h
    assert "u.new_7d" not in h, "the rolling 7 days is still what is shown"


# ── who is online: the list behind each Active users tile (2026-11-12) ───────

@pytest.fixture
def online(client, monkeypatch):
    from src.dashboard import api
    now = time.time()
    monkeypatch.setattr(api, "_user_last_active", {
        "nova": now - 600, "kat": now - 3 * 3600, "lurker": now - 20 * 3600,
        "drift": now - 5 * 86400, "moon": now - 60 * 86400, "boss": now - 30})
    monkeypatch.setattr(api, "_ws_clients", {"nova": {object(), object()}, "lurker": {object()},
                                              "boss": {object()}, "kat": set()})
    return client


def _who(client, window):
    r = client.login("boss").get("/admin/active-users?window=" + window)
    assert r.status_code == 200, r.text
    return r.json()


def test_tab_open_now_lists_who_has_the_site_open(online):
    d = _who(online, "now")
    assert d["label"] == "Tab open now" and d["count"] == 2
    assert [r["name"] for r in d["rows"]] == ["nova", "lurker"], "most recently active first; staff not listed"
    nova = d["rows"][0]
    assert nova["tabs"] == 2 and nova["paying"] is True and nova["plan_label"] == "Pro"
    assert nova["channels"] == 2                         # novafps and other, from the fixture
    assert d["rows"][1]["paying"] is False and d["paying"] == 1


def test_a_window_lists_who_used_the_site_in_it_open_tabs_first(online):
    d = _who(online, "24h")
    assert [r["name"] for r in d["rows"]] == ["nova", "lurker", "kat"], \
        "lurker has a tab open, so sits above kat who was active more recently"
    assert _who(online, "1h")["count"] == 1 and _who(online, "7d")["count"] == 4
    assert all(r["name"] != "boss" for r in _who(online, "30d")["rows"])


def test_the_list_and_the_tiles_agree(online):
    """Same windows, same people, same idea of 'paying', or the tile says 3
    and the list under it shows 4."""
    tiles = {r["key"]: r for r in _overview(online)["active"]}
    for key, tile in tiles.items():
        d = _who(online, key)
        assert (d["count"], d["paying"], d["label"]) == (tile["users"], tile["paying"], tile["label"]), key


def test_only_an_admin_can_see_who_is_online_and_windows_are_checked(online):
    assert online.login("nova").get("/admin/active-users").status_code == 403
    assert online.login("boss").get("/admin/active-users?window=forever").status_code == 400


def test_the_list_is_capped_and_says_how_many_were_left_off(online, monkeypatch):
    from src.dashboard import api
    monkeypatch.setattr(api, "_ACTIVE_LIST_MAX", 2)
    d = _who(online, "7d")
    assert d["count"] == 4 and len(d["rows"]) == 2 and d["more"] == 2


def test_the_admin_page_shows_the_list_and_lets_a_tile_be_picked():
    from src.dashboard import api
    h = api.ADMIN_HTML
    assert 'id="act-list"' in h and "let ACT_WIN = 'now';" in h
    assert "api('/admin/active-users?window=' + encodeURIComponent(want))" in h
    assert 'data-win="' in h and "function pickActive(el){" in h
    assert "Nobody has the site open right now." in h
    assert "esc(r.name)" in h, "a name is spliced into the page unescaped"
    assert "onclick=" not in h[h.index('id="act-rail"'):h.index('id="act-list"')]


def test_tables_that_arrive_with_their_wrapper_get_phone_labels():
    """Under 700px every table stacks into cards and each cell shows its
    column's name, copied from the header by the page. That only happened for
    tables drawn INSIDE an existing wrapper; the Active users list and the
    Clean up tables write the wrapper and the table together, and their cards
    had no names on a phone."""
    from src.dashboard import api
    h = api.ADMIN_HTML
    obs = h[h.index("new MutationObserver(ms => {"):]
    obs = obs[:obs.index(".observe(document.body")]
    assert "m.addedNodes.forEach(" in obs and "n.querySelectorAll('.tw').forEach(label)" in obs



# ── joined today, and who (owner, 2026-11-16) ────────────────────────────────
# "I want you to make it so that I can view new users that sign up today as
# well in over here and also can we organize it better." The Users tile was one
# sentence wrapped over four lines. It is now rows in two groups, Plans and
# Joined, and each Joined row lists the accounts behind its number.

def test_a_day_starts_at_midnight_where_the_viewer_is():
    from src.dashboard import api
    # Monday Nov 16, 2026, 9:30 PM Eastern is already Tuesday 02:30 UTC.
    now = _utc(2026, 11, 17, 2, 30)
    day, yday, used = api._day_bounds(now, "America/New_York")
    assert used == "America/New_York"
    assert day == _utc(2026, 11, 16, 5, 0), "today began at 12:00 AM Eastern, which is 05:00 UTC"
    assert yday == _utc(2026, 11, 15, 5, 0)
    # The server's own day would have called this evening sign-up "tomorrow".
    assert api._day_bounds(now, "")[0] == _utc(2026, 11, 17)


def test_yesterday_is_the_calendar_day_before_even_when_the_clocks_change():
    """Nov 1, 2026 is 25 hours long in New York. Yesterday is that whole day,
    not the last 24 hours."""
    from src.dashboard import api
    day, yday, _ = api._day_bounds(_utc(2026, 11, 2, 15, 0), "America/New_York")
    assert day == _utc(2026, 11, 2, 5, 0) and yday == _utc(2026, 11, 1, 4, 0)
    assert day - yday == 25 * 3600


@pytest.fixture
def joiners(client, monkeypatch):
    """Sign-ups either side of each boundary, as an admin in New York sees them."""
    from src.dashboard import api
    from src.auth import users as user_store
    now = time.time()
    day, yday, _ = api._day_bounds(now, "America/New_York")
    week, last, _ = api._week_bounds(now, "America/New_York")
    people = [
        dict(PEOPLE["boss"], created_at=day + 1),                                   # staff: never counted
        dict(PEOPLE["nova"], created_at=last - 90 * 86400),                         # an old customer: in no window
        {"id": "t1", "username": "t1", "created_at": day, "found_via": "tiktok"},   # midnight exactly: today
        {"id": "t2", "username": "t2", "created_at": min(now, day + 2),
         "subscription_status": "active", "stripe_customer_id": "cus_t2", "plan": "pro"},
        {"id": "y1", "username": "y1", "created_at": day - 1},                      # 11:59:59 PM: yesterday
        {"id": "y2", "username": "y2", "created_at": yday},
        {"id": "b1", "username": "b1", "created_at": yday - 1},                     # the day before: neither
        {"id": "l1", "username": "l1", "created_at": last + 60},                    # last week
        {"id": "o1", "username": "o1", "created_at": last - 1},                     # older than both weeks
    ]
    monkeypatch.setattr(user_store, "get_all", lambda: [dict(p) for p in people])
    monkeypatch.setattr(user_store, "get_by_id", lambda uid: next((p for p in people if p["id"] == uid), None))
    client.bounds = {"day": day, "yday": yday, "week": week, "last": last}
    client.people = people
    return client


def _joined(client, window, tz="America/New_York"):
    r = client.login("boss").get(f"/admin/new-users?window={window}&tz={tz}")
    assert r.status_code == 200, r.text
    return r.json()


def test_the_overview_counts_today_and_yesterday(joiners):
    u = joiners.login("boss").get("/admin/overview?tz=America/New_York").json()["users"]
    assert (u["new_today"], u["new_yesterday"]) == (2, 2)
    assert u["day_start"] == joiners.bounds["day"]


def test_joined_today_lists_who_newest_first(joiners):
    d = _joined(joiners, "today")
    assert d["label"] == "Joined today" and d["count"] == 2 and d["paying"] == 1
    assert [r["name"] for r in d["rows"]] == ["t2", "t1"], "newest first; staff not listed"
    t2, t1 = d["rows"]
    assert t2["paying"] is True and t2["plan_label"] == "Pro"
    assert t1["found_via"] == "tiktok" and t1["joined"] == joiners.bounds["day"]
    assert [r["name"] for r in _joined(joiners, "yesterday")["rows"]] == ["y1", "y2"]


def test_each_count_in_the_tile_is_the_length_of_its_list(joiners):
    """The four rows and the four lists come from one definition of each
    window, or the tile says 3 and the list under it shows 4."""
    u = joiners.login("boss").get("/admin/overview?tz=America/New_York").json()["users"]
    shown = {"today": u["new_today"], "yesterday": u["new_yesterday"],
             "week": u["new_this_week"], "last_week": u["new_last_week"]}
    for key, n in shown.items():
        assert _joined(joiners, key)["count"] == n, key
    assert sum(shown.values()) > 0


def test_a_list_follows_the_viewers_zone_like_its_count(joiners):
    """Asked with no zone, the day is the server's (UTC), for the list and the
    count alike."""
    u = joiners.login("boss").get("/admin/overview").json()["users"]
    assert _joined(joiners, "today", tz="")["count"] == u["new_today"]


def test_only_an_admin_can_see_who_joined_and_windows_are_checked(joiners):
    assert joiners.login("nova").get("/admin/new-users").status_code == 403
    assert joiners.login("boss").get("/admin/new-users?window=forever").status_code == 400


def test_the_joined_list_is_capped_and_says_how_many_were_left_off(joiners, monkeypatch):
    from src.dashboard import api
    monkeypatch.setattr(api, "_ACTIVE_LIST_MAX", 1)
    d = _joined(joiners, "today")
    assert d["count"] == 2 and len(d["rows"]) == 1 and d["more"] == 1


def test_the_users_tile_is_rows_in_two_groups_with_today_in_it():
    from src.dashboard import api
    h, js = api.ADMIN_HTML, _admin_js()
    assert '<div class="ov-list" id="ov-users-s"></div>' in h
    assert '<div class="ov-grp">Plans</div>' in js and '<div class="ov-grp">Joined</div>' in js
    assert "prow('today', 'Today', u.new_today)" in js and "prow('yesterday', 'Yesterday', u.new_yesterday)" in js
    assert "orow('Card failing', seg.grace, 'warn')" in js, "a failing card no longer stands out"
    assert "parts.join(' · ')" not in js.split("const orow = ")[1].split("set('ov-paying'")[0], \
        "the tile is one run-on line again"


def test_a_joined_row_is_a_button_that_lists_who():
    from src.dashboard import api
    h, js = api.ADMIN_HTML, _admin_js()
    assert '<div id="new-list" class="act-list" hidden></div>' in h, "the list shows before a row is picked"
    assert '<button type="button" class="ov-row ov-pick' in js and 'data-new="' in js
    assert "let NEW_WIN = '';" in h and "function pickNew(key, kind){" in h
    assert ("api('/admin/new-users?window=' + encodeURIComponent(want) + '&kind=' + encodeURIComponent(kind)" in h
            and "+ '&tz=' + encodeURIComponent(viewerZone()))" in h)
    # Re-read with the tiles every 30 s, so a new sign-up appears by itself.
    assert "loadNewList();" in js
    # The same row of the same group again closes it (a row of the other
    # group with the same window is a different row: it opens its own list).
    assert "const same = NEW_WIN === key && NEW_KIND === kind;" in h
    assert "NEW_WIN = same ? '' : key;" in h, "pressing the open row again no longer closes it"
    assert "esc(FU_LABELS[r.found_via] || r.found_via)" in h, "an answer is spliced into the page unescaped"
    assert "onclick=" not in h, "the admin page allows no inline handlers"


def test_the_users_tile_is_the_wide_one_and_takes_a_row_on_a_phone():
    css = _admin_css()
    # Five beside it: the YouTube uploads count is a line of its own, because a
    # seventh tile made six-digit figures run into each other (2026-12-07).
    assert "#rail{grid-template-columns:2fr repeat(5,minmax(0,1fr))}" in css
    assert ".rail,#rail{grid-template-columns:repeat(3,minmax(0,1fr))}" in css
    assert "#rail .cell:first-child{grid-column:1 / -1}" in css
    # The Active users strip shares .rail and .cell and must keep its own layout.
    assert ".act-rail" in css and "#rail .cell:nth-child(even){padding-left:0;border-left:none}" in css


def test_a_name_that_is_not_loaded_yet_still_opens():
    """A sign-up reaches the Joined list within 30 s and the page's own list of
    accounts within 60. In between, pressing their name did nothing."""
    from src.dashboard import api
    h = api.ADMIN_HTML
    fn = h[h.index("async function openFromList(e){"):h.index("document.getElementById('act-list').addEventListener('click', openFromList);")]
    assert "if(!u){ await loadUsers(); u = find(); }" in fn
    assert "document.getElementById('new-list').addEventListener('click'" in h


def test_the_answer_shown_beside_a_sign_up_is_the_account_s_own(joiners):
    """It is displayed, not acted on: the field goes out as the account holds it."""
    assert [r["found_via"] for r in _joined(joiners, "today")["rows"]] == ["", "tiktok"]



# ── Joined in the last hour (owner, 2026-11-18) ──────────────────────────────
# "give me a count for how many users I got in the last hour in the admin
# page". A fifth row in the Joined group. Unlike the other four it is not a
# calendar window: it is the 60 minutes up to now, whatever the viewer's zone.

@pytest.fixture
def this_hour(client, monkeypatch):
    from src.auth import users as user_store
    now = time.time()
    people = [
        dict(PEOPLE["boss"], created_at=now - 30),                              # staff: never counted
        dict(PEOPLE["nova"], created_at=now - 40 * 86400),
        {"id": "h1", "username": "h1", "created_at": now - 20, "found_via": "tiktok"},
        {"id": "h2", "username": "h2", "created_at": now - 3500,
         "subscription_status": "active", "stripe_customer_id": "cus_h2", "plan": "pro"},
        {"id": "h3", "username": "h3", "created_at": now - 3700},               # 61 minutes ago: not in it
        {"id": "h4", "username": "h4"},                                         # no sign-up time at all
    ]
    monkeypatch.setattr(user_store, "get_all", lambda: [dict(p) for p in people])
    monkeypatch.setattr(user_store, "get_by_id", lambda uid: next((p for p in people if p["id"] == uid), None))
    return client


def test_the_overview_counts_who_joined_in_the_last_hour(this_hour):
    u = this_hour.login("boss").get("/admin/overview?tz=America/New_York").json()["users"]
    assert u["new_hour"] == 2, "h1 and h2; not staff, not the one from 61 minutes ago"
    # A rolling hour, so the viewer's zone changes nothing.
    for tz in ("", "Asia/Tokyo", "not/a_zone"):
        assert this_hour.login("boss").get(f"/admin/overview?tz={tz}").json()["users"]["new_hour"] == 2


def test_the_last_hours_list_is_the_same_people_newest_first(this_hour):
    d = _joined(this_hour, "hour")
    assert d["label"] == "Joined in the last hour" and d["count"] == 2 and d["paying"] == 1
    assert [r["name"] for r in d["rows"]] == ["h1", "h2"]
    assert d["rows"][0]["found_via"] == "tiktok" and d["rows"][1]["plan_label"] == "Pro"
    u = this_hour.login("boss").get("/admin/overview").json()["users"]
    assert d["count"] == u["new_hour"], "the row says one number and the list under it shows another"
    assert this_hour.login("nova").get("/admin/new-users?window=hour").status_code == 403


def test_the_hour_is_sixty_minutes_to_the_second():
    from src.dashboard import api
    now = 1_800_000_000.0
    label, start, until = api._joined_windows(now, "America/New_York")["hour"]
    assert (label, start, until) == ("Joined in the last hour", now - 3600.0, float("inf"))
    assert list(api._joined_windows(now, ""))[0] == "hour"
    # The four calendar windows are what they were.
    assert set(api._joined_windows(now, "")) == {"hour", "today", "yesterday", "week", "last_week"}


def test_last_hour_is_the_first_row_of_joined_and_opens_its_list():
    from src.dashboard import api
    h, js = api.ADMIN_HTML, _admin_js()
    joined = js[js.index('<div class="ov-grp">Joined</div>'):]
    assert joined.index("prow('hour', 'Last hour', u.new_hour)") < joined.index("prow('today', 'Today', u.new_today)")
    # The list shows the time of day, and says so plainly when it is empty.
    assert "const byDay = want === 'hour' || want === 'today' || want === 'yesterday';" in h
    assert "want === 'hour' ? 'Nobody has signed up in the last hour.'" in h
    assert "Last hour is the 60 minutes up to now." in js
    # It moves by itself: the tile and the open list are re-read every 30 s.
    assert "setInterval(function(){ if(!document.hidden) loadOverview(); }, 30000);" in h
    assert "loadNewList();" in js


# ── Started paying, by the same five windows (owner, 2026-11-18) ─────────────
# "Give me a paying section that shows the different paying users from the
# different time increments". Nothing recorded WHEN an account started paying,
# so the record gains `paying_since`; the tile gains a third group counted by
# it, and each row lists who.

@pytest.fixture
def people_store(monkeypatch):
    """The real writers, over a list in memory."""
    from src.auth import users as user_store
    rows = [{"id": "a", "username": "a", "subscription_status": "none"},
            {"id": "b", "username": "b", "subscription_status": "trialing", "stripe_customer_id": "cus_b"},
            {"id": "c", "username": "c", "subscription_status": "past_due", "stripe_customer_id": "cus_c",
             "paying_since": 111.0},
            {"id": "d", "username": "d", "subscription_status": "active", "stripe_customer_id": "cus_d"}]
    monkeypatch.setattr(user_store, "_load", lambda: rows)
    monkeypatch.setattr(user_store, "_save", lambda users: None)
    return user_store, {r["id"]: r for r in rows}


def test_the_day_an_account_starts_paying_is_written_when_it_happens(people_store):
    store, who = people_store
    t0 = time.time()
    store.update_subscription("a", "cus_a", "active")                 # never subscribed -> paying
    assert t0 <= who["a"]["paying_since"] <= time.time()
    store.update_subscription_by_customer("cus_b", "active")          # a trial reaching its first charge
    assert t0 <= who["b"]["paying_since"] <= time.time()
    # A card that was failing and went through is the SAME customer: the day
    # they first paid stays. And an account already paying is not restarted.
    store.update_subscription("c", "cus_c", "active")
    assert who["c"]["paying_since"] == 111.0
    store.update_subscription("d", "cus_d", "active")
    assert "paying_since" not in who["d"]


def test_leaving_keeps_the_date_and_coming_back_starts_a_new_one(people_store):
    store, who = people_store
    store.update_subscription("a", "cus_a", "active")
    first = who["a"]["paying_since"]
    store.update_subscription("a", "cus_a", "past_due")               # the card starts failing
    store.update_subscription("a", "cus_a", "inactive")               # Stripe gives up
    assert who["a"]["paying_since"] == first, "the date was lost when they stopped paying"
    who["a"]["paying_since"] = first - 5000                           # (a while ago)
    store.update_subscription("a", "cus_a", "active")                 # they subscribe again
    assert who["a"]["paying_since"] > first, "a returning subscriber kept their old start"
    # A status that is not `active` never writes one.
    for status in ("trialing", "past_due", "incomplete", "canceled"):
        store.update_subscription("d", "cus_d", "inactive")
        who["d"].pop("paying_since", None)
        store.update_subscription("d", "cus_d", status)
        assert "paying_since" not in who["d"], status


def test_stripes_date_only_fills_an_empty_one(people_store):
    store, who = people_store
    assert store.set_paying_since("d", 5000.0) is True and who["d"]["paying_since"] == 5000.0
    assert store.set_paying_since("d", 9000.0) is False and who["d"]["paying_since"] == 5000.0
    assert store.set_paying_since("c", 9000.0) is False and who["c"]["paying_since"] == 111.0
    for junk in (0, -4, None, "soon"):
        assert store.set_paying_since("a", junk) is False
    assert "paying_since" not in who["a"] and store.set_paying_since("nobody", 5.0) is False


def test_when_stripe_says_a_subscription_began_to_be_paid_for():
    from src.billing.stripe_billing import paying_since_of
    now = 2_000_000.0
    assert paying_since_of({"start_date": 1000, "created": 900}, now) == 1000.0
    assert paying_since_of({"created": 900}, now) == 900.0
    # A card-up-front trial: paid from the day the trial ended, not the day it began.
    assert paying_since_of({"start_date": 1000, "trial_end": 608_000}, now) == 608_000.0
    # A trial still running has not been paid for; the caller only stores an `active` one.
    assert paying_since_of({"start_date": 1000, "trial_end": now + 50}, now) == 1000.0

    class Sub:                                           # stripe-python's objects are not dicts
        start_date, trial_end, created = 4000, None, 3900
    assert paying_since_of(Sub(), now) == 4000.0
    assert paying_since_of({}, now) is None and paying_since_of({"start_date": "x"}, now) is None


def test_the_hourly_check_fills_in_subscribers_from_before_the_date_was_kept(monkeypatch):
    from src.auth import users as user_store
    from src.billing import stripe_billing
    from src.dashboard import api
    rows = [{"id": "old", "username": "old", "subscription_status": "active",
             "stripe_customer_id": "cus_old", "plan": "pro"},
            {"id": "trial", "username": "trial", "subscription_status": "trialing",
             "stripe_customer_id": "cus_trial", "plan": "pro"}]
    monkeypatch.setattr(user_store, "_load", lambda: rows)
    monkeypatch.setattr(user_store, "_save", lambda users: None)
    monkeypatch.setattr(user_store, "get_by_id", lambda uid: next((dict(r) for r in rows if r["id"] == uid), None))

    async def truth(cust):
        return {"status": "active" if cust == "cus_old" else "trialing", "plan": "pro", "raw": "x",
                "trial_end": 0, "subscription": "sub", "price_id": None, "monthly": None,
                "paying_since": 1_700_000_000.0}
    monkeypatch.setattr(stripe_billing, "authoritative_subscription", truth)
    for r in rows:
        assert asyncio.run(api.reconcile_one_user(dict(r)))["drift"] == []     # quiet: nothing the user sees
    assert rows[0]["paying_since"] == 1_700_000_000.0
    assert "paying_since" not in rows[1], "an account on trial was given a paying date"
    rows[0]["paying_since"] = 42.0
    asyncio.run(api.reconcile_one_user(dict(rows[0])))
    assert rows[0]["paying_since"] == 42.0, "Stripe's date replaced one written when it happened"


@pytest.fixture
def paying_people(client, monkeypatch):
    from src.auth import users as user_store
    now = time.time()

    def paying(uid, started, **kw):
        base = {"id": uid, "username": uid, "created_at": now - 60 * 86400, "subscription_status": "active",
                "stripe_customer_id": "cus_" + uid, "plan": "pro", "monthly_price": 25.0}
        if started is not None:
            base["paying_since"] = started
        base.update(kw)
        return base
    people = [
        dict(PEOPLE["boss"], created_at=now - 30, paying_since=now - 30),       # staff: never counted
        paying("p_now", now - 120, created_at=now - 3 * 86400),
        paying("p_hour", now - 3500, monthly_price=15.0),
        paying("p_old", now - 200 * 86400),
        paying("p_undated", None),                                              # from before the date was kept
        paying("gift", now - 60, plan_source="granted"),                        # comped: not paying
        paying("nocard", now - 60, stripe_customer_id=""),                      # no Stripe customer: not paying
        {"id": "trial", "username": "trial", "subscription_status": "trialing", "paying_since": now - 60,
         "stripe_customer_id": "cus_t", "created_at": now - 86400},
        {"id": "left", "username": "left", "subscription_status": "inactive", "paying_since": now - 60,
         "stripe_customer_id": "cus_l", "created_at": now - 86400},
        {"id": "free", "username": "free", "created_at": now - 100},
    ]
    monkeypatch.setattr(user_store, "get_all", lambda: [dict(p) for p in people])
    # `nova` stays a real, signed-in, non-admin account for the admin-only check
    # (a session whose account does not exist is sent to the sign-in page).
    monkeypatch.setattr(user_store, "get_by_id",
                        lambda uid: next((p for p in people if p["id"] == uid), None) or PEOPLE.get(uid))
    return client


def test_the_overview_counts_who_started_paying_in_each_window(paying_people):
    u = paying_people.login("boss").get("/admin/overview?tz=America/New_York").json()["users"]
    assert u["paying"] == 4, "four accounts are paying: p_now, p_hour, p_old, p_undated"
    assert u["paying_new"]["hour"] == 2, "p_now and p_hour; not staff, a gift, a trial or someone who left"
    assert set(u["paying_new"]) == {"hour", "today", "yesterday", "week", "last_week"}
    assert u["paying_undated"] == 1
    # However the day and the week fall, no window can hold more than are paying.
    assert all(0 <= n <= u["paying"] for n in u["paying_new"].values())
    assert u["paying_new"]["today"] + u["paying_new"]["yesterday"] >= 2
    # Joined is still its own count: p_now paid two minutes ago and joined three days ago.
    assert u["new_hour"] == 1, "only `free` was created in the last hour"


def test_the_list_behind_a_paying_row_is_those_people_newest_first(paying_people):
    r = paying_people.login("boss").get("/admin/new-users?window=hour&kind=paying&tz=America/New_York")
    d = r.json()
    assert r.status_code == 200 and d["kind"] == "paying" and d["label"] == "Started paying in the last hour"
    assert [x["name"] for x in d["rows"]] == ["p_now", "p_hour"] and d["count"] == 2
    assert d["monthly"] == 40.0, "what the two of them are charged a month"
    first = d["rows"][0]
    assert first["paying"] is True and first["plan_label"] == "Pro"
    assert first["paying_since"] > first["joined"], "the day they joined and the day they paid are both there"
    u = paying_people.login("boss").get("/admin/overview").json()["users"]
    assert d["count"] == u["paying_new"]["hour"], "the row says one number and the list under it shows another"
    # The Joined list is what it was, and says for each account whether it pays.
    j = paying_people.login("boss").get("/admin/new-users?window=hour").json()
    assert j["kind"] == "joined" and [x["name"] for x in j["rows"]] == ["free"] and j["rows"][0]["paying_since"] == 0
    assert paying_people.login("boss").get("/admin/new-users?window=hour&kind=nonsense").status_code == 400
    assert paying_people.login("nova").get("/admin/new-users?window=hour&kind=paying").status_code == 403


def test_started_paying_is_a_third_group_of_the_users_tile_and_each_row_lists_who():
    from src.dashboard import api
    h, js, css = api.ADMIN_HTML, _admin_js(), _admin_css()
    grp = js[js.index('<div class="ov-grp">Started paying</div>'):]
    for key, label in (("hour", "Last hour"), ("today", "Today"), ("yesterday", "Yesterday"),
                       ("week", "This week"), ("last_week", "Last week")):
        assert f"prow('{key}', '{label}', pn.{key}, 'paying')" in grp, key
    assert js.index('<div class="ov-grp">Joined</div>') < js.index('<div class="ov-grp">Started paying</div>')
    assert ".ov-wide{grid-column:1 / -1" in css, "the third group no longer runs the width of the tile"
    # A row knows which group it is in, so "Today" under Joined and "Today"
    # under Started paying open different lists and light up separately.
    assert "data-kind=\"' + (kind || 'joined') + '\"" in js and "let NEW_KIND = 'joined';" in h
    assert "(b.getAttribute('data-kind') || 'joined') === NEW_KIND" in h
    assert "pickNew(b.getAttribute('data-new'), b.getAttribute('data-kind') || 'joined')" in h
    assert "if(want !== NEW_WIN || kind !== NEW_KIND) return;" in h
    # The paying list shows when they started paying AND when they joined.
    assert "'<th>Started paying</th><th>Joined</th>'" in h and "esc(when(r.paying_since))" in h
    assert "Nobody has started paying in the last hour." in h and "Nobody has started paying yet today." in h
    # Subscribers with no date yet are said, not silently left out.
    assert "of the paying have no start date yet;" in js and "it is read from Stripe within the hour." in js
    assert "Started paying counts accounts that are paying now" in js
    assert "onclick=" not in h
