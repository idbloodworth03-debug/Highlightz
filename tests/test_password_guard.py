"""Too many wrong passwords pause the password form (owner, 2026-12-31:
"create the rule for too many sign in attempts").

Guessing comes from hundreds of addresses, each inside a limit of its own, so
the count that matters is everybody's together. What must stay true: a stop
answers a right password exactly like a wrong one, Twitch and Kick are not
touched, and somebody guessing cannot lock the owner out."""

import re

import pytest
from fastapi.testclient import TestClient

from src.auth import password_guard as guard
from src.auth import users as user_store
from src.dashboard import api

RIGHT, WRONG = "the-admins-own-password-1", "not-the-password"
T = 1_800_000_000.0


@pytest.fixture
def mail(monkeypatch):
    out = []
    monkeypatch.setattr(api, "_tell_owner_email", lambda subject, text: out.append((subject, text)))
    return out


@pytest.fixture
def site(tmp_path, monkeypatch, mail):
    monkeypatch.setattr(user_store, "_USERS_FILE", tmp_path / "users.json")
    monkeypatch.setattr(user_store, "_BACKUP_FILE", tmp_path / "users.json.bak")
    monkeypatch.setattr(api, "_login_attempts", {})
    monkeypatch.setattr(api, "_pw_slow_spent", [])
    monkeypatch.setattr(api, "_pw_waiting", 0)
    monkeypatch.setattr(api, "_pw_gate", None)
    monkeypatch.setattr(api, "_pw_gate_loop", None)
    boss = user_store.create("boss", RIGHT)
    user_store.set_admin(boss["id"], True)
    user_store.create("reviewer", "the-reviewers-password-1")

    def browser(address="9.9.9.9"):
        # As nginx hands it over: the proxy is the peer, the visitor is in the header.
        c = TestClient(api.app, base_url="https://testserver", client=("127.0.0.1", 5000), follow_redirects=False)
        c.headers["x-forwarded-for"] = address
        return c
    return browser


def press(c, password):
    return c.post("/login", data={"password": password}).headers["location"]


def guess_from_everywhere(site, n):
    return [press(site(f"10.0.{i // 200}.{i % 200}"), WRONG) for i in range(n)]


# ── the rules, on their own ──────────────────────────────────────────────────

def test_one_address_waits_after_ten_and_the_others_do_not():
    for i in range(guard.PER_ADDRESS):
        guard.begin("a", now=T + i).wrong(T + i)
    assert guard.begin("a", now=T + 60) is None
    assert guard.begin("b", now=T + 60) is not None
    assert guard.begin("a", now=T + guard.WINDOW_S + 60) is not None


def test_everybody_together_pauses_the_form_and_it_opens_again():
    paused = [guard.begin(f"a{i}", now=T).wrong(T) for i in range(guard.EVERYBODY)]
    assert paused == [False] * (guard.EVERYBODY - 1) + [True]
    assert guard.begin("somebody-new", now=T + guard.PAUSE_S - 1) is None
    assert guard.begin("somebody-new", now=T + guard.PAUSE_S + 1) is not None


def test_a_thousand_at_once_do_not_all_get_through():
    """Counted before the password is looked at, so none of these has an answer yet."""
    assert sum(guard.begin(f"a{i}", now=T) is not None for i in range(1000)) == guard.EVERYBODY


def test_a_right_one_or_one_never_looked_at_is_not_counted():
    for _ in range(100):
        guard.begin("a", now=T).right()
        guard.begin("a", now=T).not_checked()
    assert guard.begin("a", now=T) is not None


def test_signing_in_does_not_wipe_the_wrong_ones():
    """Else anybody with a password of their own could guess for ever."""
    for _ in range(guard.PER_ADDRESS):
        guard.begin("a", now=T).right()
        guard.begin("a", now=T).wrong(T)
    assert guard.begin("a", now=T) is None


def test_a_known_browser_is_not_stopped_by_the_others_but_has_its_own_limit():
    for i in range(guard.EVERYBODY):
        guard.begin(f"a{i}", now=T).wrong(T)
    for _ in range(guard.PER_ADDRESS):
        assert guard.begin("a1", staff="boss", now=T).wrong(T) is False
    assert guard.begin("a1", staff="boss", now=T) is None
    assert guard.begin("a1", staff="other-admin", now=T) is not None


# ── on the site ──────────────────────────────────────────────────────────────

def test_guessing_from_everywhere_pauses_it_and_the_right_password_looks_wrong_too(site, mail):
    answers = guess_from_everywhere(site, guard.EVERYBODY)
    assert set(answers) == {"/login?error=incorrect_password"}
    stranger = site("20.0.0.1")
    a, b = stranger.post("/login", data={"password": WRONG}), stranger.post("/login", data={"password": RIGHT})
    assert a.headers["location"] == b.headers["location"] == "/login?error=signin_paused"
    assert (a.status_code, a.content, "set-cookie" in a.headers) == (b.status_code, b.content, "set-cookie" in b.headers)
    assert stranger.get("/admin").status_code == 302, "signed in while paused"
    page = stranger.get("/login?error=signin_paused").text
    assert "Password sign-in is paused after too many wrong tries" in page and "/auth/twitch" in page


def test_the_right_password_is_not_looked_at_while_it_is_paused(site, monkeypatch):
    guess_from_everywhere(site, guard.EVERYBODY)

    async def _never(password):
        raise AssertionError("a password was looked at")
    monkeypatch.setattr(api, "_password_account", _never)
    assert press(site("20.0.0.1"), RIGHT) == "/login?error=signin_paused"


def test_twitch_still_works_while_it_is_paused(site, monkeypatch):
    monkeypatch.setattr(api.settings, "twitch_client_id", "an-id")
    monkeypatch.setattr(api.settings, "twitch_client_secret", "a-secret")
    guess_from_everywhere(site, guard.EVERYBODY)
    assert "twitch.tv" in site("20.0.0.1").get("/auth/twitch").headers["location"]


def test_the_owners_own_browser_can_still_use_the_password(site):
    owner = site("30.0.0.1")
    assert press(owner, RIGHT) == "/"
    owner.cookies.delete("session")
    guess_from_everywhere(site, guard.EVERYBODY)
    assert press(owner, RIGHT) == "/"
    assert owner.get("/admin").status_code == 200


def test_a_made_up_or_borrowed_staff_cookie_opens_nothing(site):
    from itsdangerous import TimestampSigner
    users = {u["username"]: u["id"] for u in user_store.get_all()}
    good = site("30.0.0.1")
    press(good, RIGHT)
    real = re.sub(r'^"|"$', "", good.cookies.get("hz_staff"))
    guess_from_everywhere(site, guard.EVERYBODY)
    for value in ("1", "1.", "1." + users["boss"], real[:-2] + "xx", real.replace("1.", "2.", 1),
                  "1." + TimestampSigner("another key", salt="hz-staff-browser").sign(users["boss"]).decode(),
                  "1." + TimestampSigner(api.settings.dashboard_secret_key).sign(users["boss"]).decode(),
                  "1." + api._staff_signer().sign(users["reviewer"]).decode(),
                  "1." + api._staff_signer().sign("nobody").decode()):
        c = site("40.0.0.1")
        c.cookies.set("hz_staff", value)
        assert press(c, RIGHT) == "/login?error=signin_paused", value


def test_a_customers_browser_never_gets_the_cookie(site):
    c = site("50.0.0.1")
    assert press(c, "the-reviewers-password-1") == "/"
    assert c.cookies.get("hz_staff") is None


# ── the emails ───────────────────────────────────────────────────────────────

def test_the_owner_is_told_once_when_it_pauses(site, mail):
    guess_from_everywhere(site, guard.EVERYBODY + 20)
    assert len(mail) == 1
    subject, text = mail[0]
    assert "paused" in subject and f"{guard.EVERYBODY} wrong tries from {guard.EVERYBODY} addresses" in text
    assert WRONG not in text


def test_a_pause_is_not_emailed_again_for_six_hours():
    def pause(t):
        for i in range(guard.EVERYBODY):
            guard.begin(f"a{i}", now=t).wrong(t)
        return guard.pause_email(t)
    assert pause(T)
    assert pause(T + 2 * 3600) is None and pause(T + 4 * 3600) is None
    assert pause(T + 6 * 3600 + 1)


def test_every_admin_password_sign_in_is_emailed_with_what_to_do(site, mail):
    c = site("30.0.0.1")
    c.headers["user-agent"] = "Mozilla/5.0\tTest"
    press(c, RIGHT)
    (subject, text), = mail
    assert "signed in with the admin password" in subject
    assert "30.0.0.1" in text and "boss" in text and "Mozilla/5.0 Test" in text and "before: no" in text
    assert "scripts/lock_admin.py now" in text and RIGHT not in text
    press(c, RIGHT)
    assert "before: yes" in mail[1][1]


def test_somebody_elses_password_account_is_not_emailed(site, mail):
    press(site("50.0.0.1"), "the-reviewers-password-1")
    assert mail == []


def test_the_command_in_the_email_is_the_one_in_the_script():
    from pathlib import Path
    command = guard.signed_in_email("a", "b", "c", False)[1].split("\n")[-1]
    assert command in Path("scripts/lock_admin.py").read_text()
