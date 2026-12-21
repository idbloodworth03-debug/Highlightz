"""The guides, advertised on the landing page in big letters.

Owner, 2026-12-08: "advertise the blog page on the landing page use key words
like 'how to make money clipping' and 'how we compare to others' in big
letters around the landing page so more people see it".

Since 2026-12-21 (owner: "put all clipping advice in the school") the money
phrase links to the Clipping School, where that guide now lives.

Held here: both phrases are the links' own text (that is what a search
engine reads as what the page links to), they appear in four places, all
inside the existing sections (the page stays at eight), the FAQ answers both
searches (so the FAQ schema carries them), and the targets exist.
"""

import re

from src.dashboard import api, blog_content

HTML = api.LANDING_HTML
MONEY = "/learn"


def _links(text: str) -> list[str]:
    return [h for h, t in re.findall(r'<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', HTML, re.S)
            if text in re.sub(r"<[^>]+>", "", t)]


def test_both_phrases_are_link_text_in_four_places():
    assert _links("How to make money clipping").count(MONEY) == 3      # hero, band, close
    assert _links("How we compare to others").count("/compare") == 4   # + under the plans
    assert '<a class="guides-all" href="/blog">' in HTML


def test_they_sit_where_the_owner_will_see_them():
    sec = lambda i: re.search(r'<section[^>]*id="' + i + r'".*?</section>', HTML, re.S).group(0)
    assert 'class="proof-guides"' in sec("proof")
    assert 'class="guides"' in sec("numbers") and "guide-t" in sec("numbers")
    assert 'class="guide guide-price" href="/compare"' in sec("pricing")
    assert 'class="end-guides"' in sec("start")
    assert HTML.count("<section") == 8, "a ninth section; the page is held at eight"


def test_the_letters_are_big():
    css = re.search(r"<style>(.*?)</style>", HTML, re.S).group(1)
    big = re.search(r"\.guide-t\{[^}]*font-size:clamp\((\d+)px,[^,]+,(\d+)px\)", css)
    assert big and int(big.group(1)) >= 32 and int(big.group(2)) >= 88
    row = re.search(r"\.proof-guides a,\.end-guides a\{[^}]*font-size:clamp\((\d+)px", css)
    assert row and int(row.group(1)) >= 18


def test_the_faq_answers_both_searches():
    assert "How do clippers make money?" in HTML
    assert "How does Highlightz compare to other clipping tools?" in HTML
    schema = api._faq_schema(HTML)
    assert "How do clippers make money?" in schema and "compare to other clipping tools" in schema


def test_the_targets_exist():
    paths = {getattr(r, "path", "") for r in api.app.routes}
    assert {"/compare", "/blog", "/blog/{slug}", "/learn"} <= paths
    # Nothing on the page points at a guide that moved.
    for old in blog_content.MOVED:
        assert "/blog/" + old not in HTML, old
