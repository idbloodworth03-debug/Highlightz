"""Pro back to $25 a month and Studio back to $250 a year, for new subscribers
only (owner, 2026-12-21: "the price will be going back to the old 25$ and the
old studio price"; the site named December 26, and on 2026-12-26 the notice
had come down with nothing switched).

The promise on the page was that a plan bought before the rise keeps its
price ("Yes, they keep it"). So scripts/prices_back_up.py must never touch a
subscription: it swaps which price is SOLD and keeps the lowered one mapped
to its plan. Held here: it refuses before changing anything; both plans are
checked before either is changed; one .env write; a second run changes
nothing; and afterwards the site says $25 and $250 with nothing struck and
nothing advertised as lowered, while a subscriber on $15 or $100 is still on
their plan.
"""

from __future__ import annotations

import importlib.util
import pathlib

import pytest

from src.billing import plans

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _load():
    spec = importlib.util.spec_from_file_location("prices_back_up", ROOT / "scripts" / "prices_back_up.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _price(pid, cents, product="prod_P", interval="month", active=True):
    return {"id": pid, "active": active, "type": "recurring", "unit_amount": cents, "currency": "usd",
            "recurring": {"interval": interval, "interval_count": 1}, "product": product}


def _sub(sid, price, status="active"):
    return {"id": sid, "status": status,
            "items": {"data": [{"id": f"si_{sid}", "price": {"id": price}}]}}


class FakeStripe:
    """The account as scripts/pro_price_15.py and studio_price_100.py left it:
    Pro sold at $15 with $25 kept, Studio at $100 a year with $250 kept."""

    def __init__(self, subs=()):
        self.by_id = {"price_15": _price("price_15", 1500), "price_25": _price("price_25", 2500),
                      "price_s100": _price("price_s100", 10000, "prod_S", "year"),
                      "price_s250": _price("price_s250", 25000, "prod_S", "year")}
        self.subs = list(subs)
        self.made, self.portal, self.touched, self.switched_on = [], [], [], []
        outer = self

        class Prices:
            def retrieve(self, pid):
                if pid not in outer.by_id:
                    raise RuntimeError("No such price")
                return outer.by_id[pid]

            def list(self, params):
                return {"data": [p for p in outer.by_id.values()
                                 if p["product"] == params["product"] and p["active"]]}

            def create(self, params):
                pid = f"price_made_{len(outer.made)}"
                p = _price(pid, params["unit_amount"], params["product"], params["recurring"]["interval"])
                outer.made.append(params)
                outer.by_id[pid] = p
                return p

            def update(self, pid, params):
                outer.switched_on.append(pid)
                outer.by_id[pid] = {**outer.by_id[pid], **params}

        class Subs:
            def list(self, params):
                on = [s for s in outer.subs
                      if any(i["price"]["id"] == params["price"] for i in s["items"]["data"])]
                return {"data": on, "has_more": False}

            def update(self, sid, params):
                outer.touched.append(sid)

        self.config = {"id": "bpc_1", "features": {"subscription_update": {
            "enabled": True, "default_allowed_updates": ["price"],
            "products": [{"product": "prod_P", "prices": ["price_15"]},
                         {"product": "prod_S", "prices": ["price_s100"]}]}}}

        class Configs:
            def list(self, params):
                return {"data": [outer.config]}

            def update(self, cid, params):
                outer.portal.append((cid, params))
                outer.config = {"id": cid, **params}

        class Portal:
            configurations = Configs()

        self.prices, self.subscriptions, self.billing_portal = Prices(), Subs(), Portal()


LOWERED = ("STRIPE_SECRET_KEY=sk_test\n# prices\nSTRIPE_PRICE_ID_PRO=price_15\nSTRIPE_PRICE_ID_PRO_OLD=price_25\n"
           "PRO_PRICE=15\nSTRIPE_PRICE_ID_STUDIO=price_s100\nSTRIPE_PRICE_ID_STUDIO_OLD=price_s250\n"
           "STUDIO_PRICE=100\nSTUDIO_INTERVAL=year\nOTHER=kept\n")


@pytest.fixture
def env(tmp_path):
    p = tmp_path / ".env"
    p.write_text(LOWERED)
    return p


def _keys(path):
    return dict(line.split("=", 1) for line in path.read_text().splitlines() if "=" in line)


# ── the script ────────────────────────────────────────────────────────────────

def test_it_swaps_what_is_sold_and_touches_no_subscription(env, capsys):
    fake = FakeStripe(subs=[_sub("a", "price_15"), _sub("b", "price_15", "past_due"),
                            _sub("c", "price_15", "canceled"), _sub("d", "price_s100")])
    assert _load().main([], client=fake, env_path=env) == 0
    k = _keys(env)
    assert (k["STRIPE_PRICE_ID_PRO"], k["STRIPE_PRICE_ID_PRO_OLD"], k["PRO_PRICE"]) == ("price_25", "price_15", "25")
    assert (k["STRIPE_PRICE_ID_STUDIO"], k["STRIPE_PRICE_ID_STUDIO_OLD"], k["STUDIO_PRICE"]) == \
        ("price_s250", "price_s100", "250")
    assert k["STUDIO_INTERVAL"] == "year" and k["OTHER"] == "kept" and k["STRIPE_SECRET_KEY"] == "sk_test"
    assert "# prices" in env.read_text(), "a comment in .env was lost"
    assert fake.touched == [], "a subscription was changed: the promise was that they keep their price"
    assert fake.made == [] and fake.switched_on == []
    (cid, params), = fake.portal
    assert params["features"]["subscription_update"]["products"] == [
        {"product": "prod_P", "prices": ["price_25"]}, {"product": "prod_S", "prices": ["price_s250"]}]
    out = capsys.readouterr().out
    assert "2 live subscriptions on $15 a month: kept at that price, not touched" in out
    assert "1 live subscription on $100 a year: kept at that price, not touched" in out
    assert len(list(env.parent.glob(".env.bak-*"))) == 1, "no backup beside .env"


def test_check_changes_nothing(env, capsys):
    fake = FakeStripe(subs=[_sub("a", "price_15")])
    assert _load().main(["--check"], client=fake, env_path=env) == 0
    assert env.read_text() == LOWERED and fake.portal == [] and fake.made == [] and fake.touched == []
    out = capsys.readouterr().out
    assert "would set STRIPE_PRICE_ID_PRO=price_25" in out and "Checked only; nothing was changed." in out


def test_a_second_run_changes_nothing(env, capsys):
    fake = FakeStripe()
    mod = _load()
    assert mod.main([], client=fake, env_path=env) == 0
    after = env.read_text()
    fake.portal.clear()
    capsys.readouterr()
    assert mod.main([], client=fake, env_path=env) == 0
    assert env.read_text() == after and fake.portal == [] and fake.made == [] and fake.touched == []
    out = capsys.readouterr().out
    assert "Pro       already $25 a month" in out and "Studio    already $250 a year" in out
    assert ".env      already right" in out


def test_an_old_price_that_env_forgot_is_found_on_the_product(env):
    env.write_text(LOWERED.replace("STRIPE_PRICE_ID_PRO_OLD=price_25\n", ""))
    fake = FakeStripe()
    assert _load().main([], client=fake, env_path=env) == 0
    assert _keys(env)["STRIPE_PRICE_ID_PRO"] == "price_25" and fake.made == []


def test_an_old_price_that_does_not_exist_is_made(env):
    env.write_text(LOWERED.replace("STRIPE_PRICE_ID_STUDIO_OLD=price_s250\n", ""))
    fake = FakeStripe()
    del fake.by_id["price_s250"]
    assert _load().main([], client=fake, env_path=env) == 0
    (made,) = fake.made
    assert made["unit_amount"] == 25000 and made["recurring"]["interval"] == "year" and made["product"] == "prod_S"
    assert _keys(env)["STRIPE_PRICE_ID_STUDIO"] == "price_made_0"


def test_an_archived_old_price_is_switched_back_on(env, capsys):
    fake = FakeStripe()
    fake.by_id["price_25"]["active"] = False
    assert _load().main([], client=fake, env_path=env) == 0
    assert fake.switched_on == ["price_25"] and fake.made == []
    assert "switched back on" in capsys.readouterr().out


def test_studio_stays_billed_as_often_as_it_is_now(env):
    """Studio sold monthly (it never went yearly): back to $250 a MONTH."""
    env.write_text(LOWERED.replace("STUDIO_INTERVAL=year\n", ""))
    fake = FakeStripe()
    fake.by_id["price_s100"] = _price("price_s100", 10000, "prod_S", "month")
    fake.by_id["price_s250"] = _price("price_s250", 25000, "prod_S", "month")
    assert _load().main([], client=fake, env_path=env) == 0
    assert _keys(env)["STRIPE_PRICE_ID_STUDIO"] == "price_s250"


@pytest.mark.parametrize("break_it, says", [
    (lambda f, e: e.write_text(LOWERED.replace("STRIPE_PRICE_ID_STUDIO=price_s100\n", "")),
     "STRIPE_PRICE_ID_STUDIO is not set"),
    (lambda f, e: f.by_id.pop("price_s100"), "Stripe has no price price_s100"),
    (lambda f, e: f.by_id.update(price_s100=_price("price_s100", 9900, "prod_S", "year")),
     "neither Studio's $100 nor its $250 price"),
    (lambda f, e: f.by_id.update(price_15=_price("price_15", 1500, "prod_P", "year")), "Pro is monthly"),
    (lambda f, e: f.by_id.update(price_25b=_price("price_25b", 2500), price_25=_price("price_25", 2500, "prod_X")),
     None),      # the remembered $25 is on another product: the product's own is used
    (lambda f, e: f.by_id.update(price_s100=_price("price_s100", 10000, "prod_P", "year"),
                                 price_s250=_price("price_s250", 25000, "prod_P", "year")),
     "prices of the same product"),
])
def test_it_refuses_before_changing_anything(env, break_it, says):
    fake = FakeStripe()
    break_it(fake, env)
    before = env.read_text()
    mod = _load()
    if says is None:
        assert mod.main([], client=fake, env_path=env) == 0
        assert _keys(env)["STRIPE_PRICE_ID_PRO"] == "price_25b"
        return
    with pytest.raises(SystemExit) as stop:
        mod.main([], client=fake, env_path=env)
    assert says in str(stop.value) and "NOTHING WAS CHANGED" in str(stop.value)
    assert env.read_text() == before and fake.portal == [] and fake.made == [] and fake.touched == []


def test_a_refusal_on_studio_has_not_already_changed_pro(env):
    fake = FakeStripe()
    fake.by_id["price_s100"] = _price("price_s100", 5000, "prod_S", "year")
    with pytest.raises(SystemExit):
        _load().main([], client=fake, env_path=env)
    assert _keys(env)["STRIPE_PRICE_ID_PRO"] == "price_15" and _keys(env)["PRO_PRICE"] == "15"


def test_two_old_prices_on_the_product_is_a_refusal_not_a_guess(env):
    env.write_text(LOWERED.replace("STRIPE_PRICE_ID_PRO_OLD=price_25\n", ""))
    fake = FakeStripe()
    fake.by_id["price_25b"] = _price("price_25b", 2500)
    with pytest.raises(SystemExit) as stop:
        _load().main([], client=fake, env_path=env)
    assert "More than one active $25-a-month price" in str(stop.value)


# ── what the site says afterwards ─────────────────────────────────────────────

@pytest.fixture
def back_up(monkeypatch):
    """The app after the script and a restart."""
    from src.billing import stripe_billing as sb
    monkeypatch.setitem(plans.PLAN_LIMITS["pro"], "price", 25)
    monkeypatch.setitem(plans.PLAN_LIMITS["studio"], "price", 250)
    monkeypatch.setattr(sb.settings, "stripe_price_id_pro", "price_25")
    monkeypatch.setattr(sb.settings, "stripe_price_id_pro_old", "price_15")
    monkeypatch.setattr(sb.settings, "stripe_price_id_studio", "price_s250")
    monkeypatch.setattr(sb.settings, "stripe_price_id_studio_old", "price_s100")
    monkeypatch.setattr(sb.settings, "studio_interval", "year")
    return sb


def test_a_subscriber_on_the_lowered_price_is_still_on_their_plan(back_up):
    sb = back_up
    assert sb.plan_for_price("price_15") == "pro" and sb.plan_for_price("price_25") == "pro"
    assert sb.plan_for_price("price_s100") == "studio" and sb.plan_for_price("price_s250") == "studio"
    # What a new checkout sells.
    assert sb.price_id_for("pro") == "price_25" and sb.price_id_for("studio") == "price_s250"
    # And what they pay is what Stripe charges them, not the list price.
    assert plans.billed_monthly({"plan": "pro", "monthly_price": 15.0}) == 15.0
    assert plans.get_plan({"subscription_status": "active", "plan": "pro", "monthly_price": 15.0}) == "pro"


def test_nothing_is_struck_or_advertised_as_lowered(back_up):
    from src.dashboard import api, price_news
    assert plans.price_text("pro") == "$25/month" and plans.price_text("studio") == "$250/year"
    assert plans.was_price("pro") is None and plans.was_price("studio") is None
    assert api._was_prices() == {}
    assert "plan-was" not in api._pricing() and "plan-was" not in api._paywall_plans()
    assert price_news.current() is None, "the site would still advertise new lower prices"
    assert price_news.rise(price_news.current()) is None
