"""scripts/lock_admin.py: a new admin password and every sign-in ended, or nothing at all."""

import importlib.util
import pathlib

import pytest

_spec = importlib.util.spec_from_file_location("lock_admin", pathlib.Path("scripts/lock_admin.py"))
la = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(la)

ENV = "A=1\n# note\nDASHBOARD_SECRET_KEY=old-key\nDASHBOARD_PASSWORD='old pass'\nTOKEN_ENCRYPTION_KEY=tok\nB=2\n"


@pytest.fixture
def store(tmp_path, monkeypatch):
    from src.auth import users as u
    monkeypatch.setattr(u, "_USERS_FILE", tmp_path / "users.json")
    monkeypatch.setattr(u, "_BACKUP_FILE", tmp_path / "users.json.bak")
    u.create("admin", "the old password 1", is_admin=True)
    u.create("reviewer", "a reviewer password 2")
    env = tmp_path / ".env"
    env.write_text(ENV)
    monkeypatch.setattr(la, "ENV", env)
    return u, env


def test_it_changes_the_key_and_only_the_admins_password(store, capsys, monkeypatch):
    u, env = store
    monkeypatch.setattr(la, "site_is_up", lambda: False)
    assert la.main(["x", "now"]) == 0
    out = capsys.readouterr().out
    word = next(l.strip() for l in out.splitlines() if l.startswith("    "))
    assert u.password_candidates(word)[0]["username"] == "admin" and u.verify(u.password_candidates(word)[0], word)
    assert u.password_candidates("the old password 1") == (None, [])
    assert u.password_candidates("a reviewer password 2")[0]["username"] == "reviewer"
    text = env.read_text()
    assert len(la.value(text, "DASHBOARD_SECRET_KEY")) == 64 and "old-key" not in text and "old pass" not in text
    assert la.value(text, "TOKEN_ENCRYPTION_KEY") == "tok" and text.startswith("A=1\n# note\n") and text.endswith("B=2\n")
    assert word not in text


@pytest.mark.parametrize("up,change,said", [
    (True, ("", ""), "still running"), (None, ("", ""), "Could not ask"),
    (False, ("TOKEN_ENCRYPTION_KEY=tok", ""), "would disconnect"),
    (False, ("TOKEN_ENCRYPTION_KEY=tok", "TOKEN_ENCRYPTION_KEY=old-key"), "same one")])
def test_when_it_is_not_safe_nothing_changes(store, capsys, monkeypatch, up, change, said):
    u, env = store
    env.write_text(ENV.replace(*change) if change[0] else ENV)
    before = (env.read_bytes(), u._USERS_FILE.read_bytes())
    monkeypatch.setattr(la, "site_is_up", lambda: up)
    assert la.main(["x", "now"]) == 1
    out = capsys.readouterr().out
    assert said in out and "NOTHING WAS CHANGED" in out
    assert (env.read_bytes(), u._USERS_FILE.read_bytes()) == before


def test_without_now_it_only_looks(store, capsys):
    u, env = store
    before = (env.read_bytes(), u._USERS_FILE.read_bytes())
    assert la.main(["x"]) == 0 and "NOTHING WAS CHANGED" in capsys.readouterr().out
    assert (env.read_bytes(), u._USERS_FILE.read_bytes()) == before


def test_a_new_key_really_does_end_a_sign_in(tmp_path):
    """The claim the whole thing rests on: a cookie signed with the old key is nobody."""
    import base64
    import json

    from itsdangerous import TimestampSigner
    from starlette.applications import Starlette
    from starlette.middleware.sessions import SessionMiddleware
    from starlette.responses import PlainTextResponse
    from starlette.routing import Route
    from starlette.testclient import TestClient
    app = Starlette(routes=[Route("/", lambda r: PlainTextResponse(str(r.session.get("auth"))))])
    app.add_middleware(SessionMiddleware, secret_key="new")
    for key, want in (("old", "None"), ("new", "True")):
        c = TestClient(app)
        c.cookies.set("session", TimestampSigner(key).sign(base64.b64encode(json.dumps({"auth": True}).encode())).decode())
        assert c.get("/").text == want


def test_connected_accounts_and_media_links_do_not_use_the_sign_in_key():
    """If one ever does, this script would disconnect people without a word."""
    import re
    for path in ("src/auth/users.py", "src/publish/media_link.py"):
        for line in pathlib.Path(path).read_text().splitlines():
            if "settings.dashboard_secret_key" in line:
                assert re.search(r"settings\.token_encryption_key or settings\.dashboard_secret_key", line), line
