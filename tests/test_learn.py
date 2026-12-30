"""The Clipping School (/learn): a free course on making money clipping.

Owner, 2026-12-18: "lets try to make our brand around the clipping software
that actually teaches people how to make money clipping", then "yes build it".
Held here: every lesson is public and found (bar, footer, sitemap, the AI
brief), sourced, free of income promises and of the word AI, never describes
where Highlight clips come from, says nothing unreleased, and ends on a step
that lands on a real screen of the dashboard.
"""

import html as _html
import json
import re

import pytest
from fastapi.testclient import TestClient

from src.dashboard import api, blog_content as B, learn_content as L, learn_html as LH

client = TestClient(api.app)
PATHS = L.paths()


def _text(page: str) -> str:
    body = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", page, flags=re.S)
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", body)))


def _main(page: str) -> str:
    """The page without its bar and footer: what the course itself says."""
    return page[page.index("<header"):page.index('<section class="closer"')]


@pytest.mark.parametrize("path", PATHS)
def test_every_page_is_public(path):
    r = client.get(path, follow_redirects=False)
    assert r.status_code == 200, f"{path} -> {r.status_code}"
    assert path in api._OPEN_PATHS


def test_an_unknown_lesson_is_not_found_not_sign_in():
    r = client.get("/learn/how-to-get-rich", follow_redirects=False)
    assert r.status_code == 404


def test_sixteen_lessons_in_order_each_complete():
    # Nine since 2026-12-21 (the blog's TikTok and YouTube guides), thirteen the
    # same day: accounts, numbers, copyright and clip channels. Sixteen since
    # 2026-12-30: warming up an account, how the algorithms pick clips, view jail.
    assert len(L.lessons()) == 16
    assert len({x.slug for x in L.lessons()}) == 16
    for x in L.lessons():
        assert len(x.sources) >= 3, x.slug
        assert len(x.remember) == 3, x.slug
        assert all(s.url.startswith("https://") for s in x.sources), x.slug
        assert 70 <= len(x.description) <= 320, x.slug
        text, label, href = L.do_step(x)
        assert text and label and href, x.slug


@pytest.mark.parametrize("path", PATHS)
def test_every_internal_link_on_the_course_is_a_real_page(path):
    page = client.get(path).text
    for href in set(re.findall(r'href="(/[^"#]*)', page)):
        if href.startswith("/static/"):
            continue
        if href.startswith("/login?next="):
            assert href.split("=", 1)[1] in api._AFTER_SIGN_IN, f"{path}: {href}"
            continue
        assert client.get(href, follow_redirects=False).status_code in (200, 302), f"{path} -> {href}"


def test_every_do_step_lands_on_its_screen():
    """/login?next=<screen> signs in and opens that screen: the key is in the
    sign-in map, it points at /?view=<screen>, and the dashboard opens it."""
    from src.dashboard.aurora_html import DASHBOARD_HTML as JSX
    nav_ids = set(re.findall(r"\{id:'([a-z]+)'", re.search(r"const NAV=\[(.*?)\];", JSX).group(1)))
    handled = re.search(r"\[((?:'[a-z]+',?)+)\]\.includes\(_params\.get\('view'\)\)", JSX)
    assert handled, "the dashboard no longer opens a screen from ?view="
    views = set(re.findall(r"'([a-z]+)'", handled.group(1)))
    assert views <= nav_ids
    for x in L.lessons():
        for _t, _l, href in (x.do, x.do_campaigns or ("", "", "")):
            if href.startswith("/login?next="):
                key = href.split("=", 1)[1]
                assert key in api._AFTER_SIGN_IN, key
                target = api._AFTER_SIGN_IN[key]
                if target.startswith("/?view="):
                    assert target.split("=", 1)[1] in views | {"campaigns", "promote"}, key


def test_a_signed_in_reader_goes_straight_to_the_screen(monkeypatch):
    r = client.get("/login?next=vod", follow_redirects=False)
    assert r.status_code == 200          # signed out: the sign-in form
    assert api._after_sign_in("vod") == "/?view=vod"
    assert api._after_sign_in("https://evil.example") == "/"


# ── what it may not say ─────────────────────────────────────────────────────

PROMISES = (
    r"you(?:'| wi)ll (?:earn|make)\b", r"\bguaranteed?\b", r"passive income", r"quit your job",
    r"\$\s?[\d,]+(?:\.\d+)?\s*(?:a|per|/)\s*(?:day|week|month|year)", r"get rich", r"six figures",
    r"\bearn up to\b", r"easy money",
)


@pytest.mark.parametrize("path", PATHS)
def test_no_income_promises(path):
    low = _text(_main(client.get(path).text)).lower()
    for pat in PROMISES:
        assert not re.search(pat, low), f"{path} says {re.search(pat, low).group(0)!r}"


@pytest.mark.parametrize("path", PATHS)
def test_the_scoring_is_never_called_ai(path):
    txt = _text(_main(client.get(path).text))
    assert not re.search(r"\bAI\b|artificial intelligence|machine learning", txt), path


@pytest.mark.parametrize("path", PATHS)
def test_where_highlight_clips_come_from_is_never_said(path):
    low = _text(client.get(path).text).lower()
    for phrase in ("viewer clip", "viewer-made", "clipped by viewers", "viewers clip", "made by viewers",
                   "clips made by other", "twitch clips that"):
        assert phrase not in low, f"{path}: {phrase!r}"


@pytest.mark.parametrize("path", PATHS)
def test_no_emoji(path):
    txt = _text(client.get(path).text)
    assert not re.search("[\U0001F300-\U0001FAFF\u2600-\u27BF]", txt), path


def test_the_scripts_carry_no_backslashes():
    assert "\\" not in LH._JS


# ── nothing unreleased ──────────────────────────────────────────────────────

def test_the_editor_is_only_shown_once_it_is_out(monkeypatch):
    from src.dashboard import compare_content
    monkeypatch.setattr(compare_content, "_shipped", lambda: False)
    page = LH.render_lesson("edit-for-the-phone")
    assert "editor-hook.webp" not in page and "Open the Editor" not in page
    assert "/login?next=uploads" not in page
    post = LH.render_lesson("post-it-right")
    assert "Scheduler" not in _text(_main(post))
    monkeypatch.setattr(compare_content, "_shipped", lambda: True)
    page = LH.render_lesson("edit-for-the-phone")
    assert "editor-hook.webp" in page and "/login?next=uploads" in page


def test_campaigns_are_only_mentioned_while_clippers_can_see_them(monkeypatch):
    monkeypatch.setattr(api.settings, "campaigns_enabled", False)
    for x in L.lessons():
        page = _main(LH.render_lesson(x.slug))
        assert "Highlightz Campaigns" not in page and "next=campaigns" not in page, x.slug
    monkeypatch.setattr(api.settings, "campaigns_enabled", True)
    assert "next=campaigns" in LH.render_lesson("pick-a-campaign")
    assert "Highlightz Campaigns" in LH.render_lesson("submit-and-get-paid")


def test_plan_numbers_come_from_the_plans():
    from src.billing.plans import PLAN_LIMITS
    txt = _text(LH.render_lesson("choose-your-streamers"))
    for plan in ("free", "pro", "studio"):
        assert str(PLAN_LIMITS[plan]["max_streams"]) in txt


def test_figures_are_the_blogs():
    """The chart is the blog's own, from the same table, so the course and
    the blog cannot quote two rates for one route."""
    page = LH.render_lesson("how-clippers-get-paid")
    for label, *_ in B.PAY_PER_1K:
        assert _html.escape(label) in page


# ── found ───────────────────────────────────────────────────────────────────

def test_a_learn_tab_on_every_public_bar_and_footer():
    for p in ["/", "/tutorial", "/compare", "/blog", "/affiliates", "/tos", "/twitch-clipping-bot"]:
        page = client.get(p).text
        assert '<a href="/learn" class="nav-link">Clipping School</a>' in page, f"{p}: no tab"
        assert '<a href="/learn">Clipping School</a>' in page, f"{p}: no footer link"
    page = client.get("/learn").text
    assert '<a href="/learn" class="nav-link on" aria-current="page">Clipping School</a>' in page
    assert '<a href="/blog" class="nav-link">Blog</a>' in page        # the blog is not marked current


def test_the_landing_page_advertises_it():
    from src.dashboard.api import LANDING_HTML
    # The hero row (the band under the figures was removed 2026-12-21).
    assert 'href="/learn"' in re.search(r'<p class="proof-guides">.*?</p>', LANDING_HTML, re.S).group(0)
    assert 'href="/learn"' in re.search(r'<p class="end-guides">.*?</p>', LANDING_HTML, re.S).group(0)


def test_in_the_sitemap_and_the_ai_brief():
    xml = client.get("/sitemap.xml").text
    brief = client.get("/llms.txt").text
    full = client.get("/llms-full.txt").text
    for p in PATHS:
        assert re.search(r"<loc>https://highlightz\.app" + p + r"</loc><lastmod>\d{4}-\d{2}-\d{2}</lastmod>", xml), p
        assert "https://highlightz.app" + p in brief, p
    for x in L.lessons():
        assert x.title in full and x.lead in full


def test_the_course_and_its_lessons_carry_their_schema():
    def blobs(page):
        return [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)]
    course = blobs(client.get("/learn").text)[0]
    assert course["@type"] == "Course" and course["isAccessibleForFree"] is True
    assert len(course["hasPart"]) == 16
    assert course["offers"]["price"] == 0
    for x in L.lessons():
        d = blobs(client.get("/learn/" + x.slug).text)[0]
        assert "LearningResource" in d["@type"] and d["isPartOf"]["url"] == "https://highlightz.app/learn"
        assert d["citation"] == [s.url for s in x.sources]


def test_each_lesson_leads_to_the_next():
    lessons = L.lessons()
    for i, x in enumerate(lessons):
        page = LH.render_lesson(x.slug)
        assert "Lesson " + str(i + 1) + " of 16" in page
        if i + 1 < len(lessons):
            assert 'class="nx" href="/learn/' + lessons[i + 1].slug + '"' in page
        else:
            assert 'class="nx" href="/learn"' in page
