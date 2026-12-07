"""The Clip Library draws a page of cards at a time (2026-12-07).

With a library of several thousand clips the screen built every card at once,
enough to crash a browser tab. Measured on a throwaway server with a test
library of that size: before, every card, about 165,000 elements, 98 MB of
script memory and about 3,000 picture requests; after, 60 cards, 11 MB and 40
requests, and scrolling or "Show more" adds 60 at a time."""
import re
from pathlib import Path

SRC = (Path(__file__).resolve().parent.parent / "src/dashboard/aurora_html.py").read_text()


def _library():
    i = SRC.index("function LibraryScreen(")
    return SRC[i:SRC.index("\nfunction ", i + 10)]


def test_the_library_draws_one_page_of_cards():
    lib = _library()
    assert "const PAGE = 60;" in lib
    assert "clipsArr.slice(0, shown).map(" in lib
    assert "clipsArr.map(" not in lib


def test_more_cards_come_by_scrolling_and_by_the_button():
    lib = _library()
    assert "new IntersectionObserver(" in lib and "setShown(n => n + PAGE)" in lib
    assert re.search(r"Show more \(\{\(clipsArr\.length - shown\)", lib)


def test_a_new_sort_or_filter_starts_at_the_top_but_a_new_clip_does_not():
    lib = _library()
    assert "const viewKey = effChan + '|' + effKind + '|' + sortBy + '|' + sortDir;" in lib
    assert "useEffect(() => { setShown(PAGE); }, [viewKey]);" in lib


def test_card_pictures_load_lazily():
    i = SRC.index("function RdClip(")
    card = SRC[i:SRC.index("\nfunction ", i + 10)]
    assert 'loading="lazy" decoding="async"' in card
