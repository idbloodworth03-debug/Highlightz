"""Every word and every image on /tutorial, in one place.

WHY A DATA FILE. The page's layout code renders this list and nothing else, so
copy and screenshots can be rewritten without going near the HTML — and, more
importantly, so the tutorial's claims sit somewhere a test can read. The whole
failure mode of a walkthrough is documenting a button that no longer exists;
tests/test_tutorial.py asserts that every label quoted below is still present
in the live dashboard source.

SCOPE IS DELIBERATE. The Clip Editor, the Scheduler and auto-captions are NOT
documented here. Captions are off in production (CAPTIONS_ENABLED is unset, so
settings.captions_enabled is False and the panel does not render); the Editor
and Scheduler were excluded by the owner. Documenting a tab a reader cannot
open is worse than omitting it — they go looking, fail, and stop trusting the
rest of the page.

EVERY LABEL IN **BOLD** IS COPIED FROM THE REAL UI. "Monitor stream", "Scan
VOD", "Search a streamer", the nine preset names, the empty-state sentences —
all lifted from src/dashboard/aurora_html.py rather than invented, so a reader
can pattern-match the page against their screen.

MEDIA. Paths are relative to /static/tutorial/. A missing file is not an error:
the renderer draws a labelled placeholder instead, so the page ships and stays
readable before a single screenshot is captured. Regenerate with
`node scripts/capture_tutorial_media.mjs`.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from config.settings import settings
from src.billing import watch_hours as _wh
from src.billing.plans import PLAN_LIMITS


@dataclass(frozen=True)
class Media:
    """One image or video slot.

    `caption` is not decoration — it is the text description that makes a video
    usable with sound off, and it is rendered visibly beneath every video
    rather than hidden in an attribute.
    """
    src:     str                 # "04-add-stream.webp" — bare filename. Screenshots are
                                 # WebP (site audit, 2026-12-14: the PNGs made /tutorial
                                 # 2.1 MB); the PNGs stay so old links still resolve.
    alt:     str                 # real alt text, never "screenshot"
    kind:    str = "image"       # "image" | "video"
    caption: str = ""            # shown under video; required for kind="video"
    poster:  str = ""            # video poster frame; defaults to <stem>-poster.jpg
    width:   int = 1440          # intrinsic size, so the box reserves space
    height:  int = 900           # and nothing shifts while it loads

    @property
    def poster_src(self) -> str:
        if self.poster:
            return self.poster
        return self.src.rsplit(".", 1)[0] + "-poster.jpg"

    @property
    def stem(self) -> str:
        return self.src.rsplit(".", 1)[0]


@dataclass(frozen=True)
class Section:
    id:    str                          # anchor + TOC target
    nav:   str                          # short label for the TOC
    title: str
    body:  str = ""
    steps: tuple[str, ...] = ()         # numbered, using real UI labels
    media: Media | None = None
    tip:   str = ""                     # the "Tip" callout
    plan:  str = ""                     # "" | "Pro" — renders a plan chip
    note:  str = ""                     # caveat rendered under the steps


# ── Hero ─────────────────────────────────────────────────────────────────────

HERO_TITLE = "How to use Highlightz"
HERO_LEAD = (
    "Highlightz watches a live Twitch stream, scores every second, and clips the "
    "good parts by itself. This page walks through every screen, from connecting "
    "your account to approving your first clip, using the exact buttons you will see."
)
# STILLS, NOT VIDEO. Screen recordings of this dashboard came out soft and
# juddery: Chrome's screencast only emits a frame when the page repaints, so a
# mostly-static UI captures at ~16fps no matter how it is encoded. A screenshot
# has none of those problems — it is pixel-exact, loads instantly, and a reader
# following along wants to compare a still against their own screen anyway.
HERO_MEDIA = Media(
    src="00-overview.webp",
    alt="The Highlightz dashboard on the Live Streams tab: a monitored channel with "
        "a live trigger score of 94, its score chart climbing past the threshold, "
        "and the clips it has caught listed below.",
)


# ── Get started in 4 steps ───────────────────────────────────────────────────

# FREE HAS CLOSED (2026-12-26, plans.free_closed): the smallest plan is then
# Basic, with Free's numbers, and nothing here may offer a free plan. Built
# at import, which is right: the switch is written to .env and the app
# restarts.
def _closed() -> bool:
    from src.billing.plans import free_closed
    return free_closed()


_ENTRY = PLAN_LIMITS["basic" if _closed() else "free"]


def _entry_price(style: str = "words") -> str:
    from src.billing.plans import ENTRY_PLAN, price_text
    return price_text(ENTRY_PLAN, style)


def _vod_text(limits: dict) -> str:
    from src.billing.plans import vod_text
    return vod_text(limits)


QUICKSTART_TITLE = "Get started in 4 steps"
QUICKSTART_LEAD = (
    # Derived, not typed: this quoted 20 and 3 as literals and would have gone
    # on stating them after the plan moved.
    (f"{_ENTRY['label']} is {_entry_price()} with no time limit — one channel watched, a "
     if _closed() else
     "The free plan needs no card and does not expire — one channel watched, a ")
    + f"queue of {_ENTRY['max_pending']} clips, up to "
    f"{_ENTRY['max_suggested']} highlight clips on top of that, "
    f"and {_ENTRY['max_library_week']} "
    "clips a week you can keep. You can be monitoring a live channel before "
    "you finish reading this page."
)

QUICKSTART: tuple[Section, ...] = (
    Section(
        id="qs-signin",
        nav="Sign in",
        title="Sign in with Twitch",
        body=(
            "Highlightz has no separate password. You sign in with the Twitch "
            "account the clips should belong to, because clips are created "
            "under that account through Twitch's official API."
        ),
        steps=(
            "Click **Get started** in the top-right of the homepage.",
            "On the sign-in screen, click **Continue with Twitch**.",
            "Twitch asks you to authorise Highlightz. Approve it.",
        ),
        media=Media(
            src="01-signin.webp",
            alt="The Highlightz sign-in card with a Continue with Twitch button.",
        ),
        tip=(
            "Sign in with the account you want the clips on. Whichever Twitch "
            "account you authorise is the one every clip gets attributed to."
        ),
    ),
    Section(
        id="qs-welcome",
        nav="First look",
        title="Name a channel to watch",
        body=(
            "A new account opens on one question: which channel to watch. "
            "Yours or someone else's, both work. The rest of the app appears as "
            "soon as you have answered it."
        ),
        steps=(
            "Type a channel's name in the box, or paste its link.",
            "Click **Watch**. Scoring starts within seconds of the channel going live.",
        ),
        media=Media(
            src="02-welcome.webp",
            alt="The first screen, headed Add a channel to watch, with one box for "
                "the channel's name and a Watch button.",
        ),
    ),
    Section(
        id="qs-add",
        nav="Add a channel",
        title="Add more channels",
        body=(
            "Every other channel is added from **Live Streams**. It does not "
            "have to be your own — you can monitor any live Twitch channel that "
            "has not opted out."
        ),
        steps=(
            "Open the **Live Streams** tab.",
            "Type a name into **Search a streamer**. Suggestions appear as you type.",
            "Pick a preset that matches the content — see the list below.",
            "Click **Monitor stream**.",
        ),
        media=Media(
            src="03-add-stream.webp",
            alt="The Add a stream panel with a channel typed into the search box, the "
                "preset dropdown open, and the Monitor stream button below it.",
        ),
        tip=(
            "The channel has to be live for anything to happen. Adding an offline "
            "channel is fine — it simply waits, and starts scoring the moment "
            "that streamer goes live."
        ),
    ),
    Section(
        id="qs-approve",
        nav="Approve a clip",
        title="Approve your first clip",
        body=(
            "Clips do not go anywhere until you say so. Every capture lands in "
            "**Clip Review** and waits for you."
        ),
        steps=(
            "Open the **Clip Review** tab.",
            "Watch the clip in place.",
            "Click **Approve** to keep it, or **Reject** to bin it.",
        ),
        media=Media(
            src="04-approve.webp",
            alt="A pending clip in the review queue with its trigger score, title and "
                "channel, and the Approve and Reject buttons beneath it.",
        ),
        tip=(
            "Rejecting is not wasted effort. Every reject raises that channel's "
            "bar and every approve lowers it, so the detector tunes itself to your "
            "taste as you go."
        ),
    ),
)


# ── One section per feature ──────────────────────────────────────────────────

FEATURES: tuple[Section, ...] = (
    Section(
        id="live-streams",
        nav="Live Streams",
        title="Live Streams",
        body=(
            "This is the control room: every channel you are watching, its live "
            "trigger score, and the chart of how that score has been moving. "
            "A channel scores against **its own** normal, so a quiet chess stream "
            "and a loud FPS stream fire at the same fairness."
        ),
        steps=(
            "Type a channel into **Search a streamer** and pick it from the list.",
            "Choose the preset that fits: **Default**, **Small streamer**, **FPS**, "
            "**MOBA**, **Chess / Strategy**, **Casino / Gambling**, **IRL / Outdoor**, "
            "**Variety / Just Chatting** or **Sports**.",
            "Click **Monitor stream**. It appears under **Monitored streams**.",
            "To stop watching a channel, remove it from that list.",
        ),
        media=Media(
            src="05-live-streams.webp",
            alt="The Live Streams tab showing a monitored channel with a live trigger "
                "score and a chart of the score over time.",
        ),
        tip=(
            "The preset only sets the starting point. Highlightz keeps learning the "
            "channel after that, so picking the closest match is good enough — you "
            "do not need to get it perfect."
        ),
        note=(
            "Before you see anything move, the channel has to be live. An empty "
            "list reads **No streams yet. Add one to start monitoring.**"
        ),
    ),
    Section(
        id="clip-review",
        nav="Clip Review",
        title="Clip Review",
        body=(
            "Everything the detector catches lands here first. Nothing is published, "
            "deleted or posted anywhere until you decide — this queue is the only "
            "way a clip reaches your library."
        ),
        steps=(
            "Open **Clip Review**.",
            "Filter with **All**, **Pending** or **Approved**.",
            "Re-order with the **Sort** menu: **Date added**, **Trigger score** "
            "or **Virality**.",
            "Click the button beside it to flip between **High to low** and "
            "**Low to high**.",
            "With more than one channel, narrow it using the **Streamer** menu.",
            "Click **Approve** or **Reject** on each clip.",
        ),
        media=Media(
            src="06-clip-review.webp",
            alt="The Clip Review queue with pending clips, filter buttons for All, "
                "Pending and Approved, and Approve and Reject buttons on each clip.",
        ),
        tip=(
            "Sorting by **Virality**, high to low, is the fast way to work a big "
            "queue — it floats the clips most likely to travel to the top, so the "
            "best ones get seen even if you never reach the bottom. **Trigger "
            "score** sorts by what the detector measured instead, which is the "
            "one to use when you are checking whether the formula is calling it "
            "right."
        ),
        note=(
            "An empty queue reads **Waiting for clips** — *Add a channel on the Live "
            "Streams tab, clips appear here the moment a highlight fires.*"
        ),
    ),
    Section(
        id="highlight-clips",
        nav="Highlight clips",
        title="Highlight clips",
        body=(
            "Some clips arrive wearing a purple **Highlight** badge. Alongside the "
            "score, Highlightz has a second way of finding moments, and these are "
            "what it finds: usually the higher-quality clips, the ones most likely "
            "to travel. They are worth watching first."
        ),
        steps=(
            "Look for the purple **Highlight** badge in the corner of a clip.",
            "Some of them carry a green label as well, reading **Trending**, "
            "**Huge clip**, **Blowing up** and so on. A green label means the clip "
            "stood out even more: those are the best clips you will get.",
            "Watch it and **Approve** or **Reject** it like any other clip.",
        ),
        tip=(
            "If you only have time for a handful, start with the green labels, "
            "then the rest of the Highlights. They are the clips most likely to be "
            "worth posting, which makes them the fastest way to get value out of "
            "a long queue."
        ),
        # NO MECHANISM, on the owner's instruction: the tutorial says what these
        # are worth, not how they are found. Two things still constrain the
        # wording. It may not promise virality — the site's whole pitch is a
        # formula that does not overclaim, and the virality model measured close
        # to blind (within-labeler r = -0.060), so "will go viral" would be a
        # claim the product cannot keep. And it may not credit viewers with the
        # find; that framing was deliberately removed from the queue once
        # already. "Strongest material", "most likely to travel" carries the
        # value without either.
        note=(
            "Every plan gets these, and they have their own allowance — see the "
            "plan table below. They carry no trigger score, rejecting one does not "
            "move the channel's threshold, and they never take a slot from a clip "
            "the detector caught on its own."
        ),
    ),
    Section(
        id="clip-library",
        nav="Clip Library",
        title="Clip Library",
        body=(
            "Everything you approved, newest approval first. This is the keep pile — "
            "clips you rejected never arrive here, and pending clips stay in review "
            "until you rule on them."
        ),
        steps=(
            "Open **Clip Library**.",
            "Filter by channel if you are monitoring several.",
            "Open any clip to watch it or copy its Twitch link.",
        ),
        media=Media(
            src="07-clip-library.webp",
            alt="The Clip Library grid showing approved clips with their titles, "
                "channel names and trigger scores.",
        ),
        tip=(
            "Order is by when you **approved** a clip, not when it was captured. "
            "Approve something from last week and it goes to the front, which is "
            "usually where you want it."
        ),
    ),
    Section(
        id="vod-scanner",
        nav="VOD Scanner",
        title="VOD Scanner",
        plan="Pro",
        body=(
            "The detector normally works live. The VOD Scanner runs the same scoring "
            "over a broadcast that has already finished, on Twitch or Kick, so you can "
            "mine streams from before you signed up, or catch the ones you missed. "
            "You do not need a link: pick the streamer, then pick the stream."
            + (" Every moment it finds comes back as a real clip, cut from the VOD with "
               "the build-up, on Twitch and Kick alike." if settings.clip_fetch_enabled else "")
        ),
        steps=(
            "Open the **VOD Scanner** tab. **Pick a past stream** is at the top.",
            "Choose **Twitch** or **Kick** and type the streamer's name, or tap one "
            "of your own channels under **Yours**.",
            "Click **Show streams**. Their recent past streams come up with the date, "
            "the length and the views.",
            "Click **Scan** on the one you want. Its progress shows below as it goes.",
            ("Each moment it finds lands in **Clip Review** as its own clip: 30 seconds "
             "to a minute with the build-up, its picture taken from the clip, ready to "
             "watch, download or edit like any other."
             if settings.clip_fetch_enabled else
             "Each moment it finds lands in **Clip Review**, linked straight to that "
             "timestamp in the VOD."),
        ),
        media=Media(
            src="08-vod-scanner.webp",
            alt="The VOD Scanner tab: Pick a past stream with Twitch chosen, a "
                "streamer's name typed in, and a list of their past streams, each "
                "with its date, length, views and a Scan button.",
        ),
        tip=(
            "Already have the link? Paste it under **Or paste a VOD link** and click "
            "**Scan VOD**. The preset in that card is the one every scan uses, so "
            "set it first for a game that needs one. A long VOD takes a while, and "
            "the job keeps running if you switch tabs."
            + (" The clips are cut once the whole VOD is scored, and arrive one by one "
               "while it says **Cutting the clips**." if settings.clip_fetch_enabled else "")
        ),
        note=(
            # No plan, no scan (owner, 2026-12-27: "dont let them get a free
            # scan"): the one free scan belonged to the Free plan.
            ((f"The VOD Scanner is on **Pro** and **Studio** without a limit, and **{_ENTRY['label']}** "
              f"gets **{_ENTRY['vod_scans_month']} scans a month**.")
             if _closed() and _ENTRY.get("vod_scans_month") else
             "The VOD Scanner is on **Pro** and **Studio**." if _closed() else
             ("The VOD Scanner is on **Pro** and **Studio**. A free account gets "
              "**one free scan** to try it on any past stream."))
        ),
    ),
    Section(
        id="settings",
        nav="Settings",
        title="Settings",
        body=(
            "Where you tune how eager the detector is. If it is catching too much or "
            "too little on a channel, this is the dial — not a setting you have to "
            "touch to get started."
        ),
        steps=(
            "Open the **Settings** tab.",
            "Adjust the trigger sensitivity for a channel.",
            "Review storage and workflow options.",
        ),
        media=Media(
            src="09-settings.webp",
            alt="The Settings tab showing trigger, storage and workflow controls.",
        ),
        tip=(
            "Try approving and rejecting for a session before changing anything here. "
            "The detector already moves toward your taste on its own, and that is "
            "usually enough."
        ),
    ),
    Section(
        id="account",
        nav="Account & plans",
        title="Account and plans",
        body=(
            # Derived, not typed: the queue size and the channel counts read the
            # plan so this cannot advertise a cap the product does not enforce.
            "Your plan, your billing and your connected accounts. "
            + ((f"{_ENTRY['label']} is {_entry_price()} — {_ENTRY['max_streams']} channel, "
                f"a {_ENTRY['max_pending']}-clip queue and no time limit")
               if _closed() else
               ("Every account "
                f"starts on the free plan — {PLAN_LIMITS['free']['max_streams']} channel, "
                f"a {PLAN_LIMITS['free']['max_pending']}-clip queue, no card and "
                + _wh.public_words("long")))
            + ". When one channel stops being enough, Pro watches "
            f"{PLAN_LIMITS['pro']['max_streams']} and adds the VOD Scanner, and Studio "
            f"watches {PLAN_LIMITS['studio']['max_streams']} with the front of the line."
        ),
        steps=(
            "Open the **Settings** tab and scroll down to **Plan status** and **Membership**.",
            "**Upgrade to Pro** starts a Stripe checkout.",
            "**Manage billing** opens the Stripe portal to change or cancel a plan.",
            "**Delete my account** removes your data permanently.",
        ),
        media=Media(
            src="10-account.webp",
            alt="The account section of Settings showing plan status, a membership summary, and "
                "buttons to upgrade and manage billing.",
        ),
        tip=(
            "Cancelling does not delete anything. Your monitoring stops and every "
            "clip you already have stays in your library."
        ),
    ),
)


# ── Plans table ──────────────────────────────────────────────────────────────
# Mirrors src/billing/plans.py PLAN_LIMITS. A test asserts these numbers match,
# because a pricing table that drifts from the enforcement is worse than none.

PLANS_TITLE = "What each plan gives you"

# BUILT FROM plans.py, NOT TYPED OUT. The previous version was a hand-written
# table with a "Free — $0 — 1 channel" column, which is a tier nobody can sign
# up for: plans.py marks free LEGACY ONLY and new accounts go trial -> locked.
# Writing the numbers by hand is exactly how the page came to advertise it, so
# they are read from the source of truth instead.
#
# The first column is FREE, because that is what a new reader actually gets —
# it is a standing tier now rather than a countdown, so it carries its own
# numbers instead of borrowing pro's.
def _tiktok_named() -> bool:
    """TikTok named as something you post to: only once its posts can go out
    public (release.advertised_live, 2026-12-08)."""
    from src.publish import release
    return "tiktok" in release.advertised_live()


def _week(limits: dict) -> str:
    from src.billing.plans import UNLIMITED_PENDING
    n = limits.get("max_library_week", 0)
    return "Unlimited" if n >= UNLIMITED_PENDING else str(n)


def _plan_rows() -> tuple[tuple[str, ...], ...]:
    from src.billing.plans import PLAN_LIMITS, highlights_text, price_text
    free = _ENTRY
    pro, studio = PLAN_LIMITS["pro"], PLAN_LIMITS["studio"]
    yn = lambda p, k: "Yes" if p.get(k) else "No"      # noqa: E731
    return (
        ("",                       free["label"], "Pro", "Studio"),
        ("Price",                  _entry_price("short") if _closed() else "$0, no card",
         price_text("pro", "short"), price_text("studio", "short")),
        ("Channels at once",       str(free["max_streams"]),
         str(pro["max_streams"]), str(studio["max_streams"])),
        ("Clips held for review",  str(free["max_pending"]),
         str(pro["max_pending"]), str(studio["max_pending"])),
        ("Highlight clips",        highlights_text(free),
         highlights_text(pro), highlights_text(studio)),
        # The sentinel is a number; printed raw it would read "1000000000".
        ("Clips kept per week",    _week(free), _week(pro), _week(studio)),
        # Free has no scanner but every free account gets one scan
        # (_free_vod_available in api.py), so its cell says that, not "No".
        ("VOD Scanner",            _vod_text(free),
         yn(pro, "vod"), yn(studio, "vod")),
        (f"Ahead of {free['label']} when busy", yn(free, "ahead"), yn(pro, "ahead"),
         yn(studio, "ahead")),
        ("Front of the line",      yn(free, "priority"), yn(pro, "priority"),
         yn(studio, "priority")),
        ("No campaign fee",        yn(free, "no_campaign_fee"), yn(pro, "no_campaign_fee"),
         yn(studio, "no_campaign_fee")),
    )


PLAN_ROWS: tuple[tuple[str, ...], ...] = _plan_rows()


# ── Troubleshooting ──────────────────────────────────────────────────────────
# Sourced from the REAL error responses in src/dashboard/api.py, not imagined.

FAQ_TITLE = "Common questions"
FAQ_LEAD = "The things that actually come up, and what they mean."

FAQ: tuple[tuple[str, str], ...] = (
    ("I added a channel but nothing is happening.",
     "The channel has to be <b>live</b>. An offline channel sits waiting and starts "
     "scoring by itself the moment that streamer goes on air. If they are live and "
     "the score is still flat, give it a few minutes — Highlightz learns what is "
     "normal for a channel before it decides what counts as a spike."),

    ("It says the stream limit is reached.",
     "You are monitoring as many channels as your plan allows — "
     f"<b>{_ENTRY['max_streams']}</b> on " + ("Basic" if _closed() else "the free plan") + ", "
     f"<b>{PLAN_LIMITS['pro']['max_streams']}</b> on Pro, "
     f"<b>{PLAN_LIMITS['studio']['max_streams']}</b> on Studio. Remove a channel to "
     "free a slot, or upgrade from the Settings tab."),

    ("What is the green label on a Highlight clip?",
     "A Highlight clip is usually a higher-quality clip already. A green label "
     "beside the purple badge marks the ones that stood out even more, so those "
     "are the best clips you will get and the first ones to look at."),

    ("What does “clips kept per week” mean?",
     "How many clips you can approve into your library in a week. Reaching the "
     "number pauses new approvals until the week rolls over. Nothing already in "
     "your library is ever removed because of it."),

    ("It says that streamer has opted out.",
     "Streamers can ask not to be clipped through Highlightz, and that request is "
     "honoured everywhere. You cannot monitor a channel that has opted out. Your own "
     "channel is never blocked from you."),

    ("It says the stream is already registered.",
     "That channel is already on your Monitored streams list. Check the list on the "
     "Live Streams tab — you do not need to add it twice."),

    ("Why does the VOD Scanner say it is a Pro feature?",
     "Because it is. The VOD Scanner is included on <b>Pro</b>. "
     + ((f"{_ENTRY['label']} gets {_ENTRY['vod_scans_month']} scans a month, "
         "and the tab offers the upgrade once those are used. Live ")
        if _closed() and _ENTRY.get("vod_scans_month") else
        "Live " if _closed() else
        ("A free account gets "
         "one scan to try it, and the tab offers the upgrade once that is used. Live "))
     + "monitoring, review, Highlight clips and your library work on every plan"
     + ("." if _closed() else ", the free one included.")),

    ("A streamer shows no past streams.",
     "Twitch and Kick only keep past broadcasts for a while, and some streamers turn "
     "them off or delete them. Check the name is spelt the way it is in their "
     "channel's address, and that <b>Twitch</b> or <b>Kick</b> is the right one."),

    ("The VOD link was not accepted.",
     "It needs a full VOD address: <b>https://www.twitch.tv/videos/123456789</b> on "
     "Twitch, or <b>https://kick.com/channel/videos/</b> followed by the video's id on "
     "Kick. A clip link or a channel link will not work, because the scanner reads a "
     "past broadcast. Easier still: pick the stream from <b>Pick a past stream</b> "
     "and skip the link."),

    ("Are clips actually posted to my Twitch?",
     "A clip is created on Twitch, under your account, through the official API — "
     "the same thing that happens when you press Twitch's own Clip button. Nothing is "
     "posted anywhere else unless you tell it to: approving a clip keeps it in your "
     # Follows the release flag (2026-09-30): while posting is held back there is
     # no posting queue or Autopilot to point at, and Autopilot never posts to TikTok.
     + ("library, and from there you download the file and post it wherever you like."
        if not settings.uploads_enabled else
        "library, and a clip only goes to another platform when you post it or "
        "give it a time to be posted, or when "
        "Autopilot is switched on for an account you connected."
        + (" A clip only goes to TikTok once you have chosen who can see it there."
           if _tiktok_named() else ""))),

    ("Do you record my stream?",
     "Not all of it, and never a channel that has opted out. While a channel is being "
     "monitored, Highlightz holds a few minutes of it in a rolling buffer that keeps "
     "overwriting itself, so that when a moment hits it can be saved as a video file "
     "as well as a Twitch clip. Where that recording did not catch a moment, Highlightz "
     "fetches the clip's video from Twitch instead when you ask for it, so every clip "
     "can be downloaded. When you scan a past broadcast on Twitch or Kick, the stretch "
     "around each moment it finds is copied from the VOD so it arrives as a clip. Either way the file is private to the account that caught it, "
     "is deleted with the clip, and is never kept for a channel that has opted out. On "
     "Twitch the clip itself is also a real Twitch clip that Twitch makes and hosts; on "
     "Kick the file is the clip."),

    ("Can I use this on a channel that is not mine?",
     "Yes, as long as that streamer has not opted out. A lot of people run Highlightz "
     "on channels they clip for rather than their own."),

    ("Does cancelling delete my clips?",
     ("No. When the time you paid for runs out your channels are paused, not removed, "
      "and every clip you already approved stays in your library."
      if _closed() else
      "No. Cancelling puts you back on the free plan. Monitoring drops to one "
      "channel and every clip you already approved stays in your library.")),
)


# ── Closing ──────────────────────────────────────────────────────────────────

CTA_TITLE = "Start clipping"
CTA_BODY = (
    (f"Plans start at {_entry_price()}, and you can cancel any time. " if _closed() else
     "Free to start — no card, " + _wh.public_words("short") + ". ")
    + "Add a channel and let it watch a "
    "stream; that is the fastest way to see whether the detector works on your "
    "content."
)
CTA_BUTTON = "Start clipping" if _closed() else "Start clipping free"

SUPPORT_TITLE = "Still stuck?"
SUPPORT_BODY = (
    "Use the <b>Feedback</b> tab inside the dashboard — pick "
    "<b>Question</b> or <b>Bug report</b> and it comes straight to us. "
    'Not signed in? Email <a href="mailto:business@highlightz.app">business@highlightz.app</a>.'
)


def all_sections() -> tuple[Section, ...]:
    """Everything with an anchor, in page order — what the TOC is built from."""
    return QUICKSTART + FEATURES


def all_media() -> tuple[Media, ...]:
    out = [HERO_MEDIA]
    out += [s.media for s in all_sections() if s.media]
    return tuple(out)


# ── the same words, for the in-app reader ────────────────────────────────────
# The dashboard shows this tutorial on its own tab rather than sending people to
# /tutorial in a new tab. It CANNOT just link there: the dashboard is a
# long-lived SPA holding a live socket, and navigating away throws that state
# out — which is why the old link opened a new tab in the first place.
#
# Serialised here rather than in the API layer so there is still exactly one
# source for this content. The public page and the in-app tab render the same
# dataclasses; if they were transcribed separately they would drift, and a
# walkthrough that disagrees with itself is worse than one that is merely old.
#
# `_media_dict` reports whether the file EXISTS. The web page draws a labelled
# placeholder for a missing screenshot rather than a broken-image icon, and the
# in-app reader has to be able to do the same — otherwise the two disagree
# about what a not-yet-captured slot looks like.

def _media_dict(m: "Media | None") -> dict | None:
    if m is None:
        return None
    from pathlib import Path
    media_dir = Path(__file__).parent / "static" / "tutorial"
    return {
        "src": "/static/tutorial/" + m.src,
        "alt": m.alt,
        "kind": m.kind,
        "caption": m.caption,
        "poster": "/static/tutorial/" + m.poster_src,
        "width": m.width,
        "height": m.height,
        "exists": (media_dir / m.src).is_file(),
    }


def _section_dict(s: "Section") -> dict:
    return {
        "id": s.id, "nav": s.nav, "title": s.title, "body": s.body,
        "steps": list(s.steps), "media": _media_dict(s.media),
        "tip": s.tip, "plan": s.plan, "note": s.note,
    }


def as_dict() -> dict:
    """The whole tutorial as JSON-safe data, for the in-app tab."""
    return {
        "hero": {"title": HERO_TITLE, "lead": HERO_LEAD,
                 "media": _media_dict(HERO_MEDIA)},
        "quickstart": {"title": QUICKSTART_TITLE, "lead": QUICKSTART_LEAD,
                       "sections": [_section_dict(s) for s in QUICKSTART]},
        "features": [_section_dict(s) for s in FEATURES],
        "plans": {"title": PLANS_TITLE, "rows": [list(r) for r in PLAN_ROWS]},
        "faq": {"title": FAQ_TITLE, "lead": FAQ_LEAD,
                "items": [{"q": q, "a": a} for q, a in FAQ]},
        "support": {"title": SUPPORT_TITLE, "body": SUPPORT_BODY},
    }
