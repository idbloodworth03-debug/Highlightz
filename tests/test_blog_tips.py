"""The clipping tips, and Reach.

Owner, 2026-12-08: "lets also add a clipping tips part in the blog. Make this
combined with the how to make money part. Also try to find some other sites
you can use to make money clipping and mention ours as a place to earn at I
know the site Reach is a pretty big one ... Adding a hook ... Blurred
background ... Captions ... Creative thumbnails, the actual caption in the
comments and trendy hashtags ... how the different algorithms work on each
site and explain best times to post, how many to post a day ... Tell them
they can use our own editor to make these or use free ones like capcut,
davinci resolve or the in app ones."

Then, 2026-12-21: "get rid of the clipping advice on the blog page and only
talk about tools on there. put all clipping advice in teh school". The money
guide with the tips in it moved into the Clipping School's lessons, and its
address redirects to the course.

Pinned: every one of those tips is still taught, now in the school; the
editor is described and pictured only once it is out; our campaigns are among
the places to earn while they are open; Reach is the right Reach and is held to
the same eight questions as every platform; the old guide's address lands on
the course.
"""

import re

import pytest
from fastapi.testclient import TestClient

from src.dashboard import api
from src.dashboard import blog_content as B
from src.dashboard import blog_html as H
from src.dashboard import learn_html as LH

client = TestClient(api.app)

# Where each part of the old money guide is taught now.
TIP_LESSONS = ("how-clippers-get-paid", "pick-a-campaign", "edit-for-the-phone",
               "how-the-algorithms-work", "post-it-right")


@pytest.fixture
def shipped(monkeypatch):
    from src.dashboard import compare_content

    def set_(on: bool):
        monkeypatch.setattr(compare_content, "_shipped", lambda: on)
    return set_


def _heads(html: str) -> list:
    return re.findall(r'<h2 id="[^"]*">([^<]+)</h2>', html)


def _school() -> str:
    return "".join(LH.render_lesson(s) for s in TIP_LESSONS)


def test_the_school_covers_everything_the_owner_listed(shipped):
    shipped(True)
    html = _school()
    heads = _heads(html)
    for h in ("The four routes", "What 1,000 views is worth", "Where campaigns are",
              "The marketplaces, one line each", "1. Open on a hook", "2. Fill the phone",
              "3. Captions for the sound off", "What to edit with",
              "The cover, the caption, the hashtags", "How each app decides who sees a clip",
              "When to post", "How often"):
        assert h in heads, f"missing section: {h}"
    for what in ("TikTok", "YouTube Shorts", "Instagram Reels", "CapCut", "DaVinci Resolve",
                 "Edits app", "hashtags", "pin your own one-line take", "Buffer", "Sprout Social",
                 "Metricool", "three to five posts a week", "Reach", "Content Rewards",
                 "Promote.fun"):
        assert what in html, what


def test_the_editor_is_shown_and_pictured_only_once_it_is_out(shipped):
    shipped(True)
    on = LH.render_lesson("edit-for-the-phone")
    for f in ("editor-hook.webp", "editor-blur-bars.webp", "editor-captions.webp"):
        assert "/static/blog/" + f in on
    assert "press Hook here" in on and "Blur Bars style" in on and "Add captions listens" in on
    shipped(False)
    off = LH.render_lesson("edit-for-the-phone")
    assert "/static/blog/editor-" not in off
    assert "Clip Editor" not in off, "the editor is pitched before it is out"
    # The tips themselves stay: they are how to do it anywhere.
    assert "Open on a hook" in off and "CapCut" in off


def test_our_campaigns_are_a_place_to_earn_while_they_are_open(monkeypatch):
    monkeypatch.setattr(B, "_campaigns_on", lambda: True)
    monkeypatch.setattr(B, "_requests_on", lambda: False)
    assert 'href="/blog/' + B.CAMPAIGNS_SLUG + '"' in LH.render_lesson("pick-a-campaign")
    monkeypatch.setattr(B, "_campaigns_on", lambda: False)
    assert "/blog/" + B.CAMPAIGNS_SLUG not in LH.render_lesson("pick-a-campaign"), \
        "ours is offered while campaigns are closed"


def test_reach_is_reach_clipping_and_answers_the_same_questions():
    reach = next(p for p in B.PLATFORMS if p.slug == "reach")
    assert reach.url == "https://reachclipping.com/"
    assert [k for k, _ in reach.reqs] == list(B.REQ_FIELDS)
    assert any("ReachCat" in w for w in reach.watch_outs), "the two Reaches are not told apart"
    assert reach.checked == B.UPDATED_ON
    html = H.render_article("clipping-platforms")
    assert 'id="reach"' in html and "Checked " + B.UPDATED_ON in html


def test_content_rewards_is_named_as_it_is_now():
    cr = next(p for p in B.PLATFORMS if p.slug == "whop")
    assert cr.name == "Content Rewards" and cr.url == "https://contentrewards.com/"
    assert "formerly Whop Content Rewards" in cr.summary
    assert "10% creator fee" in dict(cr.reqs)["Fees"]


def test_the_old_guide_lands_on_the_course():
    r = client.get("/blog/how-clippers-make-money", follow_redirects=False)
    assert r.status_code == 301 and r.headers["location"] == "/learn"
    assert B.article("how-clippers-make-money") is None


def test_the_tips_never_describe_how_highlight_clips_are_found(shipped):
    shipped(True)
    low = _school().lower()
    for tell in ("audience clipping", "viewers clip", "clip spike", "crowd-sourced"):
        assert tell not in low


# ── our marketplace beside the six (owner, 2026-12-08: "add our marketplace
# to this as well") ──────────────────────────────────────────────────────────

def test_our_marketplace_leads_the_tiles_and_has_a_profile_while_open(monkeypatch):
    monkeypatch.setattr(B, "_campaigns_on", lambda: True)
    monkeypatch.setattr(B, "_requests_on", lambda: False)
    html = H.render_article("clipping-platforms")
    tiles = re.search(r'<div class="glance">(.*?)</div><section', html, re.S).group(1)
    assert tiles.startswith('<a class="gl ours" href="#highlightz">'), "ours is not the first tile"
    assert "Free to join" in tiles
    # Its profile comes first and answers the same eight questions...
    ids = re.findall(r'<section class="plat[^"]*" id="([a-z]+)"', html)
    assert ids[0] == "highlightz" and len(ids) == len(B.PLATFORMS) + 1
    sec = re.search(r'id="highlightz">(.*?)</section>', html, re.S).group(1)
    for k in B.REQ_FIELDS:
        assert ">" + k + "<" in sec, k
    # ...but rates nobody: it is ours, and the page says so.
    assert "Highlightz fit" not in sec and "Ours &middot; free to join" in sec
    assert "carries no fit rating" in html
    index = H.render_index()
    assert '<a class="gl ours" href="/blog/clipping-platforms#highlightz">' in index
    assert "Our marketplace and the six platforms" in index


def test_our_marketplace_is_not_shown_while_campaigns_are_closed(monkeypatch):
    monkeypatch.setattr(B, "_campaigns_on", lambda: False)
    assert B.campaigns_platform() is None
    for html in (H.render_article("clipping-platforms"), H.render_index()):
        assert "gl ours" not in html and 'id="highlightz"' not in html
    assert "The six platforms" in H.render_index()
