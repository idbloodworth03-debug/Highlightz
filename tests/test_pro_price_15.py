"""Pro is $15 a month for good, with the old $25 struck through, and everyone
on $25 is moved to $15 (owner, 2026-12-08: "make the permanant price for pro
15$ and lets also put a slash through the old 25$ price next to it and
grandfather our other users into it").

Held here: until scripts/pro_price_15.py writes PRO_PRICE the site says (and
Stripe bills) $25, so the words and the charge never disagree; with it, every
page reads $15 and the pricing, paywall and Settings strike $25 beside it; the
old price id still means Pro; and the script refuses before it changes
anything, moves only live subscriptions on $25, charges and refunds nothing
today, and does nothing the second time.
"""

from __future__ import annotations

import importlib.util
import pathlib

import pytest

from src.billing import plans

ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.fixture
def fifteen(monkeypatch):
    monkeypatch.setitem(plans.PLAN_LIMITS["pro"], "price", 15)


# ── the price ─────────────────────────────────────────────────────────────────

def test_until_the_script_runs_pro_is_25_and_nothing_is_struck():
    from config.settings import Settings
    assert Settings().pro_price == 25
    assert plans.PLAN_LIMITS["pro"]["price"] == 25
    assert plans.was_price("pro") is None and plans.was_text("pro") == ""


@pytest.mark.parametrize("value, expect", [(15, 15), (25, 25), (0, 25), (30, 25), ("x", 25)])
def test_the_setting_is_read_and_a_wrong_one_reads_as_the_old_price(monkeypatch, value, expect):
    monkeypatch.setattr(plans, "PRO_LIST_PRICE", 25)
    from config.settings import settings
    monkeypatch.setattr(settings, "pro_price", value, raising=False)
    assert plans._pro_price() == expect


def test_at_15_the_old_price_is_struck(fifteen):
    assert plans.price_text("pro") == "$15/month"
    assert plans.was_price("pro") == 25
    assert plans.was_text("pro") == "$25/month"
    assert plans.was_text("pro", "short") == "$25/mo"
    assert plans.was_price("studio") is None


def test_the_old_price_id_is_still_pro(monkeypatch):
    from src.billing import stripe_billing as sb
    monkeypatch.setattr(sb.settings, "stripe_price_id_pro", "price_15")
    monkeypatch.setattr(sb.settings, "stripe_price_id_pro_old", "price_25")
    assert sb.plan_for_price("price_25") == "pro" and sb.plan_for_price("price_15") == "pro"
    monkeypatch.setattr(sb.settings, "stripe_price_id_pro_old", "")
    assert sb.plan_for_price("") is None


# ── the pages ─────────────────────────────────────────────────────────────────

STRUCK = '<s class="plan-was"><span class="vh">Was </span>$25</s><span class="vh">, now </span>$15'


def test_the_pricing_strikes_25_beside_15(fifteen):
    from src.dashboard import api
    html = api._pricing()
    assert STRUCK in html and html.count("plan-was") == 1


def test_the_paywall_strikes_25_beside_15(fifteen):
    from src.dashboard import api
    html = api._paywall_plans()
    assert STRUCK in html and html.count("plan-was") == 1


def test_at_25_no_page_strikes_anything():
    from src.dashboard import api
    assert "plan-was" not in api._pricing() and "plan-was" not in api._paywall_plans()
    assert api._was_prices() == {}


def test_settings_gets_the_old_price(fifteen):
    from src.dashboard import api
    from src.dashboard.aurora_html import DASHBOARD_HTML
    assert api._was_prices() == {"pro": "$25/month"}
    assert '<s className="was-price">{me.was_prices.pro}</s>' in DASHBOARD_HTML
    src = (ROOT / "src/dashboard/api.py").read_text()
    assert '"was_prices":          _was_prices(),' in src


def test_the_holiday_sale_halves_15(fifteen, monkeypatch):
    from datetime import datetime, timezone
    from src.dashboard import holiday_sale as hs
    monkeypatch.setattr(hs.settings, "holiday_sale_code", "CLIPPER")
    monkeypatch.setattr(hs.settings, "holiday_sale_percent", 50)
    monkeypatch.setattr(hs.settings, "holiday_sale_last_day", "2027-01-01")
    monkeypatch.setattr(hs.settings, "holiday_sale_plans", "pro")
    sale = hs.current(now=datetime(2026, 12, 10, tzinfo=timezone.utc))
    (pro,) = sale["plans"]
    assert pro["price"] == "$15" and pro["sale"] == "$7.50"


# ── the script ────────────────────────────────────────────────────────────────

def _load():
    spec = importlib.util.spec_from_file_location("pro_price_15", ROOT / "scripts" / "pro_price_15.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _price(pid, cents, product="prod_P", active=True):
    return {"id": pid, "active": active, "type": "recurring", "unit_amount": cents, "currency": "usd",
            "recurring": {"interval": "month", "interval_count": 1}, "product": product}


def _sub(sid, price, status="active"):
    return {"id": sid, "status": status,
            "items": {"data": [{"id": f"si_{sid}", "price": {"id": price}}]}}


class FakeStripe:
    def __init__(self, subs=(), page=100, list_fails=False):
        self.by_id = {"price_25": _price("price_25", 2500),
                      "price_studio": _price("price_studio", 25000, product="prod_S")}
        self.subs = list(subs)
        self.made, self.portal, self.moved = [], [], []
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
                p = _price("price_15", params["unit_amount"], product=params["product"])
                outer.made.append(params)
                outer.by_id["price_15"] = p
                return p

        class Subs:
            def list(self, params):
                if list_fails:
                    raise RuntimeError("Stripe is down")
                on = [s for s in outer.subs
                      if any(i["price"]["id"] == params["price"] for i in s["items"]["data"])]
                start = 0
                if params.get("starting_after"):
                    start = [s["id"] for s in on].index(params["starting_after"]) + 1
                chunk = on[start:start + page]
                return {"data": chunk, "has_more": start + page < len(on)}

            def update(self, sid, params):
                outer.moved.append((sid, params))
                for s in outer.subs:
                    if s["id"] == sid:
                        for i, it in zip(s["items"]["data"], params["items"]):
                            i["price"] = {"id": it["price"]}

        self.config = {"id": "bpc_1", "features": {"subscription_update": {
            "enabled": True, "default_allowed_updates": ["price"],
            "products": [{"product": "prod_P", "prices": ["price_25"]},
                         {"product": "prod_S", "prices": ["price_studio"]}]}}}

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
    p.write_text("STRIPE_SECRET_KEY=sk_test\nSTRIPE_PRICE_ID_PRO=price_25\n"
                 "STRIPE_PRICE_ID_STUDIO=price_studio\n")
    return p


def _keys(path):
    return dict(line.split("=", 1) for line in path.read_text().splitlines() if "=" in line)


def test_it_makes_15_writes_env_and_moves_the_live_25_subscribers(env, capsys):
    fake = FakeStripe(subs=[_sub("a", "price_25"), _sub("b", "price_25", "trialing"),
                            _sub("c", "price_25", "canceled"), _sub("d", "price_studio")])
    assert _load().main([], client=fake, env_path=env) == 0
    assert [m["unit_amount"] for m in fake.made] == [1500]
    k = _keys(env)
    assert (k["STRIPE_PRICE_ID_PRO"], k["STRIPE_PRICE_ID_PRO_OLD"], k["PRO_PRICE"]) == \
        ("price_15", "price_25", "15")
    assert [sid for sid, _ in fake.moved] == ["a", "b"], "only live subscriptions on $25"
    for _sid, params in fake.moved:
        assert params["proration_behavior"] == "none"
        assert params["items"][0]["price"] == "price_15"
    (cid, params), = fake.portal
    prods = params["features"]["subscription_update"]["products"]
    assert prods == [{"product": "prod_P", "prices": ["price_15"]},
                     {"product": "prod_S", "prices": ["price_studio"]}]
    assert "Moved     2 of 2" in capsys.readouterr().out


def test_check_changes_nothing(env, capsys):
    fake = FakeStripe(subs=[_sub("a", "price_25")])
    before = env.read_text()
    assert _load().main(["--check"], client=fake, env_path=env) == 0
    assert fake.made == [] and fake.moved == [] and fake.portal == []
    assert env.read_text() == before
    out = capsys.readouterr().out
    assert "would make" in out and "1 live subscription" in out


def test_a_second_run_changes_nothing(env):
    fake = FakeStripe(subs=[_sub("a", "price_25")])
    mod = _load()
    assert mod.main([], client=fake, env_path=env) == 0
    after = env.read_text()
    fake.moved.clear()
    fake.portal.clear()
    assert mod.main([], client=fake, env_path=env) == 0
    assert env.read_text() == after and fake.moved == [] and fake.portal == []
    assert len(fake.made) == 1


def test_it_finds_an_existing_15_price_rather_than_making_another(env):
    fake = FakeStripe()
    fake.by_id["price_x15"] = _price("price_x15", 1500)
    assert _load().main([], client=fake, env_path=env) == 0
    assert fake.made == [] and _keys(env)["STRIPE_PRICE_ID_PRO"] == "price_x15"


def test_every_page_of_subscribers_is_moved(env):
    fake = FakeStripe(subs=[_sub(f"s{i}", "price_25") for i in range(5)], page=2)
    assert _load().main([], client=fake, env_path=env) == 0
    assert len(fake.moved) == 5


@pytest.mark.parametrize("setup, says", [
    (lambda f, e: f.by_id.__setitem__("price_25", _price("price_25", 3000)), "not Pro's $25"),
    (lambda f, e: e.write_text("STRIPE_PRICE_ID_STUDIO=price_studio\n"), "STRIPE_PRICE_ID_PRO is not set"),
    (lambda f, e: e.write_text("STRIPE_PRICE_ID_PRO=price_nope\n"), "Stripe has no price"),
])
def test_it_refuses_before_changing_anything(env, setup, says):
    fake = FakeStripe(subs=[_sub("a", "price_25")])
    setup(fake, env)
    before = env.read_text()
    with pytest.raises(SystemExit) as e:
        _load().main([], client=fake, env_path=env)
    assert says in str(e.value) and "NOTHING WAS CHANGED" in str(e.value)
    assert env.read_text() == before and fake.made == [] and fake.moved == []


def test_a_failed_subscriber_list_changes_nothing(env):
    fake = FakeStripe(list_fails=True)
    before = env.read_text()
    with pytest.raises(SystemExit) as e:
        _load().main([], client=fake, env_path=env)
    assert "NOTHING WAS CHANGED" in str(e.value)
    assert fake.made == [] and env.read_text() == before


def test_one_failed_move_is_reported_and_the_rest_go(env, capsys):
    fake = FakeStripe(subs=[_sub("a", "price_25"), _sub("b", "price_25")])
    real = fake.subscriptions.update

    def flaky(sid, params):
        if sid == "a":
            raise RuntimeError("card declined")
        real(sid, params)
    fake.subscriptions.update = flaky
    assert _load().main([], client=fake, env_path=env) == 1
    assert [sid for sid, _ in fake.moved] == ["b"]
    assert "FAILED    a" in capsys.readouterr().out
