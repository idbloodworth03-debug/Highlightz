"""The prices go back up after Christmas (owner, 2026-12-21: "the free tier
will be going away after christmas and the price will be going back to the
old 25$ and the old studio price. Free will now 5$ a month and the hours
things will go away also after christmas as well").

The owner's answers the same day: the day is December 26, and a plan bought
before then keeps its price for as long as it stays subscribed.

Held here: until midnight Pacific going into PRICE_RISE_DAY, while Pro or
Studio still sells for less, the landing page, the plans page and the app all
say the day, what each plan goes back to, that Free ends and becomes $5 a
month with no hour limit, and the lock-in; the page counts down to it and a
tab left open takes it down at that moment; after it, or with the prices
already back up, nothing is said. "For good" is said nowhere.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

import pytest

from src.billing import plans
from src.dashboard import api, holiday_sale, price_news


@pytest.fixture
def lower(monkeypatch):
    from config.settings import settings
    monkeypatch.setitem(plans.PLAN_LIMITS["pro"], "price", 15)
    monkeypatch.setitem(plans.PLAN_LIMITS["studio"], "price", 100)
    monkeypatch.setattr(settings, "studio_interval", "year")
    monkeypatch.setattr(settings, "price_rise_day", "2026-12-26")


BEFORE = datetime(2026, 12, 21, 18, tzinfo=timezone.utc)
# Midnight Pacific going into December 26 is 08:00 UTC.
RISE = datetime(2026, 12, 26, 8, tzinfo=timezone.utc)


def _landing(now=BEFORE):
    return holiday_sale.apply(api.LANDING_HTML, now=now)


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def test_the_default_day_is_december_26():
    from config.settings import Settings
    assert Settings().price_rise_day == "2026-12-26"
    assert price_news.rise_at() == RISE


def test_the_landing_page_says_it_everywhere_the_sale_was(lower):
    page = _landing()
    text = _text(page)
    assert "Prices go up Dec 26" in text                                    # bar, pill, closing line
    assert "Lock in today&rsquo;s prices before December 26." in page       # the card in Pricing
    assert "On December 26, Pro goes back to $25 a month and Studio to $250 a year." in text
    assert "The free plan ends that day: the smallest plan becomes $5 a month, and the " \
           "weekly hour limit and paying by the hour end with it." in text
    assert "Subscribe before then and you keep $15 a month or $100 a year for as long " \
           "as you stay subscribed" in text
    assert "Are the prices changing?" in text                               # the FAQ, open
    assert ('<span class="hz-plan-k">Ends Dec 26</span><span>Then <b>$5/mo</b>, '
            'no hour limit</span>') in page                                 # Free's column
    assert "<b>$15/mo</b> until Dec 26, then $25/mo" in page                # Pro's column
    assert "<b>$100/yr</b> until Dec 26, then $250/yr" in page              # Studio's column
    assert 'aria-label="Time left before prices go up"' in page             # the countdown
    assert "<!--SALE_" not in page
    assert page.count("<section") == api.LANDING_HTML.count("<section")


def test_the_page_never_says_for_good_or_never_expires(lower):
    for now in (BEFORE, RISE + timedelta(days=1)):
        page = _landing(now).lower()
        assert "for good" not in page and "stay down" not in page
        assert "never expires" not in page
        assert "these are the prices from now on" not in page


def test_an_open_tab_takes_it_down_at_the_rise(lower):
    page = _landing()
    assert f"var END = {int(RISE.timestamp() * 1000)}," in page


def test_after_the_rise_it_is_gone(lower):
    page = _landing(RISE)
    assert "Prices go up" not in page and "Lock in" not in page
    assert price_news.rise(price_news.current(), RISE) is None


def test_nothing_to_lock_in_once_the_prices_are_back_up(monkeypatch):
    from config.settings import settings
    monkeypatch.setattr(settings, "price_rise_day", "2026-12-26")
    assert price_news.current() is None                                     # $25 and $250
    page = _landing()
    assert "Prices go up" not in page and "<!--SALE_" not in page


def test_a_day_that_cannot_be_read_says_nothing(lower, monkeypatch):
    from config.settings import settings
    for bad in ("", "after christmas", "2026-13-40"):
        monkeypatch.setattr(settings, "price_rise_day", bad)
        assert price_news.rise_at() is None
        assert "Prices go up" not in _landing()


def test_the_plans_page_says_it(lower):
    top = holiday_sale.paywall_pieces(None, now=BEFORE)["<!--SALE_PAYWALL-->"]
    assert "Prices go up December 26:" in top
    assert "Pro goes back to $25 a month and Studio goes back to $250 a year" in top
    assert "you keep $15 a month or $100 a year for as long as you stay subscribed" in top
    assert "the smallest plan becomes $5 a month" in top


def test_the_app_is_told_and_hides_it_at_the_rise(lower):
    s = holiday_sale.for_app({"subscription_status": "none"}, now=BEFORE)
    assert s["kind"] == "prices"
    assert s["rise"] == {"day": "December 26", "day_short": "Dec 26", "free_next": "$5/month"}
    assert s["ends_ms"] == int(RISE.timestamp() * 1000)
    assert holiday_sale.for_app({"subscription_status": "active"}, now=BEFORE) is None
    assert "rise" not in (holiday_sale.for_app({"subscription_status": "none"}, now=RISE) or {})


def test_the_app_says_it_and_not_for_good():
    from src.dashboard.aurora_html import DASHBOARD_HTML
    assert "Prices go up {sale.rise.day}:" in DASHBOARD_HTML
    assert "The free plan ends that day, and the smallest plan becomes {sale.rise.free_next}." in DASHBOARD_HTML
    assert "Subscribe now and keep {q.now}." in DASHBOARD_HTML
    for line in DASHBOARD_HTML.splitlines():
        if "hz-saleline" in line or "hz-salestrip-t" in line:
            assert "for good" not in line.lower(), line
