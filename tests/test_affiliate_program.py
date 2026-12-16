"""The affiliate programme, self-serve (owner, 2026-12-16: "Build affiliate page").

What these defend:
  1. anyone signed in can claim ONE code, but never a built-in referrer's key
     or a code that already has signups attributed to it;
  2. the commission estimate: COMMISSION_PCT of each payment, monthly plans
     once a month up to COMMISSION_MONTHS, Studio once, unpaid accounts out;
  3. the payout email is validated and kept on the affiliate's own record;
  4. /r/<code> works for a signed-out stranger with any affiliate's code;
  5. /affiliates is public, quotes the terms from one place, and sends a
     signed-out visitor through sign-in to the portal.
"""

import base64
import json as _j
import time

import pytest

from src.auth import affiliates as A

DAY = 86400.0


@pytest.fixture
def people(monkeypatch):
    from src.auth import users as user_store
    ppl = {
        "aff":   {"id": "aff", "username": "Clipper_Kid", "subscription_status": "none"},
        "other": {"id": "other", "username": "other", "subscription_status": "none", "affiliate_code": "taken1"},
        "old":   {"id": "old", "username": "old", "subscription_status": "none", "ref": "histcode"},
    }
    monkeypatch.setattr(user_store, "get_by_id", lambda uid: ppl.get(uid))
    monkeypatch.setattr(user_store, "get_all", lambda: list(ppl.values()))

    def _code(uid, code):
        if code:
            ppl[uid]["affiliate_code"] = code
        else:
            ppl[uid].pop("affiliate_code", None)
        return True

    def _pay(uid, email):
        if email:
            ppl[uid]["affiliate_payout_email"] = email
        else:
            ppl[uid].pop("affiliate_payout_email", None)
        return True
    monkeypatch.setattr(user_store, "set_affiliate_code", _code)
    monkeypatch.setattr(user_store, "set_affiliate_payout", _pay)
    return ppl


def test_claiming_a_code(people):
    ok, _ = A.claim("aff", "Clipper_Kid")
    assert ok and people["aff"]["affiliate_code"] == "clipper_kid"
    ok, msg = A.claim("aff", "another")
    assert not ok and "already" in msg


@pytest.mark.parametrize("code", ["taken1", "histcode", "affiliates", "x", "bad code!"])
def test_codes_that_cannot_be_claimed(people, code):
    ok, _ = A.claim("aff", code)
    assert not ok and "affiliate_code" not in people["aff"]


def test_a_built_in_referrer_key_cannot_be_claimed(people, monkeypatch):
    from src.auth import referrals
    monkeypatch.setitem(referrals.REFERRERS, "tommyx", "Tommy")
    ok, _ = A.claim("aff", "tommyx")
    assert not ok


def test_the_suggestion_is_their_name_made_legal(people):
    assert A.suggest_code("Clipper_Kid") == "clipper_kid"
    assert A.suggest_code("other") == "other"
    people["x"] = {"id": "x", "affiliate_code": "other"}
    assert A.suggest_code("other") == "", "a held code is not suggested"


def test_payout_email_is_checked(people):
    assert A.set_payout("aff", "me@paypal.com")[0]
    assert people["aff"]["affiliate_payout_email"] == "me@paypal.com"
    assert not A.set_payout("aff", "not an email")[0]
    assert A.set_payout("aff", "")[0] and "affiliate_payout_email" not in people["aff"]


def test_the_commission_estimate():
    from src.billing.plans import PLAN_LIMITS
    now = 1_000_000_000.0
    pro, studio = PLAN_LIMITS["pro"]["price"], PLAN_LIMITS["studio"]["price"]
    cut = A.COMMISSION_PCT / 100
    users = [
        {"id": "a", "ref": "c", "plan": "pro", "subscription_status": "active", "paying_since": now - 70 * DAY},   # 3rd month
        {"id": "b", "ref": "c", "plan": "pro", "subscription_status": "active", "paying_since": now - 900 * DAY},  # past 12 months
        {"id": "d", "ref": "c", "plan": "studio", "subscription_status": "active", "paying_since": now - 5 * DAY},
        {"id": "e", "ref": "c", "subscription_status": "none"},                                                      # free
        {"id": "f", "ref": "zz", "plan": "pro", "subscription_status": "active", "paying_since": now},               # someone else's
    ]
    c = A.commission_for("c", users=users, now=now)
    assert c["paying"] == 3
    expect_total = pro * cut * 3 + pro * cut * A.COMMISSION_MONTHS + studio * cut
    assert c["estimated_total"] == round(expect_total, 2)
    assert c["estimated_month"] == round(pro * cut + studio * cut, 2), "past its first year earns nothing this month"


@pytest.fixture
def client(people, monkeypatch):
    from fastapi.testclient import TestClient
    from src.dashboard import api
    c = TestClient(api.app)

    def login(uid):
        from itsdangerous import TimestampSigner
        c.cookies.clear()
        signer = TimestampSigner(api.settings.dashboard_secret_key)
        data = base64.b64encode(_j.dumps({"auth": True, "user_id": uid, "username": people[uid]["username"],
                                          "subscription_status": "none"}).encode())
        c.cookies.set("session", signer.sign(data).decode())
        return c
    c.login = login
    return c


def test_the_portal_claims_and_saves_a_payout(client, people):
    c = client.login("aff")
    st = c.get("/portal/stats").json()
    assert st["code"] is None and st["suggest"] == "clipper_kid"
    assert st["terms"]["pct"] == A.COMMISSION_PCT and st["terms"]["months"] == A.COMMISSION_MONTHS
    assert c.post("/portal/claim", json={"code": "clipper_kid"}).status_code == 200
    st = c.get("/portal/stats").json()
    assert st["code"] == "clipper_kid" and st["stats"]["link"] == "https://highlightz.app/r/clipper_kid"
    assert "commission" in st
    assert c.post("/portal/payout", json={"email": "nope"}).status_code == 400
    assert c.post("/portal/payout", json={"email": "kid@example.com"}).status_code == 200
    assert c.get("/portal/stats").json()["payout_email"] == "kid@example.com"
    assert c.post("/portal/claim", json={"code": "second"}).status_code == 400


def test_payout_needs_a_code_first(client):
    assert client.login("aff").post("/portal/payout", json={"email": "a@b.com"}).status_code == 400


def test_a_short_link_works_signed_out_for_any_affiliate(client, people):
    client.cookies.clear()
    r = client.get("/r/taken1", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "/"
    assert client.get("/r/nobody-has-this", follow_redirects=False).status_code == 404


def test_the_public_page():
    from src.dashboard.affiliates_html import render
    out = render(signed_in=False)
    assert f"{A.COMMISSION_PCT}%" in out and f"{A.COMMISSION_MONTHS} months" in out
    assert 'href="/login?next=affiliate"' in out
    assert 'href="/portal"' in render(signed_in=True)
    from src.dashboard import api
    assert api._after_sign_in("affiliate") == "/portal"


def test_the_page_is_public_and_in_every_footer(client):
    client.cookies.clear()
    assert client.get("/affiliates", follow_redirects=False).status_code == 200
    from src.dashboard import api
    assert '<a href="/affiliates">Affiliates</a>' in api.render_landing()
    assert '<a href="/affiliates">Affiliates</a>' in client.get("/compare").text


def test_the_page_is_in_every_top_bar(client):
    """Owner, 2026-12-16: "add it to the top menu bar"."""
    client.cookies.clear()
    from src.dashboard import api
    tab = '<a href="/affiliates" class="nav-link">Affiliates</a>'
    assert tab in api.render_landing()
    for path in ("/compare", "/tutorial", "/blog", "/tos"):
        assert tab in client.get(path).text, path
    assert '<a href="/affiliates" class="nav-link on" aria-current="page">Affiliates</a>' in client.get("/affiliates").text


# ── The admin Affiliates tab (owner, 2026-12-16: "remove the referrals section
# in the admin portal and redo to specifically monitor affiliates and just call
# it affiliates. Put everything we need in there") ─────────────────────────────

def test_owed_is_earned_less_what_was_paid():
    u = {"affiliate_payouts": [{"amount": 10}, {"amount": 5.5}]}
    assert A.paid_total(u) == 15.5
    assert A.owed(u, 40) == 24.5
    assert A.owed(u, 10) == 0, "never negative when Stripe and the estimate disagree"
    assert A.paid_total(None) == 0 and A.owed({}, 12.345) == 12.35


def test_one_accounts_commission_matches_the_total():
    from src.billing.plans import PLAN_LIMITS
    now = 1_000_000_000.0
    cut = PLAN_LIMITS["pro"]["price"] * A.COMMISSION_PCT / 100
    u = {"id": "a", "ref": "c", "plan": "pro", "subscription_status": "active", "paying_since": now - 70 * DAY}
    earned, month = A.account_commission(u, now)
    assert round(earned, 2) == round(cut * 3, 2) and round(month, 2) == round(cut, 2)
    assert A.account_commission({"subscription_status": "none"}, now) == (0.0, 0.0)
    assert A.commission_for("c", users=[u], now=now)["estimated_total"] == round(earned, 2)


def test_becoming_an_affiliate_is_dated_and_payouts_are_kept(tmp_path, monkeypatch):
    from src.auth import users as user_store
    store = [{"id": "u1", "username": "u1"}]
    monkeypatch.setattr(user_store, "_load", lambda: store)
    monkeypatch.setattr(user_store, "_save", lambda users: None)
    assert user_store.set_affiliate_code("u1", "abc")
    since = store[0]["affiliate_since"]
    assert since > 0
    user_store.set_affiliate_code("u1", "abd")
    assert store[0]["affiliate_since"] == since, "changing the code keeps the date"
    got = user_store.add_affiliate_payout("u1", 25.004, "pp-123")
    assert got and got[-1]["amount"] == 25.0 and got[-1]["note"] == "pp-123"
    assert user_store.add_affiliate_payout("nobody", 5) is None
    user_store.set_affiliate_code("u1", None)
    assert "affiliate_since" not in store[0]


@pytest.fixture
def admin_client(client, people, monkeypatch):
    from src.auth import users as user_store
    from src.billing.plans import PLAN_LIMITS
    now = time.time()
    people["boss"] = {"id": "boss", "username": "boss", "is_admin": True, "subscription_status": "none"}
    people["aff"].update(affiliate_code="kid", affiliate_payout_email="kid@example.com", affiliate_since=now - 90 * DAY)
    people["p1"] = {"id": "p1", "username": "payer", "ref": "kid", "plan": "pro", "subscription_status": "active",
                    "paying_since": now - 100 * DAY, "created_at": now - 120 * DAY, "twitch_id": "t1"}
    people["f1"] = {"id": "f1", "username": "freebie", "ref": "kid", "subscription_status": "none",
                    "created_at": now - 3 * DAY}

    def _payout(uid, amount, note=""):
        if uid not in people:
            return None
        people[uid].setdefault("affiliate_payouts", []).append({"at": time.time(), "amount": round(amount, 2), "note": note})
        return people[uid]["affiliate_payouts"]
    monkeypatch.setattr(user_store, "add_affiliate_payout", _payout)
    client.cut = PLAN_LIMITS["pro"]["price"] * A.COMMISSION_PCT / 100
    return client


def test_the_admin_tab_shows_who_to_pay_and_records_a_payout(admin_client, people):
    c = admin_client.login("boss")
    d = c.get("/admin/affiliates").json()
    row = next(r for r in d["rows"] if r["code"] == "kid")
    assert row["signups"] == 2 and row["paying"] == 1 and row["payout_email"] == "kid@example.com"
    assert row["owed"] == row["est_total"] == round(admin_client.cut * 4, 2)
    assert d["summary"]["ready"] == 1 and d["terms"]["payout_min"] == A.PAYOUT_MIN
    assert c.post("/admin/affiliates/aff/payout", json={"amount": 0}).status_code == 422
    assert c.post("/admin/affiliates/f1/payout", json={"amount": 5}).status_code == 404, "not an affiliate"
    assert c.post("/admin/affiliates/aff/payout", json={"amount": 10, "note": "pp-1"}).status_code == 200
    d = c.get("/admin/affiliates").json()
    row = next(r for r in d["rows"] if r["code"] == "kid")
    assert row["paid_total"] == 10 and row["owed"] == round(admin_client.cut * 4 - 10, 2)
    assert d["payouts"][0]["code"] == "kid" and d["payouts"][0]["note"] == "pp-1"
    # And the affiliate sees the same in their portal.
    com = admin_client.login("aff").get("/portal/stats").json()["commission"]
    assert com["paid"] == 10 and com["owed"] == row["owed"]


def test_the_admin_sees_the_accounts_an_affiliate_brought_in(admin_client):
    c = admin_client.login("boss")
    acc = c.get("/admin/affiliates/aff/accounts").json()
    assert acc["code"] == "kid" and [a["username"] for a in acc["accounts"]] == ["freebie", "payer"]
    payer = acc["accounts"][1]
    assert payer["paying"] and payer["connected"] and payer["earned"] == round(admin_client.cut * 4, 2)
    assert c.get("/admin/affiliates/f1/accounts").status_code == 404


def test_only_the_admin_reads_or_records_affiliate_money(admin_client):
    c = admin_client.login("aff")
    assert c.get("/admin/affiliates").status_code in (401, 403)
    assert c.get("/admin/affiliates/aff/accounts").status_code in (401, 403)
    assert c.post("/admin/affiliates/aff/payout", json={"amount": 5}).status_code in (401, 403)
