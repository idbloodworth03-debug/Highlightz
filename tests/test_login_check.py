"""scripts/login_check.py: is somebody guessing at the sign-in, and did they get in?

The sign-in form answers a right and a wrong password with the same 302, so the
answer is in what opened afterwards. Getting it wrong either way is bad: a "no"
that should be "yes" is a break-in missed, and a "yes" for a public page is a
fright for nothing."""

import gzip
import importlib.util
import pathlib

import pytest

_spec = importlib.util.spec_from_file_location("login_check", pathlib.Path("scripts/login_check.py"))
lc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lc)


def line(ip, at, req, code):
    return f'{ip} - - [31/Dec/2026:{at} +0000] "{req} HTTP/1.1" {code} 12 "-" "x"\n'


def guesses(ip, n=40):
    return "".join(line(ip, f"07:{i:02d}:00", "POST /login", 302) for i in range(n))


def report(tmp_path, text, users=()):
    f = tmp_path / "access.log"
    f.write_text(text)
    return "\n".join(lc.report(lc.read([f]), list(users)))


def test_refused_everywhere_is_a_plain_no(tmp_path):
    out = report(tmp_path, guesses("1.1.1.1") + line("1.1.1.1", "08:00:00", "GET /admin", 302)
                 + line("1.1.1.1", "08:00:01", "GET /admin/overview", 401) + line("1.1.1.1", "08:00:02", "GET /", 200)
                 + line("1.1.1.1", "08:00:03", "GET /campaigns-news", 200) + line("1.1.1.1", "08:00:04", "GET /static/icon.png", 200))
    assert "NO. No page that needs an account ever opened" in out


@pytest.mark.parametrize("path", ["/admin", "/admin/overview"])
def test_an_admin_page_that_opened_is_said_loudly(tmp_path, path):
    out = report(tmp_path, guesses("1.1.1.1") + line("1.1.1.1", "08:00:00", f"GET {path}?x=1", 200))
    assert "IT WAS SIGNED IN" in out and f"OPENED: {path} x1" in out and "or a PASSWORD" in out


def test_an_account_signed_in_with_twitch_is_named(tmp_path):
    from datetime import datetime, timezone
    at = datetime(2026, 12, 31, 8, 0, 5, tzinfo=timezone.utc).timestamp()
    out = report(tmp_path, guesses("2.2.2.2") + line("2.2.2.2", "08:00:01", "GET /auth/twitch/callback?code=abc&state=y", 307)
                 + line("2.2.2.2", "08:00:09", "GET /me", 200), [{"username": "nova", "created_at": at}, {"username": "someoneelse", "created_at": 5}])
    assert "with Twitch or Kick, 1 time(s), as nova" in out and "someoneelse" not in out and "none opened" in out
    assert "abc" not in out, "a sign-in code was printed"


def test_somebody_who_mistyped_is_not_listed(tmp_path):
    out = report(tmp_path, guesses("3.3.3.3", 5) + line("3.3.3.3", "08:00:00", "GET /me", 200))
    assert "Nobody pressed sign-in" in out


def test_zipped_logs_and_garbage_lines_are_read_through(tmp_path):
    f = tmp_path / "access.log.2.gz"
    with gzip.open(f, "wt") as g:
        g.write('9.9.9.9 - - [31/Dec/2026:07:00:00 +0000] "\\x16\\x03\\x01" 400 157 "-" "-"\nrubbish\n' + guesses("1.1.1.1"))
    assert lc.judge(lc.read([f]))[0]["tries"] == 40


def test_every_page_it_calls_private_really_needs_a_sign_in():
    from src.dashboard import api
    for p in lc.PRIVATE + lc.ADMIN:
        assert p not in api._OPEN_PATHS and not any(p.startswith(x) for x in api._OPEN_PREFIXES), p
    for p in api._OPEN_PATHS:
        assert not lc.is_in(p, lc.PRIVATE + lc.ADMIN), p


def test_a_common_password_is_found_and_never_printed(tmp_path, monkeypatch):
    from src.auth import users as u
    monkeypatch.setattr(u, "_USERS_FILE", tmp_path / "users.json")
    monkeypatch.setattr(u, "_BACKUP_FILE", tmp_path / "users.json.bak")
    u.create("boss", "letmein", is_admin=True)
    u.create("reviewer1", "a-long-one-nobody-guesses-77")
    before = (tmp_path / "users.json").read_bytes()
    out = "\n".join(lc.passwords(u, u._load()))
    assert "EASY TO GUESS    boss" in out and "letmein" not in out and "2, of which 1 can open" in out
    assert (tmp_path / "users.json").read_bytes() == before, "a read-only check wrote to the accounts"
