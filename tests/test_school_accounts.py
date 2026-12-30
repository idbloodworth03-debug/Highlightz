"""Accounts, warming up and the algorithms, in the Clipping School.

Owner, 2026-12-30: "can you talk about setting up accounts more in the
clipping school it is a question a lot of people ask about. Do real research
about warming up accounts, if you have to or not and talk about the
algorithms".

Held here:
  * the accounts lesson covers each app, how many accounts, and when to add one;
  * the warm-up lesson answers the question in its first word, says what is
    known and what is not, and never tells anyone they must;
  * the algorithms lesson carries 2026's rules on reposted clips, and no lesson
    still quotes Instagram's 2022 version of them;
  * claims that come from the apps are sourced to the apps' own pages.
"""

import html as _html
import json
import re

from src.dashboard import learn_content as L, learn_html as LH


def _text(slug: str) -> str:
    page = LH.render_lesson(slug)
    page = page[page.index("<header"):page.index('id="sources"')]
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", page)))


def _hosts(slug: str) -> set:
    return {s.url.split("/")[2] for s in L.lesson(slug).sources}


def test_the_accounts_lesson_sets_up_each_app():
    t = _text("set-up-your-accounts")
    for ph in ("Start with one account on each app", "no follower minimum",
               "each one can only be linked to one", "accounts under 16",
               "One phone number can verify two channels a year", "Feature eligibility",
               "Account Status", "When to open a second account",
               "get around a ban", "sold as aged or warmed up"):
        assert ph in t, ph
    assert 'href="/learn/warm-up-a-new-account"' in LH.render_lesson("set-up-your-accounts")


def test_the_warm_up_question_is_answered_straight_away():
    x = L.lesson("warm-up-a-new-account")
    assert x.title.endswith("?") and x.lead.startswith("No.")
    t = _text(x.slug)
    for ph in ("Neither follower count nor", "Can, not will", "train your own feed",
               "What can really hold a new account back", "our advice, not a rule from any app",
               "200-view jail", "about 500 views", "Do not start over"):
        assert ph in t, ph
    # What is not known is said, and so is who sells the opposite answer.
    assert "could not find a published test" in t
    assert "companies that sell warm-up tools" in t
    assert not re.search(r"\b(?:must|need to|have to) warm up (?:your|the|every) account", t, re.I)


def test_the_warm_up_lesson_cites_both_sides():
    labels = " ".join(s.label for s in L.lesson("warm-up-a-new-account").sources)
    assert "the case against" in labels and "the case for" in labels


def test_the_algorithms_lesson_has_this_years_rules():
    t = _text("how-the-algorithms-work")
    for ph in ("How each app decides who sees a clip", "Instagram, 30 April", "YouTube, 1 October",
               "TikTok, already", "the last 30 days", "It has not said when", "Collab",
               "paid partnership label", "Myths you can stop worrying about", "What you can control"):
        assert ph in t, ph
    # Our own captions and crop are not sold as what makes a clip original.
    assert "They are just not what makes a clip original" in t


def test_view_jail_covers_each_app_and_how_to_get_out():
    """Owner, 2026-12-30: "mention things about different platforms like tiktoks
    300 view jail or youtubes 1000 view jail and how to break out of both"."""
    t = _text("view-jail")
    for ph in ("Is view jail real?", "TikTok: stuck at 200 to 300 views", "How to break out on TikTok",
               "YouTube Shorts: stuck at about 1,000 views", "How to break out on YouTube",
               "Instagram: stuck at about 200 views", "What does not get you out", "A 20-clip plan"):
        assert ph in t, ph
    # The figures, as the studies give them.
    for ph in ("512,411", "6,955", "about 330 views", "62%", "15% of accounts", "39% within",
               "27,710", "463 views", "70 to 90%", "1,102 pairs", "61% against 30%"):
        assert ph in t, ph
    # Whose studies they are, and what they cannot show.
    assert "companies that sell creator tools, not by the apps" in t
    assert "not what causes what" in t
    assert "YouTube has never said how big that first audience is" in t
    for slug in ("warm-up-a-new-account", "read-your-numbers"):
        assert 'href="/learn/view-jail"' in LH.render_lesson(slug), slug


def test_captions_are_never_taught_as_what_makes_a_clip_yours():
    t = _text("edit-for-the-phone")
    assert "your captions, your title and your take are what make a clip yours" not in t
    assert "do not count them as making it original" in t


def test_no_lesson_still_teaches_the_2022_version():
    for x in L.lessons():
        t = _text(x.slug)
        assert "since 2022 it recommends fewer reposts" not in t, x.slug
        assert "Recommends fewer reposts from aggregator accounts" not in t, x.slug
    grow = _text("grow-without-getting-banned")
    assert "Since April 2026" in grow and "Since October 2026" in grow
    post = LH.render_lesson("post-it-right")
    assert 'href="/learn/how-the-algorithms-work"' in post
    assert "How each app decides who sees a clip" not in post, "taught twice, so it will drift apart"


def test_what_the_apps_say_is_sourced_to_the_apps():
    assert {"www.tiktok.com", "support.google.com", "help.instagram.com"} <= _hosts("set-up-your-accounts")
    assert {"newsroom.tiktok.com", "support.google.com", "creators.instagram.com"} <= _hosts("warm-up-a-new-account")
    assert {"newsroom.tiktok.com", "support.google.com", "creators.instagram.com"} <= _hosts("how-the-algorithms-work")


def test_the_new_lessons_are_dated_when_they_were_written():
    for slug in ("set-up-your-accounts", "warm-up-a-new-account", "how-the-algorithms-work", "view-jail"):
        page = LH.render_lesson(slug)
        d = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S).group(1))
        assert d["dateModified"] == "2026-12-30", slug
        assert "Checked on 30 December 2026" in _text(slug), slug
        assert L.KEYWORDS[slug]
        assert len(L.lesson(slug).description) <= 165, "search results cut it off"


def test_the_count_on_the_course_page_is_the_count():
    words = {16: "Sixteen"}
    assert words[len(L.lessons())] + " short lessons" in L.COURSE_LEAD
