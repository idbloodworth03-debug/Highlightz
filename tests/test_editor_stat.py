"""POST /editor-stat: one line per Clip Editor step about its local copy.

Owner, 2026-12-08: "Still seeing this loading video problem as soon as I start
trimming the video". How a browser got its copy of the video (uploaded from
that tab, kept from before, downloaded) and how long it took is only known in
that browser; this puts it in the journal as `editor_local`. An INFO line: a
repeating warning emails the owner (src/alerts).
"""

import base64
import json

import pytest
from fastapi.testclient import TestClient
from itsdangerous import TimestampSigner

from src.dashboard import api


class _Log:
    def __init__(self):
        self.lines = []

    def __getattr__(self, level):
        def _log(event, **kw):
            self.lines.append((level, event, kw))
        return _log

    def stats(self):
        return [(lv, kw) for lv, e, kw in self.lines if e == "editor_local"]


@pytest.fixture
def rec(monkeypatch):
    r = _Log()
    monkeypatch.setattr(api, "log", r)
    monkeypatch.setattr(api, "_editor_stat_hits", {})
    return r


@pytest.fixture
def client(monkeypatch):
    from src.auth import users as user_store
    people = {"u1": {"id": "u1", "subscription_status": "active", "plan": "pro"}}
    monkeypatch.setattr(user_store, "get_by_id", lambda uid: people.get(uid))
    c = TestClient(api.app)
    signer = TimestampSigner(api.settings.dashboard_secret_key)
    data = base64.b64encode(json.dumps(
        {"auth": True, "user_id": "u1", "subscription_status": "active"}).encode())
    c.cookies.set("session", signer.sign(data).decode())
    return c


def test_a_download_is_logged_as_info_with_its_numbers(client, rec):
    r = client.post("/editor-stat", json={"how": "download", "mb": 51.6, "secs": 21.37, "rate": 2.41,
                                          "held": 3.2, "holds": 4, "pct": 0},
                    headers={"user-agent": "Mozilla/5.0 (Windows NT 10.0) Chrome/150"})
    assert r.status_code == 204
    [(level, kw)] = rec.stats()
    assert level == "info"
    assert kw["user_id"] == "u1" and kw["how"] == "download"
    assert (kw["mb"], kw["secs"], kw["mb_per_s"], kw["held_secs"], kw["holds"]) == (51.6, 21.37, 2.41, 3.2, 4)
    assert "Windows" in kw["ua"]


def test_the_steps_the_editor_sends_are_accepted(client, rec):
    for how in ("upload", "tab", "store", "download", "none", "closed", "switch", "play_error"):
        assert client.post("/editor-stat", json={"how": how}).status_code == 204, how
    assert [kw["how"] for _, kw in rec.stats()][-1] == "play_error"


def test_garbage_is_refused_and_logs_nothing(client, rec):
    assert client.post("/editor-stat", json={"how": "anything"}).status_code == 400
    assert client.post("/editor-stat", content=b"not json",
                       headers={"content-type": "application/json"}).status_code == 400
    assert client.post("/editor-stat", json=[1, 2]).status_code == 400
    assert client.post("/editor-stat", content=b"x" * 5000,
                       headers={"content-type": "application/json"}).status_code == 413
    assert rec.stats() == []


def test_numbers_are_clamped_and_text_cut_short(client, rec):
    client.post("/editor-stat", json={"how": "none", "why": "w" * 500, "mb": -5, "secs": 1e99,
                                      "rate": "fast", "ms": None})
    [(_, kw)] = rec.stats()
    assert len(kw["why"]) == 60 and kw["mb"] == 0 and kw["secs"] == 1e6
    assert kw["mb_per_s"] == 0 and kw["switch_ms"] == 0


def test_a_stranger_cannot_write_to_the_journal(client, rec):
    client.cookies.clear()
    r = client.post("/editor-stat", json={"how": "download"}, headers={"accept": "application/json"})
    assert r.status_code == 401 and rec.stats() == []


def test_one_account_is_capped_per_window(client, rec):
    for _ in range(api._EDITOR_STAT_MAX + 5):
        assert client.post("/editor-stat", json={"how": "switch"}).status_code == 204
    assert len(rec.stats()) == api._EDITOR_STAT_MAX
