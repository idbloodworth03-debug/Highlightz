"""The admin page's YouTube tab (owner, 2026-12-23).

YouTube refuses the server signed out (checked on prod, 2026-12-22), the owner
chose to sign it in with a spare account, and pasting a cookies file into a
terminal did not work out. So the admin page takes the exported file and runs
the server check from a button.

Held here:
  * only an admin reaches any of it;
  * a file that is not a signed-in YouTube export is refused and NOTHING is
    written;
  * what is saved is only YouTube's cookies, readable by the service alone,
    and no answer ever carries a cookie's value;
  * the sign-in in use is whichever of the two files (root script, this page)
    was saved last, and Remove deletes only this page's;
  * the check runs the real script, one at a time, and its lines and RESULT
    are read back;
  * YouTube is still not offered to users.
"""

import asyncio
import os
import sys
import time

import pytest

from src.ingestion.platform import youtube as Y
from tests.test_admin_panel import client  # noqa: F401  (the admin test client)
from tests.test_youtube_live import COOKIES_TXT

SIGNED_OUT = ".youtube.com\tTRUE\t/\tTRUE\t1900000000\tPREF\tx\n"


@pytest.fixture(autouse=True)
def _no_server_file(tmp_path, monkeypatch):
    from config.settings import settings
    monkeypatch.setattr(settings, "youtube_cookies_file", str(tmp_path / "server_cookies.txt"))
    monkeypatch.setitem(Y._cookie_cache, "key", None)
    monkeypatch.setitem(Y._cookie_cache, "cookies", {})


def test_only_an_admin_reaches_it(client):
    c = client.login("nova")
    assert c.get("/admin/youtube").status_code == 403
    assert c.post("/admin/youtube/signin", json={"text": COOKIES_TXT}).status_code == 403
    assert c.post("/admin/youtube/signout").status_code == 403
    assert c.post("/admin/youtube/check").status_code == 403
    assert not Y.page_cookies_path().exists()


def test_nothing_saved_reads_as_signed_out(client):
    d = client.login("boss").get("/admin/youtube").json()
    assert d["signed_in"] is False and d["cookies"] == 0 and d["saved_by"] == ""
    assert d["offered"] is False, "YouTube is not offered to users until the check passes"
    assert d["check"]["running"] is False and d["check"]["lines"] == []


def test_a_bad_file_is_refused_and_nothing_is_written(client):
    c = client.login("boss")
    r = c.post("/admin/youtube/signin", json={"text": "just some words"})
    assert r.status_code == 400 and "Nothing was changed" in r.json()["detail"]
    r = c.post("/admin/youtube/signin", json={"text": SIGNED_OUT})
    assert r.status_code == 400 and "NOT signed in" in r.json()["detail"]
    assert c.post("/admin/youtube/signin", json={"text": "x" * 300_001}).status_code == 422
    assert not Y.page_cookies_path().exists()
    assert c.get("/admin/youtube").json()["signed_in"] is False


def test_a_signed_in_export_is_saved_privately_and_never_echoed(client):
    c = client.login("boss")
    r = c.post("/admin/youtube/signin", json={"text": COOKIES_TXT})
    assert r.status_code == 200
    d = r.json()
    assert d["signed_in"] is True and d["saved_by"] == "page" and d["cookies"] == 4
    assert abs(d["saved_at"] - time.time()) < 60
    for secret in ("sid-value", "psid", "sap/isid"):
        assert secret not in r.text and secret not in c.get("/admin/youtube").text
    f = Y.page_cookies_path()
    saved = f.read_text()
    assert "sid-value" in saved and "not-ours" not in saved, "only YouTube's cookies are kept"
    assert os.stat(f).st_mode & 0o077 == 0, "the service alone can read it"
    assert Y.load_cookies()["SID"] == "sid-value", "and the readers use it"


def test_the_newest_of_the_two_files_is_the_one_in_use(client, tmp_path):
    server = Y.server_cookies_path()
    Y.save_cookies_text(COOKIES_TXT.replace("sid-value", "from-terminal"), server)
    assert Y.cookies_path() == server
    assert client.login("boss").get("/admin/youtube").json()["saved_by"] == "server"
    Y.save_cookies_text(COOKIES_TXT, Y.page_cookies_path(), mode=0o600)
    later = time.time() + 5
    os.utime(Y.page_cookies_path(), (later, later))
    assert Y.cookies_path() == Y.page_cookies_path()
    assert Y.load_cookies()["SID"] == "sid-value"


def test_remove_deletes_only_this_pages_file(client):
    c = client.login("boss")
    server = Y.server_cookies_path()
    Y.save_cookies_text(COOKIES_TXT, server)
    old = time.time() - 50
    os.utime(server, (old, old))
    c.post("/admin/youtube/signin", json={"text": COOKIES_TXT})
    d = c.post("/admin/youtube/signout").json()
    assert not Y.page_cookies_path().exists() and server.exists()
    assert d["saved_by"] == "server" and "terminal" in d["note"]
    server.unlink()
    d = c.post("/admin/youtube/signout").json()      # nothing left: not an error
    assert d["signed_in"] is False and "note" not in d


def test_the_check_runs_the_script_and_keeps_its_words(client, tmp_path, monkeypatch):
    api = client.api
    script = tmp_path / "scripts" / "fake_check.py"
    script.parent.mkdir()
    script.write_text(
        "print('YouTube Live check, run from this server')\n"
        "print('2026-12-23 [info     ] youtube_chat_connected')\n"
        "print('{\"event\": \"noise\"}')\n"
        "print('')\n"
        "print('1. The live page')\n"
        "print('RESULT: YouTube Live works from this server: page, video and chat. Paste this to Claude.')\n")
    monkeypatch.setattr(api, "_YT_CHECK_SCRIPT", script)
    monkeypatch.setattr(api, "_YT_CHECK", {"running": True, "started": time.time(), "finished": 0.0,
                                           "lines": [], "result": ""})
    asyncio.run(api._run_youtube_check())
    ck = api._YT_CHECK
    assert ck["running"] is False and ck["finished"] > 0
    assert ck["lines"] == ["YouTube Live check, run from this server", "1. The live page",
                           "RESULT: YouTube Live works from this server: page, video and chat. Paste this to Claude."]
    assert ck["result"].startswith("RESULT: YouTube Live works")


def test_a_check_that_hangs_or_cannot_start_still_ends(client, tmp_path, monkeypatch):
    api = client.api
    script = tmp_path / "scripts" / "slow.py"
    script.parent.mkdir()
    script.write_text("import time\nprint('started', flush=True)\ntime.sleep(30)\n")
    monkeypatch.setattr(api, "_YT_CHECK_SCRIPT", script)
    monkeypatch.setattr(api, "_YT_CHECK_MAX_S", 1)
    monkeypatch.setattr(api, "_YT_CHECK", {"running": True, "started": time.time(), "finished": 0.0,
                                           "lines": [], "result": ""})
    asyncio.run(api._run_youtube_check())
    assert api._YT_CHECK["running"] is False and "did not finish" in api._YT_CHECK["result"]

    monkeypatch.setattr(sys, "executable", str(tmp_path / "no-such-python"))
    monkeypatch.setattr(api, "_YT_CHECK", {"running": True, "started": time.time(), "finished": 0.0,
                                           "lines": [], "result": ""})
    asyncio.run(api._run_youtube_check())
    assert api._YT_CHECK["running"] is False and "could not be started" in api._YT_CHECK["result"]


def test_one_check_at_a_time(client, monkeypatch):
    api = client.api
    started = []

    async def fake():
        started.append(1)

    monkeypatch.setattr(api, "_run_youtube_check", fake)
    monkeypatch.setattr(api, "_YT_CHECK", {"running": False, "started": 0.0, "finished": 0.0,
                                           "lines": ["old line"], "result": "RESULT: old"})
    c = client.login("boss")
    d = c.post("/admin/youtube/check").json()
    assert d["check"]["running"] is True and d["check"]["lines"] == [] and d["check"]["result"] == ""
    c.post("/admin/youtube/check")
    assert len(started) <= 1, "a second press while one runs starts nothing"


def test_the_real_check_script_is_the_one_run():
    from src.dashboard import api
    assert api._YT_CHECK_SCRIPT.name == "youtube_live_check.py" and api._YT_CHECK_SCRIPT.exists()


def test_the_admin_page_has_the_tab():
    from src.dashboard import api
    h = api.ADMIN_HTML
    assert 'data-tab="youtube"' in h and 'id="panel-youtube"' in h
    assert "if(b.dataset.tab === 'youtube') loadYouTube();" in h
    assert "apiJson('/admin/youtube/signin', 'POST', {text: text})" in h
    assert "api('/admin/youtube/check', 'POST')" in h and "api('/admin/youtube/signout', 'POST')" in h
    assert "never the one that posts your Shorts" in h, "the spare-account warning is on the page"
    assert "setInterval(loadYouTube, 2000)" in h, "the check's lines arrive while it runs"
