"""Every claim on /blog, in one place.

THE BLOG IS ABOUT TOOLS (owner, 2026-12-21: "get rid of the clipping advice on
the blog page and only talk about tools on there. put all clipping advice in
the school"). It keeps the clipping-bot guide, the marketplaces and their
requirements, and Highlightz Campaigns. The money guide with its tips, the
TikTok and YouTube guides and the guide to finding streamer campaigns moved
into the Clipping School (learn_content), facts and sources with them; their
old addresses redirect to the lesson that has them now (MOVED).

WHY A CONTENT MODULE. Same split as /compare and /tutorial: the renderer only
lays out what is here. This matters more on the blog than anywhere: it names
five real companies, quotes their pay rates and their rules, and tells readers
what to expect from TikTok and YouTube. A reader who acts on a wrong number
here loses money, so the rules are the /compare rules, tightened
(tests/test_blog.py enforces all of them):

  1. EVERY platform profile carries sources, and the page renders them, with
     the date they were checked. Rates and terms change; a dated, linked
     claim is a quotation the reader can check, an undated one is a promise.
  2. EVERY platform answers the SAME requirement questions (REQ_FIELDS), in
     the same order, so five profiles can be compared line by line. Owner,
     2026-09-23: "add in the different requirements for each as well. I need
     it to be transparent for the user."
  3. WHAT WE COULD NOT CONFIRM, WE SAY. A requirement no reachable source
     states is written NOT_PUBLISHED — never guessed, never left blank. Where
     sources disagree (Ssemble's marketing vs its help centre; Vyro's minimum
     payout) the page says so and the reader gets the stricter reading.
  4. THE FIT RATING IS HONEST. Highlightz watches LIVE streams on Twitch and
     Kick. Marketplaces built on pre-recorded creator videos or brand briefs
     are rated "Limited" for it, and the page says why, because a reader who
     signs up expecting help Highlightz cannot give is the reader who leaves.
  5. NOTHING UNRELEASED IS PITCHED AS AVAILABLE. The Clip Editor and the
     Scheduler are gated on the same switch /compare uses
     (compare_content._shipped): while they are held back the blog says
     they are coming, not that they are here.
  6. HOW HIGHLIGHT CLIPS ARE FOUND NEVER APPEARS. That is the owner's secret;
     the blog says what they are worth, never where they come from.

SOURCES. The build environment's proxy blocks almost every site named here,
so figures were gathered through search on the date below, from each
platform's own pages where their text was retrievable and from independent
guides otherwise. Several guides are written by a competing marketplace
ranking itself first; nothing here rests on one of those alone.
"""

from __future__ import annotations

from dataclasses import dataclass

CHECKED_ON = "23 September 2026"
PUBLISHED = "2026-09-23"          # ISO, for the structured data

# The tips, the places to earn, Reach and Content Rewards were checked again
# on this day (owner, 2026-12-08: "lets also add a clipping tips part in the
# blog. Make this combined with the how to make money part").
UPDATED_ON = "8 December 2026"
UPDATED = "2026-12-08"

NOT_PUBLISHED = "Not published"

# The guide to clipping bots (owner, 2026-12-09: "How can I get my site to
# come up on google when people search ... 'twitch clipping bot' or
# 'clipping bot'"), checked and published that day.
BOTS_SLUG = "best-twitch-clipping-bots"
# The editing, caption and scheduling tools (2026-12-21, owner: "make sure the
# blog and school are covering everything important"), checked that day.
TOOLS_SLUG = "editing-and-posting-tools"
TOOLS_CHECKED = "21 December 2026"
TOOLS_PUBLISHED = "2026-12-21"
BOTS_CHECKED = "9 December 2026"
BOTS_PUBLISHED = "2026-12-09"

# The questions every platform profile answers, in this order.
REQ_FIELDS = (
    "Audience needed",
    "Accounts and verification",
    "Views before a clip earns",
    "Minimum payout",
    "Fees",
    "When you get paid",
    "Where views count",
    "Campaign rules",
)


@dataclass(frozen=True)
class Source:
    label: str
    url:   str


@dataclass(frozen=True)
class Platform:
    slug:       str
    name:       str
    url:        str
    summary:    str              # one sentence: what it is
    who_posts:  str              # streamers, creators, brands — honestly
    pay:        str              # how the money works
    reqs:       tuple            # ((REQ_FIELDS label, answer), ...) in order
    watch_outs: tuple            # things a reader should know first
    fit:        str              # "Strong" | "Good" | "Limited"
    fit_why:    str              # why, in terms of what Highlightz does
    tip:        str              # our suggestion for using it
    sources:    tuple            # (Source, ...)
    checked:    str = CHECKED_ON  # the day this profile's facts were checked


FITS = ("Strong", "Good", "Limited")


# ── the five platforms ───────────────────────────────────────────────────────

PLATFORMS_INTRO = (
    "These are the six marketplaces that come up most consistently across "
    "2026 guides to clipping. It is not a ranking by earnings — none of them "
    "publish comparable numbers. None of the links on this page are paid or "
    "affiliate links."
)

PLATFORMS = (
    # Reach (owner, 2026-12-08: "I know the site Reach is a pretty big one out
    # right now that is good"). reachclipping.com, NOT ReachCat (reach.cat),
    # a different company the profile says it is not. Its campaigns run on
    # Content Rewards' system, so payout timing is Content Rewards'.
    Platform(
        slug="reach",
        name="Reach",
        url="https://reachclipping.com/",
        summary=("A clipping marketplace for streamer and creator campaigns, many "
                 "of them prize pools. You post clips on your own accounts and "
                 "submit the links; it runs on Content Rewards' system."),
        who_posts=("Mostly streamers: its campaign pages include Kai Cenat, Lacy, "
                   "Clix, Silky and YourRAGE, alongside brand campaigns such as CORE."),
        pay=("Two kinds of campaign. A flat rate per 1,000 views — its pages show "
             "$1 to $3 — or a pool: a fixed sum, $5,000 to $30,000 on the pools we "
             "saw, split by each clipper's share of approved views once they pass "
             "the pool's minimum."),
        reqs=(
            ("Audience needed",
             "None — “no following needed”. Campaigns can require that at least "
             "half of a clip's audience is in the US, Canada, the UK, Australia or "
             "New Zealand."),
            ("Accounts and verification",
             "Join through Content Rewards (on Whop) and link the accounts you post "
             "from. Views are read from the platforms and checked for bots."),
            ("Views before a clip earns",
             "Set per campaign. A pool needs a minimum across your approved clips — "
             "400,000 to 2,000,000 views on the pools we saw — and below it you get "
             "no share."),
            ("Minimum payout", "Set per campaign."),
            ("Fees", "Reach keeps 10% of what you earn on a campaign, taken out of each payout."),
            ("When you get paid",
             "Through Content Rewards: a per-view round settles about 10 days after "
             "it opens; a pool pays when the campaign ends, after a 3-day hold."),
            ("Where views count",
             "TikTok, Instagram Reels and YouTube Shorts; X on some campaigns."),
            ("Campaign rules",
             "Per campaign. On the pages we read: no botted or reposted views, no "
             "AI-generated videos, recent footage only, and nothing that shows the "
             "streamer in a bad light."),
        ),
        watch_outs=(
            "A pool pays nothing below its minimum views, however close you get.",
            "Views from outside a campaign's countries can count against a clip.",
            "Not the same company as ReachCat (reach.cat), a separate, newer clipping platform.",
        ),
        fit="Strong",
        fit_why=("Its campaigns are mostly for live streamers — the moments "
                 "Highlightz catches while they are happening."),
        tip=("Pools pay on your total approved views, so volume counts: add the "
             "campaign's streamer to Highlightz, post several clips from each "
             "stream, and keep every one inside the rules."),
        sources=(
            Source("Reach Clipping", "https://reachclipping.com/"),
            Source("Reach — Campaigns", "https://reachclipping.com/campaigns"),
            Source("Reach — $5,000 Clix GTA VI Marathon Pool", "https://reachclipping.com/ClixGTA"),
            Source("Reach — $30,000 Lacy Pool Campaign", "https://reachclipping.com/Lacy"),
            Source("Reach on Whop", "https://whop.com/reachclipping/"),
            Source("Content Rewards — Creator Terms", "https://contentrewards.com/terms"),
        ),
        checked=UPDATED_ON,
    ),
    # Content Rewards: "Whop Content Rewards" until its own company (June 2025)
    # and its own app (August 2026). The slug stays "whop" so old links to
    # #whop and a logo file keep working.
    Platform(
        slug="whop",
        name="Content Rewards",
        url="https://contentrewards.com/",
        summary=("The biggest clipping marketplace, formerly Whop Content Rewards. "
                 "Streamers, creators, brands and music labels fund campaigns; you "
                 "post clips on your own accounts and are paid for verified views."),
        who_posts=("A mix of streamers, creators, brands and music labels — the "
                   "largest pool of campaigns of the six, hundreds live at a time. "
                   "Filter for creator and streamer campaigns if that is what you clip."),
        pay=("Per 1,000 verified views at the rate each campaign sets, or a share "
             "of a prize pool. In late 2026 the typical per-view campaign paid about "
             "$1 to $1.40 per 1,000, by its own published figures."),
        reqs=(
            ("Audience needed", "None stated. Views are what is paid for."),
            ("Accounts and verification",
             "Sign up at contentrewards.com or inside Whop and link the accounts "
             "you post from; views are verified through the platforms' own "
             "systems. Whop moves the money and runs any identity checks (KYC) "
             "under its own terms."),
            ("Views before a clip earns",
             "Set per campaign through its minimum payout — $2 is usual, by its "
             "help centre. A pool sets a minimum number of views across your "
             "approved clips instead, and below it you get no share."),
            ("Minimum payout", "Set per campaign, and shown on it."),
            ("Fees",
             "A flat 10% creator fee on per-view and pool payouts, by its Creator "
             "Terms (per-post campaigns: 10% under a $5,000 budget, none above). "
             "Withdrawal timing and fees are Whop's."),
            ("When you get paid",
             "A per-view round is a 7-day earning period, then a 3-day hold — about "
             "10 days after it opens. A pool pays when it ends, after a 3-day hold. "
             "A credited payout can be reversed if the clip is later rejected or "
             "fraud-flagged."),
            ("Where views count", "Whatever each campaign lists — check the brief."),
            ("Campaign rules",
             "Every submission is reviewed by whoever runs the campaign and can "
             "be rejected, including after the views arrive. Each gets a 0–100 "
             "bot score; high scores go to human review. A campaign stops "
             "paying when its budget runs out."),
        ),
        watch_outs=(
            "A clip can be rejected after it has already got its views.",
            "Budgets run out mid-campaign; the earlier you post, the safer.",
            "A pool's payout shown before it ends is an estimate, not earnings.",
            "Some campaigns promote gambling or crypto sponsors — see our note on those.",
        ),
        fit="Strong",
        fit_why=("The biggest pool of streamer campaigns. Once you have joined a "
                 "streamer's campaign, Highlightz watches that channel live and "
                 "catches the moment while it is happening, so you are not the "
                 "twentieth person to post it."),
        tip=("Join two or three streamer campaigns with budgets left, add those "
             "channels to Highlightz, and post the moments while the stream is "
             "still live — early posts collect views before the budget drains."),
        sources=(
            Source("Content Rewards", "https://contentrewards.com/"),
            Source("Content Rewards — Creator Terms", "https://contentrewards.com/terms"),
            Source("Content Rewards Help — What Content Rewards costs", "https://help.contentrewards.com/en/articles/16830146-what-content-rewards-costs"),
            Source("Content Rewards — Is Content Rewards part of Whop?", "https://contentrewards.com/articles/is-content-rewards-part-of-whop"),
            Source("Content Rewards — Clipping data, November 2026", "https://contentrewards.com/articles/clipping-data"),
            Source("Whop — Getting paid on Whop", "https://whop.com/blog/getting-paid-on-whop/"),
            Source("OpusClip — What is Whop Content Rewards?", "https://www.opus.pro/blog/whop-content-rewards"),
        ),
        checked=UPDATED_ON,
    ),
    Platform(
        slug="vyro",
        name="Vyro",
        url="https://vyro.com/",
        summary=("A clipping marketplace backed by MrBeast. Creators and brands "
                 "post campaigns with source videos; you clip them and post to "
                 "your own accounts."),
        who_posts=("Verified creators and brands. Most campaigns are pre-recorded "
                   "creator videos rather than live streams."),
        pay=("Advertised at $3 per 1,000 views. Each campaign sets its own rate, "
             "and independent reviews put the realistic range at about $1–$2 per "
             "1,000 eligible views. One review reports a $1,000 cap per clip."),
        reqs=(
            ("Audience needed", "None. Anyone can join."),
            ("Accounts and verification",
             "Verify you own your social accounts, link them to Vyro, and "
             "onboard with its payment providers before you are paid "
             "(Vyro's Clipper Terms)."),
            ("Views before a clip earns", NOT_PUBLISHED),
            ("Minimum payout",
             "Not published by Vyro. One review reports $10, withdrawable once "
             "a week."),
            ("Fees", NOT_PUBLISHED),
            ("When you get paid",
             "Earnings update hourly. Withdraw to PayPal, bank or crypto; "
             "payouts go through Stripe or PayPal depending on your country."),
            ("Where views count",
             "TikTok, Instagram Reels and YouTube Shorts, combined. Some "
             "sources also list X."),
            ("Campaign rules",
             "Vyro publishes Clipper Content Requirements — read them before "
             "posting."),
        ),
        watch_outs=(
            "The $3 headline is not the typical rate; plan on the campaign's own number.",
            "Minimum payout and fees are not on any Vyro page we could reach.",
        ),
        fit="Limited",
        fit_why=("Highlightz watches live streams on Twitch and Kick. Most Vyro "
                 "campaigns are pre-recorded videos, so it only helps on the "
                 "ones for live streamers."),
        tip=("Use Vyro for creator campaigns you clip by hand, and Highlightz for "
             "any streamer campaigns on it."),
        sources=(
            Source("Vyro", "https://vyro.com/"),
            Source("Vyro — Clipper Terms", "https://www.vyro.com/clipper-terms"),
            Source("Vyro — Clipper Content Requirements", "https://vyro.com/content-requirements"),
            Source("Vyro — What is Vyro?", "https://vyro.com/help/getting-started/what-is-vyro"),
            Source("OpusClip — Vyro vs Whop Content Rewards", "https://www.opus.pro/blog/vyro-vs-whop"),
            Source("Ssemble — Vyro review 2026", "https://www.ssemble.com/blog/vyro-review-2026"),
            Source("ClipAffiliates — Vyro review", "https://www.clipaffiliates.com/blog/vyro-review"),
        ),
    ),
    Platform(
        slug="vues",
        name="Vues",
        url="https://vues.app/",
        summary=("A pay-per-view clipping marketplace. The rate is printed on "
                 "each campaign brief before you post."),
        who_posts=("Mainly brands — Vues reports more than 60 funded brands. Its "
                   "own guides say crypto, betting and finance briefs pay the most."),
        pay=("Per 1,000 views at the rate on the brief. By Vues' own account, "
             "general entertainment briefs are often under $2, and crypto, "
             "betting and finance briefs several dollars."),
        reqs=(
            ("Audience needed", "None — no follower minimum."),
            ("Accounts and verification",
             "Paste the post link; views are read automatically. Identity "
             "checks: " + NOT_PUBLISHED.lower() + "."),
            ("Views before a clip earns",
             "None — every view accrues at the campaign rate."),
            ("Minimum payout",
             "A withdrawal minimum applies; the amount is not published in any "
             "source we could reach."),
            ("Fees", "A processing fee per withdrawal, shown before you confirm."),
            ("When you get paid",
             "Automatically when the campaign ends. Withdraw to crypto (USDT, "
             "SOL, BTC), PayPal or bank transfer."),
            ("Where views count", "TikTok, Instagram Reels, YouTube Shorts and X."),
            ("Campaign rules", "Set on each brief."),
        ),
        watch_outs=(
            "You are paid when the campaign ends, not as views come in.",
            "Its scale figures (over $3M paid, 301,000+ approved clips) are its own.",
            "Its best-paying briefs are crypto and betting — see our note on those.",
        ),
        fit="Limited",
        fit_why=("Vues is built around brand briefs, not streamers. Highlightz "
                 "helps only when a brief is for a live streamer."),
        tip=("Worth adding for X, which it counts and most others do not — but "
             "do not expect many streamer briefs."),
        sources=(
            Source("Vues", "https://vues.app/"),
            Source("Vues — Campaigns", "https://vues.app/campaigns"),
            Source("Vues — Best clipping platforms for beginners", "https://vues.app/blog/best-clipping-platforms-for-beginners"),
            Source("Vues — Best clipping platforms that pay via PayPal", "https://vues.app/blog/best-clipping-platforms-that-pay-paypal"),
        ),
    ),
    Platform(
        slug="ssemble",
        name="Ssemble Clip Rewards",
        url="https://www.ssemble.com/clip-rewards",
        summary=("A clipping marketplace built into Ssemble's video editor, so "
                 "you can cut and submit in one place."),
        who_posts="Streamers, podcasters and brands.",
        pay="About $0.35 to $4 per 1,000 verified views, depending on the campaign.",
        reqs=(
            ("Audience needed",
             "None — no follower minimum or watch-hour gate, and free to join."),
            ("Accounts and verification",
             "To withdraw, connect a payout account through Stripe (identity "
             "and bank). You can clip and earn before setting it up."),
            ("Views before a clip earns",
             "1,000 views, per Ssemble's help centre. Its marketing says "
             "“from view 1”; plan on the stricter."),
            ("Minimum payout", "$20."),
            ("Fees", "No membership fee. Withdrawal fees: " + NOT_PUBLISHED.lower() + "."),
            ("When you get paid",
             "Earnings become payable 5 days after the clip is posted, after "
             "bot and abuse review."),
            ("Where views count", NOT_PUBLISHED),
            ("Campaign rules", "Set per campaign."),
        ),
        watch_outs=(
            "Payouts are through Stripe, available in 39 countries — check yours first.",
            "Its own pages disagree on when a clip starts earning.",
        ),
        fit="Good",
        fit_why=("It has streamer campaigns alongside podcasts and brands. "
                 "Highlightz catches the streamer moments; Ssemble's editor is "
                 "there if you want to cut in it."),
        tip=("Pick its streamer campaigns, let Highlightz find the moments, and "
             "check your country is on Stripe's list before you put in the hours."),
        sources=(
            Source("Ssemble — Clip Rewards", "https://www.ssemble.com/clip-rewards"),
            Source("Ssemble — For clippers", "https://www.ssemble.com/clipper"),
            Source("Ssemble Help — How to monetize clips", "https://help.ssemble.com/how-to-monetize-clips/"),
            Source("Ssemble — Best clipping platforms 2026", "https://www.ssemble.com/blog/best-clipping-platforms-2026"),
        ),
    ),
    Platform(
        slug="clipify",
        name="Clipify",
        url="https://docs.sxbot.io/clipify/get-paid-to-clip-on-discord",
        summary=("A Discord-based clipping community. Campaigns are posted and "
                 "tracked inside Discord, run with the Sx Bot."),
        who_posts=("Streamers, creators, music artists and brands. Its own pages "
                   "name MrBeast, iShowSpeed, Kai Cenat, Marlon, FaZe Clan, Adin "
                   "Ross and xQc — and the gambling brands Stake and RainBet."),
        pay=("Performance-based, set per campaign. Campaign types are streamer "
             "moments, logo shout-outs and music."),
        reqs=(
            ("Audience needed", NOT_PUBLISHED),
            ("Accounts and verification",
             "Join its Discord; campaigns and submissions run through the bot."),
            ("Views before a clip earns", "Set per campaign; " + NOT_PUBLISHED.lower() + " centrally."),
            ("Minimum payout", "Set per campaign; " + NOT_PUBLISHED.lower() + " centrally."),
            ("Fees",
             "Not published for clippers. Clipify's docs describe premium "
             "access arranged through its support server — confirm what "
             "applies to you before joining."),
            ("When you get paid", NOT_PUBLISHED),
            ("Where views count", NOT_PUBLISHED),
            ("Campaign rules", "Set per campaign."),
        ),
        watch_outs=(
            "The fewest published terms of the five — get each campaign's rules in writing.",
            "Gambling sponsors: TikTok and YouTube restrict gambling promotion.",
        ),
        fit="Strong",
        fit_why=("Its campaigns are for live streamers — exactly the moments "
                 "Highlightz is built to catch as they happen."),
        tip=("Take streamer campaigns, skip the gambling ones, and add the "
             "streamers to Highlightz so you have the moment before the rest "
             "of the server does."),
        sources=(
            Source("Sx Bot Docs — Get paid to clip on Discord", "https://docs.sxbot.io/clipify/get-paid-to-clip-on-discord"),
            Source("Sx Bot Docs — Clipify clipping campaigns", "https://docs.sxbot.io/clipify/clipify-clipping-campaigns"),
            Source("Sx Bot Docs — Make a clipping server", "https://docs.sxbot.io/clipify/how-to-make-a-clipping-server-for-content-creators"),
        ),
    ),
)


# ── what Highlightz does, for the "how it fits" sections ────────────────────

def _shipped() -> bool:
    """The same switch /compare uses, so the two pages can never disagree
    about whether the editor and the scheduler are out."""
    from src.dashboard.compare_content import _shipped as shipped
    return shipped()


def _closed() -> bool:
    """Free has closed (2026-12-26, plans.free_closed): the smallest plan is
    then Basic and nothing here may offer a free plan. Read when a page is
    built; the switch is written to .env and the app restarts."""
    from src.billing.plans import free_closed
    return free_closed()


def _entry_label() -> str:
    """"Free", or "Basic" once Free has closed."""
    from src.billing.plans import ENTRY_PLAN, PLAN_LIMITS
    return PLAN_LIMITS[ENTRY_PLAN if _closed() else "free"]["label"]


def _entry_price(style: str = "words") -> str:
    from src.billing.plans import ENTRY_PLAN, price_text
    return price_text(ENTRY_PLAN, style)


def _entry_vod_scans() -> int:
    """Basic's VOD scans a month (0 while Free is the smallest plan)."""
    from src.billing.plans import ENTRY_PLAN, PLAN_LIMITS, vod_scans_month
    return vod_scans_month(PLAN_LIMITS[ENTRY_PLAN]) if _closed() else 0


def _limit(plan: str) -> int:
    from src.billing.plans import ENTRY_PLAN, PLAN_LIMITS
    if plan == "free" and _closed():
        plan = ENTRY_PLAN               # the smallest plan there is now
    return PLAN_LIMITS[plan]["max_streams"]


def highlightz_points() -> tuple:
    """(title, body) pairs describing what Highlightz does for a clipper.
    Computed, not constant: plan numbers come from the real plans, and the
    editor/scheduler line changes tense on the deploy that releases them."""
    pts = [
        ("It watches live channels for you",
         f"Add Twitch or Kick channels and Highlightz watches them while they "
         f"are live — {_limit('free')} on {_entry_label()}, {_limit('pro')} on Pro, "
         f"{_limit('studio')} on Studio — so you are not sitting on six streams at once."),
        ("It catches the moment while it is happening",
         "Clips are made during the stream and land in a review queue. In a "
         "per-view campaign the first good post usually gets the views, and "
         "budgets run out."),
        ("Highlight clips",
         "Some clips arrive marked Highlight, in purple — usually the "
         "higher-quality ones — so you know which to look at first."),
        ("You keep the file",
         "Every clip is a video file you can download, then edit and post "
         "wherever the campaign counts views."),
    ]
    if _shipped():
        pts.append(("Edit and schedule in one place",
                    "The Clip Editor turns a clip vertical with captions, and the "
                    "Scheduler posts it to your connected accounts."))
    else:
        pts.append(("Editing and scheduling are coming",
                    "A Clip Editor and a Scheduler are on the way; today you "
                    "download the file and post it yourself."))
    if _campaigns_on():
        # Not only streamers fund them (the first is Highlightz's own money),
        # and a post made anywhere enters by its link (owner, 2026-10-27),
        # which every clip needs to count (owner, 2026-12-04).
        pts.append(("Campaigns with prize pools",
                    "Highlightz runs campaigns with prize pools, put up by a streamer or "
                    "by Highlightz itself. Joining is free on any plan, and a clip you post "
                    "for one, from Highlightz or anywhere else, is an entry once you add its "
                    "link, ranked on a live leaderboard. "
                    "[How campaigns work](/blog/" + CAMPAIGNS_SLUG + ")."))
    return tuple(pts)


# Real product captures, so every picture on the blog shows a shipped screen:
# (path under static/, alt text, width, height). The landing page's tour, and
# the Clip Editor (2026-12-08), captured from the real editor with footage
# made for it (a made-up game and streamer, so nobody's stream is shown).
SHOTS = {
    "live":    ("landing/tour-live.webp", "Highlightz watching several live channels at once", 1200, 750),
    "review":  ("landing/tour-review.webp", "The review queue, where caught clips land during a stream", 1200, 750),
    "library": ("landing/tour-library.webp", "The clip library, where every approved clip is kept as a file", 1200, 750),
    "hook":    ("blog/editor-hook.webp",
                "Setting a hook in the Clip Editor: the pink box on the timeline plays first, then the clip",
                1600, 1092),
    "blur":    ("blog/editor-blur-bars.webp",
                "The Blur Bars style: the whole stream across the middle, a blurred copy filling the frame above and below",
                1600, 1092),
    "captions": ("blog/editor-captions.webp",
                 "Captions in the Clip Editor, boxed under the picture with the spoken word lit up",
                 1600, 1092),
}


# ── what each route pays, for the chart ──────────────────────────────────────
# (label, low $ per 1,000 views, high $, what it applies to, source index)

PAY_PER_1K = (
    ("YouTube Shorts (gaming)", 0.02, 0.08,
     "Shorts ad-pool share, gaming channels"),
    ("TikTok Creator Rewards", 0.40, 1.00,
     "Per 1,000 qualified views, eligible videos only"),
    ("Clipping campaigns", 0.50, 4.00,
     "Typical per-view campaign rates"),
    ("YouTube long-form (gaming)", 2.00, 6.00,
     "Ad revenue, gaming videos over the Shorts length"),
)
PAY_SOURCES = (
    Source("Fluxnote — Gaming Shorts RPM 2026", "https://fluxnote.io/guides/youtube-shorts-rpm-gaming-niche"),
    Source("Elev8or — TikTok Creator Rewards RPM 2026", "https://www.elev8or.io/blog/tiktok-creator-rewards-rpm-2026"),
    Source("Posthype — Clipping pays up to $5 per 1,000 views", "https://www.posthype.news/article/clipping-ftc-disclosure"),
    Source("AIR Media-Tech — Shorts RPM vs long-form", "https://air.io/en/air-data-findings/youtube-shorts-rpm-vs-long-form-how-much-do-shorts-earn-in-2026"),
)


# ── articles ─────────────────────────────────────────────────────────────────
# A block is ("p", text) | ("h", heading) | ("list", (item, ...)) |
# ("req", ((label, value), ...)) | ("chart",) | ("platforms",) |
# ("highlightz",) | ("shot", key) | ("note", text).
# Text may carry [label](/path-or-url) links; everything else is escaped.

@dataclass(frozen=True)
class Article:
    slug:        str
    title:       str
    description: str
    kicker:      str
    lead:        str
    blocks:      tuple
    sources:     tuple
    checked:     str = CHECKED_ON      # the date its facts were checked
    published:   str = PUBLISHED       # ISO, for the structured data
    modified:    str = ""              # ISO, when it was last rewritten
    # The <title> when `title` is too long for a search result (about 60
    # characters show); the page's own headline stays `title`. Site audit,
    # 2026-12-14.
    seo_title:   str = ""


ARTICLES = (
    # Tools only (2026-12-21). Advice belongs in learn_content.
    # What people mean when they search "Twitch clipping bot": three kinds of
    # tool, honestly, and which one fits whom. Ours is the third kind; the
    # keyword pages (bot_content) say the rest.
    Article(
        slug=BOTS_SLUG,
        title="Twitch clipping bots in 2026: chat bots, Discord bots and auto clippers",
        description=("What people mean by a Twitch clipping bot: chat !clip bots, Discord "
                     "clip bots and automatic clippers that watch the stream live, what "
                     "each one does, and which to pick."),
        kicker="Tools",
        lead=("“Clipping bot” means three different things. Which one you want depends on "
              "whether you are the streamer or the person doing the clipping."),
        blocks=(
            ("h", "1. Chat !clip bots"),
            ("p", "A bot joins a streamer's chat and makes a clip through Twitch's Create "
                  "Clip API when someone types a command such as !clip. Open-source ones "
                  "like TwitchClip run on your own machine, and some only fire when enough "
                  "people type the command at once."),
            ("list", (
                "Good for: a streamer who wants their own community to clip.",
                "Limits: the bot has to be added to the channel, somebody has to notice the "
                "moment and type, Twitch rate-limits clip creation, and it is Twitch only.",
            )),
            ("h", "2. Discord clip bots"),
            ("p", "Most of these do not make clips at all. They watch a list of channels for "
                  "new clips and post each one into a Discord server, so a community sees "
                  "every clip in one place. A few newer Discord bots clip on their own as well."),
            ("list", (
                "Good for: sharing clips with a community.",
                "Limits: most only repost clips that somebody else already made.",
            )),
            ("h", "3. Automatic clippers"),
            ("p", "These decide when to clip by themselves. Some watch the stream live: "
                  "Klypra, for example, reads a channel's chat as a bot account while it is "
                  "on air. Others, like Eklipse and Opus Clip, work through a stream after it "
                  "ends. [Our comparison](/compare) sets out what each one does and costs."),
            ("list", (
                "Good for: clippers who follow many channels, and anyone clipping for "
                "campaigns, where the first good post usually gets the views.",
                "Watch for: credits or minutes that run out, whether it works on Kick as "
                "well as Twitch, and whether it clips live or only after the stream.",
            )),
            ("h", "Which one to pick"),
            ("list", (
                "You are the streamer and want your chat to clip: a chat !clip bot.",
                "You run a community Discord and want every clip in one channel: a Discord "
                "clip bot.",
                "You clip other people's streams, for campaigns or your own channels: an "
                "automatic clipper that works live.",
            )),
            ("h", "Where Highlightz fits"),
            ("p", "Highlightz is the third kind, for Twitch and Kick, and it works live. "
                  "The [Twitch clipping bot](/twitch-clipping-bot) and "
                  "[Kick clipping bot](/kick-clipping-bot) pages say how."),
            ("highlightz",),
            ("shot", "live"),
            ("note", "Checked on " + BOTS_CHECKED + "."),
        ),
        sources=(
            Source("GitHub — TwitchClip, a self-hosted chat clip bot", "https://github.com/gorgarp/TwitchClip"),
            Source("Twitch Developer Forums — Create Clip rate limit questions", "https://discuss.dev.twitch.com/t/create-clip-rate-limit-questions/17472"),
            Source("GitHub — clipbot, posts new Twitch clips to Discord", "https://www.github.com/keyboardmedicNL/clipbot"),
            Source("Discord Bot List — Automatic Clipper", "https://discordbotlist.com/bots/automatic-clipper/upvote"),
            Source("SimilarLabs — Klypra", "https://similarlabs.com/p/klypra-twitch-vod-highlights-clipper"),
            Source("Eklipse — Auto clipper", "https://eklipse.gg/features/auto-clipper/"),
        ),
        checked=BOTS_CHECKED,
        published=BOTS_PUBLISHED,
    ),
    # The tools a clipper edits, captions and posts with (2026-12-21). Ours
    # only once it is out (the "shipped" blocks), like every guide here.
    Article(
        slug=TOOLS_SLUG,
        title="Editing, caption and scheduling tools for clippers in 2026",
        seo_title="Editing and Scheduling Tools for Clippers (2026)",
        description=("The editors, caption tools and schedulers clippers use in 2026: CapCut, "
                     "DaVinci Resolve, Instagram's Edits, the apps' own editors, Buffer, "
                     "Metricool and the free schedulers built into the apps."),
        kicker="Tools",
        lead=("What to cut, caption and post your clips with, what each one costs, and "
              "where the free versions stop."),
        blocks=(
            ("h", "Editors"),
            ("shipped",
             ("list", (
                 "Highlightz's Clip Editor, on Pro and Studio: the clip Highlightz caught, made "
                 "vertical with a hook, Blur Bars and the other styles, captions and a title, "
                 "in your browser.",)),
             None),
            ("list", (
                "[CapCut](https://www.capcut.com/): free on phone and computer, with vertical "
                "templates and effects. Some features need its paid Pro plan, and what is "
                "free has changed often.",
                "[DaVinci Resolve](https://www.blackmagicdesign.com/products/davinciresolve): "
                "free and professional, on Windows, Mac and Linux, with vertical timelines.",
                "Instagram's free Edits app: a timeline, auto captions, and exports with no "
                "watermark.",
                "The apps' own editors: TikTok's has auto captions and its sound library; the "
                "YouTube app trims a Short and adds text and music.",
            )),
            ("h", "Captions"),
            ("list", (
                "Free: TikTok's own auto captions and Instagram's Edits.",
                "CapCut: auto captions can need the paid Pro plan.",
                "DaVinci Resolve: automatic captions from speech are in the paid Studio "
                "version; the free one takes typed captions or a subtitle file.",
            )),
            ("shipped",
             ("p", "In Highlightz's Clip Editor, Add captions writes them for you and you pick "
                   "the look."),
             None),
            ("h", "Scheduling"),
            ("list", (
                "Free and built in: YouTube Studio schedules videos and Shorts, Meta Business "
                "Suite schedules Reels, and TikTok Studio schedules TikToks.",
                "[Buffer](https://buffer.com/): a free plan for three channels with ten "
                "scheduled posts each, and it posts Reels, TikToks and Shorts.",
                "[Metricool](https://metricool.com/): a free plan for one brand with a monthly "
                "cap on scheduled posts (guides disagree on the number).",
                "[Later](https://later.com/): built around Instagram and TikTok, with a trial "
                "rather than a full free plan.",
            )),
            ("shipped",
             ("p", "Highlightz's Scheduler posts an edited clip to the accounts you connect, at "
                   "the time you choose."),
             None),
            ("h", "Which to pick"),
            ("list", (
                "Just starting: the apps' own editors and schedulers cost nothing and need no "
                "export.",
                "Posting the same clip to three apps: one editor, then a scheduler that posts "
                "to all three, each with its own caption.",
                "Whatever you use, export 1080 x 1920, and never post a clip with another "
                "app's watermark on it.",
            )),
            ("p", "How to edit a clip people finish is taught in the Clipping School: "
                  "[Edit for the phone](/learn/edit-for-the-phone)."),
            ("h", "Where Highlightz fits"),
            ("highlightz",),
            ("note", "Checked on " + TOOLS_CHECKED + ". Prices and free plans change often; "
                     "each tool's own pricing page is the authority."),
        ),
        sources=(
            Source("CapCut Help — Why some features need payment", "https://www.capcut.com/help/features-needs-to-paid"),
            Source("Larry Jordan — Vertical video and captions in DaVinci Resolve 20", "https://larryjordan.com/articles/transform-horizontal-to-vertical-video-and-create-captions-in-davinci-resolve-20/"),
            Source("Meta for Creators — Edits, a video creation app", "https://creators.facebook.com/blog/edits-video-creation-app"),
            Source("Ripclip — Social media scheduler pricing compared (2026)", "https://ripclip.org/social-media-scheduler-pricing-compared"),
            Source("Fulin Labs — Best TikTok, Reels and Shorts schedulers", "https://fulinlabs.com/blog/best-tools-schedule-tiktok-reels-shorts-2026/"),
            Source("Hashtag Tools — Buffer vs Later vs Metricool", "https://hashtagtools.io/blog/buffer-vs-later-vs-metricool-best-scheduler-2026"),
        ),
        checked=TOOLS_CHECKED,
        published=TOOLS_PUBLISHED,
    ),
    Article(
        slug="clipping-platforms",
        title="The 6 biggest clipping platforms, and every requirement they publish",
        description=("Reach, Content Rewards, Vyro, Vues, Ssemble Clip Rewards and "
                     "Clipify compared: who posts campaigns, how pay works, "
                     "minimum views and payouts, fees, and which suit clipping "
                     "live streamers."),
        kicker="Platform guide",
        lead=("Who funds the campaigns, what you need to join, when you get "
              "paid, and what each platform does not tell you — side by side."),
        blocks=(
            ("p", PLATFORMS_INTRO),
            ("platforms",),
            # What to check before joining, and disclosure, are advice:
            # the Clipping School teaches them (2026-12-21).
            ("p", "What to check in a campaign before you clip for it, the red flags, and "
                  "why paid clips have to be disclosed are taught in the free Clipping "
                  "School: [Pick a campaign worth your time](/learn/pick-a-campaign)."),
            ("h", "How Highlightz fits"),
            ("highlightz",),
            ("shot", "review"),
            ("note", "Each profile shows the day it was checked: " + CHECKED_ON
                     + ", or " + UPDATED_ON + " for Reach and Content Rewards. Rates "
                       "and terms change — each profile links its sources, and the "
                       "platform's own page wins over anything here."),
        ),
        sources=(
            Source("Posthype — Clipping and FTC disclosure", "https://www.posthype.news/article/clipping-ftc-disclosure"),
            Source("Lumina — Is clipping legal?", "https://luminaclippers.com/blog/is-clipping-legal"),
            Source("Ssemble — Best clipping platforms 2026", "https://www.ssemble.com/blog/best-clipping-platforms-2026"),
            Source("Cut.Pro — Clipping campaign platforms compared", "https://cut.pro/en/blog/clipping-campaign-platforms-comparison-2026"),
            Source("Growthr — Best clipping platforms", "https://growthr.com/resources/best-clipping-platforms/"),
            Source("ClipAffiliates — Whop and Vyro alternatives", "https://www.clipaffiliates.com/blog/whop-vyro-clipping-alternatives-2026"),
        ),
        modified=UPDATED,
    ),
)

# ── Highlightz Campaigns (owner, 2026-10-25: "Make sure our blog page talks
# about our internal campaigns now too") ──────────────────────────────────────
# Our own campaign marketplace (src/campaigns). Shown only while clippers can
# see it (CAMPAIGNS_ENABLED); the part for streamers only while they can ask
# for one (CAMPAIGN_REQUESTS_ENABLED), as on the landing page. Built per call
# from the settings, so the fee, the budget range and whether posting is open
# are never typed here: rule 5 above, for a feature behind a switch.

CAMPAIGNS_SLUG = "highlightz-campaigns"
CAMPAIGNS_CHECKED = "4 December 2026"
CAMPAIGNS_PUBLISHED = "2026-10-25"


def _campaigns_on() -> bool:
    from config.settings import settings
    return bool(settings.campaigns_enabled)


def _requests_on() -> bool:
    from config.settings import settings
    return bool(settings.campaign_requests_enabled)


def _entry_posting() -> str:
    """How an entry is made: posted anywhere, or from Highlightz on Pro, and
    then added by its link on the campaign page (owner, 2026-10-25; since
    2026-12-04 every clip needs its link to count, one posted from Highlightz
    included)."""
    from config.settings import settings
    return ("anywhere, or from Highlightz on Pro, then added by its link on the campaign page"
            if settings.uploads_enabled
            else "anywhere, then added by its link on the campaign page (posting from Highlightz opens on Pro)")


def campaigns_article() -> Article | None:
    if not _campaigns_on():
        return None
    blocks = [
        ("h", "How a campaign works"),
        ("p", "Each campaign has a prize pool, split into places, put up by the streamer "
              "or by Highlightz itself: Highlightz funds some campaigns, its first one "
              "included. The campaign "
              "names the streams to clip, the dates, the platforms that count, the "
              "hashtags every post must carry and how the winners are picked. Clippers "
              "join the campaign, which opens its full rules, the tags their posts need "
              "and its leaderboard, then clip those streams and post their entries, from "
              "Highlightz or anywhere else, adding the link. Joining is free, on any plan"
              + (" or none. " if _closed() else ", the Free plan included. ") + "When it ends, the whole pool goes to the winners."),
        ("h", "What counts as an entry"),
        ("req", (("Posted from", _entry_posting()),
                 ("When", "While the campaign is live, between its start and its end"),
                 ("Where", "A platform the campaign names"),
                 ("Its link", "Added under Your entries on the campaign page. A clip without "
                              "its link does not count"),
                 ("Caption", "Every hashtag and mention the campaign asks for, filled in for you "
                             "when you post from Highlightz"),
                 ("Counted", "Its views, and its likes and comments where the campaign uses them, read from the post"))),
        ("p", "Every clip needs its link added on the campaign page to count, wherever it "
              "was posted, a clip posted from Highlightz included. It has to be your own "
              "post, made while the campaign runs, and Highlightz counts it from the post "
              "itself."),
        ("h", "How the winners are picked"),
        ("list", ("Most views on a single clip.",
                  "Most views across your best few clips, added up.",
                  "Most engagement: views, likes and comments across your best few clips.",
                  "Or judged by the organisers, against the rules on the campaign page.")),
        ("p", "Each campaign says which one it uses. A tie goes to whoever posted first. "
              "A prize can be withheld from an entry that breaks the campaign's rules or "
              "used views, likes or comments that were bought or faked."),
        ("h", "The leaderboard, and getting paid"),
        ("p", "Every campaign you join has a live leaderboard with names and scores and your "
              "own row marked, updated as entries are counted. Some campaigns keep "
              "counting views for a few days after posting closes, so a clip posted on "
              "the last day still has time to grow; the page says until when. Then "
              "Highlightz confirms the winners and asks each one where to send the prize: "
              "PayPal, Venmo, Cash App, a bank transfer or another way. Only the winner "
              "and Highlightz see those details, and the winner is told when the prize "
              "is sent."),
    ]
    sources = [Source("Highlightz Terms of Service, Section 4A: Campaigns",
                      "https://highlightz.app/tos#campaigns")]
    if _requests_on():
        from src.dashboard.promote_html import _fee_text, _range_text
        blocks += [
            ("h", "Running a campaign for your stream"),
            ("p", "Any account can ask for one, a free one included. You choose the "
                  "budget, from " + _range_text() + ", how it splits into prizes, and the "
                  "rules. A person reviews every request, usually within a day, and you "
                  "pay by card only once it is approved: the budget plus our fee of "
                  + _fee_text() + ". The whole budget is paid to the winners, and prizes "
                  "nobody wins come back to you. [How campaigns work for streamers](/promote)."),
            ("p", "We do not promise any number of entries or views."),
        ]
        sources.append(Source("Highlightz Campaigns, for streamers", "https://highlightz.app/promote"))
    blocks.append(("note", "This describes Highlightz Campaigns as of " + CAMPAIGNS_CHECKED
                           + ". The [Terms of Service, Section 4A](/tos#campaigns) are the "
                             "authority."))
    return Article(
        slug=CAMPAIGNS_SLUG,
        title="Highlightz Campaigns: prize pools for clipping streams",
        # The search snippet. It said clippers post "from Highlightz", which
        # is Pro; a post made anywhere and added by its link counts too, and
        # joining is free on every plan (owner, 2026-10-25 and 2026-10-27).
        description=("How campaigns on Highlightz work: a streamer or Highlightz puts up a "
                     "prize pool, clippers join free on any plan and post clips of the "
                     "stream, a live leaderboard ranks them, and the winners are paid."),
        kicker="New on Highlightz",
        lead=("A campaign is a prize pool for clips of one streamer's streams, and the "
              "best entries win it. How it works for clippers, and for streamers who "
              "want to run one."),
        blocks=tuple(blocks), sources=tuple(sources),
        checked=CAMPAIGNS_CHECKED, published=CAMPAIGNS_PUBLISHED)


def campaigns_platform() -> Platform | None:
    """Our own marketplace, shown above the six and profiled beside them
    (owner, 2026-12-08: "add our marketplace to this as well"), only while
    clippers can join (CAMPAIGNS_ENABLED). It answers the same eight
    questions as every platform, but is NOT in PLATFORMS and carries no fit
    rating: it is ours, so rating it would be marking our own homework, and
    the page says so."""
    if not _campaigns_on():
        return None
    return Platform(
        slug="highlightz",
        name="Highlightz Campaigns",
        url="/blog/" + CAMPAIGNS_SLUG,
        summary=("Our own marketplace: prize pools for the best clips of a "
                 "streamer's streams, ranked on a live leaderboard. Free to join "
                 "on any plan."),
        who_posts=("A streamer funding a campaign for their own stream, or "
                   "Highlightz itself: Highlightz funds some campaigns, its first "
                   "one included."),
        pay=("A fixed prize pool split into places, not a rate per view. The whole "
             "pool goes to the winners, picked by the rule the campaign names."),
        reqs=(
            ("Audience needed", "None. Joining is free, with any plan or none."
             if _closed() else "None. Joining is free on any plan, the Free plan included."),
            ("Accounts and verification",
             "A Highlightz account. Each entry is your own post, added by its link "
             "on the campaign page and counted from the post itself."),
            ("Views before a clip earns",
             "No minimum. Prizes go to the best entries by the campaign's rule: most "
             "views on a single clip, most views across your best few, most "
             "engagement, or judged by the organisers."),
            ("Minimum payout", "None. A prize is a fixed amount."),
            ("Fees", "None for clippers: the whole pool is paid to the winners."),
            ("When you get paid",
             "When the campaign ends and the winners are confirmed. Highlightz asks "
             "each winner where to send the prize: PayPal, Venmo, Cash App, a bank "
             "transfer or another way."),
            ("Where views count", "The platforms each campaign names."),
            ("Campaign rules",
             "On each campaign's page: the streams to clip, the dates, the hashtags "
             "every post needs and how winners are picked. A tie goes to whoever "
             "posted first. A prize can be withheld for bought or faked views, "
             "likes or comments."),
        ),
        watch_outs=(
            "A prize pool pays the winners, not everyone who enters.",
            "Every entry needs its link added on the campaign page to count, wherever it was posted.",
            "Some campaigns keep counting views for a few days after posting closes; the page says until when.",
        ),
        fit="Ours",
        fit_why=("It is built into Highlightz. Add the campaign's streamer as a "
                 "channel and the moments land in your review queue while the "
                 "stream is live, ready to post as entries."),
        tip=("Join every campaign for a streamer you already clip: joining costs "
             "nothing, and a good clip can win a prize as well as its views."),
        sources=(
            Source("Highlightz Terms of Service, Section 4A: Campaigns", "https://highlightz.app/tos#campaigns"),
            Source("Highlightz Campaigns: how they work", "https://highlightz.app/blog/" + CAMPAIGNS_SLUG),
        ),
        checked=UPDATED_ON,
    )


def platforms_intro() -> str:
    """The six, and ours above them while it is open, said plainly."""
    if campaigns_platform() is None:
        return PLATFORMS_INTRO
    return ("Highlightz Campaigns is ours, so it comes first and carries no fit "
            "rating; it answers the same questions as the others. " + PLATFORMS_INTRO)


def _with_campaigns(a: Article) -> Article:
    """The platform guide, with ours above the six. The rest are unchanged."""
    from dataclasses import replace
    if a.slug == "clipping-platforms":
        # Ours sits above the six (owner, 2026-12-08), and the intro says why
        # it has no fit rating.
        return replace(a, blocks=tuple(("p", platforms_intro()) if blk == ("p", PLATFORMS_INTRO) else blk
                                       for blk in a.blocks))
    return a


def articles() -> tuple:
    """The articles as published right now: ours first while campaigns are
    open, and the platform guide mentioning it."""
    camp = campaigns_article()
    if camp is None:
        return ARTICLES
    return (camp,) + tuple(_with_campaigns(a) for a in ARTICLES)


INDEX_TITLE = "Clipping tools"
INDEX_LEAD = ("Plain guides to the tools clippers use: clipping bots, editors, caption "
              "and scheduling tools, and the marketplaces that pay for clips and what "
              "each one requires. Every figure is dated and linked to its source.")
INDEX_DESC = ("Guides to clipping tools: Twitch and Kick clipping bots, auto clippers, "
              "editors, caption and scheduling tools, and the clipping marketplaces with "
              "every requirement they publish.")
# How to clip for money is the Clipping School's (2026-12-21); the index
# points there once, under its list.
INDEX_SCHOOL = ("Learning how to clip for money? The free [Clipping School](/learn) "
                "teaches it, from your first campaign to getting paid.")


# What each guide is about, in the words people search with. Goes into the
# guide's structured data ("keywords"); never shown, never stuffed into copy.
KEYWORDS = {
    "clipping-platforms": (
        "clipping platforms, Reach clipping, Content Rewards, Whop Content Rewards, Vyro, "
        "Vues, Ssemble Clip Rewards, Clipify, Highlightz Campaigns, get paid to clip"),
    TOOLS_SLUG: (
        "best editor for clips, CapCut, DaVinci Resolve, Edits app, auto captions, schedule "
        "TikTok, schedule YouTube Shorts, Buffer, Metricool, Later"),
    BOTS_SLUG: (
        "twitch clipping bot, clipping bot, clip bot, twitch clip bot, kick clipping bot, "
        "auto clipper, discord clip bot, !clip command"),
    CAMPAIGNS_SLUG: (
        "Highlightz Campaigns, clipping prize pool, clipping competition, streamer campaign"),
}


def article(slug: str) -> Article | None:
    return next((a for a in articles() if a.slug == slug), None)


def paths() -> tuple:
    """Every public blog URL right now — the index and each article. The
    router, the sitemap and the tests read this one list."""
    return ("/blog",) + tuple("/blog/" + a.slug for a in articles())


# The guides that moved to the Clipping School (2026-12-21), and the lesson
# each one's address now sends a reader to, permanently (301), so links and
# search results that point at the old address still land on the advice.
MOVED = {
    "how-clippers-make-money": "/learn",
    "tiktok-creator-rewards": "/learn/paid-by-the-apps",
    "youtube-for-clippers": "/learn/paid-by-the-apps",
    "find-streamer-campaigns": "/learn/pick-a-campaign",
}


def moved_paths() -> tuple:
    """The old addresses that redirect: public, so a signed-out reader gets
    the redirect and not the 404."""
    return tuple("/blog/" + k for k in MOVED)


def all_paths() -> tuple:
    """Every blog URL that can exist, switched on or not: the auth allowlist
    is built once at startup, so it lists the campaigns article always and its
    route answers 404 while campaigns are off (as /promote does)."""
    return ("/blog",) + tuple("/blog/" + a.slug for a in ARTICLES) + ("/blog/" + CAMPAIGNS_SLUG,)
