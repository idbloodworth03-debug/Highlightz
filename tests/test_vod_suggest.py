"""The VOD scanner suggests streamers as you type (owner, 2026-12-21: "make it
so in the vod scanner where you can look up a streamer it suggests streamers
when you start typing so you dont have to type out the full name").

Held here: the box asks the same search the Live Streams box uses, with the
channels you already watch included (all=1), since scanning a past stream of
one is the point; picking a name shows that streamer's past streams; the list
follows the platform switch and the keyboard.
"""

import base64
import json
import re
import time

import pytest
from fastapi.testclient import TestClient
from itsdangerous import TimestampSigner

from src.dashboard import api


@pytest.fixture
def client(monkeypatch, tmp_path):
    from src.auth import users as user_store
    from src.output import twitch_clips
    monkeypatch.setattr(user_store, "_USERS_FILE", tmp_path / "users.json")
    monkeypatch.setattr(user_store, "_BACKUP_FILE", tmp_path / "users.json.bak")
    (tmp_path / "users.json").write_text(json.dumps([
        {"id": "u1", "username": "one", "subscription_status": "active", "created_at": time.time()}]))
    monkeypatch.setattr(api, "_streams", {"u1:twitch:kestrel": {"channel": "kestrel", "platform": "twitch",
                                                                "user_id": "u1"}})
    monkeypatch.setattr(api, "_save_streams", lambda: None)
    monkeypatch.setattr(api.settings, "local_storage_path", str(tmp_path))

    async def search(q):
        return [{"login": x, "name": x, "avatar": "", "is_live": False, "game": ""}
                for x in ("kestrel", "kestrelplays") if x.startswith(q)]
    monkeypatch.setattr(twitch_clips, "search_channels", search)
    c = TestClient(api.app)
    signer = TimestampSigner(api.settings.dashboard_secret_key)
    c.cookies.set("session", signer.sign(base64.b64encode(json.dumps(
        {"auth": True, "user_id": "u1", "username": "one", "is_admin": False,
         "subscription_status": "active"}).encode())).decode())
    return c


def _logins(r):
    assert r.status_code == 200
    return [x["login"] for x in r.json()["results"]]


def test_the_vod_box_is_offered_channels_you_already_watch(client):
    assert _logins(client.get("/streams/suggest?all=1&platform=twitch&q=kest")) == ["kestrel", "kestrelplays"]


def test_the_live_streams_box_still_leaves_them_out(client):
    assert _logins(client.get("/streams/suggest?platform=twitch&q=kest")) == ["kestrelplays"]


def _vod_screen() -> str:
    from src.dashboard.aurora_html import DASHBOARD_HTML
    i = DASHBOARD_HTML.index("function VodScreen(")
    return DASHBOARD_HTML[i:DASHBOARD_HTML.index("\nfunction ", i + 20)]


def test_the_box_suggests_while_typing_and_a_pick_shows_their_streams():
    src = _vod_screen()
    assert "'/streams/suggest?all=1&platform=' + encodeURIComponent(platform) + '&q='" in src
    assert "setTimeout(() => fetchWho(q, pf), q ? 250 : 0)" in src, "not debounced"
    assert "whoQ.current === platform + ':' + q" in src, "a slow answer can replace a newer one"
    assert 'role="combobox"' in src and 'role="listbox"' in src and 'role="option"' in src
    assert "onMouseDown={e=>{ e.preventDefault(); findPast(r.login, pf); }}" in src
    assert "findPast(whoHi >= 0 && list[whoHi] ? list[whoHi].login : who, pf)" in src, "Enter ignores the highlighted name"
    assert "e.key==='ArrowDown'" in src and "e.key==='ArrowUp'" in src and "e.key==='Escape'" in src


def test_the_list_follows_the_platform_and_sits_above_the_next_card():
    from src.dashboard.aurora_html import DASHBOARD_HTML
    src = _vod_screen()
    assert re.search(r"useEffect\(\(\)=>\{ setWhoSugg\(null\);.*?\}, \[pf\]\);", src), "a Twitch list shown under Kick"
    assert 'className="rd-card glass vod-findcard"' in src
    assert ".rd-vod .vod-findcard{position:relative;z-index:5}" in DASHBOARD_HTML
