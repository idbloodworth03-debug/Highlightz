"""The blog, the platforms and the case for Highlightz, readable by AI search
and well described to web search.

Owner, 2026-12-08: "make sure all of this is visible to ai searches and also
comes up on web searches as well to help make us more known to people".

Checked on production the same day: robots.txt allows every crawler, and
GPTBot, OAI-SearchBot, ClaudeBot, PerplexityBot, Googlebot, bingbot, Applebot
and Meta's agent all get 200 on the guides and /compare. What was missing was
in the files AI search reads: /llms.txt named "the five marketplaces" and
/llms-full.txt carried one guide of six, with nothing of the compare page's
reasons. These pin that every guide, every platform and every reason is there,
generated from the same content the pages render, and that the pages' own
structured data names the platforms and shows the pictures.
"""

import asyncio
import json
import re

import pytest

from src.dashboard import api
from src.dashboard import blog_content as B
from src.dashboard import blog_html as H
from src.dashboard import compare_content as C
from src.dashboard import compare_html as CH


def _text(r) -> str:
    return r if isinstance(r, str) else r.body.decode()


def brief() -> str:
    return _text(asyncio.run(api.llms_txt()))


def full() -> str:
    return _text(asyncio.run(api.llms_full_txt()))


@pytest.fixture(params=[False, True], ids=["campaigns-off", "campaigns-on"])
def campaigns(request, monkeypatch):
    monkeypatch.setattr(api.settings, "campaigns_enabled", request.param)
    monkeypatch.setattr(api.settings, "campaign_requests_enabled", False)
    return request.param


def test_the_brief_lists_every_guide_and_every_reason(campaigns):
    b = brief()
    for a in B.articles():
        assert f"[{a.title}](https://highlightz.app/blog/{a.slug})" in b, a.slug
    assert "five main clipping marketplaces" not in b, "the old blog line is back"
    assert "## Why clippers choose Highlightz" in b
    for t, _d in C._why_points():
        assert f"- {t}:" in b, t


def test_the_full_copy_carries_every_guide_in_full(campaigns):
    f = full()
    for a in B.articles():
        assert f"## {a.title} (from /blog/{a.slug})" in f, a.slug
    # The tips and the places to earn, in the Clipping School since
    # 2026-12-21, and every platform's requirements.
    for h in ("#### 1. Open on a hook", "#### When to post", "#### How often",
              "#### How each app decides who sees a clip", "#### The marketplaces, one line each",
              "#### TikTok Creator Rewards: the requirements"):
        assert h in f, h
    for p in B.PLATFORMS:
        assert f"#### {p.name} (Highlightz fit: {p.fit})" in f, p.slug
        for k in B.REQ_FIELDS:
            assert f"- {k}: " in f
    assert ("#### Highlightz Campaigns (ours, free to join)" in f) == campaigns
    # Read on its own, away from the site: no relative links.
    assert "](/" not in f
    assert "(https://highlightz.app/static/blog/editor-hook.webp)" in f


def test_the_full_copy_carries_the_reasons_from_compare():
    f = full()
    comp = f[f.index("## Comparison (from /compare)"):]
    assert f"### {C.WHY_US['title']}" in comp
    for i, (t, _d) in enumerate(C._why_points(), 1):
        assert f"{i}. {t}." in comp, t


def _ld(html: str) -> list:
    return [json.loads(m) for m in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)]


def test_the_guides_structured_data_names_the_platforms_and_shows_the_pictures(monkeypatch):
    monkeypatch.setattr(B, "_campaigns_on", lambda: True)
    monkeypatch.setattr(B, "_requests_on", lambda: False)
    for slug in ("clipping-platforms",):
        post = _ld(H.render_article(slug))[0]
        names = [m["name"] for m in post["mentions"]]
        assert names[0] == "Highlightz Campaigns", slug
        assert set(p.name for p in B.PLATFORMS) <= set(names), slug
        assert post["keywords"] and "Reach" in post["keywords"]
        assert post["dateModified"] == B.UPDATED
    # The editor pictures are taught in the Clipping School now (2026-12-21).
    from src.dashboard import learn_html
    edit = learn_html.render_lesson("edit-for-the-phone")
    for path in ("blog/editor-hook.webp", "blog/editor-blur-bars.webp", "blog/editor-captions.webp"):
        assert "/static/" + path in edit


def test_the_compare_page_states_its_reasons_and_its_faq_as_data():
    lds = _ld(CH.render())
    items = next(d for d in lds if d["@type"] == "ItemList")["itemListElement"]
    ours = items[0]["item"]
    assert ours["name"] == "Highlightz" and ours["url"] == "https://highlightz.app/"
    assert ours["featureList"] == [t + ". " + d for t, d in C._why_points()]
    assert all("featureList" not in i["item"] for i in items[1:]), "a competitor got our reasons"
    faq = next(d for d in lds if d["@type"] == "FAQPage")
    assert [q["name"] for q in faq["mainEntity"]] == [q for q, _ in C.FAQ]
    assert all("<" not in q["acceptedAnswer"]["text"] for q in faq["mainEntity"])


def test_crawlers_are_let_in_and_pointed_at_everything():
    from fastapi.testclient import TestClient
    c = TestClient(api.app)
    robots = c.get("/robots.txt").text
    assert "User-agent: *\nAllow: /" in robots
    for blocked in ("Disallow: /blog", "Disallow: /compare", "Disallow: /llms"):
        assert blocked not in robots
    assert "Sitemap: https://highlightz.app/sitemap.xml" in robots
    sitemap = c.get("/sitemap.xml").text
    for p in B.paths() + ("/compare",):
        assert f"<loc>https://highlightz.app{p}</loc>" in sitemap, p
