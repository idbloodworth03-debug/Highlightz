"""The admin's Usage tab (owner, 2026-12-18: "make a new tracking thing on
the admin page that tells us who is actually using the site and who has
gone silent").

Held here:
  * the per-account action log counts the actions that mean use, by day,
    and nothing about a clip or a channel; it never raises; it forgets an
    account that is deleted and days past KEEP_DAYS;
  * each account lands in exactly one group, by the last thing it DID, then
    its last visit: a tab left open is not use;
  * the endpoint is admin-only, leaves staff out, and its counts add up;
  * the action endpoints really count (approve, reject, add a channel, scan,
    download, edit, post), and the Privacy Policy says so.
"""

from __future__ import annotations

import inspect
import time

import pytest

from src.stats import usage
from tests.test_admin_panel import client  # noqa: F401  (the admin test client)

DAY = 86400.0


@pytest.fixture
def log(tmp_path, monkeypatch):
    monkeypatch.setattr(usage, "_PATH", tmp_path / "usage.json")
    monkeypatch.setattr(usage, "_data", {})
    monkeypatch.setattr(usage, "_loaded", False)
    monkeypatch.setattr(usage, "_dirty", False)
    monkeypatch.setattr(usage, "_last_flush", 0.0)
    return usage


# ── the log ──────────────────────────────────────────────────────────────────

def test_actions_are_counted_by_day_and_summarised(log):
    now = time.time()
    log.record("u1", "approve", now - 2 * DAY)
    log.record("u1", "approve", now - 2 * DAY)
    log.record("u1", "reject", now - 10 * DAY)
    log.record("u1", "download", now - 40 * DAY)       # outside the 30 days
    s = log.summary("u1", now)
    assert s["week"] == 2 and s["month"] == 3
    assert s["by_action"] == {"approve": 2, "reject": 1}
    assert s["what"] == "approve" and now - s["last"] < 3 * DAY


def test_only_known_actions_count_and_nothing_raises(log):
    log.record("u1", "watched_a_video")
    log.record("", "approve")
    assert log.summary("u1")["month"] == 0


def test_it_is_written_and_read_back_and_old_days_go(log):
    now = time.time()
    log.record("u1", "post", now - (log.KEEP_DAYS + 5) * DAY)
    log.record("u2", "edit", now)
    log.flush(force=True)
    log._loaded, log._data = False, {}
    assert log.summary("u2")["month"] == 1
    assert "u1" not in log._data, "an account with only days past KEEP_DAYS is pruned"
    assert log.since() > 0


def test_a_deleted_account_leaves_nothing(log):
    log.record("u1", "approve")
    log.delete_user("u1")
    assert log.summary("u1")["month"] == 0 and "u1" not in log._data


def test_no_clip_channel_or_title_is_stored(log):
    log.record("u1", "approve")
    row = log._data["u1"]
    assert set(row) == {"d", "last", "what"}
    assert all(set(day) <= set(log.ACTIONS) for day in row["d"].values())


# ── the groups ───────────────────────────────────────────────────────────────

def test_each_account_lands_in_one_group():
    from src.dashboard.api import _usage_group as g
    now = time.time()
    assert g(now, now - 2 * DAY, now - 9 * DAY, True) == "using"
    assert g(now, now - 20 * DAY, now - 1 * DAY, True) == "looking", "a visit is not use"
    assert g(now, 0, now - 1 * DAY, False) == "looking"
    assert g(now, 0, now - 12 * DAY, False) == "never"
    assert g(now, now - 20 * DAY, now - 12 * DAY, True) == "quiet"
    assert g(now, now - 60 * DAY, now - 45 * DAY, True) == "silent"
    assert g(now, 0, 0, True) == "silent"


# ── the endpoint ─────────────────────────────────────────────────────────────

def test_the_tab_places_everybody_and_its_counts_add_up(client, log, monkeypatch):
    api = client.api
    now = time.time()
    monkeypatch.setattr(api, "_user_last_active", {
        "nova": now - 3600, "kat": now - 2 * DAY, "drift": now - 12 * DAY,
        "legacy": now - 90 * DAY, "boss": now - 60})
    monkeypatch.setattr(api, "_ws_clients", {"kat": {object()}})
    log.record("nova", "approve", now - 3600)
    # legacy used it once, long ago: silent, not "never started"
    api._clips["long-ago"] = {"id": "long-ago", "user_id": "legacy", "status": "approved",
                              "approved_at": now - 80 * DAY}
    d = client.login("boss").get("/admin/usage").json()
    by = {r["name"]: r for r in d["rows"]}
    assert "boss" not in by, "staff are left out"
    assert by["nova"]["group"] == "using" and by["nova"]["did"] == "approved a clip"
    assert by["nova"]["paying"] is True and by["nova"]["week"] == 1
    assert by["kat"]["group"] == "looking" and by["kat"]["tabs"] == 1, "a tab open is not use"
    assert by["drift"]["group"] == "never", "never added a channel or reviewed a clip"
    assert by["legacy"]["group"] == "silent"
    assert by["nova"]["channels"] == 2 and by["nova"]["waiting"] == 1
    assert sum(c["all"] for c in d["counts"].values()) == d["total"] == len(d["rows"])
    assert [g["key"] for g in d["groups"]] == ["using", "looking", "never", "quiet", "silent"]
    order = [r["group"] for r in d["rows"]]
    assert order == sorted(order, key=["using", "looking", "never", "quiet", "silent"].index)


def test_an_approved_clip_from_before_the_log_still_counts(client, log, monkeypatch):
    api = client.api
    now = time.time()
    monkeypatch.setattr(api, "_user_last_active", {"drift": now - 10 * DAY})
    api._clips["old"] = {"id": "old", "user_id": "drift", "status": "approved",
                         "approved_at": now - 12 * DAY}
    d = client.login("boss").get("/admin/usage").json()
    drift = next(r for r in d["rows"] if r["name"] == "drift")
    assert drift["group"] == "quiet" and drift["did"] == "approved a clip"
    assert drift["approved_30d"] == 1


def test_only_an_admin_sees_it(client, log):
    assert client.login("nova").get("/admin/usage").status_code == 403


# ── signed up, not used since (owner, 2026-12-21) ───────────────────────────

def test_not_used_since_signup_is_nothing_after_the_first_day():
    from src.dashboard.api import _unused_since_signup as u
    now = time.time()
    assert u(now, now - 20 * DAY, 0), "signed up and never did anything"
    assert u(now, now - 20 * DAY, now - 19.5 * DAY), "only tried it on its first day"
    assert not u(now, now - 20 * DAY, now - 5 * DAY), "came back and used it"
    assert not u(now, now - 1 * DAY, 0), "too new to count"
    assert not u(now, now - 2.9 * DAY, 0)
    assert u(now, 0, 0) and not u(now, 0, now - DAY), "no join date: only if it did nothing"


def test_the_tab_lists_every_unused_email(client, log, monkeypatch):
    api = client.api
    from src.auth import users as user_store
    now = time.time()
    monkeypatch.setattr(api, "_user_last_active", {"drift": now - 1 * DAY, "legacy": now - 90 * DAY})
    people = {u["id"]: dict(u) for u in user_store.get_all()}
    people["drift"]["email"] = "drift@example.com"      # visits daily, never did a thing
    people["legacy"]["email"] = "LEGACY@example.com"
    people["gifted"]["email"] = "legacy@example.com"    # same address twice: copied once
    people["lurker"]["email"] = "lurker@example.com"    # joined yesterday: too new
    monkeypatch.setattr(user_store, "get_all", lambda: list(people.values()))
    log.record("nova", "approve", now - 3600)
    d = client.login("boss").get("/admin/usage").json()
    by = {r["name"]: r for r in d["rows"]}
    assert by["drift"]["unused"] is True, "a visit is not use"
    assert by["nova"]["unused"] is False
    assert by["lurker"]["unused"] is False
    assert "drift@example.com" in d["unused_emails"]
    assert "lurker@example.com" not in d["unused_emails"]
    assert sum(1 for e in d["unused_emails"] if e.lower() == "legacy@example.com") == 1
    assert d["unused"]["all"] == sum(1 for r in d["rows"] if r["unused"])
    assert d["unused"]["no_email"] == sum(1 for r in d["rows"] if r["unused"] and not r["email"])
    assert "boss" not in by, "staff are still left out"


def test_the_admin_page_has_the_not_used_since_button():
    from src.dashboard import api
    h = api.ADMIN_HTML
    assert 'id="us-unused"' in h and "Copy emails: signed up, not used since" in h
    assert "US_DATA.unused_emails" in h, "it copies the server's full list, not the rows shown"
    assert "US_GROUP === 'unused' ? r.unused" in h, "the chip shows who they are"


# ── wired in ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("fn,action", [
    ("approve_clip", "approve"), ("reject_clip", "reject"), ("bulk_cull_clips", "reject"),
    ("add_stream", "add_channel"), ("start_vod_analysis", "vod_scan"),
    ("get_clip_file", "download"), ("send_clip_to_editor", "edit"),
    ("publish_schedule_add", "post"), ("publish_schedule_post_now", "post"),
    ("publish_post_now", "post"),
])
def test_the_action_endpoints_count(fn, action):
    from src.dashboard import api
    assert f'_used(uid, "{action}")' in inspect.getsource(getattr(api, fn))


def test_counts_are_saved_on_the_reaper_tick_and_deleted_with_the_account():
    from src.dashboard import api
    assert "_usage.flush()" in inspect.getsource(api)
    assert "_usage_purge.delete_user(uid)" in inspect.getsource(api.delete_account)


def test_the_privacy_policy_says_what_is_counted():
    from src.dashboard import api
    p = api.PRIVACY_HTML
    assert "when you last used the site" in p
    assert "approved or rejected a clip, added a channel, scanned a VOD, downloaded a clip, opened the editor or posted" in p


def test_the_admin_page_has_the_tab():
    from src.dashboard import api
    h = api.ADMIN_HTML
    assert 'data-tab="usage"' in h and 'id="panel-usage"' in h
    assert "api('/admin/usage')" in h and "if(b.dataset.tab === 'usage') loadUsage();" in h
    assert "Copy emails" in h
