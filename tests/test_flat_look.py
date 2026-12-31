"""The inside of the site after the facelift (owner, 2026-12-31: "a huge ui
facelife ... super polished and clean", with the landing page left as it is).

What these hold: one flat ground, one amber button for the thing to press, a
short list of corners, and no glow, glass or gradient creeping back in one rule
at a time, which is how the old look came to have 21 greys and 77 shadows."""

import re

import pytest

from src.dashboard import api
from src.dashboard.aurora_html import DASHBOARD_HTML

CSS = re.sub(r"/\*.*?\*/", "", DASHBOARD_HTML[DASHBOARD_HTML.index("<style>"):DASHBOARD_HTML.index("</style>")], flags=re.S)
JSX = DASHBOARD_HTML[DASHBOARD_HTML.index('<script type="text/babel">'):]
RULES = [(" ".join(s.split()), b) for s, b in re.findall(r"([^{}]+)\{([^{}]*)\}", CSS)]


def _rule(sel):
    hit = [b for s, b in RULES if s == sel]
    assert hit, f"{sel} is gone"
    return hit[0]


# A gradient is allowed only where it is a picture's own shade, a shimmer that
# moves, a slider's line or a select's arrow. Each is named here.
GRADIENTS = (".rd-learnbar", ".rd-nudge", ".plat-wipe", ".rd-thumb", ".rd-modal-media .thumb", ".cmp-hz-badge",
             ".vod-hl-badge", ".apt-prev", ".rd-quota-full", "select.", "input[type=range]", ".rd-sk", ".rd-calbar",
             "::before", "::after")


def test_a_panel_is_one_flat_colour():
    for sel in ("body", ".rd-app", ".glass", ".rd-nav", ".rd-header", ".rd-clip", ".rd-stream", ".sc-cal", ".ed", ".ed-main",
                ".rd-modal", ".rd-ann", ".apx-hero", ".cmp-card", ".cmp-join"):
        for s, b in RULES:
            if s == sel:
                assert "gradient" not in b, f"{sel} has a gradient again: {b}"


def test_gradients_stay_on_the_short_list():
    stray = [s for s, b in RULES if "gradient(" in b and not any(k in s for k in GRADIENTS)]
    assert not stray, f"a gradient outside the short list: {stray}"


def test_nothing_is_glass():
    assert "backdrop-filter" not in CSS and "backdropFilter" not in JSX


def test_only_things_that_float_have_a_shadow():
    """One token, and only on what sits over the page. A spread-only shadow is
    a line, not a shadow, so those are free."""
    for s, b in RULES:
        for v in re.findall(r"box-shadow:([^;]+)", b):
            soft = [x for x in re.split(r",(?![^(]*\))", v) if not re.match(r"\s*(inset )?0 0 0 ", x)]
            soft = [x for x in soft if x.strip() not in ("none", "var(--shadow-pop)") and "!important" not in x]
            assert not soft, f"{s} has a shadow of its own: {soft}"


def test_the_corners_come_from_the_short_list():
    ok = {"0", "50%", "999px", "99px", "2px", "3px", "4px", "1px", "inherit"}
    stray = {}
    for s, b in RULES:
        for v in re.findall(r"border-radius:([^;]+)", b):
            for x in v.replace("!important", "").split():
                if x not in ok and not re.fullmatch(r"var\(--r-(sm|md|lg|xl|pill)\)", x):
                    stray[s] = v
    assert not stray, f"corners off the list: {stray}"
    root = CSS[CSS.index(":root"):CSS.index("}", CSS.index(":root"))]
    assert re.findall(r"--r-(?:sm|md|lg|xl):\s*(\d+)px", root) == ["4", "6", "8", "12"]


def test_the_thing_to_press_is_amber_and_nothing_else_is():
    grad = _rule(".rd-btn.grad")
    assert "var(--cta)" in grad and "var(--cta-ink)" in grad
    assert "--cta: #f7a745" in CSS
    for s in (".rd-btn", ".rd-btn.live", ".rd-btn.danger"):
        assert "--cta" not in _rule(s)


def test_a_switch_shows_where_the_keyboard_is():
    """`all:unset` drops the ring, and the first version of this look had no
    ring on any switch: caught by tabbing through it."""
    assert ':is(a,button,summary,[tabindex="0"]):focus-visible{' in CSS
    assert "all:unset" in _rule(".ap-switch")


def test_a_question_popup_does_not_open_with_an_answer_ringed():
    """The focus went to the first answer, whose ring read as already picked."""
    assert "el.querySelector('button'); if (f) f.focus()" not in JSX
    assert JSX.count('<div className="rd-onb glass" ref={box} tabIndex={-1}>') == 3
    assert JSX.count("(document.activeElement === first || document.activeElement === box.current)") == 3


def test_the_two_platform_buttons_are_as_wide_as_each_other():
    """The coloured pill is half the control. Side by side at their own widths
    "Twitch" was wider than half, and the pill stopped short of its name."""
    assert "grid-auto-columns:1fr" in _rule(".plat-switch")


@pytest.mark.parametrize("name", ["LOGIN_HTML", "PAYWALL_HTML", "_PLAN_CHANGE_HTML", "_PORTAL_ERROR_HTML",
                                  "_SIGN_OUT_HTML", "_GOOGLE_UNVERIFIED_HTML"])
def test_the_pages_round_the_app_wear_the_same_look(name):
    html = getattr(api, name)
    css = html[html.index("<style>"):html.index("</style>")]
    assert "#0a0a0c" in css
    assert "gradient" not in css and "blur(" not in css and "drop-shadow" not in css


def test_the_landing_page_was_left_alone():
    """Its own page: it keeps the pictures, lights and type the owner loves."""
    css = api.LANDING_HTML[api.LANDING_HTML.index("<style>"):]
    assert "--bone:#0A0A0C" in css and "'Lobster'" in css and ".proof" in css and "--lit" in css
