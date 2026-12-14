"""An address nothing serves is "not found", not "sign in" (site audit,
2026-12-14). Signed out, a typo, a removed article or /index.html used to
redirect to /login: a soft 404 to a search engine, a dead end to a person.
"""

from fastapi.testclient import TestClient

from src.auth import referrals
from src.dashboard import api

c = TestClient(api.app, follow_redirects=False)
PAGE = {"accept": "text/html", "sec-fetch-mode": "navigate", "sec-fetch-dest": "document"}


def test_an_address_nothing_serves_is_a_404_page_that_search_engines_skip():
    for path in ("/this-page-does-not-exist", "/index.html", "/TWITCH-CLIPPING-BOT", "/.env", "/blog/no-such-post"):
        r = c.get(path, headers=PAGE)
        assert r.status_code == 404, path
        assert "Page not found" in r.text and '<meta name="robots" content="noindex">' in r.text, path
        assert "Back to Highlightz" in r.text and "Back to dashboard" not in r.text


def test_real_pages_behind_sign_in_still_go_to_sign_in():
    for path in ("/admin", "/me", "/docs", "/openapi.json", "/logout"):
        r = c.get(path, headers=PAGE)
        assert r.status_code == 302 and r.headers["location"] == "/login", path


def test_public_pages_and_referral_links_are_untouched():
    for path in ("/", "/login", "/compare", "/twitch-clipping-bot", "/blog", "/blog/best-twitch-clipping-bots"):
        assert c.get(path, headers=PAGE).status_code == 200, path
    code = referrals.all_keys()[0]
    r = c.get("/" + code, headers=PAGE)
    assert r.status_code == 302 and r.headers["location"] == "/", "a referral link stopped working"


def test_a_script_still_gets_an_error_it_can_act_on():
    r = c.get("/no-such-thing", headers={"accept": "application/json"})
    assert r.status_code == 401 and r.json() == {"detail": "Not authenticated"}
