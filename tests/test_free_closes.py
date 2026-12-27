"""Free closes; Basic is sold in its place; the accounts that had Free keep it
for two weeks.

Owner, 2026-12-21: "the free tier will be going away after christmas and the
price will be going back to the old 25$ and the old studio price. Free will
now 5$ a month and the hours things will go away". Asked on 2026-12-26 what
happens to the people already on Free: "give the people using it 2 weeks to
keep it free after that they have to pay".

Held here:
  * until scripts/free_to_basic.py writes FREE_CLOSED_AT, nothing changes;
  * from that moment a new account has no free plan, and an account that
    already existed keeps Free, as it was, for 14 days and not a day more;
  * a paying account is never touched by any of it;
  * when the two weeks end the channels are HELD (paused, kept), told once,
    and nothing but a plan brings them back; picking a plan does, at once;
  * Basic is Free's numbers, paid: sold, switchable, recognised by the
    webhook, and it watches while you are away;
  * the script writes the date once and never moves it.
"""

from __future__ import annotations

import asyncio
import importlib.util
import pathlib
import time

import pytest

from src.billing import plans
from src.dashboard import api

ROOT = pathlib.Path(__file__).resolve().parent.parent
DAY = 86400
CLOSED = 1_798_300_000.0          # 2026-12-26
NOW = CLOSED + 3 * DAY            # three days into the two weeks


@pytest.fixture
def clock(monkeypatch):
    """A clock the tests move. plans reads time.time()."""
    t = {"now": NOW}
    monkeypatch.setattr(plans.time, "time", lambda: t["now"])
    return t


@pytest.fixture
def closed(monkeypatch, clock):
    from config.settings import settings
    monkeypatch.setattr(settings, "free_closed_at", CLOSED)
    monkeypatch.setattr(settings, "free_grace_days", 14)
    monkeypatch.setattr(settings, "stripe_price_id_basic", "price_basic")
    return clock


OLD = {"id": "old", "subscription_status": "none", "created_at": CLOSED - 30 * DAY}
NEW = {"id": "new", "subscription_status": "none", "created_at": CLOSED + 60}
UNDATED = {"id": "undated", "subscription_status": "none"}


# ── before the switch: nothing changes ───────────────────────────────────────

def test_until_the_switch_free_is_the_floor_for_everybody():
    assert not plans.free_closed() and plans.free_ends_at() == 0
    for user in (OLD, NEW, UNDATED, {"id": "x", "subscription_status": "canceled", "plan": "pro"}):
        assert plans.get_plan(user) == "free"
    assert plans.sellable() == ("pro", "studio")
    assert plans.next_plan("locked") == "pro" and plans.next_plan("free") == "pro"
    assert plans.free_state(OLD) is None


def test_the_default_is_open_and_fourteen_days():
    from config.settings import Settings
    assert Settings().free_closed_at == 0 and Settings().free_grace_days == 14
    assert Settings().stripe_price_id_basic == ""


# ── the two weeks ────────────────────────────────────────────────────────────

def test_an_account_that_existed_keeps_free_for_fourteen_days(closed):
    assert plans.get_plan(OLD) == "free" and plans.limits_for(OLD)["max_streams"] == 1
    assert plans.get_plan(UNDATED) == "free", "a record with no sign-up date is an old account"
    closed["now"] = CLOSED + 14 * DAY - 1
    assert plans.get_plan(OLD) == "free", "the last second of the two weeks"
    closed["now"] = CLOSED + 14 * DAY
    assert plans.get_plan(OLD) == "locked" and plans.limits_for(OLD)["max_streams"] == 0
    assert plans.get_plan(UNDATED) == "locked"


def test_an_account_made_after_the_close_never_has_free(closed):
    assert plans.get_plan(NEW) == "locked"
    assert plans.limits_for(NEW)["max_streams"] == 0 and plans.limits_for(NEW)["max_pending"] == 0
    assert not plans.had_free(NEW) and plans.had_free(OLD)


@pytest.mark.parametrize("user, plan", [
    ({"subscription_status": "active", "plan": "pro"}, "pro"),
    ({"subscription_status": "active", "plan": "studio"}, "studio"),
    ({"subscription_status": "active", "plan": "starter"}, "starter"),
    ({"subscription_status": "active", "plan": "basic"}, "basic"),
    ({"subscription_status": "active"}, "pro"),                       # the $15-era subscriber
    ({"subscription_status": "trialing", "trial_ends_at": CLOSED + 500 * DAY}, "pro"),
    ({"is_admin": True, "subscription_status": "none"}, "pro"),
    ({"is_labeler": True, "subscription_status": "none"}, "pro"),
])
def test_nobody_on_a_plan_is_touched_by_the_close(closed, user, plan):
    closed["now"] = CLOSED + 400 * DAY
    assert plans.get_plan({**user, "created_at": CLOSED - DAY}) == plan
    assert plans.get_plan({**user, "created_at": CLOSED + DAY}) == plan


def test_everything_that_used_to_land_on_free_lands_on_the_floor(closed):
    closed["now"] = CLOSED + 15 * DAY
    for status in ("none", "canceled", "inactive", "expired", "past_due", "incomplete", "unpaid", "nonsense"):
        assert plans.get_plan({**OLD, "subscription_status": status, "plan": "pro"}) == \
            ("pro" if status == "incomplete" else "locked"), status
    # A first payment still confirming keeps the tier it already holds; with
    # none stored it is nothing yet.
    assert plans.get_plan({**OLD, "subscription_status": "incomplete"}) == "locked"
    # Inside the two weeks a failing card is on Free, as it always was.
    closed["now"] = NOW
    assert plans.get_plan({**OLD, "subscription_status": "past_due", "plan": "pro"}) == "free"


def test_what_the_dashboard_is_told(closed):
    s = plans.free_state(OLD)
    assert s["ends_at"] == CLOSED + 14 * DAY and s["days_left"] == 11
    assert s["entry"] == {"plan": "basic", "label": "Basic", "price": "$5/month",
                          "price_words": "$5 a month", "vod_scans": 5}
    assert plans.free_state(NEW) == {"never": True, "entry": s["entry"]}
    closed["now"] = CLOSED + 14 * DAY + 5
    assert plans.free_state(OLD) == {"ended_at": CLOSED + 14 * DAY, "entry": s["entry"]}
    assert plans.free_state({"subscription_status": "active", "plan": "basic"}) is None
    assert plans.free_state(None) is None


# ── Basic ────────────────────────────────────────────────────────────────────

def test_basic_is_frees_numbers_paid_for():
    b, f = plans.PLAN_LIMITS["basic"], plans.PLAN_LIMITS["free"]
    for k in ("max_streams", "max_pending", "max_suggested", "max_library_week", "vod", "uploads",
              "highlight_priority", "priority", "ahead", "keep_files"):
        assert b[k] == f[k], k
    assert b["price"] == 5 and b["label"] == "Basic" and plans.price_text("basic") == "$5/month"
    assert b["meters_watching"] is False, "the hours go away"
    assert b["pauses_when_idle"] is False, "a paid plan watches while you are away"
    assert "basic" in plans.PAID_PLANS and plans.is_paid({"subscription_status": "active", "plan": "basic"})
    assert plans.billed_monthly({"plan": "basic"}) == 5.0


def test_basic_is_sold_from_the_moment_free_closes(closed):
    assert plans.sellable() == ("basic", "pro", "studio")
    assert plans.next_plan("locked") == "basic" and plans.next_plan("basic") == "pro"
    assert plans.next_plan("free") == "pro", "an account still on Free is offered what it lacks"
    assert api._from_price() == "$5/month" and api._floor_label() == "Basic"


def test_stripe_knows_basic(closed):
    from src.billing import stripe_billing as sb
    assert sb.price_id_for("basic") == "price_basic" and sb.plan_for_price("price_basic") == "basic"


def test_checkout_sells_basic_only_once_free_has_closed(monkeypatch):
    from fastapi.testclient import TestClient
    from config.settings import settings
    monkeypatch.setattr(settings, "stripe_secret_key", "sk_test")
    monkeypatch.setattr(settings, "stripe_price_id_basic", "price_basic")
    c = TestClient(api.app)
    r = c.get("/billing/checkout?plan=basic", follow_redirects=False)
    assert r.status_code in (302, 307) and r.headers["location"] == "/billing/paywall", \
        "Basic was sold while Free was still open"
    monkeypatch.setattr(settings, "free_closed_at", CLOSED)
    r = c.get("/billing/checkout?plan=basic", follow_redirects=False)
    assert r.headers["location"] == "/login", "signed out: sign in first, then the checkout"
    monkeypatch.setattr(settings, "stripe_price_id_basic", "")
    r = c.get("/billing/checkout?plan=basic", follow_redirects=False)
    assert r.headers["location"] == "/billing/paywall?unavailable=basic"


def test_the_plans_page_leads_with_basic_once_closed(closed):
    cards = api._paywall_plans()
    assert cards.index("plan=basic") < cards.index("plan=pro") < cards.index("plan=studio")
    assert "Choose Basic" in cards and "$5<span>/mo</span>" in cards and 'class="plan-row three"' in cards
    assert "1 monitored stream<" in cards and "1 monitored streams" not in cards
    assert "Ahead of Basic accounts" in cards and "Ahead of Free" not in cards


def test_the_plans_page_before_the_close_is_as_it_was():
    cards = api._paywall_plans()
    assert "plan=basic" not in cards and 'class="plan-row"' in cards and "Ahead of Free accounts" in cards


def test_the_plans_page_speaks_to_whoever_is_reading(closed):
    inside = api._paywall_copy("new", OLD)
    assert inside["headline"] == "Free ends on January 9"
    assert "Basic watches 1 channel with a queue of 20 clips and 5 VOD scans a month for $5 a month" in inside["subline"]
    never = api._paywall_copy("new", NEW)
    assert never["headline"] == "Pick a plan to start clipping"
    closed["now"] = CLOSED + 15 * DAY
    over = api._paywall_copy("new", OLD)
    assert over["headline"] == "Pick a plan to carry on" and "two weeks on Free are over" in over["subline"]
    assert "paused, not removed" in over["subline"]
    for copy in (inside, never, over, api._paywall_copy("returning", OLD), api._paywall_copy("trial_ended", NEW)):
        assert "on the free plan" not in copy["subline"].lower(), "told they have a plan they do not have"


def test_the_landing_pricing_shows_basic_pro_studio_once_closed(closed):
    html = api._pricing()
    assert html.index(">Basic<") < html.index(">Pro<") < html.index(">Studio<")
    assert ">Free<" not in html and "Start free" not in html and "Get Basic" in html
    assert "Plans start at $5 a month." in html and "Ahead of Basic when busy" in html


def test_the_landing_pricing_before_the_close_is_as_it_was():
    html = api._pricing()
    assert ">Free<" in html and "Start free" in html and ">Basic<" not in html


# ── the channels, when the two weeks end ─────────────────────────────────────

class _Stop(Exception):
    pass


@pytest.fixture
def scene(tmp_path, monkeypatch, closed):
    users, started, stopped, sent, notes = {}, [], [], [], []

    async def _new(channel, platform, preset, uid=""):
        started.append(channel)

    async def _rm(channel, uid=""):
        stopped.append(channel)

    async def _bcast(msg, user_id=None):
        sent.append((msg.get("event"), user_id, msg))

    from src.auth import users as user_store
    monkeypatch.setattr(user_store, "get_by_id", lambda uid: users.get(uid))
    monkeypatch.setattr(user_store, "add_notices", lambda n: notes.append(dict(n)) or len(n))
    monkeypatch.setattr(api, "_streams", {})
    monkeypatch.setattr(api, "_paused_users", set())
    monkeypatch.setattr(api, "_user_last_active", {})
    monkeypatch.setattr(api, "_save_streams", lambda: None)
    monkeypatch.setattr(api, "_ACTIVITY_FILE", tmp_path / "activity.json")
    monkeypatch.setattr(api, "_publish_new_stream", _new)
    monkeypatch.setattr(api, "_publish_remove_stream", _rm)
    monkeypatch.setattr(api, "broadcast", _bcast)
    api._live_slots.clear()

    def person(uid, status="none", plan=None, channels=1, created=CLOSED - 30 * DAY, **extra):
        users[uid] = {"id": uid, "username": uid, "subscription_status": status, "created_at": created,
                      **({"plan": plan} if plan else {}), **extra}
        api._user_last_active[uid] = time.time() - 60
        for i in range(channels):
            key = f"{uid}:ch{i}"
            api._streams[key] = {"channel": f"ch{i}", "platform": "kick", "preset": "default",
                                 "status": "live", "user_id": uid, "added_at": 100.0 + i}
            api._live_slots.add(key)

    def chans(uid):
        return {r["channel"]: (r["status"], r.get("hold")) for k, r in sorted(api._streams.items())
                if k.startswith(uid + ":")}

    def tick():
        calls = {"n": 0}

        async def fake_sleep(_s):
            calls["n"] += 1
            if calls["n"] > 1:
                raise _Stop()
        monkeypatch.setattr(api.asyncio, "sleep", fake_sleep)
        with pytest.raises(_Stop):
            asyncio.run(api.idle_stream_reaper())

    return type("Scene", (), {"person": staticmethod(person), "chans": staticmethod(chans),
                              "tick": staticmethod(tick), "users": users, "started": started,
                              "stopped": stopped, "sent": sent, "notes": notes, "clock": closed})


HELD = ("paused", "plan")


def test_inside_the_two_weeks_the_channel_keeps_running(scene):
    scene.person("u1")
    scene.tick()
    assert scene.chans("u1") == {"ch0": ("live", None)}
    assert scene.notes == [] and not [e for e, _u, _m in scene.sent if e == "subscription_expired"]


def test_when_the_two_weeks_end_the_channel_is_held_and_the_account_is_told_once(scene):
    scene.person("u1")
    scene.clock["now"] = CLOSED + 14 * DAY + 60
    scene.tick()
    assert scene.chans("u1") == {"ch0": HELD}, "the channel was deleted, or left running"
    assert scene.stopped == ["ch0"] and api._live_slots == set()
    (note,) = scene.notes
    assert note["u1"]["title"] == "Your Free plan has ended" and "paused, not removed" in note["u1"]["body"]
    told = [m for e, _u, m in scene.sent if e == "subscription_expired"]
    assert len(told) == 1 and "two weeks on the Free plan are over" in told[0]["message"]
    assert "Basic is $5 a month" in told[0]["message"]
    assert all(u == "u1" for _e, u, _m in scene.sent), "an event went to somebody else"
    # The next pass says nothing more.
    scene.sent.clear()
    scene.tick()
    assert scene.notes == [note] and not [e for e, _u, _m in scene.sent if e == "subscription_expired"]


def test_a_visit_does_not_bring_a_held_channel_back(scene):
    scene.person("u1")
    scene.clock["now"] = CLOSED + 15 * DAY
    asyncio.run(api._enforce_stream_limit("u1"))
    api._paused_users.add("u1")
    assert asyncio.run(api._resume_user_streams("u1")) == 0
    assert asyncio.run(api._settle_billing_hold("u1")) == 0
    assert scene.chans("u1") == {"ch0": HELD} and scene.started == []


def test_picking_a_plan_brings_the_channel_straight_back(scene):
    scene.person("u1")
    scene.clock["now"] = CLOSED + 15 * DAY
    asyncio.run(api._enforce_stream_limit("u1"))
    scene.users["u1"].update(subscription_status="active", plan="basic")
    assert asyncio.run(api._settle_billing_hold("u1")) == 1
    assert scene.chans("u1") == {"ch0": ("starting", None)} and scene.started == ["ch0"]


def test_a_plan_smaller_than_what_was_held_keeps_the_oldest_and_drops_the_rest(scene):
    """A lapsed Pro: ten channels held with no plan, then it picks Basic."""
    scene.person("u1", status="canceled", plan="pro", channels=3)
    scene.clock["now"] = CLOSED + 15 * DAY
    assert asyncio.run(api._enforce_stream_limit("u1")) == 3
    assert set(scene.chans("u1").values()) == {HELD}
    scene.users["u1"].update(subscription_status="active", plan="basic")
    asyncio.run(api._settle_billing_hold("u1"))
    assert scene.chans("u1") == {"ch0": ("starting", None)}, "Basic watches one: the first one added"


def test_a_subscription_that_ends_with_no_free_under_it_holds_too(scene):
    scene.person("u1", status="canceled", plan="basic", created=CLOSED + DAY)
    assert asyncio.run(api._enforce_stream_limit("u1")) == 1
    assert scene.chans("u1") == {"ch0": HELD}


def test_a_failing_card_is_still_held_as_a_failing_card(scene):
    scene.person("u1", status="past_due", plan="pro", channels=2, created=CLOSED + DAY)
    asyncio.run(api._enforce_stream_limit("u1"))
    assert scene.chans("u1") == {"ch0": ("paused", "billing"), "ch1": ("paused", "billing")}
    assert "plan and channels are paused" in api._lapse_message("locked", "past_due")
    assert "Free plan" not in api._lapse_message("locked", "past_due")


def test_a_deleted_account_still_loses_its_channels(scene):
    scene.person("u1")
    del scene.users["u1"]
    asyncio.run(api._enforce_stream_limit("u1"))
    assert scene.chans("u1") == {}


def test_a_new_account_cannot_add_a_channel_and_is_told_what_to_do(closed, monkeypatch):
    from fastapi import HTTPException
    from src.auth import users as user_store
    monkeypatch.setattr(user_store, "get_by_id", lambda uid: dict(NEW))
    monkeypatch.setattr(api, "_streams", {})
    src = (ROOT / "src/dashboard/api.py").read_text()
    assert 'detail=f"Pick a plan to watch a channel. {PLAN_LIMITS[nxt][\'label\']} "' in src
    assert plans.next_plan(plans.get_plan(NEW)) == "basic"
    # And keeping a clip with no plan names the plan, not a week that rolls over.
    assert api._entry_offer() == "Basic is $5 a month"
    assert "Pick a plan to keep clips" in src
    del HTTPException


def test_the_account_endpoint_carries_the_state(closed, monkeypatch):
    from src.auth import users as user_store
    monkeypatch.setattr(user_store, "get_by_id", lambda uid: dict(OLD))
    assert api._free_state_for_me(dict(OLD))["ends_at"] == CLOSED + 14 * DAY
    src = (ROOT / "src/dashboard/api.py").read_text()
    assert '"free":                _free_state_for_me(user),' in src


def test_the_dashboard_says_so_on_every_screen_and_rereads_at_the_end():
    from src.dashboard.aurora_html import DASHBOARD_HTML as js
    assert "<FreeEndBar free={me.free}/>" in js
    assert "'The Free plan ends on ' + day" in js and "'Your Free plan has ended.'" in js
    assert "'Pick a plan to start clipping.'" in js
    assert "setTimeout(refetchAll, Math.max(1000, ms))" in js, "the tab would not notice the two weeks ending"
    assert "s.hold==='plan' ? 'paused · pick a plan'" in js and "active.hold==='plan' ? 'paused · pick a plan'" in js
    assert "Pick a plan to keep watching" in js


# ── the script ───────────────────────────────────────────────────────────────

def _load():
    spec = importlib.util.spec_from_file_location("free_to_basic", ROOT / "scripts" / "free_to_basic.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _price(pid, cents, product, interval="month", active=True):
    return {"id": pid, "active": active, "type": "recurring", "unit_amount": cents, "currency": "usd",
            "recurring": {"interval": interval, "interval_count": 1}, "product": product}


class FakeStripe:
    def __init__(self):
        self.prices_by_id = {"price_25": _price("price_25", 2500, "prod_P"),
                             "price_s250": _price("price_s250", 25000, "prod_S", "year")}
        self.products_by_id = {"prod_P": {"id": "prod_P", "name": "Highlightz Pro", "active": True},
                               "prod_S": {"id": "prod_S", "name": "Highlightz Clipping Tool", "active": True}}
        self.made, self.portal = [], []
        outer = self

        class Prices:
            def retrieve(self, pid):
                if pid not in outer.prices_by_id:
                    raise RuntimeError("No such price")
                return outer.prices_by_id[pid]

            def list(self, params):
                return {"data": [p for p in outer.prices_by_id.values()
                                 if p["product"] == params["product"] and p["active"]], "has_more": False}

            def create(self, params):
                pid = "price_basic_new"
                outer.made.append(("price", params))
                outer.prices_by_id[pid] = _price(pid, params["unit_amount"], params["product"],
                                                 params["recurring"]["interval"])
                return outer.prices_by_id[pid]

        class Products:
            def list(self, params):
                return {"data": [p for p in outer.products_by_id.values() if p["active"]], "has_more": False}

            def create(self, params):
                outer.made.append(("product", params))
                outer.products_by_id["prod_B"] = {"id": "prod_B", "name": params["name"], "active": True}
                return outer.products_by_id["prod_B"]

        self.config = {"id": "bpc_1", "features": {"subscription_update": {
            "enabled": True, "default_allowed_updates": ["price"],
            "products": [{"product": "prod_P", "prices": ["price_25"]},
                         {"product": "prod_S", "prices": ["price_s250"]}]}}}

        class Configs:
            def list(self, params):
                return {"data": [outer.config]}

            def update(self, cid, params):
                outer.portal.append((cid, params))
                outer.config = {"id": cid, **params}

        class Portal:
            configurations = Configs()

        self.prices, self.products, self.billing_portal = Prices(), Products(), Portal()


BEFORE = ("STRIPE_SECRET_KEY=sk_test\nSTRIPE_PRICE_ID_PRO=price_25\nSTRIPE_PRICE_ID_STUDIO=price_s250\n"
          "FREE_WATCH_HOURS_WEEK=5\n# kept\nOTHER=1\n")


@pytest.fixture
def env(tmp_path):
    p = tmp_path / ".env"
    p.write_text(BEFORE)
    return p


def _keys(path):
    return dict(line.split("=", 1) for line in path.read_text().splitlines() if "=" in line)


def test_the_script_makes_basic_closes_free_and_turns_the_hours_off(env, capsys):
    fake = FakeStripe()
    assert _load().main([], client=fake, env_path=env, now=CLOSED) == 0
    assert [kind for kind, _ in fake.made] == ["product", "price"]
    assert fake.made[0][1]["name"] == "Highlightz Basic"
    assert fake.made[1][1]["unit_amount"] == 500 and fake.made[1][1]["recurring"]["interval"] == "month"
    k = _keys(env)
    assert k["STRIPE_PRICE_ID_BASIC"] == "price_basic_new" and k["FREE_CLOSED_AT"] == str(int(CLOSED))
    assert k["FREE_WATCH_HOURS_WEEK"] == "0" and k["OTHER"] == "1" and "# kept" in env.read_text()
    (cid, params), = fake.portal
    assert params["features"]["subscription_update"]["products"] == [
        {"product": "prod_B", "prices": ["price_basic_new"]},
        {"product": "prod_P", "prices": ["price_25"]}, {"product": "prod_S", "prices": ["price_s250"]}]
    out = capsys.readouterr().out
    assert "accounts that already exist keep Free until January 9, 2027" in out
    assert "now offers Basic, Pro and Studio" in out
    assert len(list(env.parent.glob(".env.bak-*"))) == 1


def test_check_changes_nothing(env, capsys):
    fake = FakeStripe()
    assert _load().main(["--check"], client=fake, env_path=env, now=CLOSED) == 0
    assert env.read_text() == BEFORE and fake.made == [] and fake.portal == []
    assert "would make the product and a $5-a-month USD price" in capsys.readouterr().out


def test_a_second_run_never_moves_the_date(env, capsys):
    fake = FakeStripe()
    mod = _load()
    assert mod.main([], client=fake, env_path=env, now=CLOSED) == 0
    after = env.read_text()
    fake.portal.clear()
    made = len(fake.made)
    capsys.readouterr()
    assert mod.main([], client=fake, env_path=env, now=CLOSED + 5 * DAY) == 0
    assert env.read_text() == after, "the two weeks were moved by running it again"
    assert len(fake.made) == made and fake.portal == []
    out = capsys.readouterr().out
    assert "already closed on December 26, 2026" in out and ".env      already right" in out


def test_a_basic_that_already_exists_in_stripe_is_used_not_made_again(env):
    fake = FakeStripe()
    fake.products_by_id["prod_B"] = {"id": "prod_B", "name": "highlightz basic", "active": True}
    fake.prices_by_id["price_b5"] = _price("price_b5", 500, "prod_B")
    assert _load().main([], client=fake, env_path=env, now=CLOSED) == 0
    assert fake.made == [] and _keys(env)["STRIPE_PRICE_ID_BASIC"] == "price_b5"


@pytest.mark.parametrize("break_it, says", [
    (lambda f, e: e.write_text(BEFORE.replace("STRIPE_PRICE_ID_STUDIO=price_s250\n", "")),
     "STRIPE_PRICE_ID_STUDIO is not set"),
    (lambda f, e: f.prices_by_id.pop("price_25"), "Stripe has no price price_25"),
    (lambda f, e: e.write_text(BEFORE + "STRIPE_PRICE_ID_BASIC=price_25\n"), "not Basic's $5 monthly price"),
    (lambda f, e: e.write_text(BEFORE + "FREE_CLOSED_AT=soon\n"), "FREE_CLOSED_AT in .env is not a number"),
    (lambda f, e: (f.products_by_id.update(prod_B={"id": "prod_B", "name": "Highlightz Basic", "active": True},
                                           prod_B2={"id": "prod_B2", "name": "Highlightz Basic", "active": True})),
     'More than one active Stripe product is called "Highlightz Basic"'),
    (lambda f, e: (f.products_by_id.update(prod_B={"id": "prod_B", "name": "Highlightz Basic", "active": True}),
                   f.prices_by_id.update(a=_price("a", 500, "prod_B"), b=_price("b", 500, "prod_B"))),
     "More than one active $5-a-month price"),
])
def test_the_script_refuses_before_changing_anything(env, break_it, says):
    fake = FakeStripe()
    break_it(fake, env)
    before = env.read_text()
    with pytest.raises(SystemExit) as stop:
        _load().main([], client=fake, env_path=env, now=CLOSED)
    assert says in str(stop.value) and "NOTHING WAS CHANGED" in str(stop.value)
    assert env.read_text() == before and fake.made == [] and fake.portal == []


def test_with_the_hours_at_zero_nobody_is_metered(monkeypatch):
    from config.settings import settings
    from src.billing import watch_hours
    monkeypatch.setattr(settings, "free_watch_hours_week", 0)
    assert watch_hours.allowance_s() == 0
    assert not watch_hours.metered({"id": "u", "subscription_status": "none", "created_at": time.time()})
