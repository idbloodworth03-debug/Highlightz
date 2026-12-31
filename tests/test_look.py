"""How the inside of the site looks (owner, 2026-12-31).

First: "a huge ui facelife ... super polished and clean", with the landing page
left as it is. Then, of the plain dark version that made: "I like the look but
I still want the colors like I had on the other screen I need it colorful and I
dont want it too different so people dont understand it anymore".

So: the clean layout, in the purple and pink people know, with every button
where it was and named as it was."""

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


def test_the_owners_colours_are_the_apps_colours():
    root = CSS[CSS.index(":root"):CSS.index("}", CSS.index(":root"))]
    assert "--grad: linear-gradient(135deg,#f943ff 0%,#b86adc 52%,#7c6bff 100%)" in root
    assert "--acc: #c489e4" in root and "--rd-bg: #0e0b11" in root
    # The button, the badge on a tab, the switch, the bars and the avatars.
    for sel in (".rd-btn.grad", ".rd-nav .navbadge", ".ap-switch.on", ".rd-weight .wf", ".rd-clip-ch .av",
                ".rd-user-chip .uc-init", ".ed-play", ".apx-ico"):
        assert "background:var(--grad)" in _rule(sel), sel
    # Yes is green, no is red, and Force clip is orange.
    assert "background:var(--live)" in _rule(".rd-btn.live")
    assert "color:var(--danger)" in _rule(".rd-btn.danger")
    assert "color:var(--warm)" in _rule(".rd-btn.ghost-force")


def test_every_panel_is_lit_by_one_name():
    """One token, made from the platform's own accent, so a panel cannot stay
    purple on Kick, and a change of mind is one line."""
    for sel in (".glass", ".rd-clip", ".rd-metrics", ".apx-hero"):
        assert "background:var(--lit)" in _rule(sel), sel
    lit = re.search(r"--lit:([^;]+);", CSS).group(1)
    assert "var(--acc-2)" in lit and "#" not in lit


@pytest.mark.parametrize("theme", [".kick-theme", ".yt-theme"])
def test_the_other_platforms_recolour_all_of_it(theme):
    rule = _rule(theme)
    for name in ("--acc:", "--acc-2:", "--acc-3:", "--acc-soft:", "--acc-line:", "--grad:", "--grad-soft:", "--glow:"):
        assert name in rule, f"{theme} leaves {name} purple"


def test_the_calendar_is_the_one_surface_with_no_light_in_it():
    """Owner, 2026-09-19: "I dont like the weird aura gradient going on inside
    the scheduler"."""
    assert "background:var(--rd-bg-2)" in _rule(".sc-cal")


def test_people_find_things_where_they_were():
    """The sidebar's order and icons, the account at the top right, Sign out at
    the foot, and a clip card that says who, what, then when."""
    nav = re.search(r"const NAV=\[(.*?)\];", JSX).group(1)
    assert re.findall(r"label:'([^']+)'", nav) == [
        "Live Streams", "Clip Review", "Clip Library", "VOD Scanner", "Editor", "Scheduler", "Marketplace",
        "Training", "Landing Page", "Tutorial", "Settings", "Feedback"]
    assert "{id:'uploads',label:'Editor',icon:'upload'" in nav
    head = JSX[JSX.index('<header className="rd-header">'):JSX.index("</header>")]
    assert head.index("plat-switch") < head.index('className="rd-live"') < head.index("<InboxBell") < head.index('className="rd-user-chip"')
    side = JSX[JSX.index("<nav className={'rd-nav'"):JSX.index("</nav>")]
    assert '<span className="tx">Sign out</span>' in side
    card = JSX[JSX.index("function RdClip({"):JSX.index("function UndoToast(")]
    order = [card.index(x) for x in ('className="rd-clip-ch"', 'className="rd-clip-title"', 'className="rd-clip-meta"', 'className="rd-clip-actions"')]
    assert order == sorted(order)


def test_a_cards_buttons_have_names():
    card = JSX[JSX.index("function RdClip({"):JSX.index("function UndoToast(")]
    for name in ("Approve</button>", "Reject</button>", "Download</a>", "Edit</button>", "Post</button>", "'Open on ' + outName"):
        assert name in card, name


def test_what_you_can_do_to_a_channel_is_always_in_sight():
    """They showed only under the pointer in the plain version."""
    assert "rd-stream:hover .rd-stream-actions" not in CSS


def test_nothing_is_glass():
    assert "backdrop-filter" not in CSS and "backdropFilter" not in JSX


def test_shadows_come_from_two_names():
    """`--shadow-pop` under what floats over the page and `--glow` under the
    button to press. There were 77 of them. A spread-only shadow is a line, not
    a shadow, so those are free; a Highlight card keeps its own small one."""
    for s, b in RULES:
        for v in re.findall(r"box-shadow:([^;]+)", b):
            soft = [x for x in re.split(r",(?![^(]*\))", v) if not re.match(r"\s*(inset )?0 0 0 ", x)]
            soft = [x for x in soft if x.strip() not in ("none", "var(--shadow-pop)", "var(--glow)") and "!important" not in x]
            if s == ".rd-clip.suggested":
                continue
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
    assert re.findall(r"--r-(?:sm|md|lg|xl):\s*(\d+)px", root) == ["6", "10", "14", "18"]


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
    assert "#0e0b11" in css and "#f7a745;color:#0a0a0c" not in css
    assert "blur(" not in css
    if name != "LOGIN_HTML":      # its one button is Twitch's purple
        assert "linear-gradient(135deg,#f943ff 0%,#b86adc 52%,#7c6bff 100%)" in css


def test_the_landing_page_was_left_alone():
    """Its own page: it keeps the pictures, lights and type the owner loves."""
    css = api.LANDING_HTML[api.LANDING_HTML.index("<style>"):]
    assert "--bone:#0A0A0C" in css and "'Lobster'" in css and ".proof" in css and "--lit" in css
