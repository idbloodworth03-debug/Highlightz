"""The money guide with the clipping tips in it, and Reach.

Owner, 2026-12-08: "lets also add a clipping tips part in the blog. Make this
combined with the how to make money part. Also try to find some other sites
you can use to make money clipping and mention ours as a place to earn at I
know the site Reach is a pretty big one ... Adding a hook ... Blurred
background ... Captions ... Creative thumbnails, the actual caption in the
comments and trendy hashtags ... how the different algorithms work on each
site and explain best times to post, how many to post a day ... Tell them
they can use our own editor to make these or use free ones like capcut,
davinci resolve or the in app ones."

Pinned: every one of those is on the page; the editor is described and
pictured only once it is out (the blog's rule 5); our campaigns lead the list
of places to earn while they are open; Reach is the right Reach and is held to
the same eight questions as every platform.
"""

import re

import pytest

from src.dashboard import blog_content as B
from src.dashboard import blog_html as H

SLUG = "how-clippers-make-money"


@pytest.fixture
def shipped(monkeypatch):
    from src.dashboard import compare_content

    def set_(on: bool):
        monkeypatch.setattr(compare_content, "_shipped", lambda: on)
    return set_


def _heads(html: str) -> list:
    return re.findall(r'<h2 id="[^"]*">([^<]+)</h2>', html)


def test_the_guide_covers_everything_the_owner_listed(shipped):
    shipped(True)
    html = H.render_article(SLUG)
    heads = _heads(html)
    for h in ("Where to get paid", "What 1,000 views is worth", "Make clips that get views",
              "Open on a hook", "Fill the phone: a blurred background",
              "Captions people can read with the sound off",
              "The cover, the caption and the hashtags", "How each app decides who sees a clip",
              "When to post", "How many to post", "What to make them with", "Where Highlightz fits"):
        assert h in heads, f"missing section: {h}"
    # Money first, then the tips: it is one guide, not two stapled together.
    assert heads.index("Where to get paid") < heads.index("Open on a hook")
    for what in ("TikTok", "YouTube Shorts", "Instagram Reels", "CapCut", "DaVinci Resolve",
                 "Edits app", "hashtags", "pin your own one-line take", "Buffer", "Sprout Social",
                 "Metricool", "three to five posts a week"):
        assert what in html, what


def test_the_editor_is_shown_and_pictured_only_once_it_is_out(shipped):
    shipped(True)
    on = H.render_article(SLUG)
    for f in ("editor-hook.webp", "editor-blur-bars.webp", "editor-captions.webp"):
        assert "/static/blog/" + f in on
    assert "press Hook here" in on and "Blur Bars style" in on and "Add captions listens" in on
    shipped(False)
    off = H.render_article(SLUG)
    assert "/static/blog/editor-" not in off
    assert "Clip Editor" not in off.split('<ul class="hz">')[0], \
        "the editor is pitched before it is out"
    # The tips themselves stay: they are how to do it anywhere.
    assert "Open on a hook" in off and "CapCut" in off


def test_our_campaigns_lead_the_places_to_earn_while_they_are_open(monkeypatch):
    monkeypatch.setattr(B, "_campaigns_on", lambda: True)
    monkeypatch.setattr(B, "_requests_on", lambda: False)
    html = H.render_article(SLUG)
    places = re.search(r"<h2 id=\"where-to-get-paid\">.*?<ul>(.*?)</ul>", html, re.S).group(1)
    items = re.findall(r"<li>(.*?)</li>", places, re.S)
    assert 'href="/blog/' + B.CAMPAIGNS_SLUG + '"' in items[0], "ours is not first"
    assert ">Reach<" in items[1], "Reach comes straight after ours"
    monkeypatch.setattr(B, "_campaigns_on", lambda: False)
    html = H.render_article(SLUG)
    assert "/blog/" + B.CAMPAIGNS_SLUG not in html, "ours is offered while campaigns are closed"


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


def test_the_guide_is_dated_the_day_it_was_rewritten():
    a = B.article(SLUG)
    assert a.checked == B.UPDATED_ON and a.modified == B.UPDATED
    html = H.render_article(SLUG)
    assert '"dateModified": "' + B.UPDATED + '"' in html
    assert '"datePublished": "' + B.PUBLISHED + '"' in html


def test_the_tips_never_describe_how_highlight_clips_are_found(shipped):
    shipped(True)
    low = H.render_article(SLUG).lower()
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
