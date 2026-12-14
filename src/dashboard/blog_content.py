"""Every claim on /blog, in one place.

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


def _limit(plan: str) -> int:
    from src.billing.plans import PLAN_LIMITS
    return PLAN_LIMITS[plan]["max_streams"]


def highlightz_points() -> tuple:
    """(title, body) pairs describing what Highlightz does for a clipper.
    Computed, not constant: plan numbers come from the real plans, and the
    editor/scheduler line changes tense on the deploy that releases them."""
    pts = [
        ("It watches live channels for you",
         f"Add Twitch or Kick channels and Highlightz watches them while they "
         f"are live — {_limit('free')} on Free, {_limit('pro')} on Pro, "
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
    # THE MONEY GUIDE WITH THE TIPS IN IT (owner, 2026-12-08: "add a clipping
    # tips part in the blog. Make this combined with the how to make money
    # part ... I want to help users as much as possible"). Where to get paid,
    # what it pays, then how to make clips that get the views: the hook, the
    # blurred background, captions, the cover/caption/hashtags, how each app
    # picks what to show, when and how often to post, and what to edit with.
    # Editor lines are ("shipped", ...) blocks: said only once it is out.
    Article(
        slug="how-clippers-make-money",
        title="How to make money clipping in 2026: where to get paid, and clips that get views",
        seo_title="How to Make Money Clipping in 2026: Where to Get Paid",
        description=("Where clippers get paid in 2026, what 1,000 views is worth, and how to "
                     "make clips that get views: hooks, blurred backgrounds, captions, "
                     "covers and hashtags, how TikTok, Shorts and Reels pick what to show, "
                     "when to post and how often."),
        kicker="The complete guide",
        lead=("Where the money is, what it pays, and how to make clips people actually "
              "watch. Everything here is dated and linked to its source."),
        blocks=(
            ("h", "Where to get paid"),
            ("p", "These are the places paying clippers right now. Most pay per 1,000 "
                  "views of clips you post on your own accounts; some split a prize pool "
                  "between the best clips. Every one sets its rules per campaign, so read "
                  "the brief before you clip."),
            ("list", (
                "[Reach](https://reachclipping.com/): streamer and creator campaigns, many "
                "of them prize pools; its campaign pages include Kai Cenat, Lacy and Clix. "
                "Keeps 10% of each payout.",
                "[Content Rewards](https://contentrewards.com/), formerly Whop Content "
                "Rewards: the biggest marketplace, hundreds of live campaigns from "
                "streamers, creators and brands, typically about $1 to $1.40 per 1,000 views.",
                "[Vyro](https://vyro.com/): backed by MrBeast, mostly pre-recorded creator "
                "videos, about $1 to $2 per 1,000 in practice.",
                "[Clipify](https://docs.sxbot.io/clipify/get-paid-to-clip-on-discord): a "
                "Discord community built around streamer campaigns.",
                "[Ssemble Clip Rewards](https://www.ssemble.com/clip-rewards): campaigns "
                "inside a video editor, $0.35 to $4 per 1,000.",
                "[Vues](https://vues.app/): mostly brand briefs, and one of the few that "
                "counts views on X.",
                "Newer and smaller, worth checking for yourself: "
                "[Clipping.net](https://clipping.net/), "
                "[Promote.fun](https://promote.fun/), which pays in crypto, and "
                "[Elev8or](https://elev8or.io/).",
            )),
            ("p", "Every requirement the six biggest publish, side by side, is in "
                  "[the platform guide](/blog/clipping-platforms). Where to find "
                  "campaigns for streamers rather than products is in "
                  "[finding streamer campaigns](/blog/find-streamer-campaigns)."),
            ("h", "What 1,000 views is worth"),
            ("chart",),
            ("p", "The same thousand views can pay a few cents or a few dollars "
                  "depending on where the money comes from. For most clippers, "
                  "per-view campaigns pay the most per view and ask the least "
                  "of a new account."),
            ("h", "1. Per-view clipping campaigns"),
            ("p", "A streamer, creator or brand funds a campaign on a marketplace "
                  "or in their Discord and pays per 1,000 verified views of clips "
                  "you post on your own accounts. Typical rates run $0.50 to $4 "
                  "per 1,000. No follower count is needed — only views."),
            ("req", (("Audience", "None on the main marketplaces"),
                     ("Rights", "The campaign is the permission to clip that footage"),
                     ("Catch", "Clips can be rejected, budgets run out, and paid clips are ads that need disclosing"))),
            ("h", "2. Running a streamer's official clip channel"),
            ("p", "Many streamers pay an editor to run their clips account, for a "
                  "flat fee or a share of its revenue. It is the steadiest income "
                  "of the four, and the one with the fewest platform problems: "
                  "the clips are posted with the permission of the person who "
                  "owns them."),
            ("req", (("Audience", "None — but you need a streamer who says yes"),
                     ("Rights", "Written permission from the streamer"),
                     ("Catch", "One streamer's schedule is your income"))),
            ("h", "3. TikTok Creator Rewards"),
            ("p", "TikTok pays $0.40 to $1.00 per 1,000 qualified views, but only "
                  "on original videos longer than one minute — and a plain clip "
                  "of someone else's stream is not original by TikTok's rules. "
                  "[The Creator Rewards guide](/blog/tiktok-creator-rewards) has "
                  "the full requirements and what counts as original."),
            ("req", (("Audience", "10,000 followers and 100,000 views in 30 days"),
                     ("Rights", "Original content, judged video by video"),
                     ("Catch", "Five ineligible videos in 30 days can cost the account"))),
            ("h", "4. YouTube"),
            ("p", "Shorts pay very little for gaming — a few cents per 1,000 "
                  "views — and from February 2027 only channels with 10 million "
                  "Shorts views every 90 days earn from Shorts ads at all. "
                  "Long-form compilations pay far more. [The YouTube guide](/blog/youtube-for-clippers) "
                  "has the thresholds and the rules on reused content."),
            ("req", (("Audience", "1,000 subscribers plus watch hours or Shorts views"),
                     ("Rights", "Reused content must add significant value"),
                     ("Catch", "A violation demonetizes the whole channel"))),

            ("h", "Make clips that get views"),
            ("p", "Every route above pays for views, and on every app the views come "
                  "from the same few things: the first seconds stop the scroll, the "
                  "picture fills a phone, the words can be read with the sound off, and "
                  "the post tells the app who it is for."),
            ("shipped",
             ("p", "You can do all of it in Highlightz's Clip Editor, in a free editor "
                   "such as CapCut or DaVinci Resolve, or in the apps' own editors — the "
                   "last section has the differences."),
             ("p", "You can do all of it in a free editor such as CapCut or DaVinci "
                   "Resolve, or in the apps' own editors — the last section has the "
                   "differences.")),

            ("h", "Open on a hook"),
            ("p", "People decide in the first second or two whether to keep watching, "
                  "and every app counts that decision: TikTok and Instagram rank on watch "
                  "time, and YouTube Studio shows how many people watched a Short rather "
                  "than swiping it away. So do not make them wait for the moment. Put the "
                  "best few seconds first — the shout, the clutch, the line everyone will "
                  "quote — then play the clip from its start, so the moment lands twice."),
            ("shipped",
             ("p", "In the Clip Editor: play the clip and press Hook here (or the H key) "
                   "when the moment happens. A pink box marks five to ten seconds on the "
                   "timeline; drag it to move it, drag its right edge to change the "
                   "length, and Play hook shows the finished video — the hook, then the "
                   "clip, with a quick zoom and a whoosh between them."),
             None),
            ("shipped", ("shot", "hook"), None),
            ("p", "In any other editor it is the same by hand: copy the best five to ten "
                  "seconds to the start, add a quick cut or a whoosh, then the clip from "
                  "the beginning. A bold line of text over the first seconds works too."),

            ("h", "Fill the phone: a blurred background"),
            ("p", "Streams are wide and phones are tall. Cropping the middle loses the "
                  "scoreboard, the facecam and often the joke; shrinking the whole frame "
                  "leaves two black bars that look unfinished. What most streamer clips "
                  "do now is the middle way: the whole stream across the middle, and a "
                  "blurred, zoomed copy of it filling the space above and below."),
            ("shipped",
             ("p", "In the Clip Editor that is the Blur Bars style, one click. Cam + Game "
                   "puts the facecam on top and the game under it instead, and Full Frame "
                   "crops to the action when nothing at the edges matters."),
             None),
            ("shipped", ("shot", "blur"), None),
            ("p", "In CapCut or DaVinci Resolve: start a 9:16 project, put the clip on "
                  "two tracks, scale the lower one up until it fills the frame and blur "
                  "it, and keep the upper one at full width."),

            ("h", "Captions people can read with the sound off"),
            ("p", "A lot of short video is watched on mute. In a 2019 Verizon Media and "
                  "Publicis Media survey, 69% of people said they watch with the sound "
                  "off in public, and 80% said they are more likely to finish a video "
                  "that has captions. Big, high-contrast words, a few at a time, with the "
                  "word being spoken lit up, keep someone reading through a clip they "
                  "cannot hear. Keep them clear of the app's own buttons and text: above "
                  "the bottom fifth of the screen and away from the right edge."),
            ("shipped",
             ("p", "The Clip Editor writes them for you: Add captions listens to the clip, "
                   "then you choose where they sit, outlined or boxed, and the "
                   "word-by-word highlight."),
             None),
            ("shipped", ("shot", "captions"), None),

            ("h", "The cover, the caption and the hashtags"),
            ("list", (
                "The cover. It is what people choose from in search, on profiles and on "
                "the Shorts shelf. Pick it yourself rather than leaving the first frame: "
                "the peak of the moment or a face mid-reaction, with two or three words "
                "of text that read at the size of a stamp. YouTube now lets channels "
                "upload their own Shorts thumbnail, starting with Partner Program "
                "channels.",
                "The caption. Say what the clip is in the words people search for — the "
                "streamer, the game, what happened — and end with a question that is easy "
                "to answer. Comments tell every app that people care. Reply to the first "
                "ones, and pin your own one-line take, or the best comment, to the top.",
                "The hashtags. Three to five that describe the clip: the streamer, the "
                "game, the kind of moment, plus every tag a campaign requires. Instagram "
                "allows five a post at most since December 2025, and says hashtags help "
                "people find a post rather than spread it. Giant generic tags such as "
                "#fyp say nothing about who the clip is for.",
                "Trends, carefully. A trending sound or format can lift a clip, but a "
                "song under a stream clip can bring a copyright claim, and every music "
                "track lowers a Short's share of YouTube's Shorts ad pool.",
            )),

            ("h", "How each app decides who sees a clip"),
            ("p", "None of the apps publish their formulas, and anyone quoting exact "
                  "weights is guessing. What they say, and what the people who study them "
                  "agree on, is consistent: a new post is shown to a small group first, "
                  "how that group reacts decides whether it goes further, and followers "
                  "matter less than you would think."),
            ("req", (
                ("TikTok",
                 "Ranks on what people do with a video — whether they watch it through, "
                 "rewatch, share, comment and like — and on what it is about: its caption, "
                 "sound and hashtags. TikTok says a strong signal such as watching to the "
                 "end weighs more than a weak one, and that neither follower count nor an "
                 "account's past hits are direct factors, which is why a new clip account "
                 "can reach the For You feed."),
                ("YouTube Shorts",
                 "Shows a Short to people and widens its reach when they choose to watch "
                 "rather than swipe away. YouTube Studio reports exactly that for every "
                 "Short, as viewed versus swiped away, and pays on engaged views rather "
                 "than the public count. Swipes in the first second are the number to "
                 "fix, and the hook is how."),
                ("Instagram Reels",
                 "Instagram's head, Adam Mosseri, names three signals above the rest: "
                 "watch time, likes per reach and sends per reach — sends, people sharing "
                 "a Reel by message, mattering most for reaching people who do not follow "
                 "you. Instagram also favours originals: since 2022 it recommends fewer "
                 "reposts and aggregator accounts, and shows the original when it finds "
                 "two copies."),
                ("All of them",
                 "Barely-changed uploads of someone else's video are pushed down or kept "
                 "from earning on every app. Your edit, your hook, your captions and your "
                 "take are what make a clip yours."),
            )),

            ("h", "When to post"),
            ("p", "The big studies disagree, because each measures different accounts. "
                  "Here is what they found, in the viewer's local time:"),
            ("req", (
                ("TikTok",
                 "Buffer, 7 million posts: Sunday 9 a.m. and Monday 1 p.m., with Saturday "
                 "the best day. Sprout Social: Tuesday to Friday, 2 to 6 p.m. Metricool, "
                 "2 million posts: 6 to 8 p.m."),
                ("Instagram Reels",
                 "Buffer: Thursday 9 a.m. Sprout Social: Tuesday, 1 to 7 p.m., with "
                 "weekends the weakest. Metricool: 8 p.m. on Tuesdays and Sundays."),
                ("YouTube",
                 "Metricool: 6 to 9 p.m. on Mondays and Tuesdays. Buffer's best slot for "
                 "long videos: Sunday 10 a.m."),
            )),
            ("p", "For clips, the moment itself matters more than the clock. A clip posted "
                  "while the stream is still live, or the same evening, rides everyone "
                  "looking for what just happened; the same clip a day later competes "
                  "with twenty others. Post the big moments fast, then use your own "
                  "analytics, which show when your followers are on the app, to place "
                  "everything else."),

            ("h", "How many to post"),
            ("list", (
                "Per account, aim for at least three to five posts a week on each app. "
                "Buffer found TikTok accounts posting two to five times a week got about "
                "17% more views per post than once a week, and Instagram accounts posting "
                "three to five times a week about 12% more reach.",
                "More is fine while each clip is good. Metricool's study of nearly "
                "800,000 Shorts found each one did best at two to four a week, but a "
                "channel's total views kept rising with more. Campaign clippers usually "
                "post every day.",
                "Space them out by a few hours, so each one gets its first test audience "
                "to itself.",
                "Never post the same clip twice to one account, or the identical file to "
                "several accounts on the same app. Post it once to each app instead, "
                "with that app's caption.",
                "Keep a steady schedule. A clip a day does more than seven on Monday and "
                "nothing until Sunday.",
            )),

            ("h", "What to make them with"),
            ("shipped",
             ("list", (
                 "Highlightz's Clip Editor, on Pro and Studio: the hook, Blur Bars and the "
                 "other vertical styles, captions, a title, transitions and sound effects, "
                 "made in your browser from the clip Highlightz caught, then posted from "
                 "the Scheduler.",)),
             None),
            ("list", (
                "[CapCut](https://www.capcut.com/): free on phone and computer, with "
                "vertical templates, captions and effects. Some features, auto captions "
                "among them, can need its paid Pro plan, and what is free has changed "
                "often.",
                "[DaVinci Resolve](https://www.blackmagicdesign.com/products/davinciresolve): "
                "free, professional, on Windows, Mac and Linux, with vertical timelines. "
                "Automatic captions from speech are in the paid Studio version; the free "
                "one takes typed captions or an imported subtitle file.",
                "The apps' own editors: TikTok's editor has auto captions and its sound "
                "library; Instagram's free Edits app has a timeline, auto captions and "
                "exports with no watermark; the YouTube app trims a Short and adds text "
                "and music.",
                "Whatever you use, export 1080 × 1920, and never post a clip with another "
                "app's watermark on it.",
            )),

            ("h", "Where Highlightz fits"),
            ("highlightz",),
            ("shot", "live"),
            ("note", "Figures change. Pay rates were checked on " + CHECKED_ON + "; the "
                     "places to earn, the tips and the studies on " + UPDATED_ON + ". "
                     "Everything is linked to its source below. This is general "
                     "information, not financial or legal advice."),
        ),
        sources=PAY_SOURCES + (
            Source("Reach Clipping", "https://reachclipping.com/"),
            Source("Content Rewards — Creator Terms", "https://contentrewards.com/terms"),
            Source("Content Rewards — Clipping data, November 2026", "https://contentrewards.com/articles/clipping-data"),
            Source("Clipping Atlas — The best clipping platforms in 2026", "https://clippingatlas.com/blog/best-clipping-platforms"),
            Source("Ssemble — Best clipping platforms 2026", "https://www.ssemble.com/blog/best-clipping-platforms-2026"),
            Source("TikTok — Creator Rewards Program", "https://www.tiktok.com/creator-academy/article/creator-rewards-program"),
            Source("YouTube Help — Shorts monetization policies", "https://support.google.com/youtube/answer/12504220?hl=en"),
            Source("Tubefilter — Stricter Shorts ad eligibility (August 2026)", "https://www.tubefilter.com/2026/08/10/youtube-partner-program-ad-eligibility-requirements-shorts/"),
            Source("TikTok Newsroom — How TikTok recommends videos #ForYou", "https://newsroom.tiktok.com/en-us/how-tiktok-recommends-videos-for-you"),
            Source("YouTube Help — Shorts analytics: viewed vs swiped away", "https://support.google.com/youtube/answer/12942217"),
            Source("ZoomSphere — Instagram's ranking signals, from Adam Mosseri", "https://www.zoomsphere.com/blog/instagram-algorithm-2026-what-actually-gets-reach"),
            Source("TechCrunch — Instagram's ranking favours original content (2022)", "https://techcrunch.com/2022/04/20/instagram-ranking-system-recommend-original-content/"),
            Source("Engadget — Instagram rewards originals and penalizes aggregators", "https://www.engadget.com/instagrams-algorithm-overhaul-will-reward-original-content-and-penalize-aggregators-130018977.html"),
            Source("Social Media Today — Instagram limits hashtags to five", "https://www.socialmediatoday.com/news/instagram-implements-new-limits-on-hashtag-use/808309/"),
            Source("Social Media Today — YouTube enables custom Shorts thumbnails", "https://www.socialmediatoday.com/news/youtube-enables-custom-shorts-thumbnails/"),
            Source("3Play Media — Verizon Media and Publicis Media on captions (2019)", "https://www.3playmedia.com/blog/verizon-media-and-publicis-media-find-viewers-want-captions/"),
            Source("Buffer — Best time to post on social media", "https://buffer.com/resources/best-time-to-post-social-media/"),
            Source("Sprout Social — Best times to post on social media", "https://sproutsocial.com/insights/best-times-to-post-on-social-media/"),
            Source("Metricool — Best time to post on social networks", "https://metricool.com/best-time-to-post-social-networks/"),
            Source("PostEverywhere — How often to post, by platform", "https://posteverywhere.ai/blog/how-often-to-post-on-social-media"),
            Source("Dailies Studio — How often to post Shorts", "https://www.dailies-studio.com/en/insights/how-often-to-post-shorts/"),
            Source("CapCut Help — Why some features need payment", "https://www.capcut.com/help/features-needs-to-paid"),
            Source("Larry Jordan — Vertical video and captions in DaVinci Resolve 20", "https://larryjordan.com/articles/transform-horizontal-to-vertical-video-and-create-captions-in-davinci-resolve-20/"),
            Source("Meta for Creators — Edits, a video creation app", "https://creators.facebook.com/blog/edits-video-creation-app"),
        ),
        checked=UPDATED_ON,
        modified=UPDATED,
    ),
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
            ("h", "Before you join any of them"),
            ("list", (
                "Paid clips are ads. US FTC guidance treats a clip you are paid "
                "per view for as an endorsement that has to be disclosed, "
                "clearly and on the video itself; TikTok requires its "
                "commercial-content setting on posts that promote a brand.",
                "Only clip footage the campaign gives you, or a channel whose "
                "program you have joined.",
                "Gambling and crypto campaigns pay the most and carry the most "
                "risk: TikTok and YouTube restrict gambling promotion, and many "
                "places regulate it.",
                "Rejections after views, drained budgets and bot flags are "
                "normal on every platform. Spread your work across two or three.",
            )),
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
    Article(
        slug="tiktok-creator-rewards",
        title="TikTok Creator Rewards for clippers: the requirements, plainly",
        description=("What TikTok's Creator Rewards Program requires — followers, "
                     "views, video length, qualified views and originality — and "
                     "why most plain clips of someone else's stream do not qualify."),
        kicker="TikTok",
        lead=("TikTok pays for original videos longer than a minute. Here is "
              "every requirement, and what TikTok counts as original."),
        blocks=(
            ("h", "The requirements"),
            ("req", (
                ("Age", "18 or older"),
                ("Followers", "At least 10,000"),
                ("Views", "At least 100,000 in the last 30 days"),
                ("Video length", "Longer than one minute — a 60-second video does not qualify"),
                ("Per video", "At least 1,000 views from the For You feed"),
                ("Formats", "Not a Duet, Stitch, Photo Mode post or ad"),
                ("Qualified view", "A real account in an eligible region that watches at least 5 seconds"),
            )),
            ("h", "What TikTok counts as original"),
            ("p", "Original content is “designed, filmed, and produced by you”, "
                  "or content that “adds new ideas to preexisting content”. "
                  "Reposts, watermarked content and videos “reproduced from "
                  "others with only slight modifications” — sped up, filtered, "
                  "fixed text or stickers — are not. Captions and transitions "
                  "alone do not make someone else's stream yours."),
            ("p", "What does add new ideas is you: your voice over the clip with "
                  "your take, your face reacting with real commentary, or an edit "
                  "that tells a story rather than trimming one."),
            ("h", "How it is enforced"),
            ("list", (
                "Each video is reviewed on its own and can be appealed within 80 "
                "days; reviews take about three days.",
                "Five or more ineligible videos in 30 days can disqualify the account.",
                "Pay is $0.40 to $1.00 per 1,000 qualified views, weighted by "
                "originality, watch time, search value and engagement.",
            )),
            ("p", "For clipping someone else's stream, TikTok is usually better "
                  "as the place a campaign counts your views than as the thing "
                  "that pays you. See [how clippers make money](/blog/how-clippers-make-money)."),
            ("note", "Checked on " + CHECKED_ON + ". TikTok's own Creator Rewards "
                     "page in the app is the authority."),
        ),
        sources=(
            Source("TikTok — Creator Rewards Program", "https://www.tiktok.com/creator-academy/article/creator-rewards-program"),
            Source("TikTok — Creator Rewards eligibility", "https://www.tiktok.com/creator-academy/article/eligibility"),
            Source("TikTok — Eligible videos", "https://www.tiktok.com/creator-academy/article/monetization-creativity-program-video-eligible"),
            Source("TikTok Newsroom — The new Creator Rewards Program", "https://newsroom.tiktok.com/en-us/introducing-the-new-creator-rewards-program"),
            Source("Elev8or — Creator Rewards RPM 2026", "https://www.elev8or.io/blog/tiktok-creator-rewards-rpm-2026"),
            Source("MonetizedNow — Appealing an unoriginal-content flag", "https://monetizednow.com/creator-rewards-unoriginal-content-appeal"),
        ),
    ),
    Article(
        slug="youtube-for-clippers",
        title="YouTube and Shorts for clippers: thresholds, pay and reused content",
        description=("YouTube Partner Program thresholds now and from February "
                     "2027, what Shorts pay for gaming clips, the reused-content "
                     "rule, and how Content ID claims affect clip channels."),
        kicker="YouTube",
        lead=("YouTube allows clips that add value, pays little for Shorts, and "
              "judges the whole channel. What that means for a clip channel."),
        blocks=(
            ("h", "Getting into the Partner Program"),
            ("req", (
                ("Today", "1,000 subscribers, plus 4,000 long-form watch hours in 12 months or 10 million Shorts views in 90 days"),
                ("New channels from 1 February 2027", "1,000 subscribers, plus 8,000 watch hours or 20 million Shorts views in 90 days"),
                ("Shorts ads from 1 February 2027", "Every channel needs 10 million qualified Shorts views every 90 days"),
                ("Already in", "Existing members keep their place in the program"),
            )),
            ("h", "What Shorts pay"),
            ("p", "Ads between Shorts go into one pool per country, split by each "
                  "channel's share of engaged views; the channel keeps 45% of its "
                  "share. Each music track in a Short reduces its share. For "
                  "gaming that works out to about $0.02–$0.08 per 1,000 views, "
                  "against $2–$6 for long-form gaming videos."),
            ("p", "Shorts can be up to three minutes for vertical video. Pay is "
                  "based on engaged views, not the public view count, which since "
                  "2025 counts every start or replay."),
            ("h", "The reused-content rule"),
            ("p", "Clips, compilations and reactions can be monetized when they add "
                  "“significant original commentary, substantive modifications, "
                  "or educational or entertainment value”. Compilations “with "
                  "little or no narrative” are not. A violation switches off "
                  "monetization for the whole channel, with a 30-day wait to "
                  "reapply. Since July 2025 YouTube also names content that looks "
                  "“made with a template with little to no variation”."),
            ("h", "Content ID"),
            ("p", "If a streamer or a record label has Content ID, a claim can send "
                  "a clip's ad revenue to them. Shorts between one and three "
                  "minutes with a claim used to be blocked everywhere; from 24 "
                  "September 2026 they stay playable. Streamers who play "
                  "copyrighted music are the usual source of claims."),
            ("h", "What clip channels do on YouTube"),
            ("list", (
                "Use Shorts to grow an audience, not as the income.",
                "Earn from long-form: weekly or per-stream compilations with a story to them.",
                "Run an official clip channel with the streamer's permission, which also settles Content ID.",
            )),
            ("note", "Checked on " + CHECKED_ON + ". YouTube Help is the authority."),
        ),
        sources=(
            Source("YouTube Help — Channel monetization policies", "https://support.google.com/youtube/answer/1311392?hl=en"),
            Source("YouTube Help — Shorts monetization policies", "https://support.google.com/youtube/answer/12504220?hl=en"),
            Source("YouTube Help — Three-minute Shorts", "https://support.google.com/youtube/answer/15424877?hl=en"),
            Source("Tubefilter — Stricter Shorts ad eligibility (August 2026)", "https://www.tubefilter.com/2026/08/10/youtube-partner-program-ad-eligibility-requirements-shorts/"),
            Source("Social Media Today — Inauthentic content clarified", "https://www.socialmediatoday.com/news/youtube-clarifies-monetization-update-inauthentic-repeated-content/752892/"),
            Source("Creatipi — How the Shorts Creator Pool works", "https://www.creatipi.com/blog/youtube-shorts-revenue-sharing-explained/"),
            Source("AIR Media-Tech — Shorts RPM vs long-form", "https://air.io/en/air-data-findings/youtube-shorts-rpm-vs-long-form-how-much-do-shorts-earn-in-2026"),
            Source("vidIQ — YouTube view count update", "https://vidiq.com/blog/post/youtube-view-count-update/"),
        ),
    ),
    Article(
        slug="find-streamer-campaigns",
        title="Where to find clipping campaigns for streamers, not products",
        description=("Where clippers find paid campaigns from streamers rather "
                     "than brands: marketplaces, streamers' own clipping programs, "
                     "Discord hubs and direct deals — and what each pays."),
        kicker="Finding work",
        lead=("Most streamer clipping runs through Discord, not marketplaces. "
              "Four places to look, and what to expect from each."),
        blocks=(
            ("h", "1. Marketplaces, filtered for creators"),
            ("p", "Reach runs mostly streamer campaigns, many of them prize pools. "
                  "Content Rewards (formerly Whop Content Rewards) has the most "
                  "streamer campaigns, mixed in with brands. Clipify is built around "
                  "streamers. Ssemble lists streamers alongside podcasts. "
                  "[The platform guide](/blog/clipping-platforms) has each one's "
                  "requirements."),
            ("h", "2. Streamers' own clipping programs"),
            ("p", "Bigger streamers and organisations run open programs: join "
                  "their Discord, clip from their streams or VODs, and submit "
                  "against a published rate card. Look for a “clipping program” "
                  "or “clip team” link in their Discord, X or stream panels."),
            ("req", (
                ("Per view", "Typically $0.50–$2 per 1,000, often with a 100,000-view minimum before payout"),
                ("Per clip", "A flat fee for each accepted, posted clip"),
                ("Bounty pool", "A fixed prize split among the best clips of a stream or week"),
            )),
            ("h", "3. Clipping Discord hubs"),
            ("p", "Servers such as Clip Money, Clipster and /clipping post "
                  "streamer jobs, and DISBOARD's “clipping” tag lists more."),
            ("h", "4. Ask a streamer directly"),
            ("p", "Offer a mid-size streamer — a few hundred to a few thousand "
                  "viewers — to run their official clips account. It is the "
                  "steadiest arrangement there is, and the clips are posted with "
                  "the owner's permission."),
            ("h", "Two warnings"),
            ("list", (
                "Kick gambling campaigns advertise $10 or more per 1,000 views. "
                "They are streamer campaigns that promote casino sponsors, and "
                "TikTok and YouTube restrict gambling promotion.",
                "Paid clips are ads. Disclose them on the video, and turn on "
                "TikTok's commercial-content setting where it applies.",
            )),
            ("h", "Where Highlightz fits"),
            ("highlightz",),
            ("shot", "library"),
            ("note", "Checked on " + CHECKED_ON + "."),
        ),
        sources=(
            Source("OpenClip — Get paid to clip streamers", "https://openclip.app/guides/get-paid-to-clip-streamers"),
            Source("FindClout — Streamer clipping in 2026", "https://findclout.com/blog/streamer-clipping-guide"),
            Source("ClipSpeed — How to make money clipping streamers", "https://www.clipspeed.ai/blog/make-money-clipping-streamers.html"),
            Source("Sx Bot Docs — Get paid to clip on Discord", "https://docs.sxbot.io/clipify/get-paid-to-clip-on-discord"),
            Source("DISBOARD — Servers tagged clipping", "https://disboard.org/servers/tag/clipping"),
            Source("ClipAffiliates — Whop and Vyro alternatives", "https://www.clipaffiliates.com/blog/whop-vyro-clipping-alternatives-2026"),
            Source("Posthype — Clipping and FTC disclosure", "https://www.posthype.news/article/clipping-ftc-disclosure"),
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
              "Highlightz or anywhere else, adding the link. Joining is free, on any plan, "
              "the Free plan included. When it ends, the whole pool goes to the winners."),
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
            ("Audience needed", "None. Joining is free on any plan, the Free plan included."),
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
    """The two guides that are about finding paid campaigns, with ours in
    them. The rest are unchanged."""
    from dataclasses import replace
    link = "[Highlightz Campaigns](/blog/" + CAMPAIGNS_SLUG + ")"
    if a.slug == "find-streamer-campaigns":
        # Ours first (owner, 2026-10-25: "make highlightz listed first"); the
        # other four keep their order, renumbered 2 to 5.
        def renumber(b: tuple) -> tuple:
            if b[0] != "h":
                return b
            num, dot, rest = b[1].partition(". ")
            return ("h", str(int(num) + 1) + dot + rest) if dot and num.isdigit() else b
        ours = (("h", "1. Highlightz Campaigns"),
                ("p", "Highlightz runs its own campaigns: a prize pool, put up by a streamer "
                      "or by Highlightz itself, that the best clips of the streamer's streams "
                      "win, ranked on a live leaderboard. Joining is free on any plan. "
                      "Entries are posted from " + _entry_posting() + ". "
                      + link + " has how they work."))
        return replace(a, lead=a.lead.replace("Four places to look", "Five places to look"),
                       description=a.description.replace(
                           "marketplaces, streamers' own clipping programs",
                           "Highlightz Campaigns, marketplaces, streamers' own clipping programs"),
                       blocks=ours + tuple(renumber(b) for b in a.blocks))
    if a.slug == "clipping-platforms":
        # Ours sits above the six (owner, 2026-12-08), and the intro says why
        # it has no fit rating.
        return replace(a, blocks=tuple(("p", platforms_intro()) if blk == ("p", PLATFORMS_INTRO) else blk
                                       for blk in a.blocks))
    if a.slug == "how-clippers-make-money":
        # First in "Where to get paid" (owner, 2026-12-08: "mention ours as a
        # place to earn at").
        at = next(i for i, b in enumerate(a.blocks)
                  if b[0] == "list" and b[1][0].startswith("[Reach]"))
        item = (link + ": prize pools for clips of a streamer's streams, put up by the "
                "streamer or by Highlightz itself, ranked on a live leaderboard. Some "
                "campaigns pay prizes instead of a rate per view, and these work that "
                "way. Joining is free on any plan.")
        places = ("list", (item,) + a.blocks[at][1])
        return replace(a, blocks=a.blocks[:at] + (places,) + a.blocks[at + 1:])
    return a


def articles() -> tuple:
    """The articles as published right now: ours first while campaigns are
    open, and the two campaign guides mentioning it."""
    camp = campaigns_article()
    if camp is None:
        return ARTICLES
    return (camp,) + tuple(_with_campaigns(a) for a in ARTICLES)


INDEX_TITLE = "Making money clipping"
INDEX_LEAD = ("Plain guides to getting paid for clips: the platforms, what they "
              "pay, what they require, and where Highlightz helps. Every figure "
              "is dated and linked to its source.")
INDEX_DESC = ("Guides to making money clipping streams: clipping marketplaces "
              "and their requirements, TikTok Creator Rewards, YouTube Shorts, "
              "and where to find streamer campaigns.")


# What each guide is about, in the words people search with. Goes into the
# guide's structured data ("keywords"); never shown, never stuffed into copy.
KEYWORDS = {
    "how-clippers-make-money": (
        "make money clipping, clipping tips, how to clip streams, clipping platforms, "
        "Reach clipping, Content Rewards, Highlightz Campaigns, TikTok algorithm, "
        "YouTube Shorts algorithm, Instagram Reels algorithm, best time to post, "
        "how often to post, hook, blurred background, captions, CapCut, DaVinci Resolve"),
    "clipping-platforms": (
        "clipping platforms, Reach clipping, Content Rewards, Whop Content Rewards, Vyro, "
        "Vues, Ssemble Clip Rewards, Clipify, Highlightz Campaigns, get paid to clip"),
    "tiktok-creator-rewards": (
        "TikTok Creator Rewards, TikTok monetization, original content, clippers"),
    "youtube-for-clippers": (
        "YouTube Shorts monetization, YouTube Partner Program, reused content, Content ID, clip channel"),
    "find-streamer-campaigns": (
        "streamer clipping campaigns, clipping programs, clipping Discord, get paid to clip streamers"),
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


def all_paths() -> tuple:
    """Every blog URL that can exist, switched on or not: the auth allowlist
    is built once at startup, so it lists the campaigns article always and its
    route answers 404 while campaigns are off (as /promote does)."""
    return ("/blog",) + tuple("/blog/" + a.slug for a in ARTICLES) + ("/blog/" + CAMPAIGNS_SLUG,)
