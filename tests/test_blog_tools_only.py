"""The blog is about tools; the advice is in the Clipping School (owner,
2026-12-21: "get rid of the clipping advice on the blog page and only talk
about tools on there. put all clipping advice in teh school").

Held here: the blog lists only the tool guides; each guide that moved answers
its old address with a permanent redirect to the lesson that has it now, for
a signed-out reader too; the lessons carry what the guides said; and nothing
the site links to points at an old address.
"""

from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient

from src.dashboard import api, blog_content as B, blog_html as H, learn_content as L, learn_html as LH

client = TestClient(api.app)


def test_the_blog_lists_only_tool_guides():
    assert {a.slug for a in B.ARTICLES} == {B.BOTS_SLUG, B.TOOLS_SLUG, "clipping-platforms"}
    index = H.render_index()
    assert "<h1 class=\"disp\">Clipping tools</h1>" in index
    assert 'href="/learn"' in index, "the index does not point to the school"
    assert "What 1,000 views is worth" not in index


@pytest.mark.parametrize("old,new", sorted(B.MOVED.items()))
def test_each_moved_guide_redirects_to_its_lesson(old, new):
    r = client.get("/blog/" + old, follow_redirects=False)
    assert r.status_code == 301 and r.headers["location"] == new
    assert client.get(new).status_code == 200
    assert "/blog/" + old not in client.get("/sitemap.xml").text


def test_the_lessons_carry_what_the_guides_said():
    text = lambda slug: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", LH.render_lesson(slug)))
    apps = text("paid-by-the-apps")
    for fact in ("At least 10,000", "Longer than one minute", "appealed within 80 days",
                 "8,000 watch hours or 20 million Shorts views", "keeps 45% of its share",
                 "significant original commentary", "24 September 2026"):
        assert fact in apps, fact
    pick = text("pick-a-campaign")
    for fact in ("Clip Money, Clipster and /clipping", "100,000-view minimum", "Bounty pool",
                 "$10 or more per 1,000 views"):
        assert fact in pick, fact
    assert L.lesson("paid-by-the-apps") is L.lessons()[-1]


def test_no_public_page_links_to_an_old_address():
    pages = ["/", "/blog", "/compare", "/tutorial", "/learn", "/llms.txt", "/llms-full.txt"]
    pages += list(B.paths()) + list(L.paths())
    # Our own links only: a source such as elev8or.io/blog/tiktok-creator-
    # rewards-rpm-2026 is somebody else's address.
    ours = lambda old: re.compile(r'(href="|\]\(|highlightz\.app)/blog/' + re.escape(old) + r'(?![\w-])')
    for p in pages:
        body = client.get(p).text
        for old in B.MOVED:
            assert not ours(old).search(body), f"{p} still links to /blog/{old}"
    from src.dashboard.aurora_html import DASHBOARD_HTML
    for old in B.MOVED:
        assert not ours(old).search(DASHBOARD_HTML), old
