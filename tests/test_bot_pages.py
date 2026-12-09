"""The "clipping bot" search pages and the homepage wording (owner, 2026-12-09:
"How can I get my site to come up on google when people search common things
like 'twitch clipping bot' or 'clipping bot'", then "yes do it").

What these hold: the three pages exist for a signed-out reader and are in the
sitemap and the AI brief; each says its phrase where a search engine reads it
(title, h1, description); every number comes from the real plans; posting is
claimed only as far as it is live; nothing calls it AI or gives away how
Highlight clips are found; and every public page links to them.
"""

import json
import re

import pytest
from fastapi.testclient import TestClient

from src.dashboard import bot_content as B, bot_html as H
from src.dashboard.api import app

client = TestClient(app)
PATHS = list(B.paths())


@pytest.mark.parametrize("path", PATHS)
def test_each_page_is_served_to_a_signed_out_reader(path):
    r = client.get(path, follow_redirects=False)
    assert r.status_code == 200, f"{path} -> {r.status_code}"
    assert "<h1 " in r.text


def test_the_routes_sit_above_the_catch_all():
    from src.dashboard import api
    order = [getattr(r, "path", "") for r in api.app.routes]
    for p in PATHS:
        assert order.index(p) < order.index("/{slug}"), p
        assert p in api._OPEN_PATHS, p


@pytest.mark.parametrize("slug", B.ORDER)
def test_the_phrase_is_where_a_search_engine_reads_it(slug):
    p = B.page(slug)
    phrase = {"twitch-clipping-bot": "twitch clipping bot", "kick-clipping-bot": "kick clipping bot",
              "auto-clipper": "auto clipper"}[slug]
    html = H.render(slug)
    title = re.search(r"<title>(.*?)</title>", html).group(1).lower()
    assert title.startswith(phrase), title
    assert phrase.split()[-1] in re.search(r'<h1 class="disp">(.*?)</h1>', html).group(1).lower()
    assert phrase in p.desc.lower() or phrase.replace(" ", "") in p.desc.lower().replace(" ", "")
    assert 70 <= len(p.desc) <= 320


@pytest.mark.parametrize("slug", B.ORDER)
def test_structured_data_parses_and_is_the_page_s_own_words(slug):
    html = H.render(slug)
    blocks = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)]
    types = {b["@type"] for b in blocks}
    assert {"SoftwareApplication", "FAQPage", "BreadcrumbList"} <= types
    faq = next(b for b in blocks if b["@type"] == "FAQPage")
    for q in faq["mainEntity"]:
        assert q["name"] in html
        assert "<" not in q["acceptedAnswer"]["text"]


def test_every_number_comes_from_the_real_plans():
    from src.billing.plans import PLAN_LIMITS
    for slug in B.ORDER:
        text = " ".join(d for _, d in B.steps(slug))
        for plan in ("free", "pro", "studio"):
            assert f"{PLAN_LIMITS[plan]['max_streams']} on {plan.capitalize()}" in text, (slug, plan)
    from src.billing import watch_hours
    assert watch_hours.public_words("short") in B.closer_note()


@pytest.mark.parametrize("shipped", [False, True])
def test_editing_is_never_sold_before_release(monkeypatch, shipped):
    from src.dashboard import compare_content
    monkeypatch.setattr(compare_content, "_shipped", lambda: shipped)
    for slug in B.ORDER:
        html = H.render(slug)
        assert ("Clip Editor turns a clip vertical" in html) == shipped, slug
        if not shipped:
            assert "Autopilot" not in html


def test_posting_by_itself_is_named_only_where_it_is_live(monkeypatch):
    from src.publish import release
    monkeypatch.setattr(release, "auto_live", lambda: ())
    assert "by itself" not in B.editing_sentence()
    monkeypatch.setattr(release, "auto_live", lambda: ("youtube",))
    monkeypatch.setattr(release, "advertised_live", lambda: ("youtube",))
    monkeypatch.setattr(release, "youtube_private", lambda: False)
    from src.dashboard import compare_content
    monkeypatch.setattr(compare_content, "_shipped", lambda: True)
    s = B.editing_sentence()
    assert "posted to YouTube Shorts by itself" in s and "TikTok" not in s


@pytest.mark.parametrize("slug", B.ORDER)
def test_it_is_never_called_ai_and_highlights_stay_secret(slug):
    low = re.sub(r"<[^>]+>", " ", H.render(slug)).lower()
    # "AI" appears only to deny it: "not AI", or the FAQ question "Is it AI?".
    for m in re.finditer(r"\bai\b", low):
        near = low[max(0, m.start() - 6):m.end()]
        assert "not ai" in near or "is it ai" in near, low[max(0, m.start() - 60):m.end() + 20]
    for tell in ("audience clipping", "viewers clip", "clip spike", "crowd-sourced"):
        assert tell not in low, tell


@pytest.mark.parametrize("slug", B.ORDER)
def test_every_internal_link_is_a_real_page(slug):
    for href in set(re.findall(r'href="(/[^"#]*)', H.render(slug))):
        if href.startswith("/static/") or href in ("/login",):
            continue
        assert client.get(href, follow_redirects=False).status_code == 200, f"{slug} -> {href}"


def test_every_public_page_links_to_them():
    from src.dashboard import compare_html, tutorial_html, blog_html
    from src.dashboard.api import LANDING_HTML, TOS_HTML
    link = '<a href="/twitch-clipping-bot">Clipping bot</a>'
    for name, html in (("landing", LANDING_HTML), ("compare", compare_html.render()),
                       ("tutorial", tutorial_html.render()), ("blog", blog_html.render_index()),
                       ("legal", TOS_HTML), ("bot", H.render("auto-clipper"))):
        assert link in html, f"{name}: no clipping-bot link in the footer"


def test_they_are_in_the_sitemap_and_the_ai_brief():
    xml = client.get("/sitemap.xml").text
    brief = client.get("/llms.txt").text
    for p in PATHS:
        assert re.search(r"<loc>https://highlightz\.app" + p + r"</loc><lastmod>\d{4}-\d{2}-\d{2}</lastmod>", xml), p
        assert "https://highlightz.app" + p in brief, p


def test_the_homepage_says_clipping_bot():
    from src.dashboard.api import LANDING_HTML
    title = re.search(r"<title>(.*?)</title>", LANDING_HTML).group(1)
    assert "Clipping Bot" in title and "Twitch" in title and "Kick" in title
    desc = re.search(r'<meta name="description" content="([^"]*)">', LANDING_HTML).group(1)
    assert desc.startswith("Highlightz is a clipping bot for Twitch and Kick")
    assert '<summary class="faq-q">Is Highlightz a clipping bot?</summary>' in LANDING_HTML
    for p in PATHS[:2] + ["/blog/" + __import__("src.dashboard.blog_content", fromlist=["x"]).BOTS_SLUG]:
        assert 'href="' + p + '"' in LANDING_HTML, p


def test_the_guide_is_published_and_links_to_the_pages():
    from src.dashboard import blog_content as BC, blog_html as BH
    assert "/blog/" + BC.BOTS_SLUG in BC.paths()
    html = BH.render_article(BC.BOTS_SLUG)
    for p in ("/twitch-clipping-bot", "/kick-clipping-bot", "/compare"):
        assert 'href="' + p + '"' in html, p
    assert BC.BOTS_CHECKED in html


def test_prices_are_the_plan_prices_with_the_struck_price(monkeypatch):
    """The pages quote the live price, and the old one while it is reduced."""
    from src.billing import plans
    from src.dashboard import bot_content
    monkeypatch.setitem(plans.PLAN_LIMITS["pro"], "price", 15)
    monkeypatch.setattr(plans, "was_price", lambda p: 25 if p == "pro" else None)
    s = bot_content.plans_sentence()
    assert "Pro is $15 a month (down from $25 a month)" in s
    assert "(down from" not in s.split("Studio", 1)[1]
