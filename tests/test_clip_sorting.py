"""Ordering clips — the same way on every screen that shows them.

WHY NODE AND NOT A REGEX. The comparator is a handful of lines of JS living
inside a Python string, and every interesting thing about it is behaviour: what
a missing field sorts to, when the pending-first grouping applies, what breaks a
tie. A test that greps for `sortDir === 'asc'` passes just as happily when the
two branches are swapped. So these tests cut the REAL comparator out of
aurora_html.py and run it over fixture clips in node.

WHY IT IS SHARED. Clip Review and Clip Library render the SAME cards from the
same store, and they had drifted: Review got a sort menu and a styled streamer
picker while the Library kept a bare <select> and no ordering at all. One set of
clips, sortable on one screen and not the other. The keys, the comparator and
the direction wording now live in one place and both screens use them; each
still picks WHICH sorts it offers and what it defaults to.

THE FIXTURE IS DELIBERATELY CROSSED. Newest, highest trigger and highest
virality are three different clips, and no ordering is a rotation of another. A
fixture where the newest clip also has the top score cannot tell a working sort
from one that ignores its key.
"""

import json
import re
import shutil
import subprocess
import textwrap
from pathlib import Path

import pytest

SRC = Path("src/dashboard/aurora_html.py").read_text()
JS = SRC.split('<script type="text/babel">')[1]
NODE = shutil.which("node") or "/opt/node22/bin/node"

pytestmark = pytest.mark.skipif(
    not Path(NODE).exists(), reason="node is not installed here")


# ── cutting the real code out of the page ────────────────────────────────────

def _sort_block() -> str:
    """Keys, comparator and direction wording, exactly as they ship."""
    m = re.search(r"\nconst CLIP_SORTS = \{.*?\nfunction dirLabelFor\(.*?\n\}\n", JS, re.S)
    assert m, "the shared sort block moved — this test is no longer testing anything"
    return m.group(0)


def _screen_sorts(name: str) -> list:
    """The sort options one screen actually offers, in its own order."""
    if name == "review":
        m = re.search(r"const SORTS = \[([^\]]*)\]", JS)
    else:
        m = re.search(r"sorts=\{\[([^\]]*)\]\}", JS)
    assert m, f"{name} screen's sort list not found"
    return re.findall(r"'([a-z]+)'", m.group(1))


# Crossed on purpose: newest is 'a', top trigger is 'b', top virality is 'c',
# and 'd' is last by date but not last by either score. approved_at is set so
# the library's default sort is distinguishable from capture order.
CLIPS = [
    {"id": "a", "status": "approved", "channel": "nova",    "created_at": 400,
     "approved_at": 100, "trigger_score": 70, "virality_score": 60},
    {"id": "b", "status": "pending",  "channel": "kestrel", "created_at": 300,
     "trigger_score": 95, "virality_score": 20},
    {"id": "c", "status": "rejected", "channel": "nova",    "created_at": 200,
     "approved_at": 400, "trigger_score": 80, "virality_score": 96},
    {"id": "d", "status": "approved", "channel": "kestrel", "created_at": 100,
     "approved_at": 300, "trigger_score": 10, "virality_score": 55},
]


def _run(clips=None, sort_by="newest", sort_dir="desc", pending_first=True,
         group=None):
    """Sort `clips` with the shipped comparator. Returns ids and the dir label.

    The comparator's fourth argument was the boolean `pending_first` and is a
    MODE now — the queue grouping became a choice, because it was applied
    before the sort key and so silently overrode it. `pending_first` is kept as
    the way these tests say "grouped / not grouped" so forty existing cases did
    not have to be rewritten to say the same thing in new words; `group` is
    there for the tests that care which mode by name."""
    harness = textwrap.dedent("""
    %s
    const clips = %s;
    const shown = sortClips(clips, %s, %s, %s);
    console.log(JSON.stringify({
      ids: shown.map(c => c.id),
      dirLabel: dirLabelFor(%s, %s),
      known: Object.keys(CLIP_SORTS),
      labels: Object.keys(CLIP_SORTS).map(k => k + '|' + CLIP_SORTS[k].l),
    }));
    """) % (
        _sort_block(),
        json.dumps(CLIPS if clips is None else clips),
        json.dumps(sort_by), json.dumps(sort_dir),
        json.dumps(group if group is not None
                   else ("highlights" if pending_first else "strict")),
        json.dumps(sort_by), json.dumps(sort_dir),
    )
    out = subprocess.run([NODE, "-e", harness], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


# ── the score sorts, both directions ─────────────────────────────────────────

def test_trigger_score_high_to_low():
    assert _run(sort_by="trigger", sort_dir="desc")["ids"] == ["b", "c", "a", "d"]


def test_trigger_score_low_to_high():
    assert _run(sort_by="trigger", sort_dir="asc")["ids"] == ["d", "a", "c", "b"]


def test_virality_high_to_low():
    assert _run(sort_by="virality", sort_dir="desc")["ids"] == ["c", "a", "d", "b"]


def test_virality_low_to_high():
    assert _run(sort_by="virality", sort_dir="asc")["ids"] == ["b", "d", "a", "c"]


def test_the_two_score_sorts_do_not_produce_the_same_order():
    """If they agreed, either field could be being read for both."""
    assert _run(sort_by="trigger")["ids"] != _run(sort_by="virality")["ids"]


def test_reversing_the_direction_reverses_the_order():
    for field in ("trigger", "virality"):
        down = _run(sort_by=field, sort_dir="desc")["ids"]
        up = _run(sort_by=field, sort_dir="asc")["ids"]
        assert up == list(reversed(down)), field


# ── the date sorts ───────────────────────────────────────────────────────────

def test_the_review_default_is_the_work_queue_pending_first_then_newest():
    """This screen is a queue before it is a gallery. 'b' is the only pending
    clip so it leads; then the approved pair newest-first (a, d); then the
    rejected one. Status decides the groups, date decides within them."""
    assert _run()["ids"] == ["b", "a", "d", "c"]


def test_the_library_orders_by_when_you_APPROVED_not_when_it_was_captured():
    """The library is the record of what you decided to keep. Ordering by
    capture time meant a clip you had just approved could land pages down,
    which reads as "my approval did nothing"."""
    assert _run(sort_by="approved", pending_first=False)["ids"] == ["c", "b", "d", "a"]
    # and that is genuinely a different answer from capture order
    assert _run(sort_by="newest", pending_first=False)["ids"] == ["a", "b", "c", "d"]


def test_a_clip_approved_before_that_field_existed_falls_back_to_capture_time():
    """'b' has no approved_at. It must sort by when it was CAPTURED rather than
    collapsing to 0 and pinning itself to the bottom for ever — which is where
    every clip approved before that field shipped would then live."""
    got = _run(sort_by="approved", pending_first=False)["ids"]
    assert got[-1] != "b", "a clip with no approval timestamp sank to the bottom"
    assert got.index("b") < got.index("a"), \
        "'b' (captured at 300) should outrank 'a' (approved at 100)"


def test_pending_first_does_NOT_apply_to_an_explicit_score_sort():
    """THE POINT OF THE FEATURE. Asking for the highest trigger score and
    getting a wall of already-reviewed clips above a 95 is not sorting by
    trigger score."""
    for field in ("trigger", "virality"):
        ids = _run(sort_by=field, sort_dir="desc")["ids"]
        best = max(CLIPS, key=lambda c: c[field + "_score"])
        assert ids[0] == best["id"], f"{field}: status grouping outranked the score"


def test_a_screen_that_does_not_ask_for_grouping_does_not_get_it():
    """The library lists approved clips only, so grouping by status there would
    be sorting on a column with one value in it."""
    assert _run(pending_first=False)["ids"] == ["a", "b", "c", "d"]


def test_the_date_sort_can_still_be_flipped_to_oldest_first():
    """Within each status group — pending still leads."""
    assert _run(sort_dir="asc")["ids"] == ["b", "d", "a", "c"]


# ── the edges that make a comparator silently do nothing ─────────────────────

@pytest.mark.parametrize("field,expect", [
    ("virality", ["c", "d", "b", "a"]),
    ("trigger",  ["b", "c", "d", "a"]),
])
def test_a_clip_missing_the_field_sorts_to_the_bottom_not_to_NaN(field, expect):
    """Clips captured before a score existed have no value for it. `undefined -
    80` is NaN, and a comparator returning NaN does not sort — it leaves the
    array in whatever order it was already in, with no error anywhere."""
    clips = [dict(c) for c in CLIPS]
    del clips[0][field + "_score"]           # 'a'
    ids = _run(clips, sort_by=field, sort_dir="desc")["ids"]
    assert ids == expect, f"a clip with no {field} score did not sort to the bottom"
    assert ids[-1] == "a"


def test_every_clip_missing_the_field_still_yields_a_usable_order():
    """The all-NaN case: nothing to rank on, so it must fall through to the
    tie-break and come back newest-first rather than arbitrary."""
    clips = [{k: v for k, v in c.items() if k != "trigger_score"}
             for c in reversed(CLIPS)]
    assert _run(clips, sort_by="trigger")["ids"] == ["a", "b", "c", "d"]


def test_ties_break_on_newest_rather_than_arbitrarily():
    """Virality is banded and a quiet stream produces runs of identical trigger
    scores, so ties are the common case, not the exotic one.

    Fed in OLDEST-first on purpose: JS sort is stable, so a comparator that
    returns 0 for a tie hands back the input order untouched, and a fixture
    already in the right order cannot tell that apart from a real tie-break."""
    clips = [dict(c, trigger_score=50) for c in reversed(CLIPS)]
    assert _run(clips, sort_by="trigger")["ids"] == ["a", "b", "c", "d"]
    # And the tie-break is not itself flipped by the direction control: a tie
    # has no direction, so both give the same, stable answer.
    assert _run(clips, sort_by="trigger", sort_dir="asc")["ids"] == ["a", "b", "c", "d"]


def test_an_unknown_sort_field_falls_back_to_the_date_key():
    """State can outlive a rename — a saved 'top' from an older build must not
    empty the grid or throw."""
    got = _run(sort_by="top")["ids"]
    assert sorted(got) == ["a", "b", "c", "d"]


def test_sorting_never_drops_or_duplicates_a_clip():
    for field in ("newest", "approved", "trigger", "virality"):
        for direction in ("asc", "desc"):
            ids = _run(sort_by=field, sort_dir=direction)["ids"]
            assert sorted(ids) == ["a", "b", "c", "d"], (field, direction)


def test_the_original_array_is_not_mutated_in_place():
    """The list comes from React state. Sorting it in place mutates state
    outside setState, so a re-render can show a different order than the one
    that was just computed."""
    assert "[...list].sort(" in _sort_block(), \
        "the comparator sorts the caller's array in place"


# ── the direction control says what it will do ───────────────────────────────

@pytest.mark.parametrize("field,direction,label", [
    ("newest",   "desc", "Newest first"),
    ("newest",   "asc",  "Oldest first"),
    ("approved", "desc", "Newest first"),
    ("approved", "asc",  "Oldest first"),
    ("trigger",  "desc", "High to low"),
    ("trigger",  "asc",  "Low to high"),
    ("virality", "desc", "High to low"),
    ("virality", "asc",  "Low to high"),
])
def test_the_direction_label_uses_the_words_that_fit_the_field(field, direction, label):
    """"Ascending" on a date column is a small riddle. The label adapts."""
    assert _run(sort_by=field, sort_dir=direction)["dirLabel"] == label


def test_every_sort_is_named_for_a_human():
    """Not an exact list any more. The set grew when highlights became their own
    kind of clip and "make it super sortable" was asked for, and a test that has
    to be edited for every new key stops being read. What matters is that every
    key HAS a human label and none of them is a field name leaking through."""
    labels = dict(p.split("|", 1) for p in _run()["labels"])
    assert set(labels) >= {"newest", "approved", "trigger", "virality"}, \
        "one of the original sorts disappeared"
    for key, label in labels.items():
        assert label and label[0].isupper(), f"{key} has no human label: {label!r}"
        assert "_" not in label, f"{key} is showing a field name: {label!r}"
    assert len(set(labels.values())) == len(labels), \
        f"two sorts share a label, so one of them is unpickable: {labels}"


@pytest.mark.parametrize("screen,leads,must_offer", [
    ("review",  "newest",   {"newest", "trigger", "virality"}),
    ("library", "approved", {"approved", "newest", "trigger", "virality"}),
])
def test_each_screen_leads_with_the_sort_that_makes_sense_for_it(
        screen, leads, must_offer):
    """Shared machinery, screen-specific menu. The library leads with the date
    it was approved and Review leads with the date it arrived, because one is an
    archive and the other is a queue.

    The FIRST entry is the load-bearing part and stays pinned; the rest is a
    subset check so adding a sort does not mean editing this list."""
    offered = _screen_sorts(screen)
    assert offered[0] == leads, \
        f"{screen} leads with {offered[0]!r}, not {leads!r}"
    assert must_offer <= set(offered), \
        f"{screen} dropped a sort: {sorted(must_offer - set(offered))}"


@pytest.mark.parametrize("screen", ["review", "library"])
def test_every_offered_sort_exists(screen):
    """An option in a menu with no entry in CLIP_SORTS silently falls back to
    date — the menu changes and the grid does not."""
    known = _run()["known"]
    for v in _screen_sorts(screen):
        assert v in known, f"{screen} offers {v!r}, which is not a real sort"


# ── the two clip screens must not drift apart again ──────────────────────────

def _screen(name: str) -> str:
    m = re.search(r"function " + name + r"\(.*?\n\}\n\n", JS, re.S)
    assert m, f"{name} not found"
    return m.group(0)


@pytest.mark.parametrize("screen", ["ReviewScreen", "LibraryScreen"])
def test_neither_clip_screen_writes_its_own_sort(screen):
    """Two copies of a comparator is how one screen ends up sortable and the
    other does not."""
    body = _screen(screen)
    assert "sortClips(" in body, f"{screen} does not use the shared sort"
    assert ".sort((a,b)" not in body, f"{screen} has its own comparator again"


@pytest.mark.parametrize("screen", ["ReviewScreen", "LibraryScreen"])
def test_neither_clip_screen_writes_its_own_controls(screen):
    body = _screen(screen)
    assert "<ClipControls" in body, f"{screen} builds its own controls row"
    assert "<select" not in body, (
        f"{screen} has a native <select> again. Its popup is drawn by the "
        f"operating system, so it ignores this stylesheet entirely and lands "
        f"as a grey system menu in the middle of a dark app.")


def test_the_library_can_be_sorted_at_all():
    """It could not. Review had three sorts and the library had none, on the
    same clips."""
    body = _screen("LibraryScreen")
    assert "sortBy" in body and "setSortDir" in body
    # Rendered whenever there is anything to sort — not present-but-disabled.
    # "<ClipControls appears in the file" would still be true behind a `false`.
    assert "{approved.length>0 && <ClipControls" in body, \
        "the library's controls are no longer rendered from a real condition"


# ── the dropdowns ────────────────────────────────────────────────────────────

def _rdmenu() -> str:
    m = re.search(r"function RdMenu\(\{.*?\n\}\n", JS, re.S)
    assert m, "RdMenu not found"
    return m.group(0)


def test_the_menu_only_holds_document_listeners_while_it_is_open():
    """A long-lived tab with a dozen of these each holding a permanent document
    mousedown listener is how the dashboard starts feeling slow."""
    body = _rdmenu()
    assert re.search(r"if\(!open\) return;", body), \
        "listeners are bound even while the menu is closed"
    assert body.count("removeEventListener") == body.count("addEventListener"), \
        "a listener is added without being removed"
    assert re.search(r"\}, \[open\]\);", body), \
        "the effect does not re-run when the menu opens or closes"


def test_the_menu_closes_without_the_mouse():
    assert "'Escape'" in _rdmenu(), "Escape does not close the menu"


def test_the_menu_falls_back_rather_than_rendering_blank():
    """The selected streamer can vanish mid-session when their last clip is
    culled. A menu whose button label is empty looks broken."""
    assert re.search(r"options\.find\(o => o\.v === value\) \|\| options\[0\]",
                     _rdmenu()), "no fallback when the selected value is gone"


def test_the_menu_is_announced_as_a_listbox():
    body = _rdmenu()
    for attr in ('aria-haspopup="listbox"', "aria-expanded={open}",
                 'role="listbox"', 'role="option"', "aria-selected="):
        assert attr in body, f"missing {attr}"


def test_the_destructive_actions_are_not_in_the_same_row_as_the_view_controls():
    """Cull and Clear queue delete things; the filters and the sort only change
    what you are looking at. They used to sit in one undifferentiated run of
    five controls, with a bulk delete inches from a sort toggle."""
    toolbar = re.search(r'<div className="rd-toolbar">.*?\n        </div>', JS, re.S)
    assert toolbar, "the toolbar row is gone"
    assert "Cull clips" in toolbar.group(0)
    assert "ClearQueueButton" in toolbar.group(0)
    assert "ClipControls" not in toolbar.group(0)


def test_every_class_the_controls_use_is_actually_styled():
    """No bundler and no CSS modules here — a class name typo is invisible
    until someone looks at the page, and only on the one screen that uses it.

    Read in the direction that catches a typo: take the class names the JSX
    actually asks for and require a rule for each. Checking that the rules
    exist proves nothing — a rule nobody references still exists."""
    css = SRC.split('<script type="text/babel">')[0]
    styled = set(re.findall(r"\.(rd-[a-z-]+)", css))
    used = set()
    # SortPicker and ClipSection are in this list because the sort control was
    # extracted out of ClipControls when the queue gained two independently
    # sorted sections — scanning only ClipControls would now miss every class
    # the picker uses, which is the half most likely to be typo'd.
    for span in (_rdmenu(), _screen("ClipControls"), _screen("SortPicker"),
                 _screen("ClipSection"), _screen("LibraryScreen"),
                 re.search(r'<div className="rd-toolbar">.*?\n        </div>', JS, re.S).group(0)):
        used |= set(re.findall(r"'(rd-[a-z-]+)'", span))
        used |= set(re.findall(r'className="(rd-[a-z-]+)"', span))
    assert used, "no class names found — the extraction broke, not the CSS"
    missing = sorted(used - styled)
    assert not missing, "used but never styled: " + str(missing)
    for cls in ("rd-controls", "rd-sortwrap", "rd-dir", "rd-menu", "rd-cliphead",
                "rd-sect-h", "rd-sect-g"):
        assert cls in used, f"{cls} is no longer used"


def test_the_icons_the_controls_ask_for_exist():
    """<Icon name="..."/> with an unknown name renders nothing at all."""
    m = re.search(r"const Icon = .*?\n  const P = \{(.*?)\n  \};", JS, re.S)
    assert m, "the icon map moved"
    for name in ("chevron", "arrowdown", "arrowup", "sliders", "check", "radio"):
        assert re.search(r"\n    " + name + r":", m.group(1)), f"icon {name!r} missing"


# ── crowd suggestions rise to the top of the queue ───────────────────────────
# Asked for directly: "make those clips automatically go to the top". They are
# the moments the detector did NOT catch, so they are the ones worth seeing
# first. The fixture below is built to catch the two ways of getting this wrong.

SUG_CLIPS = [
    # Newest by a distance, and NOT a suggestion — so a working rule has to
    # actively demote it rather than leave the date order alone.
    {"id": "new", "status": "pending", "channel": "nova", "created_at": 900,
     "trigger_score": 88, "virality_score": 70},
    {"id": "old", "status": "pending", "channel": "nova", "created_at": 100,
     "trigger_score": 40, "virality_score": 30},
    # A suggestion in the MIDDLE of the date order: it cannot reach the top by
    # accident of its timestamp.
    {"id": "sug", "status": "pending", "channel": "nova", "created_at": 500,
     "trigger_score": 0, "virality_score": 0, "suggested": True},
    # An APPROVED suggestion. This is the trap: rank "suggested" before the
    # status grouping and this jumps over every pending clip still awaiting a
    # decision, which is exactly what the queue ordering exists to prevent.
    {"id": "sugdone", "status": "approved", "channel": "nova", "created_at": 800,
     "approved_at": 800, "trigger_score": 0, "virality_score": 0,
     "suggested": True},
]


def test_a_suggestion_leads_the_queue_even_when_it_is_not_the_newest():
    assert _run(SUG_CLIPS, sort_by="newest")["ids"][0] == "sug"


def test_an_approved_suggestion_does_not_jump_the_pending_clips():
    """Suggestions rise WITHIN their status band, not above it. A clip the user
    already decided on must never outrank one still waiting on them."""
    ids = _run(SUG_CLIPS, sort_by="newest")["ids"]
    assert ids == ["sug", "new", "old", "sugdone"], ids
    assert ids.index("sugdone") > ids.index("old"), \
        "an already-approved suggestion outranked a clip awaiting a decision"


def test_it_still_leads_when_the_queue_is_flipped_to_oldest_first():
    """The grouping runs before the direction-sensitive comparison, so it
    survives a direction flip — same as the pending-first grouping."""
    ids = _run(SUG_CLIPS, sort_by="newest", sort_dir="asc")["ids"]
    assert ids[0] == "sug", ids


def test_suggestions_lead_a_score_sort_too():
    """REVERSED DELIBERATELY. This used to assert the opposite — that a
    suggestion sinks below a real score on an explicit score sort, on the
    reasoning that pinning a trigger_score of 0 above an 88 answers a different
    question than the one asked.

    The premise was wrong. A suggestion is UNSCORED, not scored zero. Sorting
    it to the bottom of "highest trigger score" states, falsely, that the
    detector looked at it and rated it worst — the same mistake the "0%
    trigger" badge made on the card, and it buried the clips a human framed
    under every mediocre one the formula produced. They lead, and everything
    else still sorts exactly as asked."""
    ids = _run(SUG_CLIPS, sort_by="trigger", sort_dir="desc")["ids"]
    sug_positions = [ids.index(i) for i in ("sug", "sugdone")]
    assert max(sug_positions) < ids.index("new"), ids
    # And the rest of the list is still ordered by the key that was asked for.
    assert ids.index("new") < ids.index("old"), \
        "the score sort stopped sorting by score"


def test_an_approved_suggestion_cannot_jump_pending_clips_in_the_queue():
    """THE HAZARD IN THE CHANGE ABOVE, held down separately.

    Suggestions now lead on every sort, and the status grouping is still
    date-sorts-only — so on a SCORE sort there is no status band to keep an
    already-decided suggestion behind a clip still waiting on one. That
    combination is unreachable in the product (Clip Review is pending-only, so
    every clip it sorts has the same status) but it is one screen change away
    from being reachable, and the failure would be silent.

    Date sorts, which are what Review defaults to, keep the band."""
    ids = _run(SUG_CLIPS, sort_by="newest")["ids"]
    assert ids.index("sugdone") > ids.index("old"), \
        "an approved suggestion outranked a clip awaiting a decision"

    # The reason the score-sort case cannot bite: Review filters to pending.
    from src.dashboard.api import LANDING_HTML  # noqa: F401  (import guard)
    import re as _re
    review = _re.search(r"function ReviewScreen\(.*?\n\}\n\n", JS, _re.S).group(0)
    assert "c.status==='pending'" in review, \
        "Clip Review stopped filtering to pending, so mixed statuses can now "\
        "reach a score sort and an approved suggestion can lead it"


def test_the_library_does_not_pin_suggestions_forever():
    """queueMode=false. The library is the record of what you kept, ordered by
    when you kept it — an approved suggestion has no claim on the top of it."""
    ids = _run(SUG_CLIPS, sort_by="newest", pending_first=False)["ids"]
    assert ids == ["new", "sugdone", "sug", "old"], ids


def test_clips_without_the_field_are_unaffected():
    """Every clip captured before this feature existed has no `suggested` key.
    They must order exactly as they did — this is the whole existing library."""
    # Against the known baseline, not against another run of the same fixture —
    # the first draft compared _run() to _run(CLIPS), which is the same input
    # twice and would have passed no matter what the comparator did with a
    # missing `suggested` key. None of CLIPS carries the field.
    assert not any("suggested" in c for c in CLIPS)
    assert _run(sort_by="newest")["ids"] == ["b", "a", "d", "c"]
    assert _run(sort_by="trigger", sort_dir="desc")["ids"] == ["b", "c", "a", "d"]


def test_each_screen_passes_the_queue_flag_it_should():
    """The comparator honouring queueMode is only half of it — the screens have
    to PASS the right value. Mutation testing caught this: flipping the
    Library's call to `true` left every behavioural test above green, because
    they hand the flag to the comparator directly and never read the call site.
    Review is the queue; the Library is a record."""
    # The flag became a MODE when the grouping was made a user choice: it was
    # applied before the sort key, so it silently overrode it and there was no
    # way to see the queue in one true order. Review passes its state variable
    # (defaulting to grouped); the Library is a record and passes the literal.
    review = re.search(r"sortClips\(filtered,\s*sortBy,\s*sortDir,\s*(\w+)\)", JS)
    assert review and review.group(1) == "group", \
        "Clip Review no longer sorts as a queue"
    assert re.search(r"const \[group, setGroup\] = useState\('highlights'\)", JS), \
        "Review no longer DEFAULTS to putting highlights first"
    lib = re.search(r"sortClips\(\s*\n?\s*filterClips\(approved.*?sortBy,\s*sortDir,\s*'(\w+)'\)",
                    JS, re.S)
    assert lib and lib.group(1) == "strict", \
        "the Library now pins highlights to the top of what you have kept"


# ── the two things the highlight kind made possible ──────────────────────────
#
# Highlights became their own kind of clip and the controls did not keep up.
# Two things were asked for and neither was reachable:
#
#   * one true chronological order. The queue lifts highlights above everything
#     else BEFORE the sort key is applied, so "date added" silently meant "every
#     highlight, then the rest by date". Correct as a default, but there was no
#     way off it.
#   * strictly highlights. There was no filter for what a clip IS at all, only
#     for which streamer it came from.

# Interleaved deliberately: a highlight is NOT the newest here, so an ordering
# that only looks right because the fixture was already in order cannot pass.
MIXED = [
    {"id": "d1", "status": "pending", "channel": "zeta", "created_at": 100,
     "trigger_score": 91, "duration_seconds": 12, "suggested": False},
    {"id": "h1", "status": "pending", "channel": "aceu", "created_at": 200,
     "suggested": True, "clipper_count": 9, "suggested_views": 400},
    {"id": "d2", "status": "pending", "channel": "mid", "created_at": 300,
     "trigger_score": 55, "duration_seconds": 58, "suggested": False},
    {"id": "h2", "status": "pending", "channel": "beta", "created_at": 400,
     "suggested": True, "clipper_count": 2, "suggested_views": 900},
    {"id": "d3", "status": "pending", "channel": "aceu", "created_at": 500,
     "trigger_score": 73, "duration_seconds": 41, "suggested": False},
]


def _filter(clips, chan="all", kind="all"):
    harness = textwrap.dedent("""
    %s
    console.log(JSON.stringify(filterClips(%s, %s, %s).map(c => c.id)));
    """) % (_sort_block(), json.dumps(clips), json.dumps(chan), json.dumps(kind))
    out = subprocess.run([NODE, "-e", harness], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_strict_order_gives_one_unbroken_chronological_sequence():
    """THE ASK. Grouped, the highlights lead whatever the sort says; strict puts
    every clip where its own timestamp belongs."""
    grouped = _run(MIXED, "newest", "desc", group="highlights")["ids"]
    strict = _run(MIXED, "newest", "desc", group="strict")["ids"]
    assert strict == ["d3", "h2", "d2", "h1", "d1"], f"not chronological: {strict}"
    assert grouped == ["h2", "h1", "d3", "d2", "d1"], \
        f"the default stopped leading with highlights: {grouped}"
    assert grouped != strict, "the two modes are identical, so the control does nothing"


def test_strict_order_reverses_cleanly():
    assert _run(MIXED, "newest", "asc", group="strict")["ids"] == \
        ["d1", "h1", "d2", "h2", "d3"]


def test_highlights_can_be_looked_at_on_their_own():
    """THE OTHER ASK, its inverse, and combined with the streamer filter."""
    assert _filter(MIXED, kind="highlight") == ["h1", "h2"]
    assert _filter(MIXED, kind="detected") == ["d1", "d2", "d3"]
    assert _filter(MIXED, kind="all") == ["d1", "h1", "d2", "h2", "d3"], \
        "the unfiltered view drops clips"
    assert _filter(MIXED, chan="aceu", kind="detected") == ["d3"], \
        "the streamer and kind filters do not combine"


def test_a_measure_that_cannot_describe_a_clip_sinks_it_both_ways(
        sort_by="audience"):
    """An ordinary clip carries no audience signal — not a zero, NONE. Ranking
    it worst repeats the mistake the old "0% trigger" badge made, and asking
    for the WEAKEST signal first must not answer with a wall of clips the
    measure was never taken on.

    One sort now, not two: a second key ordered by a number shown nowhere in
    the UI, so nobody could tell what it was doing."""
    for direction in ("desc", "asc"):
        ids = _run(MIXED, sort_by, direction, group="strict")["ids"]
        assert ids[:2] == ["h1", "h2"] or ids[:2] == ["h2", "h1"], \
            f"{sort_by} {direction}: a clip the measure cannot describe led: {ids}"
        assert set(ids[2:]) == {"d1", "d2", "d3"}


def test_sorting_by_a_text_field_does_not_silently_sort_nothing():
    """The comparator subtracts, and subtracting two strings is NaN. A
    comparator returning NaN leaves the array untouched, which reads as a dead
    control rather than as a bug."""
    az = _run(MIXED, "channel", "asc", group="strict")["ids"]
    za = _run(MIXED, "channel", "desc", group="strict")["ids"]
    # h1 and d3 are both 'aceu' and tie on the key, so the documented tiebreak
    # applies: newest first inside a tie puts d3 (500) above h1 (200).
    assert az == ["d3", "h1", "h2", "d2", "d1"], f"A to Z is wrong: {az}"
    assert za == ["d1", "d2", "h2", "d3", "h1"], f"Z to A is wrong: {za}"
    assert az != [c["id"] for c in MIXED], "the text sort left the list as it found it"


def test_the_text_sorts_direction_reads_as_letters_not_numbers():
    assert _run(MIXED, "channel", "asc")["dirLabel"] == "A to Z"
    assert _run(MIXED, "channel", "desc")["dirLabel"] == "Z to A"


def test_every_offered_sort_actually_reorders_something():
    """A key that coalesces every clip to one value is a menu entry that does
    nothing when you pick it."""
    orders = {}
    for key in _run(MIXED)["known"]:
        orders[key] = tuple(_run(MIXED, key, "desc", group="strict")["ids"])
        assert sorted(orders[key]) == sorted(c["id"] for c in MIXED), \
            f"{key} lost or duplicated a clip: {orders[key]}"
    assert len(set(orders.values())) >= 5, \
        f"{len(orders)} sorts produce only {len(set(orders.values()))} orderings"


# ── the controls are wired to all of it ──────────────────────────────────────

def test_both_screens_offer_the_kind_filter():
    """A comparator supporting a sort is worth nothing if no menu offers it, and
    the same goes for the filter."""
    assert JS.count("kind={effKind} setKind={setKind}") == 2, \
        "only one of the two clip screens can filter by kind"


def test_the_order_toggle_belongs_to_the_queue_alone():
    """The Library never groups, so the toggle would have one meaningful
    setting there."""
    assert JS.count("setGroup={setGroup}") == 1, \
        "the order control leaked onto the screen that does not group"
    lib = _screen("LibraryScreen")
    assert "setGroup" not in lib, "the Library offers a grouping toggle"


def test_a_filter_whose_options_all_select_the_same_thing_is_hidden():
    """With no highlights on screen the three options mean empty, everything and
    everything. Same rule the streamer menu already follows."""
    assert "hasHighlights && <RdMenu" in JS, \
        "the kind filter renders even when every clip is the same kind"


def test_losing_the_last_highlight_does_not_strand_the_screen_empty():
    """Approve the only highlight while "Highlights only" is selected and the
    control disappears with it, leaving the view pinned to an empty set with no
    visible way back. Both screens fall back to showing everything."""
    assert JS.count("(kind!=='all' && !hasHighlights) ? 'all' : kind") == 2, \
        "a screen can be left filtered to a kind it can no longer show"


# ── the menus have to be readable by someone who has never seen the backend ──
#
# The first version of these controls shipped labels named after the data:
# "Clippers" (clipper_count), "Views on Twitch" (suggested_views), "Detected
# only" (not suggested), "Strict order" (the comparator's mode). Every one of
# them names a thing in the code, and three of them quietly tell the reader
# that a highlight came from somebody else clipping the moment — which the card
# and the detail panel had already, deliberately, stopped saying.

def _menu_labels(const: str) -> list:
    m = re.search(r"const " + const + r" = \[(.*?)\];", JS, re.S)
    assert m, const + " not found"
    return re.findall(r"l:'([^']+)'", m.group(1))


def _all_menu_labels() -> dict:
    labels = dict(p.split("|", 1) for p in _run()["labels"])
    for i, l in enumerate(_menu_labels("CLIP_KINDS")):
        labels["kind" + str(i)] = l
    for i, l in enumerate(_menu_labels("CLIP_GROUPS")):
        labels["group" + str(i)] = l
    return labels


@pytest.mark.parametrize("word", [
    "clipper",     # names other people's actions, and the UI stopped saying it
    "suggest",     # our internal name for a highlight
    "viewer",      # ditto: "2 viewers clipped it" is what this replaced
    "api",
    "queue_",
    "_count",
    "_score",
    "boolean",
    "strict",      # describes the comparator, not what the reader gets
    # "Detected" is a real word in this UI — it is the weakest rung of the
    # Audience signal scale in the detail panel — but never as the NAME of a
    # set. "Detected only" was our word for "not a highlight" and is printed on
    # nothing the reader can point at. Added after a mutation put it back and
    # every other guard here stayed green.
    "detect",
])
def test_no_menu_label_is_named_after_the_implementation(word):
    """Held as a word list rather than an exact set of labels: the wording will
    keep being edited, and the thing that must not come back is the VOCABULARY,
    not one particular phrasing."""
    for key, label in _all_menu_labels().items():
        assert word not in label.lower(), \
            f"the {key} option reads {label!r}, which names the implementation"


def test_no_menu_label_leaks_a_field_name():
    for key, label in _all_menu_labels().items():
        assert "_" not in label, f"{key} shows a field name: {label!r}"
        assert label == label.strip() and label[0].isupper(), \
            f"{key} is not written as a label: {label!r}"


def test_the_audience_sort_uses_the_same_words_as_the_clip_card():
    """A menu entry the reader cannot connect to anything on screen is one they
    have to guess at. This sorts by clipper_count, and the detail panel has
    always shown that field as "Audience signal" — so the menu says the same
    thing, and this fails if either side is renamed alone."""
    labels = dict(p.split("|", 1) for p in _run()["labels"])
    assert labels.get("audience") == "Audience signal", \
        f"the audience sort is labelled {labels.get('audience')!r}"
    assert '<span className="mk">Audience signal</span>' in JS, \
        "the detail panel no longer calls it Audience signal, so the menu and " \
        "the card now disagree about what this number is"


def test_the_kind_filter_is_named_for_the_badge_on_the_card():
    """"Highlight" is printed on the card. It is the only handle the reader has
    on what makes these clips different, so the filter uses that word."""
    kinds = _menu_labels("CLIP_KINDS")
    assert any("Highlight" in k for k in kinds), \
        f"the kind filter never says Highlight: {kinds}"
    assert ">Highlight" in JS, "the card stopped printing the Highlight badge"


@pytest.mark.parametrize("field,desc,asc", [
    ("length",   "Longest first",   "Shortest first"),
    ("audience", "Strongest first", "Weakest first"),
])
def test_a_number_sort_says_what_it_does_to_that_number(field, desc, asc):
    """"High to low" is true of every numeric field and tells the reader
    nothing about this one. A length sorted high-to-low is longest first, and
    an audience signal graded Detected / Strong / Very strong is strongest
    first — those are the words somebody can act on.

    Same principle the date columns already followed: "Ascending" on a date is
    a small riddle, "Oldest first" is not."""
    assert _run(MIXED, field, "desc")["dirLabel"] == desc
    assert _run(MIXED, field, "asc")["dirLabel"] == asc


def test_no_direction_label_is_left_speaking_in_generic_numbers():
    """Every sort whose field has a natural word for its ends should use it.
    Trigger score and Virality are percentages the card prints as "N% trigger"
    and "N% viral", so high/low IS their language and they are exempt."""
    generic = set()
    for key in _run(MIXED)["known"]:
        label = _run(MIXED, key, "desc")["dirLabel"]
        if label in ("High to low", "Low to high"):
            generic.add(key)
    assert generic <= {"trigger", "virality"}, (
        f"these sorts still describe themselves as plain numbers: "
        f"{sorted(generic - {'trigger', 'virality'})}")


# ── the two halves, sorted independently ─────────────────────────────────────
#
# "Highlights first" groups them, but ONE key still governed both halves — so
# there was no way to order highlights by how strong the signal was while
# ordering the rest by score. Split mode gives each half its own control.

def test_split_mode_is_offered_as_a_third_way_to_order_the_queue():
    groups = _menu_labels("CLIP_GROUPS")
    assert len(groups) == 3, f"the order menu has {len(groups)} options: {groups}"
    m = re.search(r"const CLIP_GROUPS = \[(.*?)\];", JS, re.S)
    assert "'split'" in m.group(1), "there is no split mode"


def test_each_half_is_sorted_by_its_own_key():
    """The load-bearing behaviour: the two halves are sorted by SEPARATE calls,
    so a key chosen for one cannot reach the other."""
    hi = _run([c for c in MIXED if c["suggested"]], "audience", "desc",
              group="strict")["ids"]
    rest = _run([c for c in MIXED if not c["suggested"]], "trigger", "desc",
                group="strict")["ids"]
    assert hi == ["h1", "h2"], f"highlights not ordered by audience signal: {hi}"
    assert rest == ["d1", "d3", "d2"], f"the rest not ordered by trigger: {rest}"
    # And the combined list is one half then the other, never interleaved.
    assert hi + rest == ["h1", "h2", "d1", "d3", "d2"]


def test_the_screen_sorts_the_two_halves_with_two_different_states():
    """A single sort state driving both sections would put a control on each
    heading that moved the other one too."""
    review = _screen("ReviewScreen")
    assert "const [restBy, setRestBy]" in review and "const [restDir, setRestDir]" in review, \
        "the non-highlight half has no sort state of its own"
    assert re.search(r"hiClips = split \? sortClips\(filtered\.filter\(c=>c\.suggested\),\s*\n?\s*sortBy, sortDir", review), \
        "the highlights half is not sorted by the primary sort"
    assert re.search(r"restClips = split \? sortClips\(filtered\.filter\(c=>!c\.suggested\),\s*\n?\s*restBy, restDir", review), \
        "the other half does not use its own sort"


def test_split_needs_both_halves_to_exist():
    """Filtered to one kind, or with no highlights in the queue at all, there is
    no second section — the mode would draw one list under a heading that
    implies there is another."""
    review = _screen("ReviewScreen")
    assert "group === 'split' && hasHighlights && effKind === 'all'" in review, \
        "split renders even when there is nothing to split"


def test_a_split_section_with_nothing_in_it_draws_nothing():
    """With a streamer filter on, one half is routinely empty, and a heading
    over no clips reads as a bug."""
    sect = _screen("ClipSection")
    assert "if(!clips.length) return null;" in sect, \
        "an empty section still renders its heading"


def test_the_toolbar_sort_stands_down_when_the_sections_carry_it():
    """Two controls for one job, and the toolbar one would silently drive only
    the Highlights half."""
    assert "hideSort={split || pending === 0}" in JS, "the toolbar keeps its sort in split mode"
    controls = _screen("ClipControls")
    assert "{!hideSort && <SortPicker" in controls, \
        "ClipControls ignores hideSort"


def test_the_split_sections_scroll_as_one_list():
    """.rd-grid IS the scrolling box (flex:1 + overflow-y:auto). Stacking two of
    them gives the screen two scrollbars and pins each half inside its own
    little viewport, which is why the sections use a plain grid inside one
    scrolling wrapper."""
    css = SRC.split('<script type="text/babel">')[0]
    grid = re.search(r"\n\.rd-grid\{([^}]*)\}", css).group(1)
    assert "overflow-y:auto" in grid, "the plain grid stopped being the scroller"
    sect_g = re.search(r"\n\.rd-sect-g\{([^}]*)\}", css).group(1)
    assert "overflow" not in sect_g, \
        "a split section scrolls on its own, so the queue has two scrollbars"
    assert "flex:1" not in sect_g, "a split section fights the wrapper for height"
    wrap = re.search(r"\n\.rd-sects\{([^}]*)\}", css).group(1)
    assert "overflow-y:auto" in wrap, "the split wrapper does not scroll"
    # Same column rule as the single-list grid, or the cards change size when
    # you switch modes.
    col = re.search(r"minmax\(\d+px,1fr\)", grid).group(0)
    assert col in sect_g


def test_the_sort_control_is_not_written_twice():
    """It is on the toolbar and on both section headings now. Three copies of a
    menu is how one of them ends up offering a sort the others do not."""
    assert JS.count("<RdMenu label={compact ? '' : 'Sort'}") == 1, \
        "the sort menu markup exists more than once"
    assert JS.count("<SortPicker") >= 2, "SortPicker is not actually reused"


def test_the_split_view_is_not_nested_inside_the_card_grid():
    """THE BUG THE RENDER CAUGHT AND THE TESTS DID NOT.

    .rd-grid is `display:grid` with `repeat(auto-fill,minmax(310px,1fr))`
    columns AND its own `overflow-y:auto`. The split view was first written
    INSIDE it, which made the entire two-section layout a single grid item: both
    sections were crushed into one 310px column, the section sort control was
    clipped mid-word, four fifths of the screen was empty, and there were two
    nested scrollbars.

    Every test passed, because they checked the CSS rules in isolation and the
    JSX for the right class names — neither of which can see one element being
    inside another. Only the screenshot showed it.

    So this checks the STRUCTURE: the split view and the grid must be
    alternatives, never one inside the other."""
    review = _screen("ReviewScreen")
    assert 'className="rd-sects"' in review and 'className="rd-grid"' in review
    sects = review.index('className="rd-sects"')
    grid = review.index('className="rd-grid"')
    assert sects < grid, (
        "the split view is rendered inside .rd-grid, which is a multi-column "
        "grid and a scroller — it will be crushed into one column")
    assert "{split && shown.length > 0" in review, \
        "the split view and the grid are not the two arms of one choice"
