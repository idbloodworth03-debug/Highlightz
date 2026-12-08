"""
Highlights outrank triggered clips on the free tier.

ON DEDUPLICATION, WHICH IS NOT WHAT IT MIGHT LOOK LIKE HERE. A wider window for
Highlight-vs-Highlight shipped alongside this and was reverted the next day on
the owner's call. The reasoning for it was sound — a Highlight is timestamped
when a VIEWER pressed clip, so two people catching one play are routinely 60-90s
apart — but a wider window also swallows genuinely separate moments, and the
preference is to keep those and tolerate the occasional duplicate pair.

The dedup tests below therefore pin the 45s position DELIBERATELY, including
the case that now lands twice. They are there so the two constants cannot drift
apart again without somebody deciding to.

WHAT MAKES THE EVICTION HALF DELICATE. Automatic deletion of a user's pending
clips was removed in 2026-08-03 precisely because a full queue silently
destroying work is hostile, and this puts a narrow version of it back. Every
one of those constraints is a test here: it only displaces a TRIGGERED clip,
only for a Highlight, only on free, only the weakest one, only while there is
something to displace, and it tells the open tab. Any of those slipping is the
old bad behaviour returning under a new name.
"""

import pytest

from src.billing import plans
from src.dashboard import api


NOW = 1_800_000_000.0

PEOPLE = {
    "freebie": {"id": "freebie", "subscription_status": "none", "plan": "free"},
    "starter": {"id": "starter", "subscription_status": "active", "plan": "starter"},
    "pro":     {"id": "pro", "subscription_status": "active", "plan": "pro"},
}

FREE_PENDING = plans.PLAN_LIMITS["free"]["max_pending"]
FREE_SUGGEST = plans.PLAN_LIMITS["free"]["max_suggested"]


@pytest.fixture
def store(monkeypatch):
    from src.auth import users as user_store
    monkeypatch.setattr(user_store, "get_by_id", lambda uid: PEOPLE.get(uid))
    monkeypatch.setattr(api, "_save_clips", lambda: None)
    monkeypatch.setattr(api, "increment_clip_counter", lambda *a, **k: None)
    monkeypatch.setattr(api, "_delete_clip_file", lambda c: None)

    sent = []

    async def _capture(msg, user_id=None):
        sent.append(msg)
    monkeypatch.setattr(api, "broadcast", _capture)

    async def _noop(*a, **k):
        return None
    monkeypatch.setattr(api, "notify_clip_missed", _noop)

    from src.stats import stream_stats
    monkeypatch.setattr(stream_stats, "record", lambda *a, **k: None)

    api._clips.clear()
    yield sent
    api._clips.clear()


def _put(uid, cid, *, suggested=False, score=50.0, ts=NOW, channel="lacy"):
    api._clips[cid] = {"id": cid, "user_id": uid, "channel": channel,
                       "status": "pending", "suggested": suggested,
                       "trigger_score": score, "created_at": ts,
                       "platform": "twitch"}
    return api._clips[cid]


def _new(uid, cid, *, suggested=False, score=50.0, ts=NOW, channel="lacy"):
    return {"id": cid, "user_id": uid, "channel": channel, "status": "pending",
            "suggested": suggested, "trigger_score": score, "created_at": ts,
            "platform": "twitch"}


def _fill(uid, n, *, suggested=False, score=50.0, channel="lacy", start=0):
    """n pending clips, spaced far enough apart to never trip the dedup."""
    for i in range(n):
        _put(uid, f"{'s' if suggested else 't'}{start + i}", suggested=suggested,
             score=score, ts=NOW - (i + 1) * 10_000, channel=channel)


# ── the eviction ─────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_a_highlight_takes_a_slot_when_its_own_budget_is_full(store):
    """The whole point. Free holds five Highlights; a sixth used to be dropped
    while twenty triggered clips sat next to it."""
    _fill("freebie", FREE_SUGGEST, suggested=True)
    _fill("freebie", 3, suggested=False, score=60.0)
    await api.notify_clip_ready(_new("freebie", "hot", suggested=True, ts=NOW))
    assert "hot" in api._clips
    assert sum(1 for c in api._clips.values() if c.get("suggested")) == FREE_SUGGEST + 1


@pytest.mark.asyncio
async def test_the_weakest_triggered_clip_is_the_one_displaced(store):
    """NOT the oldest. Displacing by age eventually throws away a 95 to make
    room, which loses on the very measure this is meant to serve."""
    _fill("freebie", FREE_SUGGEST, suggested=True)
    _put("freebie", "great", score=95.0, ts=NOW - 50_000)   # oldest, best
    _put("freebie", "weak", score=51.0, ts=NOW - 10_000)    # newest, worst
    await api.notify_clip_ready(_new("freebie", "hot", suggested=True))
    assert "weak" not in api._clips
    assert "great" in api._clips


@pytest.mark.asyncio
async def test_the_older_clip_loses_a_tie_on_score(store):
    _fill("freebie", FREE_SUGGEST, suggested=True)
    _put("freebie", "older", score=60.0, ts=NOW - 90_000)
    _put("freebie", "newer", score=60.0, ts=NOW - 10_000)
    await api.notify_clip_ready(_new("freebie", "hot", suggested=True))
    assert "older" not in api._clips and "newer" in api._clips


@pytest.mark.asyncio
async def test_it_stops_once_the_queue_is_all_highlights(store):
    """The bound. Without it this is unbounded eviction wearing a new hat."""
    _fill("freebie", FREE_SUGGEST, suggested=True)
    await api.notify_clip_ready(_new("freebie", "hot", suggested=True))
    assert "hot" not in api._clips, "nothing was left to displace"


@pytest.mark.asyncio
async def test_a_triggered_clip_never_displaces_anything(store):
    """Priority runs one way. A triggered clip hitting its own cap is dropped
    exactly as before — this feature must not become general eviction."""
    _fill("freebie", FREE_PENDING, suggested=False, score=60.0)
    _put("freebie", "s0", suggested=True, ts=NOW - 500_000)
    before = set(api._clips)
    await api.notify_clip_ready(_new("freebie", "another", score=99.0))
    assert "another" not in api._clips
    assert set(api._clips) == before, "a triggered clip evicted something"


@pytest.mark.asyncio
@pytest.mark.parametrize("uid", ["starter", "pro"])
async def test_paid_tiers_do_not_evict(store, uid):
    """They have room for both and never need the trade. Eviction there would
    be destroying a clip somebody is paying to keep."""
    cap = plans.PLAN_LIMITS[PEOPLE[uid]["plan"]]["max_suggested"]
    if cap >= plans.UNLIMITED_PENDING:
        # Unlimited Highlight clips (Pro, 2026-12-08): never full, so a new
        # one simply lands and nothing is taken to make room. (Filling a
        # billion first is not a test, it is an out-of-memory.)
        _put(uid, "t_keep", score=10.0, ts=NOW - 10_000)
        await api.notify_clip_ready(_new(uid, "hot", suggested=True))
        assert "t_keep" in api._clips and "hot" in api._clips
        return
    _fill(uid, cap, suggested=True)
    _put(uid, "t_keep", score=10.0, ts=NOW - 10_000)
    await api.notify_clip_ready(_new(uid, "hot", suggested=True))
    assert "t_keep" in api._clips
    assert "hot" not in api._clips


@pytest.mark.asyncio
async def test_only_this_users_clips_are_ever_touched(store):
    """Eviction reads the shared clip store. Scoping it by user is the only
    thing stopping one account's Highlight from deleting another's clip."""
    _fill("freebie", FREE_SUGGEST, suggested=True)
    _put("pro", "someone_elses", score=1.0, ts=NOW - 99_000)
    await api.notify_clip_ready(_new("freebie", "hot", suggested=True))
    assert "someone_elses" in api._clips


@pytest.mark.asyncio
async def test_an_approved_clip_is_never_displaced(store):
    """Only the pending queue is under pressure. An approved clip is something
    the user has already decided to keep."""
    _fill("freebie", FREE_SUGGEST, suggested=True)
    kept = _put("freebie", "approved", score=1.0, ts=NOW - 99_000)
    kept["status"] = "approved"
    await api.notify_clip_ready(_new("freebie", "hot", suggested=True))
    assert "approved" in api._clips
    assert "hot" not in api._clips, "an approved clip was treated as displaceable"


@pytest.mark.asyncio
async def test_the_open_tab_is_told_about_the_eviction(store):
    """Realtime contract. Without this the queue shows a clip that is no longer
    there until the user reloads — and 'refresh to see it' is a bug."""
    _fill("freebie", FREE_SUGGEST, suggested=True)
    _put("freebie", "weak", score=20.0, ts=NOW - 10_000)
    await api.notify_clip_ready(_new("freebie", "hot", suggested=True))
    events = [m["event"] for m in store]
    assert "clip_removed" in events
    assert events.index("clip_removed") < events.index("clip_ready"), \
        "the arrival was announced before the departure"
    removed = next(m for m in store if m["event"] == "clip_removed")
    assert removed["clip_id"] == "weak"


@pytest.mark.asyncio
async def test_the_evicted_clips_file_is_cleaned_up(store, monkeypatch):
    """It is disk nothing can free through the UI once the record is gone."""
    deleted = []
    monkeypatch.setattr(api, "_delete_clip_file", lambda c: deleted.append(c["id"]))
    _fill("freebie", FREE_SUGGEST, suggested=True)
    _put("freebie", "weak", score=20.0, ts=NOW - 10_000)
    await api.notify_clip_ready(_new("freebie", "hot", suggested=True))
    assert deleted == ["weak"]


# ── the duplicates ───────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_two_clips_of_the_same_moment_land_once(store):
    """Inside the window, whatever kind they are."""
    _put("freebie", "first", suggested=True, ts=NOW)
    await api.notify_clip_ready(
        _new("freebie", "second", suggested=True, ts=NOW + 30))
    assert "second" not in api._clips


@pytest.mark.asyncio
async def test_the_window_is_the_same_for_every_clip_type(store):
    """A WIDER HIGHLIGHT WINDOW WAS TRIED AND REVERTED (owner's call). This
    pins the position that replaced it, so the two constants cannot silently
    drift apart again: a Highlight 90s after another one LANDS, because
    widening the window to catch that pair also swallows genuinely separate
    moments, and the preference is to keep those.

    The cost is stated rather than hidden: some duplicate pairs get through.
    If they become the bigger annoyance, _DEDUP_WINDOW is the number to raise."""
    _put("freebie", "hl_first", suggested=True, ts=NOW)
    await api.notify_clip_ready(_new("freebie", "hl_late", suggested=True, ts=NOW + 90))
    assert "hl_late" in api._clips

    _put("freebie", "t_first", suggested=False, ts=NOW + 10_000)
    await api.notify_clip_ready(_new("freebie", "t_late", ts=NOW + 10_090))
    assert "t_late" in api._clips


@pytest.mark.asyncio
async def test_clips_far_enough_apart_are_still_two_moments(store):
    _put("freebie", "first", suggested=True, ts=NOW)
    await api.notify_clip_ready(
        _new("freebie", "later", suggested=True, ts=NOW + 400))
    assert "later" in api._clips


@pytest.mark.asyncio
async def test_a_highlight_is_still_deduped_against_our_own_clip(store):
    """If the detector already caught the moment, the crowd's version of it is
    a duplicate — at the narrow window, since ours is timestamped when it
    fired."""
    _put("freebie", "ours", suggested=False, ts=NOW)
    await api.notify_clip_ready(_new("freebie", "theirs", suggested=True, ts=NOW + 20))
    assert "theirs" not in api._clips


@pytest.mark.asyncio
async def test_a_different_channel_is_never_a_duplicate(store):
    _put("freebie", "on_lacy", suggested=True, ts=NOW, channel="lacy")
    await api.notify_clip_ready(
        _new("freebie", "on_marlon", suggested=True, ts=NOW + 5, channel="marlon"))
    assert "on_marlon" in api._clips


@pytest.mark.asyncio
async def test_another_users_clip_is_never_a_duplicate(store):
    """Two people watching one channel each get their own copy — the dedup is
    about one queue holding a moment twice, not about the moment existing."""
    _put("pro", "theirs", suggested=True, ts=NOW)
    await api.notify_clip_ready(_new("freebie", "mine", suggested=True, ts=NOW + 5))
    assert "mine" in api._clips


# ── the source-side guard ────────────────────────────────────────────────────

def test_the_resuggest_guard_uses_the_clustering_window():
    """One constant again, after the split was reverted. Pinned so a future
    change to one of these jobs is a deliberate split rather than a quiet
    widening of the other — CLUSTER_SECS also decides what gets grouped INTO a
    moment, and widening that merges separate plays and loses one."""
    from src.trigger import suggested_clips as sc
    buf = sc.SuggestionBuffer("lacy")
    buf._emitted_moments.append(NOW)
    assert buf._already_suggested_moment(NOW + sc.CLUSTER_SECS - 1) is True
    assert buf._already_suggested_moment(NOW + sc.CLUSTER_SECS + 1) is False


def test_free_is_the_only_tier_with_highlight_priority():
    assert plans.PLAN_LIMITS["free"]["highlight_priority"] is True
    for tier in ("starter", "pro", "locked"):
        assert plans.PLAN_LIMITS[tier]["highlight_priority"] is False, tier
