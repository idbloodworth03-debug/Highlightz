"""Two landing-page fixes (owner, 2026-12-08): "fix the highlightz clip
description on the landing page since you can get them from kick now as well
also fix the yt shorts now and say its fully live with tiktok and instagram
coming soon".

Held here, in the production state (YouTube and TikTok open, YouTube public,
TikTok's Direct Post audit pending): the public pages call YouTube Shorts
fully live and TikTok and Instagram coming soon, everywhere, with no page
still offering TikTok as live; with TikTok the only platform open the old
copy stands; and Highlight clips are said to come from Kick too exactly while
Kick Highlights can run (clip fetching on).
"""

from __future__ import annotations

import pytest

from src.dashboard import api
from src.publish import release


@pytest.fixture
def prod(monkeypatch):
    s = api.settings
    monkeypatch.setattr(s, "public_platforms", "tiktok,youtube")
    monkeypatch.setattr(s, "uploads_enabled", True)
    monkeypatch.setattr(s, "youtube_audited", True)
    monkeypatch.setattr(s, "tiktok_audited", False)
    return s


def test_tiktok_is_coming_soon_while_its_posts_can_only_be_private(prod):
    assert release.live_platforms() == ("youtube", "tiktok")
    assert release.advertised_live() == ("youtube",)
    assert release.advertised_held()[:2] == ("tiktok", "instagram")


def test_once_tiktok_is_audited_it_is_live_again(prod, monkeypatch):
    monkeypatch.setattr(prod, "tiktok_audited", True)
    assert release.advertised_live() == ("youtube", "tiktok")


def test_with_tiktok_the_only_platform_open_nothing_changes(prod, monkeypatch):
    monkeypatch.setattr(prod, "public_platforms", "tiktok")
    assert release.advertised_live() == ("tiktok",)


def _text(html: str) -> str:
    import re
    return re.sub(r"<[^>]+>", "", html)


def test_the_pill_says_shorts_is_fully_live(prod):
    pill = _text(api._proof_youtube())
    assert "Posting to YouTube Shorts is fully live" in pill
    assert "TikTok and Instagram coming soon" in pill


def test_on_a_phone_the_pill_is_short(prod):
    """.proof-new-k is hidden at 520px and under: what is left is one line."""
    import re
    phone = re.sub(r'<span class="proof-new-k">.*?</span>', "", api._proof_youtube())
    assert _text(phone).strip() == "New YouTube Shorts fully live &rarr;"


def test_the_pill_names_tiktok_once_its_posts_go_out_public(prod, monkeypatch):
    """Owner, 2026-12-31: "tiktok has been accepted ... announce it everywhere".
    Turning the switch on used to drop TikTok from "coming soon" and say
    nothing else, because the pill named only what is posted by itself."""
    import re
    monkeypatch.setattr(prod, "tiktok_audited", True)
    pill = api._proof_youtube()
    assert "Posting to YouTube Shorts and TikTok is fully live" in _text(pill)
    assert "Instagram coming soon" in _text(pill) and "TikTok and Instagram" not in _text(pill)
    phone = re.sub(r'<span class="proof-new-k">.*?</span>', "", pill)
    assert _text(phone).strip() == "New Shorts and TikTok fully live &rarr;"


def test_no_fully_live_while_youtube_uploads_land_private(prod, monkeypatch):
    monkeypatch.setattr(prod, "youtube_audited", False)
    pill = api._proof_youtube()
    assert "fully live" not in pill and "now posts to YouTube Shorts" in pill


def test_the_scheduler_copy_holds_tiktok_with_instagram(prod):
    assert api._rel_held_sentence() == "Posting to TikTok and Instagram is coming soon. "
    faq = api._faq()
    assert "For TikTok you choose who can see each clip" not in faq
    assert "YouTube channel you connect as a Short" in faq
    assert "TikTok may land a post as private" not in faq
    assert "Posting to TikTok and Instagram is coming soon." in faq


def test_the_compare_and_tutorial_pages_agree(prod):
    import importlib
    from src.dashboard import compare_content, tutorial_content
    assert compare_content._tiktok_live() is False
    assert tutorial_content._tiktok_named() is False


@pytest.mark.parametrize("fetch, says, not_says", [
    (True, "Highlight clips come from both Twitch and Kick.", "Twitch-only"),
    (False, "Highlight clips are Twitch-only.", "both Twitch and Kick"),
])
def test_highlight_clips_come_from_kick_while_they_can(monkeypatch, fetch, says, not_says):
    monkeypatch.setattr(api.settings, "clip_fetch_enabled", fetch)
    faq = api._faq()
    assert says in faq and not_says not in faq
    assert ("hosted by Twitch or Kick" in faq) is fetch


def test_the_kick_card_placeholder_is_always_filled():
    assert "<!--KICK_HL-->" not in api.LANDING_HTML
