"""Shared test isolation.

Some state lives in files resolved at import time from settings, which means a
test that forgets to redirect one writes to the REAL path under clips/. That is
not just untidy: the trial ledger is keyed on Twitch id and never forgets, so
one test recording "tw1" made a completely unrelated test fail on the next run
with 'expired' != 'trialing'. Order-dependent failures like that cost far more
to diagnose than they do to prevent.
"""

import pytest


@pytest.fixture(autouse=True)
def _isolate_trial_ledger(tmp_path, monkeypatch):
    """Point the trial ledger at a per-test file.

    Autouse on purpose. Any test that creates a Twitch user touches the ledger,
    which is most of the suite by now, and requiring each one to remember is how
    the leak happened in the first place.
    """
    from src.auth import trial_ledger
    monkeypatch.setattr(trial_ledger, "_LEDGER_FILE", tmp_path / "trials.json")


@pytest.fixture(autouse=True)
def _forget_wrong_passwords():
    """Wrong passwords are counted for an hour (src/auth/password_guard.py),
    and every test client has the same address."""
    from src.auth import password_guard
    password_guard.forget()
    yield
    password_guard.forget()


@pytest.fixture(autouse=True)
def _forget_shared_ledger_scans():
    """The admin pages keep a whole-ledger read for a minute
    (stream_stats._shared). A test must never be handed the previous test's."""
    from src.stats import stream_stats
    stream_stats.forget_scans()
    yield
    stream_stats.forget_scans()


@pytest.fixture(autouse=True)
def _isolate_vod_pins(tmp_path, monkeypatch):
    """A VOD scan pins what it was judged by (src/vod/analyzer.py, PIN_TTL_S);
    one test's scan of VOD "1" must not judge the next test's."""
    from src.vod import analyzer
    monkeypatch.setattr(analyzer, "_PINS_FILE", tmp_path / "vod_pins.json")


@pytest.fixture(autouse=True)
def _isolate_youtube_signin(tmp_path, monkeypatch):
    """The admin page saves YouTube's sign-in under clips/
    (src/ingestion/platform/youtube.py, page_cookies_path); a test must
    neither read a real one nor leave one behind."""
    from src.ingestion.platform import youtube
    monkeypatch.setattr(youtube, "page_cookies_path", lambda: tmp_path / "page_youtube_cookies.txt")
    # One read of a channel's page is shared for a while (PAGE_TTL_S); one
    # test's "chan" must not answer the next test's.
    monkeypatch.setattr(youtube, "_page_cache", {})
    monkeypatch.setattr(youtube, "last_blocked", {"at": 0.0, "reason": ""})


@pytest.fixture(autouse=True)
def _isolate_youtube_live_switch(tmp_path, monkeypatch):
    """Who is offered YouTube Live is a file under clips/ (src/youtube_live.py);
    every test starts with it off, and none leaves it on."""
    from src import youtube_live
    monkeypatch.setattr(youtube_live, "_path", lambda: tmp_path / "youtube_live.json")
    monkeypatch.setitem(youtube_live._cache, "key", None)
    monkeypatch.setitem(youtube_live._cache, "mode", "off")


@pytest.fixture(autouse=True)
def _isolate_youtube_tally(tmp_path, monkeypatch):
    """The Admin tile's YouTube upload tally (src/publish/youtube_quota.py) is
    a file under clips/; a test that posts to a fake YouTube must not add to
    the real one."""
    from src.publish import youtube_quota
    monkeypatch.setattr(youtube_quota, "_INDEX", tmp_path / "youtube_uploads.json")
