"""The new prices are advertised where the discount code was (owner,
2026-12-08: "stop advertising the discount code and instead advertise the new
pricing").

Held here: the code is off by default and appears nowhere on the page, the
plans page or the app; while a plan sells for less, the landing page, the
plans page and the app's upgrade lines say so with the old price struck, and
the code stays off even if somebody sets it; with no lower price nothing is
advertised at all.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from src.billing import plans
from src.dashboard import api, holiday_sale, price_news


@pytest.fixture
def lower(monkeypatch):
    from config.settings import settings
    monkeypatch.setitem(plans.PLAN_LIMITS["pro"], "price", 15)
    monkeypatch.setitem(plans.PLAN_LIMITS["studio"], "price", 100)
    monkeypatch.setattr(settings, "studio_interval", "year")


# The holiday look runs to HOLIDAY_SALE_LAST_DAY (2027-01-01 by default).
XMAS = datetime(2026, 12, 10, tzinfo=timezone.utc)
AFTER = datetime(2027, 1, 5, tzinfo=timezone.utc)


def _landing(now=AFTER):
    return holiday_sale.apply(api.LANDING_HTML, now=now)


def test_the_code_is_off_by_default():
    from config.settings import Settings
    assert Settings().holiday_sale_code == ""
    page = _landing()
    assert "CLIPPER" not in page
    assert 'class="hz-ribbon' not in page and "<!--SALE_" not in page


def test_no_promo_code_line_is_left():
    from src.dashboard.aurora_html import DASHBOARD_HTML
    assert "Have a promo code" not in DASHBOARD_HTML
    assert "promo codes get 50% off" not in DASHBOARD_HTML
    for kind in ("new", "returning", "trial_ended"):
        assert "promo code" not in api._paywall_copy(kind)["note"]


def test_with_nothing_lower_nothing_is_advertised():
    assert price_news.current() is None
    assert all(v == "" for v in price_news.pieces(None).values())


def test_the_new_prices_are_on_the_landing_page(lower):
    page = _landing(AFTER)
    assert 'class="hz-ribbon pn-ribbon"' in page and 'id="new-prices"' in page
    assert "<s><span class=\"pn-sr\">was </span>$25/mo</s>" in page          # the bar
    assert "<s><span class=\"pn-sr\">was </span>$250/year</s>" in page       # the card
    assert "Did the prices change?" in page
    assert "Pro is now $15 a month (it was $25 a month) and Studio is now $100 a year " \
           "(it was $250 a year)" in page
    assert "<!--SALE_" not in page and page.count("<section") == api.LANDING_HTML.count("<section")


def test_the_code_stays_off_while_the_new_prices_show(lower, monkeypatch):
    monkeypatch.setattr(api.settings, "holiday_sale_code", "CLIPPER")
    for now in (XMAS, AFTER):
        assert "CLIPPER" not in _landing(now)
        assert "CLIPPER" not in "".join(holiday_sale.paywall_pieces(None, now=now).values())
        assert "code" not in (holiday_sale.for_app({"subscription_status": "none"}, now=now) or {})
    assert "New lower prices:" in holiday_sale.paywall_pieces(None, now=AFTER)["<!--SALE_PAYWALL-->"]


# ── the Christmas look, with the prices where the code was ──────────────────

@pytest.fixture
def no_rise(monkeypatch):
    """The holiday look with no price rise coming (PRICE_RISE_DAY empty);
    the rise itself is held in tests/test_price_rise.py."""
    from config.settings import settings
    monkeypatch.setattr(settings, "price_rise_day", "")


def test_over_the_holidays_the_christmas_look_says_the_new_prices(lower, no_rise):
    page = _landing(XMAS)
    for piece in ('class="hz-ribbon hz-only"', 'class="hz-lights"', 'class="hz-tag hz-only"',
                  'class="hz-deal hz-only" id="holiday"', "Happy holidays", 'class="hz-bow"',
                  "Holiday price drop", "New lower prices.", "Did the prices change?"):
        assert piece in page, piece
    assert "<s><span class=\"pn-sr\">was </span>$25/mo</s>" in page
    assert 'class="hz-clock"' not in page, "the prices do not count down"
    assert "for good" not in page, "they go back up (owner, 2026-12-21)"
    assert "data-hz-copy=\"" not in page and "CLIPPER" not in page
    assert 'class="hz-ribbon pn-ribbon"' not in page and "<!--SALE_" not in page
    assert page.count("<section") == api.LANDING_HTML.count("<section")


def test_after_the_holidays_the_plain_look_takes_over(lower):
    page = _landing(AFTER)
    assert 'class="hz-ribbon pn-ribbon"' in page and "Happy holidays" not in page
    assert 'class="hz-lights"' not in page


def test_the_plans_page_is_red_over_the_holidays(lower, no_rise):
    top = holiday_sale.paywall_pieces(None, now=XMAS)["<!--SALE_PAYWALL-->"]
    assert 'class="sale-top pn-holiday"' in top and "Holiday price drop:" in top


def test_the_app_gets_the_prices_in_the_holiday_strip(lower, no_rise):
    s = holiday_sale.for_app({"subscription_status": "none"}, now=XMAS)
    assert s["kind"] == "prices" and s["last_day"] == "January 1"
    assert [(p["key"], p["was"], p["now"]) for p in s["plans"]] == [
        ("pro", "$25/month", "$15/month"), ("studio", "$250/year", "$100/year")]
    assert holiday_sale.for_app({"subscription_status": "active"}, now=XMAS) is None
    assert holiday_sale.for_app({"subscription_status": "none"}, now=AFTER) is None
    from src.dashboard.aurora_html import DASHBOARD_HTML
    assert "sale.kind === 'prices'" in DASHBOARD_HTML and "Holiday price drop:" in DASHBOARD_HTML


def test_the_plans_page_says_the_new_prices(lower):
    copy = api._paywall_copy("new")
    assert "from $15/month" in copy["subline"]
    assert copy["note"].startswith("Pro is now $15 a month")


def test_the_app_shows_the_new_price_under_upgrade_buttons():
    from src.dashboard.aurora_html import DASHBOARD_HTML
    assert "New lower price:" in DASHBOARD_HTML
    assert "Upgrade to Pro — $25/month" not in DASHBOARD_HTML
    # Three: the Autopilot tab's own Pro card went with the tab (2026-12-09);
    # the Editor's card pitches both now.
    # Four since 2026-12-16: the card after the one free VOD scan has one too.
    assert DASHBOARD_HTML.count("Upgrade to Pro — {((me||{}).prices||{}).pro || '$25/month'}") == 4


def test_the_search_price_range_tops_out_at_studio():
    assert '"highPrice": "250.00"' in api.LANDING_HTML
