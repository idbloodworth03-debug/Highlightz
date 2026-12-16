"""Reviews on the landing page (owner, 2026-12-16: "lets post our reviews to
our page even though we only have a few put it on our landing page").

What these defend:
  1. only published reviews appear: the user ticked consent AND an admin
     approved it. A rating alone, or consent without approval, never shows;
  2. with nothing published there is no block at all (no empty "What
     clippers say", no "0 reviews");
  3. the users' words are escaped, and their account name never appears,
     only the display name they chose;
  4. the average is over exactly the reviews shown;
  5. the page keeps its eight sections.
"""

import time

import pytest

from src.dashboard import api
from src.feedback import reviews as rv


def _r(i, stars=5, comment="Caught my best moment while I slept.", consent=True,
       approved=True, name="Sam K."):
    return rv.Review(id=f"r{i}", user_id=f"u{i}", username=f"acct{i}", stars=stars,
                     comment=comment, publish_consent=consent, display_name=name,
                     approved=approved, created_at=time.time() - i)


@pytest.fixture
def store(monkeypatch):
    def set_(*items):
        monkeypatch.setattr(rv, "_reviews", {r.id: r for r in items})
        monkeypatch.setattr(rv, "_load", lambda: None)
        return api.render_landing()
    return set_


def test_nothing_published_no_block(store):
    html = store(_r(1, consent=False), _r(2, approved=False))
    assert 'class="revs"' not in html and "What clippers say" not in html
    assert "<!--REVIEWS-->" not in html


def test_only_consented_and_approved_show(store):
    html = store(_r(1, comment="Published one."), _r(2, comment="No consent.", consent=False),
                 _r(3, comment="Not approved.", approved=False))
    assert "What clippers say" in html and "Published one." in html
    assert "No consent." not in html and "Not approved." not in html


def test_escaped_and_display_name_only(store):
    html = store(_r(1, comment='<script>alert(1)</script> & "great"', name="<b>Jo</b>"))
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt; &amp;" in html
    assert "&lt;b&gt;Jo&lt;/b&gt;" in html
    assert "acct1" not in html and "u1" not in api._reviews_block()


def test_blank_name_and_average(store):
    html = store(_r(1, stars=5, name=""), _r(2, stars=4, comment="Good."),
                 _r(3, stars=3, comment="   "))   # no words: not shown, not averaged
    assert "Highlightz user" in html
    assert "<b>4.5</b> from 2 reviews" in html
    assert html.count('<li class="rev">') == 2


def test_one_review_reads_singular(store):
    html = store(_r(1, stars=5))
    assert "<b>5.0</b> from 1 review<" in html


def test_page_keeps_eight_sections(store):
    html = store(_r(1), _r(2), _r(3))
    assert html.count("<section") == 8
