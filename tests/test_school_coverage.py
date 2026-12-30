"""The school and the blog cover what a clipper needs (owner, 2026-12-21:
"make sure the blog and school are covering everything important").

The gaps found that day, each held here: setting up the accounts, reading the
numbers, copyright beyond a line, running a streamer's clip channel, the other
apps that pay, a glossary, and the blog's editing, caption and scheduling
tools.
"""

import re

from fastapi.testclient import TestClient

from src.dashboard import api, blog_content as B, blog_html as BH, learn_content as L, learn_html as LH

client = TestClient(api.app)


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def test_the_course_runs_in_this_order():
    assert [x.slug for x in L.lessons()] == [
        "how-clippers-get-paid", "set-up-your-accounts", "warm-up-a-new-account", "pick-a-campaign",
        "choose-your-streamers", "catch-the-moment", "edit-for-the-phone",
        "how-the-algorithms-work", "post-it-right", "read-your-numbers", "view-jail",
        "submit-and-get-paid", "grow-without-getting-banned", "copyright-claims-and-strikes",
        "run-a-clip-channel", "paid-by-the-apps"]


def test_each_gap_is_taught():
    want = {
        "set-up-your-accounts": ("One lane per account", "two-step verification", "Link the exact accounts"),
        "read-your-numbers": ("viewed versus swiped away", "Average watch time", "Change one thing at a time"),
        "copyright-claims-and-strikes": ("A claim and a strike are not the same", "expires after 90 days",
                                         "four factors", "counter-notification"),
        "run-a-clip-channel": ("The pitch", "Settings and Permissions", "Put it in writing"),
        "paid-by-the-apps": ("Content Monetization program", "Snap Star", "at least 30 seconds"),
    }
    for slug, phrases in want.items():
        t = _text(LH.render_lesson(slug))
        for ph in phrases:
            assert ph in t, f"{slug}: {ph!r}"


def test_no_lesson_points_at_another_by_a_number_that_moved():
    for x in L.lessons():
        for b in L.blocks(x):
            texts = [b[1]] if b[0] in ("p", "note") and isinstance(b[1], str) else []
            texts += list(b[1]) if b[0] == "list" else []
            for t in texts:
                assert not re.search(r"\blesson \d+\b", t, re.I), f"{x.slug}: {t[:80]!r}"


def test_the_glossary_is_on_the_course_page_and_every_link_is_a_lesson():
    page = client.get("/learn").text
    assert 'id="words"' in page and "The words, explained" in page
    slugs = {x.slug for x in L.lessons()}
    for term, _d, slug in L.GLOSSARY:
        assert slug in slugs, term
        assert "<dt>" + term.replace("&", "&amp;") + "</dt>" in page, term
    assert "### The words, explained" in LH.course_markdown()


def test_the_blog_has_the_editing_and_posting_tools():
    html = BH.render_article(B.TOOLS_SLUG)
    t = _text(html)
    for ph in ("Editors", "Captions", "Scheduling", "CapCut", "DaVinci Resolve", "Edits", "Buffer",
               "Metricool", "YouTube Studio schedules", "Meta Business Suite"):
        assert ph in t, ph
    assert client.get("/blog/" + B.TOOLS_SLUG).status_code == 200
    assert "https://highlightz.app/blog/" + B.TOOLS_SLUG in client.get("/sitemap.xml").text
    # The editing lesson points at it, and it back at the lesson.
    assert 'href="/blog/' + B.TOOLS_SLUG + '"' in LH.render_lesson("edit-for-the-phone")
    assert 'href="/learn/edit-for-the-phone"' in html
