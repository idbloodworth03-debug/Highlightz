"""Scheduling a clip to TikTok (owner, 2026-12-31: "I want everyone on the pro
to be able to access scheduling to yt and tiktok").

YouTube already went out at its time. TikTok did not, because its rules make the
person choose, for each video, who can see it and the rest, and a scheduled card
had nowhere to put that. Now the clip's panel in the Scheduler asks, the card
carries the answer, and the clip goes out at its time. What these defend:

  1. every plan with the Scheduler can do it, and no other;
  2. the same choices are asked for and checked as when posting right away;
  3. it goes out at its time, once, with exactly those choices;
  4. it never goes to a TikTok account the choices were not made for;
  5. a clip ticked for TikTok without them says so, instead of reading "Posted"
     with TikTok left out;
  6. one person's slow TikTok does not hold up everybody else's posts.
"""

import asyncio
import time
from pathlib import Path

import pytest

from src.publish import connections, poster, providers, schedule as sched
from src.publish.providers import PostResult
from tests.test_post_now import PEOPLE, TIKTOK_OK, _conn, _fn, _page, env          # noqa: F401

PICKS = {**TIKTOK_OK, "privacy_level": "PUBLIC_TO_EVERYONE", "allow_comment": True}


@pytest.fixture
def posts(env, monkeypatch):                                                       # noqa: F811
    """The platforms, pretend: what was sent, to which account, with what."""
    out = []

    def send(platform):
        async def post(conn, path, size, caption, fmt, duration_s=0.0, **kw):
            out.append((platform, conn.account_id, kw.get("options")))
            return PostResult(url="https://x/" + platform, remote_id="1")
        return post
    for p in ("tiktok", "youtube"):
        monkeypatch.setattr(providers.get(p), "post", send(p))

    async def fresh(provider, conn):
        return None
    monkeypatch.setattr(providers, "ensure_fresh", fresh)
    return out


def _card(c, platforms, due=0.0, who="pro"):
    r = c.login(who).post("/publish/schedule", json={"upload_id": c.upload.id, "platforms": platforms, "due_at": due})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _choose(c, item, picks=PICKS, who="pro", **kw):
    return c.login(who).patch("/publish/schedule/" + item, json={"options": {"tiktok": picks}, **kw})


def _due(now=None):
    return asyncio.run(poster.post_due(now=now))


# ── 1-3. it works, for the plans that have it ────────────────────────────────

def test_a_pro_account_schedules_one_clip_to_both(env, posts):                      # noqa: F811
    _conn("pro", "tiktok"); _conn("pro", "youtube")
    later = time.time() + 3600
    it = _card(env, ["youtube", "tiktok"], later)
    env.sent.clear()
    r = _choose(env, it)
    assert r.status_code == 200, r.text
    # Every open tab hears about it, and only this account's.
    assert env.sent == [("schedule_updated", "pro")]
    assert _due() == 0 and posts == [], "it went out before its time"
    assert _due(later + 1) == 1
    assert [(p, a) for p, a, _ in posts] == [("youtube", "a"), ("tiktok", "a")]
    sent = posts[1][2]
    assert {k: sent[k] for k in PICKS} == {**PICKS, "commercial": False}
    card = sched.get(it, "pro")
    assert card.status == sched.POSTED and card.posted_on() == {"youtube", "tiktok"}
    assert _due(later + 60) == 0 and len(posts) == 2, "it went out twice"


def test_every_plan_with_the_scheduler_has_it():
    from src.billing.plans import PLAN_LIMITS
    assert [p for p, v in PLAN_LIMITS.items() if v["uploads"]] == ["pro", "studio"]


def test_a_plan_without_the_scheduler_does_not(env, posts):                         # noqa: F811
    _conn("pro", "tiktok")
    it = _card(env, ["tiktok"])
    assert _choose(env, it, who="starter").status_code == 403
    assert not sched.get(it, "pro").options


@pytest.mark.parametrize("edit,needle", [
    ({"privacy_level": ""}, "who can view"),
    ({"consent": False}, "usage confirmation"),
    ({"commercial": True}, "promotes yourself"),
])
def test_the_same_rules_as_posting_right_away(env, edit, needle):                   # noqa: F811
    _conn("pro", "tiktok")
    it = _card(env, ["tiktok"])
    r = _choose(env, it, {**PICKS, **edit})
    assert r.status_code == 400 and needle in r.json()["detail"].lower(), r.text
    assert not sched.get(it, "pro").options


def test_only_with_tiktok_connected_and_open_to_the_account(env, monkeypatch):      # noqa: F811
    it = _card(env, ["tiktok"])
    r = _choose(env, it)
    assert r.status_code == 400 and "not connected" in r.json()["detail"]
    _conn("pro", "tiktok")
    from src.dashboard import api
    monkeypatch.setattr(api.settings, "public_platforms", "youtube")
    assert _choose(env, it).status_code == 403


def test_changing_the_time_or_the_caption_keeps_the_choices(env, posts):            # noqa: F811
    _conn("pro", "tiktok")
    it = _card(env, ["tiktok"], time.time() + 60)
    _choose(env, it)
    moved = time.time() + 7200
    assert env.login("pro").patch("/publish/schedule/" + it, json={"due_at": moved, "caption": "new"}).status_code == 200
    assert _due(moved - 60) == 0
    assert _due(moved + 1) == 1 and posts[0][2]["privacy_level"] == "PUBLIC_TO_EVERYONE"


# ── 4. the account they were made for ────────────────────────────────────────

def test_another_tiktok_account_connected_since_is_not_posted_to(env, posts):       # noqa: F811
    _conn("pro", "tiktok"); _conn("pro", "youtube")
    it = _card(env, ["tiktok", "youtube"], time.time() - 1)
    _choose(env, it)
    connections.save(connections.Connection(user_id="pro", platform="tiktok", account_id="somebody-else",
                                            account_name="Other", access_token="AT", refresh_token="RT"))
    assert _due() == 1
    assert [p for p, _, _ in posts] == ["youtube"]
    row = sched.get(it, "pro").results["tiktok"]
    assert row["status"] == sched.R_FAILED and "different TikTok account" in row["error"]
    # Chosen again, for this one: it goes, and YouTube is not posted to twice.
    assert _choose(env, it).status_code == 200
    asyncio.run(poster.post_item(sched.reset_for_retry(it, "pro")))
    assert [(p, a) for p, a, _ in posts] == [("youtube", "a"), ("tiktok", "somebody-else")]


# ── 5. nothing is left out in silence ────────────────────────────────────────

def test_tiktok_ticked_without_the_choices_says_so_on_the_card(env, posts):         # noqa: F811
    _conn("pro", "tiktok"); _conn("pro", "youtube")
    it = _card(env, ["youtube", "tiktok"], time.time() - 1)
    assert _due() == 1 and [p for p, _, _ in posts] == ["youtube"]
    card = sched.get(it, "pro")
    assert card.status == sched.FAILED                                   # "Needs attention", not "Posted"
    assert card.results["youtube"]["status"] == sched.R_POSTED
    assert "choose who can see it on TikTok" in card.results["tiktok"]["error"]
    assert _due() == 0 and len(posts) == 1


def test_a_login_that_ran_out_says_so_too(env, posts):                              # noqa: F811
    _conn("pro", "tiktok"); _conn("pro", "youtube")
    it = _card(env, ["youtube", "tiktok"], time.time() - 1)
    _choose(env, it)
    connections.set_error("pro", "tiktok", "Your TikTok connection has expired. Connect it again.")
    _due()
    assert "needs reconnecting" in sched.get(it, "pro").results["tiktok"]["error"]


def test_without_tiktok_connected_it_stays_a_card_they_post_by_hand(env, posts):    # noqa: F811
    _conn("pro", "youtube")
    it = _card(env, ["youtube", "tiktok"], time.time() - 1)
    _due()
    assert "tiktok" not in sched.get(it, "pro").results


def test_the_missing_choices_do_not_cost_youtube_its_retry(env, posts, monkeypatch):  # noqa: F811
    _conn("pro", "tiktok"); _conn("pro", "youtube")
    works = providers.get("youtube").post

    async def quota(*a, **k):
        raise providers.ProviderError("quota", retryable=True)
    monkeypatch.setattr(providers.get("youtube"), "post", quota)
    now = time.time()
    it = _card(env, ["youtube", "tiktok"], now - 1)
    _due(now)
    monkeypatch.setattr(providers.get("youtube"), "post", works)
    assert _due(now + poster.RETRY_AFTER_S + 5) == 1
    assert sched.get(it, "pro").results["youtube"]["status"] == sched.R_POSTED


# ── 6. several accounts at the same time ─────────────────────────────────────

def test_one_slow_post_does_not_hold_up_the_others(env, monkeypatch):               # noqa: F811
    order, release_a = [], asyncio.Event

    async def go():
        gate, busy, most = release_a(), 0, 0

        async def slow(item, notify=None):
            nonlocal busy, most
            busy += 1; most = max(most, busy)
            if item.user_id == "a":
                await gate.wait()
            else:
                await asyncio.sleep(0)
            order.append((item.user_id, item.filename)); busy -= 1
            if item.user_id == "e":
                gate.set()
        monkeypatch.setattr(poster, "post_item", slow)
        monkeypatch.setattr(poster, "auto_platforms", lambda i: ["youtube"])
        for u in "aabcde":
            sched.add(u, "up", f"{u}{len(order)}.mp4", "", ["youtube"], time.time() - 5)
        return await asyncio.wait_for(poster.post_due(), 5), most
    n, most = asyncio.run(go())
    assert n == 6 and [u for u, _ in order][-2:] == ["a", "a"], order
    assert 1 < most <= poster.ACCOUNTS_AT_ONCE


def test_a_clip_removed_while_it_waits_its_turn_is_not_posted(env, monkeypatch):    # noqa: F811
    went = []

    async def post(item, notify=None):
        went.append(item.filename)
        for other in list(sched.for_user("a")):
            if other.id != item.id:
                sched.remove(other.id, "a")
    monkeypatch.setattr(poster, "post_item", post)
    monkeypatch.setattr(poster, "auto_platforms", lambda i: ["youtube"])
    sched.add("a", "up", "first.mp4", "", ["youtube"], time.time() - 9)
    sched.add("a", "up", "second.mp4", "", ["youtube"], time.time() - 5)
    assert _due() == 1 and went == ["first.mp4"]


# ── the screen ───────────────────────────────────────────────────────────────

def test_the_panel_asks_and_says_what_was_chosen():
    page = _page()
    panel = _fn(page, "ScheduleDrawer")
    assert "options: {tiktok: t.options}" in panel
    assert "disabled={!!t.ttWhy || ttBusy}" in panel                     # no choices, no button
    assert "item.due_at ? 'Schedule for TikTok' : 'Save for TikTok'" in panel
    assert "TikTok is set" in panel and "{tiktokSays(item.options.tiktok)}" in panel
    assert "'/publish/connect/tiktok'" in panel or 'href="/publish/connect/tiktok"' in panel
    # The week marks a clip still waiting for them, and a clip given its first
    # time with nowhere to go opens so its owner can say where.
    assert "if (tiktokWaits(it, connections)) return 'setup';" in page and "setup:'Finish TikTok'" in page
    assert "tiktokWaits(it, connections))) setOpenId(id);" in _fn(page, "ScheduleScreen")
    # A panel taller than the screen scrolls; it used to squash the caption box.
    assert ".sc-dr-body > *{flex-shrink:0}" in page


def test_autopilot_still_never_posts_there():
    from src import autopilot as ap
    from src.publish import release
    assert "tiktok" not in ap.AUTO_PLATFORMS and "tiktok" not in release.AUTO
    assert ap.normalize({"platforms": ["tiktok", "youtube"]})["platforms"] == ["youtube"]


def test_what_tiktok_is_told_is_what_the_app_does():
    doc = " ".join(Path("docs/tiktok-submission.md").read_text().split())
    assert "## Update for TikTok: scheduled posts (2026-12-31)" in doc
    assert "on a schedule, or in bulk" not in doc and "no automatic or scheduled" not in doc
    assert "Autopilot never posts" in doc
