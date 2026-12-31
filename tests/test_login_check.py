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
    return "\n".join(lc.report([f], list(users)))


def test_refused_everywhere_is_counted_and_not_listed(tmp_path):
    out = report(tmp_path, guesses("1.1.1.1") + line("1.1.1.1", "08:00:00", "GET /admin", 302)
                 + line("1.1.1.1", "08:00:01", "GET /admin/overview", 401) + line("1.1.1.1", "08:00:03", "GET /campaigns-news", 200)
                 + line("1.1.1.1", "08:00:04", "GET /static/icon.png", 200))
    assert "Nobody, in these logs." in out and "The other 1: 40 tries" in out and "1.1.1.1" not in out


def test_an_admin_page_that_opened_for_a_guesser_is_said_loudly_with_the_minutes_round_it(tmp_path):
    out = report(tmp_path, guesses("1.1.1.1") + line("1.1.1.1", "08:00:00", "POST /login", 302)
                 + line("1.1.1.1", "08:00:01", "GET /admin?token=SECRET", 200) + line("1.1.1.1", "09:00:00", "GET /later", 200))
    assert "THIS ONE WAS ALSO GUESSING PASSWORDS" in out
    around = out[out.index("THE MINUTES ROUND IT"):]
    assert "08:00:00  POST /login" in around and "GET /admin  200" in around and "<-- THIS" in around
    assert "SECRET" not in out and "/later" not in out


def test_what_was_changed_in_the_admin_page_is_listed(tmp_path):
    out = report(tmp_path, line("5.5.5.5", "08:00:00", "GET /admin", 200)
                 + line("5.5.5.5", "08:00:05", "POST /admin/users/aB3dEf6hIj9kLmN/admin", 200)
                 + line("5.5.5.5", "08:00:06", "POST /admin/campaign-requests/aB3dEf6hIj9kLmN/approve", 200)
                 + line("5.5.5.5", "08:00:07", "DELETE /admin/users/aB3dEf6hIj9kLmN", 403))
    assert "5.5.5.5  3 times" in out and "POST /admin/users/(id)/admin x1" in out
    assert "POST /admin/campaign-requests/(id)/approve x1" in out and "DELETE" not in out and "GUESSING PASSWORDS" not in out


def test_being_sent_on_to_the_app_is_told_from_being_sent_back(tmp_path):
    out = report(tmp_path, guesses("1.1.1.1") + line("1.1.1.1", "08:00:00", "POST /login", 302)
                 + line("1.1.1.1", "08:00:01", "GET /login?error=incorrect_password", 200)
                 + line("1.1.1.1", "08:01:00", "POST /login", 302) + line("1.1.1.1", "08:01:01", "GET /", 200))
    assert "sent back to the form 1 times, and on to the front page 1 times" in out and "Dec 31 08:01 UTC  1.1.1.1" in out


def sized(ip, at, req, code, size):
    return line(ip, at, req, code).replace(f" {code} 12 ", f" {code} {size} ")


def test_the_front_page_after_a_guess_is_told_from_the_app_by_its_size(tmp_path):
    someone = sized("8.8.4.4", "08:00:10", "GET /", 200, 47100) + line("8.8.4.4", "08:00:11", "GET /me", 200)
    visitor = sized("8.8.4.5", "08:00:20", "GET /", 200, 53400) + line("8.8.4.5", "08:00:21", "GET /me", 401)
    for size, right in ((47112, True), (53400, False)):
        out = report(tmp_path, guesses("1.1.1.1") + someone + visitor + line("1.1.1.1", "08:01:00", "POST /login", 302)
                     + sized("1.1.1.1", "08:01:01", "GET /", 200, size))
        assert ("THIS PASSWORD WAS RIGHT" in out) is right, out
        assert "THE SECONDS ROUND IT, 1.1.1.1" in out
    out = report(tmp_path, guesses("1.1.1.1") + someone + line("1.1.1.1", "08:01:00", "POST /login", 302)
                 + sized("1.1.1.1", "08:01:01", "GET /", 499, 0))
    assert "the log cannot say which" in out and "the size of the app" not in out.lower()
    out = report(tmp_path, guesses("1.1.1.1") + line("1.1.1.1", "08:01:00", "POST /login", 302) + line("1.1.1.1", "08:01:01", "GET /", 200))
    assert "nobody signed in to compare with" in out


def test_asking_what_may_be_sent_is_not_a_page_opening(tmp_path):
    """OPTIONS /admin gets 200 from the site, signed in or not. It was read as
    a break-in once (2026-12-31)."""
    out = report(tmp_path, guesses("1.1.1.1") + line("1.1.1.1", "08:00:00", "OPTIONS /admin", 200)
                 + line("1.1.1.1", "08:00:01", "OPTIONS /openapi.json", 200))
    assert "Nobody, in these logs." in out and "WAS SIGNED IN" not in out and "GUESSING PASSWORDS" not in out


def test_the_real_site_opens_nothing_on_either_list_to_somebody_signed_out():
    """The rule against the site itself: every way of asking, for every page
    the check calls private, from a client that never signed in."""
    from fastapi.testclient import TestClient
    import src.dashboard.api as api
    c = TestClient(api.app, base_url="https://highlightz.app", follow_redirects=False)
    asking = {"Origin": "https://highlightz.app", "Access-Control-Request-Method": "GET"}
    assert c.options("/admin", headers=asking).status_code == 200, "the answer that was misread is gone: opened() can be simpler"
    for path in lc.PRIVATE + lc.ADMIN:
        for method in ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"):
            for headers in ({}, asking):
                code = c.request(method, path, headers=headers).status_code
                assert not lc.opened(method, code), (method, path, code)


def test_an_account_signed_in_with_twitch_is_named(tmp_path):
    from datetime import datetime, timezone
    at = datetime(2026, 12, 31, 8, 0, 5, tzinfo=timezone.utc).timestamp()
    out = report(tmp_path, guesses("2.2.2.2") + line("2.2.2.2", "08:00:01", "GET /auth/twitch/callback?code=abc&state=y", 307)
                 + line("2.2.2.2", "08:00:09", "GET /me", 200), [{"username": "nova", "created_at": at}, {"username": "someoneelse", "created_at": 5}])
    assert "from Twitch or Kick 1 time(s), as nova" in out and "someoneelse" not in out and "WAS SIGNED IN" in out
    assert "abc" not in out, "a sign-in code was printed"


def test_somebody_who_mistyped_is_not_a_guesser(tmp_path):
    out = report(tmp_path, guesses("3.3.3.3", 5) + line("3.3.3.3", "08:00:00", "GET /me", 200))
    assert "(0 addresses, 0 tries)" in out and "3.3.3.3" not in out


def test_zipped_logs_and_garbage_lines_are_read_through(tmp_path):
    f = tmp_path / "access.log.2.gz"
    with gzip.open(f, "wt") as g:
        g.write('9.9.9.9 - - [31/Dec/2026:07:00:00 +0000] "\\x16\\x03\\x01" 400 157 "-" "-"\nrubbish\n' + guesses("1.1.1.1"))
    assert lc.tally([f])[0]["1.1.1.1"]["tries"] == 40


def test_ordinary_visitors_are_not_kept(tmp_path):
    """Millions of requests on a small server: only addresses that matter stay in memory."""
    f = tmp_path / "access.log"
    f.write_text("".join(line(f"7.7.{i // 250}.{i % 250}", "07:00:00", "GET /", 200) for i in range(2000)) + guesses("1.1.1.1", 2))
    by, span = lc.tally([f])
    assert list(by) == ["1.1.1.1"] and span["n"] == 2002


def test_staff_are_named_with_how_they_sign_in():
    out = "\n".join(lc.accounts([{"username": "boss", "is_admin": True, "password_hash": "x"}, {"username": "helper", "is_labeler": True, "twitch_id": "1"},
                                 {"username": "customer"}]))
    assert "boss  ADMIN, signs in with a password" in out and "helper  trainer only, signs in with Twitch" in out and "customer" not in out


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
