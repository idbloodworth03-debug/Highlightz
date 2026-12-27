"""Basic gets 5 VOD scans a month (owner, 2026-12-26: "lets make it so people
get 5 VOD scans a month on the basic membership").

What these hold:
  * the allowance is Basic's and nobody else's: Pro and Studio have the
    scanner with no count, an account on Free still has its one free scan
    and nothing more, and an account with no plan has none (2026-12-27,
    tests/test_no_plan_no_scan.py);
  * five in any thirty days, each one coming back thirty days after it was
    used (a rolling window, like the library week, so joining late in a month
    does not hand out ten);
  * a scan is counted when it starts and only after the link parses; the
    sixth is refused with the day the next one comes back; one that fails or
    is cancelled before finding anything is given back, once;
  * /me carries it, the open tabs are told, and the VOD Scanner screen, the
    plan tables and the pages say "5 a month".
"""

import asyncio
import base64
import json as _j
import os
import pathlib
import subprocess
import sys
import time

import pytest

from src.billing import plans

ROOT = pathlib.Path(__file__).resolve().parents[1]
VOD = "https://www.twitch.tv/videos/123456789"
DAY = 86400


# ── the plan ─────────────────────────────────────────────────────────────────

def test_five_a_month_is_basics_alone():
    assert plans.vod_scans_month(plans.PLAN_LIMITS["basic"]) == 5
    for other in ("locked", "free", "starter", "pro", "studio"):
        assert plans.vod_scans_month(plans.PLAN_LIMITS[other]) == 0, other
    assert plans.PLAN_LIMITS["basic"]["vod"] is False, "Basic was handed the whole scanner"
    assert plans.VOD_SCAN_WINDOW_S == 30 * DAY


def test_the_plan_tables_cell():
    assert plans.vod_text(plans.PLAN_LIMITS["basic"]) == "5 a month"
    assert plans.vod_text(plans.PLAN_LIMITS["pro"]) == "Yes"
    assert plans.vod_text(plans.PLAN_LIMITS["free"]) == "1 free scan"


def test_the_cell_stops_promising_a_free_scan_once_free_has_closed(monkeypatch):
    from config.settings import settings
    monkeypatch.setattr(settings, "free_closed_at", 1_798_300_000)
    assert plans.vod_text(plans.PLAN_LIMITS["locked"]) == "No"
    assert plans.vod_text(plans.PLAN_LIMITS["basic"]) == "5 a month"
    assert plans.vod_text(plans.PLAN_LIMITS["pro"]) == "Yes"


# ── the account store ────────────────────────────────────────────────────────

def test_the_store_keeps_only_the_last_thirty_days(tmp_path, monkeypatch):
    from src.auth import users as user_store
    monkeypatch.setattr(user_store, "_USERS_FILE", tmp_path / "users.json")
    monkeypatch.setattr(user_store, "_BACKUP_FILE", tmp_path / "users.json.bak")
    now = time.time()
    (tmp_path / "users.json").write_text(_j.dumps([
        {"id": "b", "username": "b", "vod_scans_at": [now - 40 * DAY, now - 29 * DAY, "junk", True]}]))
    assert user_store.vod_scan_times(user_store.get_by_id("b"), now) == [now - 29 * DAY]
    user_store.add_vod_scan("b", now)
    kept = user_store.get_by_id("b")["vod_scans_at"]
    assert kept == [now - 29 * DAY, now], "the old one was not pruned, or the new one not added"
    user_store.remove_vod_scan("b", now)
    assert user_store.get_by_id("b")["vod_scans_at"] == [now - 29 * DAY]
    user_store.remove_vod_scan("b", 12345.0)          # not there: nothing happens
    assert user_store.get_by_id("b")["vod_scans_at"] == [now - 29 * DAY]


# ── the scanner ──────────────────────────────────────────────────────────────

@pytest.fixture
def client(monkeypatch):
    from fastapi.testclient import TestClient
    from src.dashboard import api
    from src.auth import users as user_store
    import src.vod.analyzer as analyzer

    people = {
        "basic_user": {"id": "basic_user", "username": "bea", "subscription_status": "active", "plan": "basic"},
        "pro_user":   {"id": "pro_user", "username": "patty", "subscription_status": "active", "plan": "pro"},
        "free_user":  {"id": "free_user", "username": "freddy", "subscription_status": "none"},
    }
    monkeypatch.setattr(user_store, "get_by_id", lambda uid: people.get(uid))
    monkeypatch.setattr(user_store, "get_all", lambda: list(people.values()))

    def _add(uid, at):
        people[uid]["vod_scans_at"] = user_store.vod_scan_times(people[uid], at) + [float(at)]

    def _remove(uid, at):
        people[uid]["vod_scans_at"] = [t for t in people[uid].get("vod_scans_at") or [] if abs(t - at) >= 0.001]
    monkeypatch.setattr(user_store, "add_vod_scan", _add)
    monkeypatch.setattr(user_store, "remove_vod_scan", _remove)
    monkeypatch.setattr(user_store, "set_free_vod_used",
                        lambda uid, at: people[uid].__setitem__("free_vod_used_at", at) if at
                        else people[uid].pop("free_vod_used_at", None))

    events = []

    async def _bc(msg, user_id=None):
        events.append((msg.get("event"), user_id))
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

    def scan(uid):
        api._vod_rate_hits.clear()
        return login(uid).post("/vod/analyze", json={"vod_url": VOD})

    c.login, c.scan, c.api, c.people, c.events = login, scan, api, people, events
    yield c
    for t in list(api._vod_tasks.values()):
        t.cancel()
    api._vod_tasks.clear()
    api._vod_jobs.clear()
    api._vod_rate_hits.clear()


def test_me_says_how_many_are_left(client):
    me = client.login("basic_user").get("/me").json()
    assert me["vod_scans"] == {"limit": 5, "used": 0, "left": 5, "next_at": 0}
    assert me["free_vod_scan"] is False, "Basic scans on its month, not on the one free scan"
    assert me["plan_limits"]["vod"] is False
    assert client.login("pro_user").get("/me").json()["vod_scans"] is None
    free = client.login("free_user").get("/me").json()
    assert free["vod_scans"] is None and free["free_vod_scan"] is True


def test_five_scans_and_the_sixth_is_refused_with_the_day_it_comes_back(client):
    for n in range(5):
        r = client.scan("basic_user")
        assert r.status_code == 201, (n, r.text)
        assert r.json()["free"] is False and r.json()["monthly_at"] > 0
    used = client.people["basic_user"]["vod_scans_at"]
    assert len(used) == 5
    assert client.events.count(("free_vod_changed", "basic_user")) == 5, "the other tabs were not told"
    me = client.login("basic_user").get("/me").json()["vod_scans"]
    assert me["left"] == 0 and me["used"] == 5 and me["next_at"] == pytest.approx(min(used) + 30 * DAY)
    r = client.scan("basic_user")
    assert r.status_code == 403
    assert r.json()["detail"].startswith("You have used your 5 VOD scans for this month. The next one comes back on ")
    assert "Pro scans every past broadcast, without a limit." in r.json()["detail"]
    assert len(client.people["basic_user"]["vod_scans_at"]) == 5, "the refused scan was counted"


def test_a_scan_comes_back_thirty_days_after_it_was_used(client):
    now = time.time()
    client.people["basic_user"]["vod_scans_at"] = [now - 31 * DAY] + [now - d * DAY for d in (20, 10, 5, 1)]
    me = client.login("basic_user").get("/me").json()["vod_scans"]
    assert me["left"] == 1 and me["used"] == 4, "a scan from 31 days ago was still counted"
    assert client.scan("basic_user").status_code == 201
    assert client.scan("basic_user").status_code == 403


def test_a_bad_link_does_not_use_one(client):
    r = client.login("basic_user").post("/vod/analyze", json={"vod_url": "not a vod"})
    assert r.status_code == 400 and not client.people["basic_user"].get("vod_scans_at")


def test_a_scan_that_failed_with_nothing_found_is_given_back_once(client):
    job = client.scan("basic_user").json()
    j = client.api._vod_jobs[job["id"]]
    asyncio.run(client.api._give_back_free_vod(j))
    assert client.people["basic_user"]["vod_scans_at"] == []
    assert client.login("basic_user").get("/me").json()["vod_scans"]["left"] == 5
    client.people["basic_user"]["vod_scans_at"] = [j["monthly_at"]]      # as if another scan used the same instant
    asyncio.run(client.api._give_back_free_vod(j))
    assert len(client.people["basic_user"]["vod_scans_at"]) == 1, "given back twice"


def test_a_scan_that_found_something_stays_used(client):
    job = client.scan("basic_user").json()
    j = client.api._vod_jobs[job["id"]]
    j["moments"].append({"id": "m1"})
    asyncio.run(client.api._give_back_free_vod(j))
    assert len(client.people["basic_user"]["vod_scans_at"]) == 1


def test_cancelling_a_running_scan_gives_it_back(client):
    job = client.scan("basic_user").json()
    assert client.login("basic_user").delete(f"/vod/jobs/{job['id']}").status_code == 204
    assert client.people["basic_user"]["vod_scans_at"] == []


def test_pro_is_never_counted_and_free_keeps_its_one(client):
    for _ in range(7):
        assert client.scan("pro_user").status_code == 201
    assert not client.people["pro_user"].get("vod_scans_at")
    assert client.scan("free_user").status_code == 201
    r = client.scan("free_user")
    assert r.status_code == 403 and "free scan" in r.json()["detail"]
    assert not client.people["free_user"].get("vod_scans_at")


# ── the dashboard and the pages ──────────────────────────────────────────────

def test_the_vod_screen_shows_the_month():
    from src.dashboard.aurora_html import DASHBOARD_HTML as js
    assert "const vodMonth = vodLocked ? ((me && me.vod_scans) || null) : null;" in js
    assert "{monthLeft} of {vodMonth.limit} scans left this month." in js
    assert "'That was your ' + vodMonth.limit + ' scans for this month'" in js
    assert "'The next one comes back on ' + monthBack" in js
    assert "if (vodLocked && !freeScan && !vodMonth && jobs.length === 0) {" in js, \
        "a Basic account would be shown the Pro-only card instead of its scanner"
    assert "me.vod_scans.limit + ' VOD scans a month'" in js
    # The event that keeps it current is the one already handled: /me is re-read.
    assert "msg.event==='free_vod_changed'" in js


def test_the_event_and_me_are_wired_on_the_server():
    src = (ROOT / "src/dashboard/api.py").read_text()
    assert '"vod_scans":           _vod_month(user or None),' in src
    assert "if free or monthly_at:" in src


CLOSED = 1_798_300_000
RENDER = r'''
import json, re, sys
from fastapi.testclient import TestClient
from src.dashboard import api
c = TestClient(api.app)
out = {}
for path in ("/", "/tutorial", "/compare", "/tos", "/llms.txt", "/llms-full.txt", "/learn/catch-the-moment"):
    r = c.get(path)
    body = re.sub(r"<script.*?</script>|<style.*?</style>", " ", r.text, flags=re.S)
    out[path] = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body))
out["_cards"] = api._paywall_plans()
out["_copy"] = api._paywall_copy("new", {"id": "n", "subscription_status": "none", "created_at": %d})["subline"]
sys.stdout.write("PAGES::" + json.dumps(out))
''' % (CLOSED + 60)


@pytest.fixture(scope="module")
def pages(tmp_path_factory):
    env = dict(os.environ, FREE_CLOSED_AT=str(CLOSED), STRIPE_PRICE_ID_BASIC="price_basic",
               FREE_WATCH_HOURS_WEEK="0", PRO_PRICE="25", STUDIO_PRICE="250", STUDIO_INTERVAL="year",
               LOCAL_STORAGE_PATH=str(tmp_path_factory.mktemp("store")), PYTHONPATH=str(ROOT))
    done = subprocess.run([sys.executable, "-c", RENDER], cwd=ROOT, env=env, capture_output=True,
                          text=True, timeout=240)
    assert "PAGES::" in done.stdout, done.stderr[-2000:]
    return _j.loads(done.stdout.split("PAGES::", 1)[1])


def test_the_pages_say_five_a_month_once_basic_is_sold(pages):
    home = pages["/"]
    assert "VOD Scanner 5 a month" in home, "the Basic column still says 1 free scan"
    assert "Basic gets 5 scans a month too." in home
    assert "gets one scan to try it" not in home      # no plan, no scan (2026-12-27)
    assert "5 VOD scans a month" in pages["_cards"]
    assert "Basic watches 1 channel with a queue of 20 clips and 5 VOD scans a month for $5 a month" in pages["_copy"]
    assert "Basic gets 5 scans a month" in pages["/tutorial"]
    assert "5 VOD scans a month" in pages["/compare"]
    assert "It includes 5 scans of past broadcasts in any 30-day period." in pages["/tos"]
    assert "30 clips kept a week and 5 VOD scans a month." in pages["/llms.txt"]
    assert "| VOD Scanner | 5 a month | Yes | Yes |" in pages["/llms-full.txt"]
    assert "It is on Pro and Studio, and Basic gets 5 scans a month." in pages["/learn/catch-the-moment"]


def test_with_free_open_the_tables_still_say_one_free_scan():
    from src.dashboard import api, tutorial_content
    assert "<span>VOD Scanner</span><b>1 free scan</b>" in api._pricing()
    assert ("VOD Scanner", "1 free scan", "Yes", "Yes") in tutorial_content._plan_rows()
