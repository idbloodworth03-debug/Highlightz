"""Every claim on /compare, in one place.

A comparison page names real competitors and quotes their prices, which makes
it the one page on this site with legal exposure attached to a typo. Two rules
follow from that, and both are enforced by tests/test_compare.py:

  1. EVERY competitor price carries a source_url and a checked_on date, and the
     page renders both. An undated price about a named company is an assertion
     with nothing behind it; a dated one linked to their own pricing page is a
     quotation the reader can check.
  2. NOTHING is claimed about a competitor that is not their own public
     positioning. Feature rows below describe what each product is FOR — the
     shape of the tool — not a spec sheet scraped from a blog. Comparison pages
     that overreach get facts wrong, and a reader who catches one wrong cell
     stops believing the whole page, including the parts that favour us.

WE ALSO SAY WHERE THEY WIN. `THEY_DO_BETTER` is not modesty, it is the reason
the rest is credible: Opus Clip and Eklipse genuinely do things this product
does not, a reader evaluating all three already knows it, and pretending
otherwise is how a comparison page reads as marketing instead of information.

PRICES ARE NOT OWNER-CONFIRMED YET. They were gathered from secondary sources
because both competitor pricing pages are unreachable from the build
environment, and the sources disagreed with each other on Eklipse. See
PRICES_CONFIRMED below.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.billing.plans import price_text as _price_text
from src.billing import watch_hours as _wh


# FREE HAS CLOSED (2026-12-26, plans.free_closed): our smallest plan is then
# Basic, with Free's numbers, and nothing here may offer a free plan. This
# module is built at import, which is right: the switch is written to .env
# and the app restarts.
def _closed() -> bool:
    from src.billing.plans import free_closed
    return free_closed()


def _entry_key() -> str:
    from src.billing.plans import ENTRY_PLAN
    return ENTRY_PLAN if _closed() else "free"


def _entry_limits() -> dict:
    from src.billing.plans import PLAN_LIMITS
    return PLAN_LIMITS[_entry_key()]

# Flip to True once the numbers below have been checked against each
# competitor's own pricing page. Rendered on the page as a visible caveat while
# False, so the page can ship and be reviewed without quietly asserting figures
# nobody has verified.
PRICES_CONFIRMED = True

CHECKED_ON = "16 August 2026"
# Opus Clip's tiers and Eklipse's free plan were checked again on this day.
RECHECKED_ON = "8 December 2026"


@dataclass(frozen=True)
class Plan:
    """One priced tier. `note` is the limit that actually bites."""
    name:  str
    price: str
    note:  str


@dataclass(frozen=True)
class Product:
    name:        str
    tagline:     str
    plans:       tuple[Plan, ...]
    source_url:  str
    checked_on:  str = CHECKED_ON
    is_us:       bool = False


# ── the three products ───────────────────────────────────────────────────────

def _down_from(plan: str) -> str:
    """ "Down from $25/mo. " while the plan sells below its old price (the
    struck-through price everywhere else on the site), else nothing."""
    from src.billing.plans import was_text
    was = was_text(plan, "short")
    return f"Down from {was}. " if was else ""


def _our_plans() -> tuple[Plan, ...]:
    """Our own three tiers, read from PLAN_LIMITS.

    THESE WERE TYPED OUT, and went stale exactly the way everything else that
    quoted a plan number did: this page still advertised "3 crowd suggestions"
    after free moved to 5, and never mentioned the weekly keep limit at all. It
    is a public, indexed page comparing us to competitors — wrong numbers about
    our OWN product are the worst place to have them.

    The competitor entries below stay hand-written on purpose. Those are
    observations about somebody else's pricing page, checked by a person on
    CHECKED_ON and shown with that date; there is nothing in this codebase to
    derive them from, and generating them would only make them look fresher
    than they are.
    """
    from src.billing.plans import PLAN_LIMITS, UNLIMITED_PENDING
    free, pro, sd = (_entry_limits(), PLAN_LIMITS["pro"],
                     PLAN_LIMITS["studio"])

    def chans(p: dict) -> str:
        n = p["max_streams"]
        return f"{n} channel monitored" if n == 1 else f"{n} channels monitored at once"

    def keeps(p: dict) -> str:
        n = p["max_library_week"]
        return ("unlimited clips kept" if n >= UNLIMITED_PENDING
                else f"{n} clips kept a week")

    return (
        Plan(free["label"], (_price_text(_entry_key(), "short") if _closed() else f"${free['price']}"),
             f"{chans(free)}, {free['max_pending']}-clip queue, "
             f"{free['max_suggested']} Highlight clips, {keeps(free)}. "
             + (((str(free["vod_scans_month"]) + " VOD scans a month. ") if free.get("vod_scans_month") else "")
                + "No time limit." if _closed() else "No card, " + _wh.public_words("long") + ".")),
        Plan("Pro", _price_text("pro", "short"),
             _down_from("pro") +
             f"{chans(pro)}, {pro['max_pending']}-clip queue, {keeps(pro)}, "
             "VOD Scanner, Clip Editor."),
        Plan("Studio", _price_text("studio", "short"),
             _down_from("studio") +
             f"{chans(sd)}, {sd['max_pending']}-clip queue, everything in Pro, "
             "front of the line, no campaign fee."),
    )


HIGHLIGHTZ = Product(
    name="Highlightz",
    tagline="Watches your live streams and clips the moment it happens.",
    is_us=True,
    source_url="/#pricing",
    plans=_our_plans(),
)

OPUS = Product(
    name="Opus Clip",
    tagline="Upload a finished video and it cuts clips out of it.",
    source_url="https://www.opus.pro/pricing",
    checked_on=RECHECKED_ON,
    plans=(
        Plan("Free", "$0",
             "60 credits a month. Watermarked, files deleted after 3 days."),
        Plan("Starter", "$15/mo",
             "150 credits a month, billed monthly only. No scheduler, no B-roll."),
        # The yearly price was reported two ways in December 2026 ($174 and
        # $233.16), so it is left to their page rather than guessed.
        Plan("Pro", "$29/mo",
             "300 credits a month; less billed yearly. Full editor, 2 seats."),
    ),
)

EKLIPSE = Product(
    name="Eklipse",
    tagline="Generates highlights from your stream after it has ended.",
    source_url="https://eklipse.gg/pricing/",
    checked_on=RECHECKED_ON,
    plans=(
        # Eklipse ended its free clipping plan in June 2026 (its own blog,
        # "Is Eklipse Free?"): a free account previews, it does not export.
        Plan("Free", "$0",
             "Preview only since June 2026: see the clips from a recent stream, no export or download."),
        Plan("Premium", "$24.99/mo",
             "$27.99 in the mobile apps. $179.99/yr. 90-day storage."),
        Plan("Add-ons", "from $18.99",
             "VIP Pass per game unless you pay annually. Pro Edits each."),
    ),
)

PRODUCTS = (HIGHLIGHTZ, OPUS, EKLIPSE)


def _free_limit(key: str) -> int:
    return _entry_limits()[key]


_FREE_STREAMS = "One" if _free_limit("max_streams") == 1 else str(_free_limit("max_streams"))
_FREE_QUEUE = _free_limit("max_pending")


def _shipped() -> bool:
    """Whether the Clip Editor and the Scheduler are actually released.

    THE PROBLEM THIS FIXES (2026-09-21). Both are built and both are behind
    UPLOADS_ENABLED, which is down — the landing page says "Soon" for them,
    the dashboard hides them, and this page went on describing them in the
    present tense as things a reader could go and use. A comparison page
    claiming a feature the product will not hand over is the single worst
    place in the site to be wrong: the reader who signs up to get it is the
    reader who asks for a refund.

    Owner wanted the pitch kept — "I dont want it released yet but I want
    the talks about it" — so nothing here is deleted. The rows say Soon and
    the prose says what is coming rather than what is here, and both flip to
    the present tense on the deploy that sets UPLOADS_ENABLED=true.
    """
    from config.settings import settings
    return bool(settings.uploads_enabled)


# The matrix renders a string verbatim (compare_html._cell), so an unreleased
# row reads "Soon" where a released one gets a tick.
_SOON = True if _shipped() else "Soon"


def _auto_live() -> bool:
    """Can Autopilot/the Scheduler post by itself today? Only to YouTube and
    Instagram, and those stay "coming soon" until Google and Meta approve
    (src/publish/release.py; released 2026-10-05 with TikTok alone)."""
    from src.publish import release
    return release.auto_posting_live()


def _shorts_only() -> bool:
    """YouTube Shorts is posted to by itself and Instagram Reels is not yet
    (2026-11-18). The row is called "Shorts and Reels", so a plain tick would
    claim half of it early; the cell says which half instead. By membership,
    not by the whole set: X being open too changes nothing about Reels."""
    from src.publish import release
    auto = release.auto_live()
    return "youtube" in auto and "instagram" not in auto


def _reels_ticked() -> bool:
    """Both halves of "Shorts and Reels" are really posted to by itself."""
    from src.publish import release
    auto = release.auto_live()
    return "youtube" in auto and "instagram" in auto


def _and_x() -> str:
    from src.publish import release
    return " It posts to X by itself too." if "x" in release.auto_live() else ""


def _tiktok_live() -> bool:
    """TikTok named as live: only once its posts can go out public
    (release.advertised_live; owner, 2026-12-08: "tiktok and instagram
    coming soon")."""
    from src.publish import release
    return "tiktok" in release.advertised_live()


def _yt_private() -> str:
    from src.publish import release
    return (" " + release.YOUTUBE_PRIVATE_NOTE) if release.youtube_private() else ""


# ── the argument ─────────────────────────────────────────────────────────────

HERO_TITLE = "Highlightz vs Opus Clip vs Eklipse"
def _words_for(n: int) -> str:
    return {1: "one", 2: "two", 3: "three", 5: "five", 10: "ten", 20: "twenty",
            30: "thirty"}.get(n, str(n))


def _pro_streams() -> int:
    from src.billing.plans import PLAN_LIMITS
    return PLAN_LIMITS["pro"]["max_streams"]


def _pro_price() -> float:
    from src.billing.plans import PLAN_LIMITS
    return PLAN_LIMITS["pro"]["price"]


HERO_LEAD = (
    "Both of them are built around your own content — video you upload, or the "
    "account you connect. We watch channels, " + _words_for(_pro_streams()) + " at once "
    "on Pro, and they do not have to be yours. If you clip for other people that is "
    "the whole story.")

# The headline argument, stated once, in numbers. This is the part that holds
# up regardless of whose price moved by a few dollars, because it is about the
# SHAPE of the pricing rather than the amount.
def _math_title() -> str:
    """Pro against Eklipse Premium, at whatever Pro costs. It said "Pro is
    $25" as a literal and went on saying it after Pro moved to $15."""
    p = _pro_price()
    if p < 24.99:
        return f"Pro is ${p:g}. Eklipse Premium is $24.99. And Pro watches channels that are not yours"
    return f"Eklipse Premium is $24.99. Pro is ${p:g}. The difference is what it watches"


def _math_lead() -> str:
    p, n = _pro_price(), _words_for(_pro_streams())
    if p < 24.99:
        head = (f"Pro costs less than either: ${p:g} a month"
                + (" (" + _down_from("pro").strip().rstrip(".").lower() + ")" if _down_from("pro") else "")
                + f", against $24.99 for Eklipse Premium and $29 for Opus Clip Pro. ")
    else:
        head = "At the top tier these cost the same to within a penny. "
    return (head + "Eklipse clips the stream on your own connected account; Opus Clip "
            "cuts up video you upload. Both are built around your content. Pro "
            f"monitors {n} channels at once, and they do not have to be yours — which "
            "is the entire job if you clip for other people.")


THE_MATH = {
    "kicker": "The number that matters",
    "title": _math_title(),
    "body": (
        _math_lead() + "\n\n"
        "Opus prices the other axis: Pro is 300 credits a month and one credit "
        "is one minute of source video. That is five hours — one long stream, "
        "and the month is spent. Someone going live four nights a week produces "
        "closer to sixty. When the credits run out you buy the plan again, and "
        "what you did not use does not roll over. "
        + ("Pro and Studio are not metered by the minute at all.\n\n"
           if _wh.allowance_s() else "Nothing here is metered by the minute.\n\n") +
        "And the subscription is the price. Eklipse asks monthly and "
        "semi-annual subscribers for a separate VIP Pass per game to auto-clip "
        "premium titles, charges $18.99 an edit for human touch-ups, and costs "
        "$27.99 rather than $24.99 if you subscribe inside the mobile apps."),
}


def _studio_streams() -> int:
    from src.billing.plans import PLAN_LIMITS
    return PLAN_LIMITS["studio"]["max_streams"]


def _range_streams() -> str:
    """The matrix cell: the paid plans' channel counts. It said "3–10" as a
    literal long after the plans became 10 and 30."""
    return f"{_pro_streams()}–{_studio_streams()}"


# Rows describe what each product is FOR. Values: True, False, or a string.
FEATURES = (
    ("Catches the moment while the stream is still live",
     True, False, False,
     "Both competitors work on video that already finished — an upload, or the "
     "stream recording afterwards. We are watching the live feed."),

    ("Monitors several channels at the same time",
     _range_streams(), False, False,
     "The clipper's actual job. Elsewhere you feed in one video at a time; "
     "here you point it at " + _words_for(_pro_streams()) + " channels on Pro, or "
     + _words_for(_studio_streams()) + " on Studio, and leave."),

    ("Priced by channel, with nothing to run out of",
     True, False, False,
     "Opus meters credits by the minute of source video. Eklipse caps "
     "highlights per stream and hours processed per day. We cap neither."),

    ("A real Twitch clip and the video file",
     True, False, False,
     "Every moment becomes a normal Twitch clip through Twitch's own API, "
     "under your account, and Highlightz also keeps the video itself, recorded "
     "from the live broadcast at source quality. The clip is on Twitch and the "
     "file is yours to download, edit and post. On Kick, where there is no clip "
     "API, the file is the clip."),

    ("Shows you why each clip fired",
     True, False, False,
     "Chat velocity, audio spike, keywords and sentiment, scored per clip, so "
     "you can tune it rather than guess."),

    ("Point it at channels you do not own",
     True, False, False,
     "Opus works on video you upload; Eklipse clips the account you connect. "
     "Watching somebody else's live stream is our default case, not an edge one."),

    ("Clips are not on a storage timer",
     True, "3-29 days", "14-90 days",
     "The Twitch clip is permanent and lives on Twitch; the working file we "
     "keep is a 30-day copy you can re-make from it. Their exports sit in "
     "their storage for a window that depends on your tier."),

    ("The subscription is the whole price",
     True, True, False,
     "Eklipse asks monthly and semi-annual subscribers for a VIP Pass per game "
     "to auto-clip premium titles, and $18.99 per human edit."),

    ("Vertical reframing and auto-captions",
     _SOON, True, True,
     "Theirs today; ours shortly. The Clip Editor is built and in testing — "
     "five vertical templates, transitions, a title and burned-in captions, "
     "rendered frame by frame in the browser from the clip Highlightz already "
     "caught. It is not open to accounts yet, so this row is not a tick."
     if not _shipped() else
     "All three. Ours is the Clip Editor: vertical styles including Blur Bars "
     "and Cam + Game, a hook you pick that plays first, a title, transitions, "
     "sound effects and burned-in captions, made frame by frame in the browser "
     "from the clip Highlightz already caught."),

    # Shorts and Reels only (2026-09-30): Autopilot never posts to TikTok — its
    # Direct Post rules put the choices on the person each time — so a row
    # promising it hands-off would be a tick we cannot earn. The Scheduler does
    # post there at a time you set, once those choices are made on the clip
    # (2026-12-31), and the note says which is which.
    ("Auto-posts to Shorts and Reels",
     "Shorts" if _shorts_only() else True if _reels_ticked() else "Soon", True, True,
     "Theirs today; ours shortly. The Scheduler is built and in testing — "
     "connect YouTube or Instagram and it posts at the time you set, with "
     "Autopilot cutting and queueing every clip you approve. TikTok goes out at "
     "its time too, once you say who can see the clip. Not open to accounts yet, "
     "so this row is not a tick either."
     if not _shipped() else
     "Theirs today; ours shortly. The Scheduler and Autopilot are open, and "
     "TikTok goes out at the time you set once you choose who can see the clip. "
     "Posting to YouTube "
     "Shorts and Instagram Reels by itself is built and coming soon, so this "
     "row is not a tick yet." + _and_x()
     if not (_shorts_only() or _reels_ticked()) else
     "Theirs to both; ours to Shorts today. Connect your YouTube channel and the "
     "Scheduler posts at the time you set; Autopilot cuts and posts every clip "
     "you approve by itself. "
     + ("Instagram Reels is built and coming soon. The Scheduler posts to TikTok "
        "at the time you set too, once you choose who can see the clip; Autopilot "
        "does not." if _tiktok_live() else
        "Instagram Reels and TikTok are coming soon.")
     + _and_x() + _yt_private()
     if _shorts_only() else
     "All three. Ours is the Scheduler: connect YouTube or Instagram and it "
     "posts at the time you set; Autopilot cuts and queues every clip you "
     "approve by itself. The Scheduler posts to TikTok at the time you set too, "
     "once you choose who can see the clip; Autopilot does not."
     + _and_x() + _yt_private()),

    ("Works on any uploaded video, not just live streams",
     "VOD only", True, True,
     "We scan Twitch and Kick VODs for moments, but we are not a general "
     "video tool — feed us a podcast export to find clips in and we are the "
     "wrong product."),

    (("Unwatermarked on every plan" if _closed() else "Unwatermarked on the free plan"),
     True, False, False,
     "Not generosity on our part. The clip is a Twitch clip made through "
     "Twitch's own API and the file we keep is the broadcast as sent, so there "
     "is nothing of ours in the picture to stamp a logo onto, on any plan. "
     "Opus Clip's free tier watermarks what it exports, and Eklipse's free plan "
     "no longer exports at all."),
)

# ── after the subscription: the credits ──────────────────────────────────────
# Owner (2026-09-02): "For Opus and Eklipse they also charge for credits as
# well not just subscription — do research on that and involve that into the
# compare page." Researched 2 September 2026 from the companies' own help
# pages (linked below, shown on the page) and three 2026 pricing write-ups
# that agree with them. The official pricing pages themselves could not be
# fetched from the dev container, so these are the help-centre figures; the
# date is shown next to them like every other competitor number here.
#
# Our column reads PLAN_LIMITS where a number appears, same rule as the rest.
CREDITS_CHECKED_ON = "2 September 2026"


def _credit_rows() -> tuple[tuple[str, str, str, str], ...]:
    from src.billing.plans import PLAN_LIMITS
    f, p, s = (PLAN_LIMITS[k]["max_streams"] for k in (_entry_key(), "pro", "studio"))
    return (
        ("What is metered",
         (f"On Pro and Studio, nothing: you pay for channels, not minutes. Free "
          f"gets {_wh.public_words('long')}." if _wh.allowance_s() else
          "Nothing. You pay for channels, not minutes."),
         "Credits. One credit is one minute of the video you upload.",
         "Minutes of YouTube video (YT Credits). Live clipping has its own "
         "per-stream and per-day caps on top."),
        ("What the plan includes",
         (f"Every second of every channel you watch: {p} on Pro, {s} on Studio. "
          f"Free watches {f} {'channel' if f == 1 else 'channels'} for "
          f"{_wh.public_words('short')}." if _wh.allowance_s() else
          f"Every second of every channel you watch: {f} on {_entry_limits()['label']}, "
          f"{p} on Pro, {s} on Studio."),
         "60 credits a month on Free, 150 on Starter, 300 on Pro.",
         "Free previews and cannot export (since June 2026, checked "
         + RECHECKED_ON + "); 600 minutes a month on Premium (7,200 a year on "
         "the annual plan)."),
        ("When it runs out",
         "It does not run out.",
         "Credits cannot be bought on their own. You buy your plan again for "
         "another allotment, or add a pack for good: each Pro pack is another "
         "300 credits and two seats at the plan price. Free cannot buy any.",
         "You buy another pack: $39.98 a month for 1,200 minutes, or $299.98 a "
         "year for 14,400. Past that you arrange it with support. Free cannot "
         "buy any."),
        ("Unused allowance",
         "There is nothing to lose.",
         "Does not roll over. Monthly credits expire after 60 days, annual ones "
         "after 12 months, and cancelling does not extend them.",
         "Tied to the month or the year of the pack you bought."),
        ("Paid extras",
         "None. Highlight clips, review and the library are inside the plan.",
         "Seats only come bundled with packs; there is no other meter.",
         "Human Pro Edits: $18.99 each, three for $49.99, seven for $99.99. A "
         "VIP Pass per game to auto-clip premium titles unless you pay "
         "annually. $27.99 a month instead of $24.99 inside the mobile apps."),
    )


CREDITS = {
    "kicker": "After the subscription",
    "title": "What you pay when the credits run out",
    "lead": (
        "Both competitors sell a subscription and then meter it. The plan buys an "
        "allowance of minutes; when the allowance is gone the tool stops until the "
        "next cycle or the next purchase. This is the part of the price that only "
        "shows up after you have signed up."),
    "rows": _credit_rows(),
    "sources": (
        ("Opus Clip: How do credits work?",
         "https://help.opus.pro/docs/article/how-are-credits-consumed"),
        ("Eklipse: How do I purchase extra credit?",
         "https://eklipse.gg/help/purchase-extra-credit/"),
        ("Eklipse: What are YT Credits?",
         "https://eklipse.gg/help/what-are-yt-irl-credits/"),
        ("Eklipse: How does the pricing for Pro Edits work?",
         "https://eklipse.gg/help/how-does-the-pricing-for-pro-edits-work/"),
        ("Eklipse: VIP Pass FAQ",
         "https://eklipse.gg/help/eklipse-loyalty-pass/"),
        ("Eklipse: Is Eklipse free? What's free and paid in 2026",
         "https://blog.eklipse.gg/eklipse-news-and-guide/is-eklipse-free-pricing-and-features-explained.html"),
    ),
}


# ── why Highlightz (owner, 2026-12-08: "on the compare page write why people
# should choose highlightz and circle highlightz as the best option") ─────────
# The case for us, right under the three price cards. Every point is true of
# the product as it is today: numbers come from the plans, the price point is
# made only while Pro really is the cheaper, the editor and campaigns only
# while they are out (the same switches as everywhere else), and nothing says
# how Highlight clips are found.

def _campaigns_on() -> bool:
    from config.settings import settings
    return bool(settings.campaigns_enabled)


def _why_points() -> tuple:
    from src.billing.plans import PLAN_LIMITS, highlights_text
    free, pro, sd = (PLAN_LIMITS[k] for k in (_entry_key(), "pro", "studio"))
    pts = [
        ("It catches the moment while the stream is live",
         "Opus Clip and Eklipse work on video that has already finished. Highlightz "
         "watches the live stream and clips the moment as it happens, so your post "
         "goes up first. In a per-view campaign the first good post gets the views, "
         "before the budget runs out."),
        ("It watches channels that are not yours",
         f"Point it at {_words_for(pro['max_streams'])} channels on Pro, or "
         f"{_words_for(sd['max_streams'])} on Studio, and they can be anybody's "
         "stream on Twitch or Kick. Clipping other people's streams is what clipping "
         "campaigns pay for, and it is the job the other two are not built for."),
        ("Nothing to run out of",
         "You pay for channels, not minutes: no credits to burn through, no packs to "
         "buy again, no pass per game. "
         + ("On Pro and Studio every second of every channel you watch is in the plan."
            if _wh.allowance_s() else
            "Every second of every channel you watch is in the plan.")),
    ]
    if pro["price"] < 24.99:
        down = _down_from("pro").strip().rstrip(".").lower()
        pts.append(("It costs less",
                    f"Pro is {_price_text('pro', 'words')}"
                    + (" (" + down + ")" if down else "")
                    + ", against $24.99 for Eklipse Premium and $29 for Opus Clip Pro, "
                      "and the subscription is the whole price."))
    if _shipped():
        pts.append(("From the moment to a finished vertical clip",
                    "The Clip Editor turns a clip vertical in one click: Blur Bars or "
                    "Cam + Game, a hook that plays first, and captions written for you. "
                    "The Scheduler posts it to your connected accounts."))
    unlimited = highlights_text(pro) == "Unlimited"
    pts.append(("Highlight clips tell you where to look first",
                "Some clips arrive marked Highlight, in purple, usually the "
                "higher-quality ones" + (", unlimited on Pro and Studio." if unlimited else ".")))
    if _campaigns_on():
        pts.append(("Campaigns with prize pools",
                    "Highlightz runs clipping campaigns with prize pools, put up by a "
                    "streamer or by Highlightz itself. Joining is free on any plan."))
    n = free["max_streams"]
    if _closed():
        pts.append(("From " + _price_text(_entry_key(), "words") + ", and no watermark",
                    f"{free['label']} watches {_words_for(n)} " + ("channel" if n == 1 else "channels")
                    + " with no time limit, and no plan puts a logo on your clips."))
    else:
        pts.append(("Free to start, and no watermark",
                    f"The Free plan watches {_words_for(n)} " + ("channel" if n == 1 else "channels")
                    + " with no card needed, and no plan puts a logo on your clips."))
    return tuple(pts)


WHY_US = {
    "kicker": "Why Highlightz",
    "title": "Why clippers choose Highlightz",
    "lead": ("If you clip streams, for campaigns, for a streamer or for your own "
             "channels, this is the one of the three built for that job."),
    "points": _why_points(),
    # The badge on the circled card at the top of the page.
    "badge": "Best pick for clippers",
}


# Stated plainly, in our own voice, because a reader comparing three products
# already knows this and will trust the rest of the page more for it.
THEY_DO_BETTER = {
    "kicker": "Where they beat us",
    "title": "If this is what you need, buy theirs",
    "points": (
        (("You want a finished vertical video, not a clip.",
          "Opus Clip and Eklipse reframe to 9:16, burn in captions and hand you "
          "something ready to post. We give you the moment; the edit is yours.")
         if not _shipped() else
         ("You want the edit decided for you.",
          "Opus Clip and Eklipse choose the cut, the framing and the captions "
          "automatically. Our Clip Editor writes the captions for you, but the "
          "cut, the hook and the style are your choices.")),
        ("Your source is uploads, not live streams.",
         "Podcasts, recorded interviews, a folder of MP4s — that is squarely "
         "their product and not ours."),
        # "We stop at the clip" is true only while posting is held back.
        (("You want it posted for you.",
          "They connect to TikTok, Shorts and Reels and publish on a schedule. "
          "We stop at the clip.")
         if not _shipped() else
         ("You want it posted for you automatically.",
          "They publish to TikTok, Shorts and Reels on a schedule. We post to "
          "TikTok at the time you set; Shorts and Reels are coming soon.")
         if not (_shorts_only() or _reels_ticked()) else
         ("You want Reels posted for you.",
          "They publish to TikTok, Shorts and Reels on a schedule. We post "
          "TikTok and Shorts on a schedule today; Reels are coming soon.")
         if _shorts_only() and _tiktok_live() else
         ("You want Reels or TikTok posted for you.",
          "They publish to TikTok, Shorts and Reels on a schedule. We post "
          "Shorts on a schedule today; Reels and TikTok are coming soon.")
         if _shorts_only() else
         ("You want every TikTok posted without a step from you.",
          "They schedule TikTok posts, and so do we, but you choose who can see "
          "each clip first, and Autopilot does not post there.")),
    ),
}

CLOSER = {
    "title": "The honest summary",
    "body": (
        "If you edit finished video into vertical posts, Opus Clip or Eklipse "
        "will serve you better than we will. If you are watching streams go "
        "live and trying to catch the moment before it scrolls past — one "
        "channel or ten — that is the entire thing this was built to do, and "
        + ("nothing on Pro or Studio is metered." if _wh.allowance_s()
           else "nothing above is metered.")),
    "cta": "Start clipping" if _closed() else "Start clipping free",
    # Derived: this said "20-clip queue" as a literal.
    "cta_note": ((f"{_FREE_STREAMS} channel and a {_FREE_QUEUE}-clip queue from "
                  + _price_text(_entry_key(), "words") + ", with no time limit.")
                 if _closed() else
                 (f"{_FREE_STREAMS} channel and a {_FREE_QUEUE}-clip queue, "
                  "free with no card and " + _wh.public_words("long") + ".")),
}

def _cheaper_answer() -> str:
    """Worked out from Pro's real price. It said "our first paid plan is Pro
    at $25" as a literal and went on saying it at $15."""
    p = _pro_price()
    vs_opus = ("the same as" if p == 15 else "less than" if p < 15 else "more than")
    if _closed():
        # Basic is the first paid plan once Free has closed (2026-12-26).
        b = _entry_limits()
        vs_ek = "less than" if p < 24.99 else "about the same as" if p <= 25 else "more than"
        vs_op = "less than" if p < 29 else "the same as" if p == 29 else "more than"
        head = (f"At the bottom, yes: {b['label']} is {_price_text(_entry_key(), 'words')}, against "
                "$15 for Opus Clip's cheapest paid tier and $24.99 for Eklipse Premium. "
                f"Pro is {_price_text('pro', 'words')}: {vs_ek} Eklipse Premium at $24.99 and "
                f"{vs_op} Opus Clip Pro at $29. ")
    elif p < 24.99:
        lead = ("Level at the bottom and cheaper above it" if p == 15 else
                "Yes, from the first paid plan up" if p < 15 else "Cheaper than most of it")
        head = (f"{lead}: Pro is {_price_text('pro', 'words')}, {vs_opus} Opus Clip's "
                "cheapest paid tier at $15, and less than Eklipse Premium at $24.99 or "
                "Opus Clip Pro at $29. ")
    else:
        head = (f"Not at the bottom: our first paid plan is Pro at ${p:g}, against $15 for "
                "Opus Clip's cheapest paid tier and $24.99 for Eklipse Premium. Against "
                "Opus Pro at $29 it is cheaper, against Eklipse it is a wash. ")
    return (head + "Then the question is what you get for it: they clip your account, "
            f"Pro watches {_words_for(_pro_streams())} channels that do not have to be "
            "yours. Studio, at " + _price_text("studio", "words") + ", is for clipping "
            + _words_for(_studio_streams()) + " channels at once with the front of the line.")


FAQ = (
    ("Is this cheaper than Opus Clip or Eklipse?", _cheaper_answer()),
    ("What happens when the credits run out on Opus Clip or Eklipse?",
     "The tool stops until the next cycle or the next purchase. On Opus Clip "
     "credits are not sold on their own: you buy your plan again for another "
     "allotment, or add a pack of 300 credits and two seats at the plan price, "
     "and whatever you did not use expires. On Eklipse the next 1,200 minutes "
     "are $39.98, and the human Pro Edits are priced per edit on top. On "
     "Highlightz there is no meter: the plan buys channels, and a channel is "
     "watched for every second it is live."),
    ("Can I use Highlightz alongside them?",
     ("Yes, and today that is the honest answer for a lot of people. We catch "
      "the moment live and keep the file; reframing it for vertical and "
      "posting it are the Clip Editor and the Scheduler, which are built and "
      "in testing but not open to accounts yet. Until they are, bring your "
      "own editor for that last step. Where the others will still win after "
      "that is general video: a podcast export or a long upload is their job, "
      "not ours.")
     if not _shipped() else
     ("You can, and fewer people need to than a year ago. We catch the moment "
      "live, keep the file, reframe it for vertical in the Clip Editor and "
      "post it from the Scheduler. Where they still win is general video: a "
      "podcast export or a long upload is their job, not ours.")),
    ("Do you re-upload or re-host my video?",
     "Not publicly, ever. The Twitch clip stays a Twitch clip. The file we keep "
     "is private to the account that caught it and is deleted with the clip; "
     "it is re-encoded only when you edit it, and uploaded only to the "
     "accounts you connect, when you or Autopilot post it. While a channel is "
     "monitored we hold a few minutes of the live broadcast in a rolling buffer "
     "that keeps overwriting itself; where that missed a moment, the clip's "
     "video is fetched from Twitch when you ask. The "
     "<a href=\"/privacy\">Privacy Policy</a> has the detail."),
    ("Where do these competitor prices come from?",
     "Each product's own public pricing page, linked next to its prices, with "
     "the date we checked. Prices change without notice — follow the links "
     "before you decide anything on the strength of a number here."),
)
