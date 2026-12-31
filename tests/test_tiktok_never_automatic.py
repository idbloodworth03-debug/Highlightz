"""Nothing goes to TikTok without its owner's own choices for that video.

TikTok's Direct Post rules put the choices (who can view, comments/duets/
stitches, commercial-content disclosure, the music-usage agreement) on the
person for EACH post. They make them on the posting screen, or, since
2026-12-31, on the clip's panel in the Scheduler for a clip that goes out at a
time (tests/test_tiktok_scheduling.py). Without them nothing posts there: not
Autopilot, not the due-time worker, not a retry, not a "Post now" on a card.

What these defend:
  1. `poster.auto_platforms` skips TikTok unless the item carries the person's
     own TikTok choices (`options["tiktok"]`);
  2. Autopilot's saved config can no longer list TikTok (old configs are cleaned);
  3. the "time to post" nudge still reaches the person for a scheduled TikTok;
  4. Autopilot's screen does not offer TikTok, and the Scheduler's panel calls
     it "Auto" only once those choices are made.
"""

import time

import pytest

from src import autopilot as ap
from src.publish import connections, poster, schedule as sched


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    # The poster only posts to a platform that is OPEN to the account
    # (PUBLIC_PLATFORMS; tests/test_posting_gate.py). These tests are about
    # what it does once it may post, so every platform is open here.
    from config.settings import settings as _settings
    monkeypatch.setattr(_settings, "public_platforms", "youtube,tiktok,instagram")
    monkeypatch.setattr(connections, "_INDEX", tmp_path / "publish_connections.json")
    connections._conns.clear(); connections._loaded = False
    monkeypatch.setattr(sched, "_INDEX", tmp_path / "schedule.json")
    sched._items.clear(); sched._loaded = False
    for p in ("tiktok", "instagram"):
        connections.save(connections.Connection(
            user_id="u1", platform=p, account_id="a", account_name="Nova",
            access_token="AT", refresh_token="RT"))
    yield
    connections._conns.clear(); connections._loaded = False
    sched._items.clear(); sched._loaded = False


def _item(**kw):
    return sched.add("u1", "up1", "clip.mp4", "cap", ["tiktok", "instagram"],
                     time.time() - 5, **kw)


def test_a_scheduled_item_without_the_choices_is_not_posted_to_tiktok():
    assert poster.auto_platforms(_item()) == ["instagram"]


def test_an_autopilot_item_is_never_posted_to_tiktok_automatically():
    assert poster.auto_platforms(_item(source="autopilot")) == ["instagram"]


def test_tiktok_only_posts_when_the_person_chose_its_options():
    opts = {"tiktok": {"privacy_level": "SELF_ONLY", "consent": True}}
    assert poster.auto_platforms(_item(options=opts)) == ["tiktok", "instagram"]


def test_a_tiktok_only_item_has_nothing_to_post_automatically():
    it = sched.add("u1", "up1", "clip.mp4", "cap", ["tiktok"], time.time() - 5)
    assert poster.auto_platforms(it) == []


def test_autopilot_config_drops_tiktok():
    c = ap.normalize({"platforms": ["tiktok", "youtube", "instagram"]})
    assert c["platforms"] == ["youtube", "instagram"]
    assert "tiktok" not in ap.AUTO_PLATFORMS


def test_the_due_nudge_still_reaches_a_scheduled_tiktok():
    import inspect
    from src.dashboard import api
    src = inspect.getsource(api.schedule_due_task)
    assert 'auto_ok - {"tiktok"}' in src


def test_the_screens_do_not_offer_tiktok_as_automatic():
    from src.dashboard import aurora_html
    page = aurora_html.DASHBOARD_HTML
    ap_screen = page[page.index("function AutopilotSection("):]
    ap_screen = ap_screen[:ap_screen.index("\nfunction ", 10)]
    assert "c.id !== 'tiktok'" in ap_screen
    assert "TikTok is posted by you, not by Autopilot" in ap_screen
    drawer = page[page.index("function ScheduleDrawer("):]
    drawer = drawer[:drawer.index("\nfunction ", 10)]
    assert "canPostTo(c) && (c.id !== 'tiktok' || ttSet)" in drawer
