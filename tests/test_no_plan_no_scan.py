"""An account with no plan gets no free VOD scan.

Owner, 2026-12-27, on hearing what a sign-up with no plan could still do:
"dont let them get a free scan".

The one free scan was part of the Free plan. Once Free has closed
(FREE_CLOSED_AT), an account made after the close, or one whose two weeks
have run out, is on no plan at all, and it scans nothing until it picks one.
What these hold:
  * the rule: no plan, no scan; an account still inside its two weeks of Free
    keeps the scan Free came with; with Free open nothing changes;
  * the scanner refuses a no-plan account with the plans that do scan, and
    does not tell it that it "used" a scan it never had;
  * /me stops offering it, so the app's bar, the first-clip panel and the VOD
    screen stop offering it; the VOD screen names the plans and links to them;
  * no public page still promises a free scan once Free has closed, and with
    Free open the pages read as they did.
"""

import base64
import json as _j
import os
import pathlib
import re
import subprocess
import sys

import pytest

from src.billing import plans

ROOT = pathlib.Path(__file__).resolve().parents[1]
VOD = "https://www.twitch.tv/videos/123456789"
DAY = 86400
CLOSED = 1_798_300_000            # 2026-12-26 13:46 UTC
NOW = CLOSED + 2 * DAY


@pytest.fixture
def closed(monkeypatch):
    from config.settings import settings
    t = {"now": NOW}
    monkeypatch.setattr(plans.time, "time", lambda: t["now"])
    monkeypatch.setattr(settings, "free_closed_at", CLOSED)
    monkeypatch.setattr(settings, "free_grace_days", 14)
    monkeypatch.setattr(settings, "stripe_price_id_basic", "price_basic")
    return t


NEW = {"id": "new_user", "username": "nia", "subscription_status": "none", "created_at": CLOSED + 3600}
OLD = {"id": "old_user", "username": "olu", "subscription_status": "none", "created_at": CLOSED - 90 * DAY}


# ── the rule ─────────────────────────────────────────────────────────────────

def test_no_plan_no_scan(closed):
    from src.dashboard import api
    assert plans.get_plan(NEW) == "locked"
    assert api._free_vod_available(NEW) is False


def test_an_account_inside_its_two_weeks_keeps_the_scan_free_came_with(closed):
    from src.dashboard import api
    assert plans.get_plan(OLD) == "free"
    assert api._free_vod_available(OLD) is True
    assert api._free_vod_available(dict(OLD, free_vod_used_at=NOW - 60)) is False
    closed["now"] = CLOSED + 15 * DAY                      # the two weeks are over
    assert plans.get_plan(OLD) == "locked"
    assert api._free_vod_available(OLD) is False, "an unused scan does not outlive the plan it came with"


def test_with_free_open_every_free_account_still_has_its_one():
    from src.dashboard import api
    assert plans.get_plan(NEW) == "free"
    assert api._free_vod_available(NEW) is True
    assert api._free_vod_available(None) is False


def test_a_plan_is_not_affected(closed):
    from src.dashboard import api
    basic = dict(NEW, subscription_status="active", plan="basic")
    pro = dict(NEW, subscription_status="active", plan="pro")
    assert api._free_vod_available(basic) is False and api._vod_month(basic)["left"] == 5
    assert api._free_vod_available(pro) is False and plans.limits_for(pro)["vod"] is True


# ── the scanner ──────────────────────────────────────────────────────────────

@pytest.fixture
def client(monkeypatch, closed):
    from fastapi.testclient import TestClient
    from src.dashboard import api
    from src.auth import users as user_store
    import src.vod.analyzer as analyzer

    people = {"new_user": dict(NEW), "old_user": dict(OLD)}
    monkeypatch.setattr(user_store, "get_by_id", lambda uid: people.get(uid))
    monkeypatch.setattr(user_store, "get_all", lambda: list(people.values()))
    monkeypatch.setattr(user_store, "set_free_vod_used",
                        lambda uid, at: people[uid].__setitem__("free_vod_used_at", at) if at
                        else people[uid].pop("free_vod_used_at", None))

    async def _bc(msg, user_id=None):
        return None
    monkeypatch.setattr(api, "broadcast", _bc)

    async def _fake_run(vod_id, channel, preset, uid, on_progress, on_moment, on_done, on_error, platform="twitch"):
        return None
    monkeypatch.setattr(analyzer, "run_vod_analysis", _fake_run)
    monkeypatch.setattr(api, "_save_clips", lambda: None)
    api._vod_jobs.clear()
    api._vod_rate_hits.clear()
    c = TestClient(api.app)

    def login(uid):
        from itsdangerous import TimestampSigner
        c.cookies.clear()
        signer = TimestampSigner(api.settings.dashboard_secret_key)
        data = base64.b64encode(_j.dumps({
            "auth": True, "user_id": uid, "username": people[uid]["username"],
            "subscription_status": people[uid]["subscription_status"]}).encode())
        c.cookies.set("session", signer.sign(data).decode())
        return c

    c.login, c.api, c.people = login, api, people
    yield c
    for t in list(api._vod_tasks.values()):
        t.cancel()
    api._vod_tasks.clear()
    api._vod_jobs.clear()
    api._vod_rate_hits.clear()


def test_the_scanner_refuses_an_account_with_no_plan_and_names_the_plans(client):
    r = client.login("new_user").post("/vod/analyze", json={"vod_url": VOD})
    assert r.status_code == 403
    said = r.json()["detail"]
    assert said == ("Pick a plan to scan a past stream. On every plan: 5 a month on Basic, "
                    "no limit on Pro and Studio. See plans under Settings.")
    assert "used" not in said, "it never had a scan to use"
    assert not client.people["new_user"].get("free_vod_used_at")
    assert not client.api._vod_jobs, "a refused scan started a job"


def test_me_stops_offering_it(client):
    me = client.login("new_user").get("/me").json()
    assert me["plan"] == "locked" and me["free_vod_scan"] is False and me["vod_scans"] is None
    assert me["free"]["never"] is True and me["free"]["entry"]["vod_scans"] == 5


def test_an_account_still_on_free_scans_once(client):
    c = client.login("old_user")
    assert c.get("/me").json()["free_vod_scan"] is True
    assert c.post("/vod/analyze", json={"vod_url": VOD}).status_code == 201
    client.api._vod_rate_hits.clear()
    r = c.post("/vod/analyze", json={"vod_url": VOD})
    assert r.status_code == 403 and "used your free scan" in r.json()["detail"]


# ── the app ──────────────────────────────────────────────────────────────────

def test_the_app_no_longer_offers_it_to_an_account_with_no_plan():
    from src.dashboard.aurora_html import DASHBOARD_HTML as js
    # The bar across the top: a plan and its price, no free scan.
    bar = js[js.index("function FreeEndBar("):js.index("function HoursPill(")]
    assert "function FreeEndBar({ free })" in bar
    assert "scan" not in bar.lower()
    assert "<FreeEndBar free={me.free}/>" in js
    # The VOD screen: which plans scan, and the way to them.
    assert "const noPlan = !!(me && me.plan === 'locked');" in js
    assert "if (noPlan && !freeScan && !vodMonth && jobs.length === 0) {" in js
    assert "Pick a plan to scan a past stream" in js
    assert "' scans a month for '" in js and "'Pro and Studio scan without a limit.'" in js
    card = js[js.index("if (noPlan && !freeScan"):js.index("VOD scanning is a Pro feature")]
    assert 'href="/billing/paywall"' in card and "See plans" in card
    # An account that used its scan while it was on Free and now has no plan
    # is not told to "Upgrade to Pro" as if it had a plan to upgrade from.
    assert "noPlan ? 'Pick a plan to scan another stream' : 'That was your free scan'" in js
    # Everything else that offers the scan reads /me.free_vod_scan, which the
    # server now answers False for these accounts.
    assert "const freeScan = vodLocked && !!(me && me.free_vod_scan);" in js
    assert "me.free_vod_scan || (me.vod_scans && me.vod_scans.left > 0)" in js


# ── the pages ────────────────────────────────────────────────────────────────

RENDER = r'''
import json, re, sys
from fastapi.testclient import TestClient
from src.dashboard import api
c = TestClient(api.app)
paths = sorted(set(re.findall(r"<loc>https://highlightz\.app(/[^<]*)</loc>", c.get("/sitemap.xml").text)))
paths += [p for p in ("/login", "/billing/paywall", "/llms.txt", "/llms-full.txt", "/tos", "/affiliates")
          if p not in paths]
out = {}
for path in paths:
    r = c.get(path, follow_redirects=True)
    body = re.sub(r"<script(?![^>]*ld\+json).*?</script>|<style.*?</style>", " ", r.text, flags=re.S)
    out[path] = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body))
sys.stdout.write("PAGES::" + json.dumps(out))
'''

# Any way of promising a scan for nothing.
PROMISE = re.compile(r"first (?:VOD )?scan is free|one (?:free )?scan\b|1 free scan|free (?:VOD )?scan\b"
                     r"|scan (?:it |one )?(?:for )?free\b|scan to try", re.I)


def _render(tmp, **extra):
    env = dict(os.environ, LOCAL_STORAGE_PATH=str(tmp), PYTHONPATH=str(ROOT), **extra)
    for k in ("FREE_CLOSED_AT", "STRIPE_PRICE_ID_BASIC"):
        if k not in extra:
            env.pop(k, None)
    done = subprocess.run([sys.executable, "-c", RENDER], cwd=ROOT, env=env, capture_output=True,
                          text=True, timeout=240)
    assert "PAGES::" in done.stdout, done.stderr[-2000:]
    return _j.loads(done.stdout.split("PAGES::", 1)[1])


@pytest.fixture(scope="module")
def closed_pages(tmp_path_factory):
    return _render(tmp_path_factory.mktemp("closed"), FREE_CLOSED_AT=str(CLOSED),
                   STRIPE_PRICE_ID_BASIC="price_basic", FREE_WATCH_HOURS_WEEK="0",
                   PRO_PRICE="25", STUDIO_PRICE="250", STUDIO_INTERVAL="year")


@pytest.fixture(scope="module")
def open_pages(tmp_path_factory):
    return _render(tmp_path_factory.mktemp("open"))


def test_no_page_promises_a_free_scan_once_free_has_closed(closed_pages):
    assert len(closed_pages) > 20
    for path, text in closed_pages.items():
        found = PROMISE.search(text)
        assert not found, f"{path}: ...{text[max(0, found.start() - 80):found.end() + 40]}..."


def test_the_pages_say_who_does_scan(closed_pages):
    home = closed_pages["/"]
    assert "Scan a past stream On every plan: 5 a month on Basic, no limit on Pro and Studio." in home
    assert "Basic gets 5 scans a month too." in home
    assert ("Signing in costs nothing. Watching a channel or scanning a past stream needs a plan"
            in closed_pages["/login"])
    assert "Basic gets 5 scans a month, and the tab offers the upgrade once those are used." in closed_pages["/tutorial"]
    assert "Plans start at $5 a month, and you can cancel any time." in closed_pages["/tutorial"]
    assert ("It is on Pro and Studio, and Basic gets 5 scans a month."
            in closed_pages["/learn/catch-the-moment"])
    assert "Plans start at $5 a month and cancel any time" in closed_pages["/affiliates"]


def test_with_free_open_the_pages_read_as_they_did(open_pages):
    assert "Your first scan is free." in open_pages["/"]
    assert "A free account gets one scan to try it." in open_pages["/"]
    assert "A free account gets one free scan to try it on any past stream." in open_pages["/tutorial"]
    assert "and a free account gets one free scan." in open_pages["/learn/catch-the-moment"]
