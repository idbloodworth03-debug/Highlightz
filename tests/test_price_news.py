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

import pytest

from src.billing import plans
from src.dashboard import api, holiday_sale, price_news


@pytest.fixture
def lower(monkeypatch):
    from config.settings import settings
    monkeypatch.setitem(plans.PLAN_LIMITS["pro"], "price", 15)
    monkeypatch.setitem(plans.PLAN_LIMITS["studio"], "price", 100)
    monkeypatch.setattr(settings, "studio_interval", "year")


def _landing():
    return holiday_sale.apply(api.LANDING_HTML)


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
    page = _landing()
    assert 'class="hz-ribbon pn-ribbon"' in page and 'id="new-prices"' in page
    assert "<s><span class=\"pn-sr\">was </span>$25/mo</s>" in page          # the bar
    assert "<s><span class=\"pn-sr\">was </span>$250/year</s>" in page       # the card
    assert "Did the prices change?" in page
    assert "Pro is now $15 a month (it was $25 a month) and Studio is now $100 a year " \
           "(it was $250 a year)" in page
    assert "<!--SALE_" not in page and page.count("<section") == api.LANDING_HTML.count("<section")


def test_the_code_stays_off_while_the_new_prices_show(lower, monkeypatch):
    monkeypatch.setattr(api.settings, "holiday_sale_code", "CLIPPER")
    assert "CLIPPER" not in _landing()
    assert holiday_sale.for_app({"subscription_status": "none"}) is None
    pieces = holiday_sale.paywall_pieces(None)
    assert "CLIPPER" not in "".join(pieces.values())
    assert "New lower prices:" in pieces["<!--SALE_PAYWALL-->"]


def test_the_plans_page_says_the_new_prices(lower):
    copy = api._paywall_copy("new")
    assert "from $15/month" in copy["subline"]
    assert copy["note"].startswith("Pro is now $15 a month")


def test_the_app_shows_the_new_price_under_upgrade_buttons():
    from src.dashboard.aurora_html import DASHBOARD_HTML
    assert "New lower price:" in DASHBOARD_HTML
    assert "Upgrade to Pro — $25/month" not in DASHBOARD_HTML
    assert DASHBOARD_HTML.count("Upgrade to Pro — {((me||{}).prices||{}).pro || '$25/month'}") == 4


def test_the_search_price_range_tops_out_at_studio():
    assert '"highPrice": "250.00"' in api.LANDING_HTML
