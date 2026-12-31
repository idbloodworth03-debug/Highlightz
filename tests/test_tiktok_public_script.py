"""scripts/tiktok_public.py: going live on TikTok, only once TikTok says so.

Owner, 2026-12-31: "tiktok has been accepted for auto post now lets set it up
and then announce it everywhere".

On 2026-10-05 the wrong approval email was taken for this one and every TikTok
post was refused for six weeks. So the switch asks TikTok first, with the
request it refuses while the audit is outstanding, and changes nothing on any
other answer.
"""

import asyncio
import importlib.util
import os
import pathlib
import types

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("tiktok_public", ROOT / "scripts/tiktok_public.py")
tp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tp)

YES, NO, UNKNOWN = (lambda: ("yes", "ok")), (lambda: ("no", "refused")), (lambda: ("unknown", "?"))


# ── what TikTok is asked, and how its answer is read ─────────────────────────

class R:
    def __init__(self, body, status=200):
        self._b, self.status, self.ok = body, status, status < 400

    def json(self):
        return self._b


OK = {"code": "ok", "message": ""}


def _ask(monkeypatch, init, options=("PUBLIC_TO_EVERYONE", "SELF_ONLY"), creator_error=None):
    from src.publish.providers import _http
    calls = []

    async def request(method, url, **kw):
        calls.append((method, url, kw))
        if "creator_info" in url:
            return creator_error or R({"data": {"privacy_level_options": list(options)}, "error": OK})
        return init
    monkeypatch.setattr(_http, "request", request)
    got = asyncio.run(tp.ask_tiktok(types.SimpleNamespace(access_token="t")))
    return got, calls


def test_accepted_means_the_audit_is_through_and_no_video_is_sent(monkeypatch):
    (ans, said), calls = _ask(monkeypatch, R({"data": {"publish_id": "p", "upload_url": "https://up"}, "error": OK}))
    assert ans == "yes" and "PUBLIC_TO_EVERYONE" in said
    assert [c[0] for c in calls] == ["POST", "POST"], "bytes were uploaded, so something would be posted"
    assert calls[1][2]["json"]["post_info"]["privacy_level"] == "PUBLIC_TO_EVERYONE"


@pytest.mark.parametrize("code, message", [
    ("unaudited_client_can_only_post_to_private_accounts", "nope"),
    ("invalid_params", "Please review our integration guidelines at https://developers.tiktok.com"),
])
def test_the_refusal_of_an_unaudited_app_is_a_no(monkeypatch, code, message):
    (ans, said), _ = _ask(monkeypatch, R({"error": {"code": code, "message": message}}, 403))
    assert ans == "no" and code in said


def test_anything_else_is_not_a_yes(monkeypatch):
    assert _ask(monkeypatch, R({"error": {"code": "rate_limit_exceeded", "message": "slow"}}, 429))[0][0] == "unknown"
    assert _ask(monkeypatch, R({"data": {}, "error": OK}))[0][0] == "unknown", "no session opened"
    bad = R({"error": {"code": "access_token_invalid", "message": "x"}}, 401)
    assert _ask(monkeypatch, bad, creator_error=bad)[0][0] == "unknown"


def test_an_account_that_only_offers_private_cannot_tell(monkeypatch):
    (ans, said), calls = _ask(monkeypatch, None, options=("SELF_ONLY",))
    assert ans == "unknown" and "Make the account public" in said and len(calls) == 1


def test_only_an_admins_own_account_is_ever_used(monkeypatch):
    from src.auth import users as user_store
    from src.publish import connections
    row = lambda uid, **k: types.SimpleNamespace(**{"user_id": uid, "platform": "tiktok", "last_error": "",
                                                    "expires_at": 0, **k})
    monkeypatch.setattr(user_store, "admin_ids", lambda: frozenset({"boss"}))
    monkeypatch.setattr(connections, "all_connections", lambda: [row("customer")])
    conn, todo = tp._owner_connection()
    assert conn is None and "connect your own TikTok" in todo
    monkeypatch.setattr(connections, "all_connections", lambda: [row("customer"), row("boss")])
    assert tp._owner_connection()[0].user_id == "boss"
    # An expired login is the running site's to refresh, never this script's.
    monkeypatch.setattr(connections, "all_connections", lambda: [row("boss", expires_at=100)])
    conn, todo = tp._owner_connection(now=1000)
    assert conn is None and "needs a refresh" in todo
    src = (ROOT / "scripts/tiktok_public.py").read_text()
    assert "ensure_fresh" not in src and ".refresh(" not in src


# ── the switch ───────────────────────────────────────────────────────────────

@pytest.fixture
def root(monkeypatch):
    monkeypatch.setattr(os, "geteuid", lambda: 0)
    monkeypatch.setattr(tp, "_as_the_site_reads_it", lambda: "True")
    monkeypatch.setattr(tp, "_open_to_everyone", lambda: True)


def _env(tmp_path, text="A=1\nTIKTOK_AUDITED=false\nB=2\n"):
    p = tmp_path / ".env"; p.write_text(text); os.chmod(p, 0o640)
    return p


def _run(env, *argv, ask=YES):
    did = []
    code = tp.main(list(argv), env_path=env, ask=ask, restart=lambda: (did.append("restart") or (True, "the site was restarted")),
                   tell=lambda: did.append("tell") or "told", untell=lambda: did.append("untell") or "")
    return code, did


def test_on_goes_live_tells_everyone_and_restarts(tmp_path, root, capsys):
    env = _env(tmp_path)
    assert _run(env, "on") == (0, ["tell", "restart"]), "the update has to be saved before the site comes back"
    assert env.read_text() == "A=1\nTIKTOK_AUDITED=true\nB=2\n"
    assert os.stat(env).st_mode & 0o777 == 0o640
    assert "DONE: TikTok is live" in capsys.readouterr().out


@pytest.mark.parametrize("ask", [NO, UNKNOWN])
def test_without_a_yes_from_tiktok_nothing_changes(tmp_path, root, capsys, ask):
    env = _env(tmp_path); before = env.read_text()
    assert _run(env, "on", ask=ask) == (1, [])
    assert env.read_text() == before and "NOTHING WAS CHANGED" in capsys.readouterr().out


def test_looking_and_checking_change_nothing(tmp_path, root, capsys):
    env = _env(tmp_path); before = env.read_text()
    assert _run(env, ask=lambda: pytest.fail("a plain look must not contact TikTok")) == (0, [])
    assert _run(env, "check") == (0, [])
    assert _run(env, "live") == (2, [])
    assert env.read_text() == before


def test_not_open_to_accounts_or_not_root_changes_nothing(tmp_path, root, monkeypatch, capsys):
    env = _env(tmp_path); before = env.read_text()
    monkeypatch.setattr(tp, "_open_to_everyone", lambda: False)
    assert _run(env, "on") == (1, [])
    monkeypatch.setattr(tp, "_open_to_everyone", lambda: True)
    monkeypatch.setattr(os, "geteuid", lambda: 1000)
    assert _run(env, "on") == (2, [])
    assert env.read_text() == before


def test_it_never_says_done_when_the_site_does_not_read_it(tmp_path, root, monkeypatch, capsys):
    monkeypatch.setattr(tp, "_as_the_site_reads_it", lambda: "False")
    assert _run(_env(tmp_path), "on")[0] == 1
    out = capsys.readouterr().out
    assert "NOT FINISHED" in out and "DONE" not in out


def test_off_never_needs_tiktok(tmp_path, root, monkeypatch):
    monkeypatch.setattr(tp, "_as_the_site_reads_it", lambda: "False")
    env = _env(tmp_path, "TIKTOK_AUDITED=true\n")
    assert _run(env, "off", ask=lambda: pytest.fail("asked")) == (0, ["untell", "restart"])
    assert env.read_text() == "TIKTOK_AUDITED=false\n"


def test_the_line_is_added_or_collapsed_to_one():
    assert tp.with_value("A=1", True) == "A=1\nTIKTOK_AUDITED=true\n"
    out = tp.with_value("TIKTOK_AUDITED=false\nA=1\nTIKTOK_AUDITED=false\n", True)
    assert out.count("TIKTOK_AUDITED") == 1 and tp.current(out) and "A=1" in out


# ── the update everyone sees ─────────────────────────────────────────────────

def test_everyone_is_told_once_and_it_can_be_taken_down(tmp_path, monkeypatch):
    from src.dashboard import announcements as ann
    monkeypatch.setattr(ann, "_FILE", tmp_path / "announcements.json")
    assert "is up for every account" in tp.announce()
    assert "not sent again" in tp.announce()
    rows = ann.active()
    assert len(rows) == 1 and rows[0]["kind"] == "update" and ann.for_user({"id": "anyone"}) == rows
    assert tp.unannounce() and ann.active() == []


def test_the_update_promises_nothing_the_app_does_not_do():
    assert len(tp.TITLE) <= 80 and len(tp.BODY) <= 1000
    assert "choose who can see it, and give it a time" in tp.BODY       # scheduling (2026-12-31)
    assert "so Autopilot does not post there" in tp.BODY
    assert "included with Pro and Studio" in tp.BODY
    from src.billing.plans import PLAN_LIMITS
    assert PLAN_LIMITS["pro"]["uploads"] and PLAN_LIMITS["studio"]["uploads"] and not PLAN_LIMITS["basic"]["uploads"]
    # The steps name real buttons.
    from src.dashboard.aurora_html import DASHBOARD_HTML as js
    assert "Post now" in js and "Who can view" in js
