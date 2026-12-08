"""A Kick clip's card arrives with its video (owner, 2026-12-08: "when a clip
lands it has like 5-10 seconds before I can view it").

A Kick clip is only the file the stream worker cuts, so its card used to
appear at the trigger and sit on "Cutting the video now" until the cut landed.
It is now stored once the cut is whole, the way the Twitch fallback stores a
recording, and the tab is told it has a file. The clip queue below is the REAL
run_clip_processor, driven by the Twitch-fallback rig.
"""

import src.main as M
from tests.test_twitch_file_fallback import _job, rig  # noqa: F401  (the fixture)


def test_a_kick_card_waits_for_its_video(rig):
    seen = rig([_job("k", channel="tjr", platform="kick")], {}, lands=["k"], lands_after=0.08)
    assert [c["id"] for c in seen["stored"]] == ["k"]
    # Counted in flight while it waited, so the queue cap held.
    assert seen["in_flight"] == [{"u1": 1}]
    # The tab is told the video is there, and the record gets the cut's cue.
    assert ("clip_file_ready", "u1", "") in seen["said"]
    assert seen["cues"] == ["k"] and seen["discarded"] == []
    assert M._twitch_in_flight == {}


def test_no_video_means_no_card(rig):
    seen = rig([_job("k", channel="tjr", platform="kick")], {}, lands=[])
    assert seen["stored"] == [] and seen["discarded"] == ["k"]
    assert any("couldn't be captured" in m for _e, _u, m in seen["said"])
    assert M._twitch_in_flight == {}


def test_the_clip_button_is_not_held(rig):
    """No stream worker cuts a file for a manual job, so waiting for one would
    only lose it."""
    seen = rig([_job("m", channel="tjr", platform="kick", manual=True)], {}, lands=[])
    assert [c["id"] for c in seen["stored"]] == ["m"]


def test_the_queue_is_not_held_while_a_kick_clip_waits(rig):
    """Off the queue: the next job is handled while the first one's cut is
    still running."""
    seen = rig([_job("k1", channel="tjr", platform="kick"), _job("t", channel="other")],
               {}, lands=["k1"], lands_after=0.1)
    assert seen["asked"] == ["k1", "t"]
    assert [c["id"] for c in seen["stored"]] == ["t", "k1"]


def test_a_twitch_fallback_card_is_told_its_video_is_there_too(rig):
    from tests.test_twitch_file_fallback import NOT_ALLOWED
    seen = rig([_job("a")], {"a": NOT_ALLOWED}, lands=["a"])
    assert [c["id"] for c in seen["stored"]] == ["a"]
    assert ("clip_file_ready", "u1", "") in seen["said"]
