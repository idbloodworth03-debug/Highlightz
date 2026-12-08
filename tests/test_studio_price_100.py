"""Studio is $100 a year for good, $250 struck through, and everyone on $250 a
year is moved to $100 (owner, 2026-12-08: "I also updated the yearly one to
100$ now do the same thing and cross out the 250").

The same shape as tests/test_pro_price_15.py: nothing changes until the
script writes STUDIO_PRICE with the $100 price; the old price id still means
Studio; the script refuses before changing anything, finds a $100 price made
by hand rather than making a second, moves only live $250-a-year
subscriptions (never monthly ones, which would be charged today), and does
nothing the second time.
"""

from __future__ import annotations

import importlib.util
import pathlib

import pytest

from src.billing import plans

ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.fixture
def hundred(monkeypatch):
    from config.settings import settings
    monkeypatch.setitem(plans.PLAN_LIMITS["studio"], "price", 100)
    monkeypatch.setattr(settings, "studio_interval", "year")


def test_until_the_script_runs_studio_is_250():
    from config.settings import Settings
    assert Settings().studio_price == 250 and plans.PLAN_LIMITS["studio"]["price"] == 250
    assert plans.was_price("studio") is None


@pytest.mark.parametrize("value, expect", [(100, 100), (250, 250), (0, 250), (300, 250), ("x", 250)])
def test_the_setting_is_read_and_a_wrong_one_reads_as_250(monkeypatch, value, expect):
    from config.settings import settings
    monkeypatch.setattr(settings, "studio_price", value, raising=False)
    assert plans._set_price("studio") == expect


def test_at_100_250_is_struck(hundred):
    assert plans.price_text("studio") == "$100/year"
    assert plans.was_text("studio") == "$250/year" and plans.was_text("studio", "short") == "$250/yr"


def test_the_old_yearly_price_is_still_studio(monkeypatch):
    from src.billing import stripe_billing as sb
    monkeypatch.setattr(sb.settings, "stripe_price_id_studio", "price_100y")
    monkeypatch.setattr(sb.settings, "stripe_price_id_studio_old", "price_250y")
    assert sb.plan_for_price("price_250y") == "studio" and sb.plan_for_price("price_100y") == "studio"


def test_the_pricing_and_paywall_strike_250(hundred):
    from src.dashboard import api
    struck = '<s class="plan-was"><span class="vh">Was </span>$250</s><span class="vh">, now </span>$100'
    assert struck in api._pricing() and struck in api._paywall_plans()
    assert api._was_prices() == {"studio": "$250/year"}


def test_settings_strikes_studio_too():
    from src.dashboard.aurora_html import DASHBOARD_HTML
    assert DASHBOARD_HTML.count('<s className="was-price">{me.was_prices.studio}</s>') == 2


# ── the script ────────────────────────────────────────────────────────────────

def _load():
    spec = importlib.util.spec_from_file_location("studio_price_100", ROOT / "scripts" / "studio_price_100.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _price(pid, cents, interval="year", product="prod_S", active=True):
    return {"id": pid, "active": active, "type": "recurring", "unit_amount": cents, "currency": "usd",
            "recurring": {"interval": interval, "interval_count": 1}, "product": product}


def _sub(sid, price, status="active"):
    return {"id": sid, "status": status,
            "items": {"data": [{"id": f"si_{sid}", "price": {"id": price}}]}}


class FakeStripe:
    def __init__(self, subs=(), extra=()):
        self.by_id = {"price_250y": _price("price_250y", 25000),
                      "price_250m": _price("price_250m", 25000, "month", active=False),
                      "price_pro": _price("price_pro", 1500, "month", product="prod_P")}
        for p in extra:
            self.by_id[p["id"]] = p
        self.subs = list(subs)
        self.made, self.portal, self.moved = [], [], []
        self.config = {"id": "bpc_1", "features": {"subscription_update": {
            "enabled": True, "default_allowed_updates": ["price"],
            "products": [{"product": "prod_P", "prices": ["price_pro"]},
                         {"product": "prod_S", "prices": ["price_250y"]}]}}}
        outer = self

        class Prices:
            def retrieve(self, pid):
                if pid not in outer.by_id:
                    raise RuntimeError("No such price")
                return outer.by_id[pid]

            def list(self, params):
                return {"data": [p for p in outer.by_id.values() if p["product"] == params["product"]
                                 and (p["active"] or "active" not in params)]}

            def create(self, params):
                p = _price("price_100y", params["unit_amount"], params["recurring"]["interval"],
                           product=params["product"])
                outer.made.append(params)
                outer.by_id["price_100y"] = p
                return p

        class Subs:
            def list(self, params):
                on = [s for s in outer.subs
                      if any(i["price"]["id"] == params["price"] for i in s["items"]["data"])]
                return {"data": on, "has_more": False}

            def update(self, sid, params):
                outer.moved.append((sid, params))
                for s in outer.subs:
                    if s["id"] == sid:
                        for i, it in zip(s["items"]["data"], params["items"]):
                            i["price"] = {"id": it["price"]}

        class Configs:
            def list(self, params):
                return {"data": [outer.config]}

            def update(self, cid, params):
                outer.portal.append((cid, params))
                outer.config = {"id": cid, **params}

        class Portal:
            configurations = Configs()

        self.prices, self.subscriptions, self.billing_portal = Prices(), Subs(), Portal()


@pytest.fixture
def env(tmp_path):
    p = tmp_path / ".env"
    p.write_text("STRIPE_PRICE_ID_PRO=price_pro\nSTRIPE_PRICE_ID_STUDIO=price_250y\nSTUDIO_INTERVAL=year\n")
    return p


def _keys(path):
    return dict(line.split("=", 1) for line in path.read_text().splitlines() if "=" in line)


def test_it_makes_100_writes_env_and_moves_the_yearly_subscribers(env, capsys):
    fake = FakeStripe(subs=[_sub("a", "price_250y"), _sub("b", "price_250y", "canceled"),
                            _sub("m", "price_250m")])
    assert _load().main([], client=fake, env_path=env) == 0
    assert [(m["unit_amount"], m["recurring"]["interval"]) for m in fake.made] == [(10000, "year")]
    k = _keys(env)
    assert (k["STRIPE_PRICE_ID_STUDIO"], k["STRIPE_PRICE_ID_STUDIO_OLD"], k["STUDIO_PRICE"],
            k["STUDIO_INTERVAL"]) == ("price_100y", "price_250y", "100", "year")
    assert [sid for sid, _ in fake.moved] == ["a"], "only live yearly subscriptions move"
    assert fake.moved[0][1] == {"items": [{"id": "si_a", "price": "price_100y"}],
                                "proration_behavior": "none"}
    prods = fake.portal[0][1]["features"]["subscription_update"]["products"]
    assert prods == [{"product": "prod_P", "prices": ["price_pro"]},
                     {"product": "prod_S", "prices": ["price_100y"]}]
    assert "Moved     1 of 1" in capsys.readouterr().out


def test_a_100_price_made_by_hand_is_used_not_doubled(env):
    fake = FakeStripe(subs=[_sub("a", "price_250y")], extra=[_price("price_hand", 10000)])
    assert _load().main([], client=fake, env_path=env) == 0
    assert fake.made == [] and _keys(env)["STRIPE_PRICE_ID_STUDIO"] == "price_hand"
    assert fake.moved[0][1]["items"][0]["price"] == "price_hand"


def test_env_already_on_100_finds_the_250_people_are_on(tmp_path):
    """The owner may have pointed .env at the new price already: the $250-a-
    year price is found on the product, and its subscribers still move."""
    env = tmp_path / ".env"
    env.write_text("STRIPE_PRICE_ID_PRO=price_pro\nSTRIPE_PRICE_ID_STUDIO=price_hand\n")
    fake = FakeStripe(subs=[_sub("a", "price_250y")], extra=[_price("price_hand", 10000)])
    assert _load().main([], client=fake, env_path=env) == 0
    k = _keys(env)
    assert k["STRIPE_PRICE_ID_STUDIO_OLD"] == "price_250y" and k["STUDIO_PRICE"] == "100"
    assert [sid for sid, _ in fake.moved] == ["a"]


def test_studio_still_monthly_keeps_its_monthly_subscribers(tmp_path, capsys):
    env = tmp_path / ".env"
    env.write_text("STRIPE_PRICE_ID_PRO=price_pro\nSTRIPE_PRICE_ID_STUDIO=price_250m\n")
    fake = FakeStripe(subs=[_sub("m", "price_250m")])
    fake.by_id["price_250m"]["active"] = True
    del fake.by_id["price_250y"]
    assert _load().main([], client=fake, env_path=env) == 0
    k = _keys(env)
    assert (k["STRIPE_PRICE_ID_STUDIO"], k["STRIPE_PRICE_ID_STUDIO_MONTHLY"], k["STUDIO_INTERVAL"]) == \
        ("price_100y", "price_250m", "year")
    assert fake.moved == []
    assert "1 on Studio monthly keep it" in capsys.readouterr().out


def test_check_changes_nothing(env):
    fake = FakeStripe(subs=[_sub("a", "price_250y")])
    before = env.read_text()
    assert _load().main(["--check"], client=fake, env_path=env) == 0
    assert fake.made == [] and fake.moved == [] and fake.portal == [] and env.read_text() == before


def test_a_second_run_changes_nothing(env):
    fake = FakeStripe(subs=[_sub("a", "price_250y")])
    mod = _load()
    assert mod.main([], client=fake, env_path=env) == 0
    after = env.read_text()
    fake.moved.clear()
    fake.portal.clear()
    assert mod.main([], client=fake, env_path=env) == 0
    assert env.read_text() == after and fake.moved == [] and fake.portal == [] and len(fake.made) == 1


@pytest.mark.parametrize("env_text, says", [
    ("STRIPE_PRICE_ID_STUDIO=price_pro\nSTRIPE_PRICE_ID_PRO=price_pro\n", "is the Pro price"),
    ("STRIPE_PRICE_ID_STUDIO=price_nope\n", "Stripe has no price"),
    ("STRIPE_PRICE_ID_PRO=price_pro\n", "STRIPE_PRICE_ID_STUDIO is not set"),
])
def test_it_refuses_before_changing_anything(tmp_path, env_text, says):
    env = tmp_path / ".env"
    env.write_text(env_text)
    fake = FakeStripe(subs=[_sub("a", "price_250y")])
    with pytest.raises(SystemExit) as e:
        _load().main([], client=fake, env_path=env)
    assert says in str(e.value) and "NOTHING WAS CHANGED" in str(e.value)
    assert env.read_text() == env_text and fake.made == [] and fake.moved == []


def test_a_price_that_is_not_studios_is_refused(env):
    fake = FakeStripe()
    fake.by_id["price_250y"] = _price("price_250y", 9900)
    with pytest.raises(SystemExit) as e:
        _load().main([], client=fake, env_path=env)
    assert "not one of Studio's prices" in str(e.value) and "NOTHING WAS CHANGED" in str(e.value)
