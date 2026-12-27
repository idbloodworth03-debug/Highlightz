"""Every word of the Clipping School (/learn), in one place.

WHY IT EXISTS. Owner, 2026-12-18: "lets try to make our brand around the
clipping software that actually teaches people how to make money clipping
because I dont see a lot of people doing that", then "yes build it". The
course is free and open to everyone, signed in or not: it is the reason to
remember the name, and every lesson ends on the step that does it in
Highlightz.

THE RULES (tests/test_learn.py holds them):

  1. NO INCOME PROMISES. The course says what routes pay per 1,000 views,
     with the source and the date, and never what a reader will earn. A
     figure a reader acts on and loses money over is the opposite of the
     brand. No "earn $X", no "quit your job", no screenshots of payouts.
  2. EVERY FIGURE IS SOURCED, from the same checked sources the blog cites
     (blog_content), so the course and the blog can never quote two
     different numbers for the same thing. A lesson lists its sources and the
     page renders them.
  3. NOTHING UNRELEASED IS PITCHED AS AVAILABLE. The Editor and the
     Scheduler are described only once they are out (blog_content._shipped,
     the switch /compare uses), Highlightz Campaigns only while clippers can
     see them (blog_content._campaigns_on), and the VOD clips only while clip
     fetching is on.
  4. HOW HIGHLIGHT CLIPS ARE FOUND NEVER APPEARS. What they are worth, never
     where they come from.
  5. NOT AI. The scoring is a transparent formula. The course never calls it
     anything else.

THE SCHOOL HOLDS ALL THE ADVICE (owner, 2026-12-21: "get rid of the clipping
advice on the blog page and only talk about tools on there. put all clipping
advice in the school"). The blog's money guide, its TikTok and YouTube guides
and its guide to finding streamer campaigns were folded in here, every fact
and source kept: lesson 2 (the marketplaces, programs, Discord servers and
how they pay), lesson 5 (what to edit with, step by step), lesson 6 (how each
app ranks a clip, posting times per app, how often), and lesson 9 (TikTok's
and YouTube's own pay rules). Their old addresses redirect to the lesson
(blog_content.MOVED).

A lesson's blocks use the blog's grammar (blog_content: "p", "h", "list",
"req", "chart", "shot", "note", "shipped"), rendered by blog_html._block, plus
one of its own:

    ("campaigns", block_if_open, block_if_not)

which says Highlightz Campaigns only while clippers can see them, exactly as
"shipped" does for the editor.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.dashboard import blog_content as B
from src.dashboard.blog_content import Source

CHECKED_ON = "18 December 2026"
PUBLISHED = "2026-12-18"          # ISO, for the structured data

COURSE_NAME = "Clipping School"
COURSE_TITLE = "Clipping School: a free course on making money clipping streams"
COURSE_SEO_TITLE = "Clipping School: Free Course on Making Money Clipping"
COURSE_LEAD = ("A free course on getting paid to clip streams: where the money is, "
               "how to pick campaigns and streamers, and how to make clips people "
               "watch. Thirteen short lessons, every figure dated and linked to its source.")
COURSE_DESC = ("A free course on making money clipping Twitch and Kick streams: how "
               "clippers get paid, setting up accounts, campaigns and streamers, editing, "
               "posting, reading your numbers, getting paid, copyright, running a clip "
               "channel, and the apps' own pay rules.")
# The brand line (owner, 2026-12-18): the course and the tool, together.
BRAND_LINE = ("Everyone else sells you a course or a tool. Highlightz is both, "
              "and the course is free.")


@dataclass(frozen=True)
class Lesson:
    slug:        str
    title:       str               # the headline
    description: str               # the meta description and the index row
    lead:        str               # the one-paragraph promise of the lesson
    blocks:      tuple             # blog grammar, plus ("campaigns", on, off)
    remember:    tuple             # three short points, the lesson in a glance
    do:          tuple             # (what to do, button label, href)
    sources:     tuple             # (Source, ...)
    seo_title:   str = ""          # the <title> when `title` is too long
    # Said instead of `do` while Highlightz Campaigns are open, for lessons
    # whose best next step is a campaign.
    do_campaigns: tuple = ()


def _limit(plan: str) -> int:
    return B._limit(plan)


def _vod_clips() -> bool:
    from config.settings import settings
    return bool(settings.clip_fetch_enabled)


# The places to find work.
_WHERE = (
    "Marketplaces. [Reach](https://reachclipping.com/) runs mostly streamer "
    "campaigns, many of them prize pools. [Content Rewards](https://contentrewards.com/) "
    "has the most campaigns, from streamers, creators and brands. Clipify is built "
    "around streamers; Vyro, Vues and Ssemble lean towards creators and brands. "
    "[The platform guide](/blog/clipping-platforms) has every requirement they publish.",
    "Streamers' own clipping programs. Bigger streamers run them from their "
    "Discord: look for a clipping program or clip team link in their Discord, X or "
    "stream panels.",
    "Clipping Discord servers, which post streamer jobs: Clip Money, Clipster and "
    "/clipping among them, and DISBOARD's clipping tag lists more.",
    "A streamer, asked directly. Offer a mid-size streamer, a few hundred to a few "
    "thousand viewers, to run their official clips account.",
)


LESSONS = (
    # ── 1 ──────────────────────────────────────────────────────────────────
    Lesson(
        slug="how-clippers-get-paid",
        title="How clippers get paid",
        description=("The four ways clippers get paid in 2026, what 1,000 views is worth "
                     "on each, and which one asks the least of a brand-new account."),
        lead=("Clipping pays for views, not for clips. Who pays, and how much per "
              "thousand views, depends on which of four routes you take."),
        blocks=(
            ("h", "The four routes"),
            ("req", (
                ("Per-view campaigns",
                 "A streamer, creator or brand pays per 1,000 verified views of clips "
                 "you post on your own accounts, or splits a prize pool between the "
                 "best clips. Typical rates run $0.50 to $4 per 1,000. No follower "
                 "count is needed."),
                ("A streamer's clip channel",
                 "A streamer pays you a flat fee or a share of the channel's revenue "
                 "to run their official clips account. You need a streamer who says "
                 "yes, and their schedule becomes yours."),
                ("TikTok Creator Rewards",
                 "$0.40 to $1.00 per 1,000 qualified views, but only for original "
                 "videos longer than a minute, on accounts with 10,000 followers and "
                 "100,000 views in the last 30 days."),
                ("YouTube",
                 "Shorts pay a few cents per 1,000 views for gaming; long videos pay "
                 "$2 to $6. Both need the Partner Program, and reused content has to "
                 "add real value."),
            )),
            ("p", "TikTok's and YouTube's rules in full, and what counts as original, are "
                  "in [When TikTok and YouTube pay you](/learn/paid-by-the-apps)."),
            ("h", "What 1,000 views is worth"),
            ("chart",),
            ("p", "The same thousand views can pay a few cents or a few dollars, "
                  "depending on where the money comes from. Campaigns pay the most "
                  "per view and ask the least of a new account, which is why most "
                  "clippers start there."),
            ("h", "What nobody can promise you"),
            ("p", "Nobody can tell you what your clips will pay, and anyone who does is "
                  "selling something. Clips get rejected, campaign budgets run out, "
                  "and most clips get few views. What you can control is how many "
                  "good clips you post, how fast, and how well they are made. That is "
                  "what the rest of this course is about."),
            ("note", "Rates were checked on " + B.CHECKED_ON + " and are linked below. "
                     "This is general information, not financial advice."),
        ),
        remember=(
            "You are paid per 1,000 views, not per clip.",
            "Per-view campaigns ask the least of a new account: no followers needed.",
            "TikTok and YouTube pay you directly only once you have a big audience and original work.",
        ),
        do=(("Make an account. You need it for every lesson after this one.", "Sign in", "/login")
            if B._closed() else
            ("Start a free account. You need it for every lesson after this one.",
             "Start free", "/login")),
        sources=B.PAY_SOURCES + (
            Source("TikTok — Creator Rewards Program", "https://www.tiktok.com/creator-academy/article/creator-rewards-program"),
            Source("TikTok — Creator Rewards eligibility", "https://www.tiktok.com/creator-academy/article/eligibility"),
            Source("YouTube Help — Channel monetization policies", "https://support.google.com/youtube/answer/1311392?hl=en"),
            Source("YouTube Help — Shorts monetization policies", "https://support.google.com/youtube/answer/12504220?hl=en"),
        ),
    ),


    # ── 2 ──────────────────────────────────────────────────────────────────
    # The gaps found 2026-12-21 (owner: "make sure the blog and school are
    # covering everything important"): accounts, numbers, copyright, clip
    # channels, and the glossary on the course page.
    Lesson(
        slug="set-up-your-accounts",
        title="Set up your clip accounts",
        description=("How to set up the accounts you post clips from: one lane per account, "
                     "a name that says what it is, the account type that shows your numbers, "
                     "linking them to campaigns, and keeping them safe."),
        lead=("Every view you are paid for lands on an account you own. Set those up "
              "properly once, and every campaign after that is easier to join and to "
              "get paid from."),
        blocks=(
            ("h", "One lane per account"),
            ("list", (
                "Pick a lane for each account: one streamer, one game or one kind of "
                "moment. The apps show a clip to people who liked the last one, so an "
                "account that is about one thing finds its audience faster.",
                "Say what it is. The name and the bio tell a stranger whose clips these "
                "are, for example the streamer's name and the word clips.",
                "Never pass yourself off as the streamer. A clip account that looks like "
                "the person in it breaks every app's rules on impersonation, and gets "
                "removed rather than paid.",
            )),
            ("h", "Use the account type that shows your numbers"),
            ("p", "You cannot fix what you cannot see. TikTok shows its analytics on Creator "
                  "and Business accounts, and switching is free in Settings. YouTube shows "
                  "every Short's numbers in YouTube Studio, including how many people "
                  "watched it rather than swiping away. [Read your numbers](/learn/read-your-numbers) is about reading them."),
            ("h", "Link them to the campaigns"),
            ("p", "Most marketplaces read your views straight from the app, so they ask you "
                  "to link the accounts you post from, and some ask you to prove you own "
                  "them first. Link the exact accounts you post on, before you post: a "
                  "clip on an account the campaign does not know about is usually not counted."),
            ("h", "Keep them safe"),
            ("list", (
                "Turn on two-step verification on every account. A clip account with "
                "followers is worth stealing.",
                "Never give your password to a campaign or a tool. Marketplaces and "
                "schedulers connect through the app's own sign-in.",
                "Never buy followers or views. Bought views are flagged, and flagged "
                "clips are paid nothing.",
            )),
        ),
        remember=(
            "One lane per account, and a name that says whose clips they are.",
            "Use the account type that shows your numbers.",
            "Link the accounts you post from to the campaign before you post.",
        ),
        do=(("Make an account and pick a plan, so the moments for your new clip accounts "
             "start arriving.", "Start clipping", "/login")
            if B._closed() else
            ("Start a free account, so the moments for your new clip accounts start arriving.",
             "Start free", "/login")),
        sources=(
            Source("YouTube Help — Impersonation policy", "https://support.google.com/youtube/answer/2801947"),
            Source("TikTok Creator Academy — Analytics", "https://www.tiktok.com/creator-academy/en/article/tool-analytics-intro"),
            Source("Buffer — TikTok analytics for creators", "https://buffer.com/library/tiktok-analytics/"),
            Source("YouTube Help — Shorts analytics: viewed vs swiped away", "https://support.google.com/youtube/answer/12942217"),
            Source("Content Rewards — Creator Terms", "https://contentrewards.com/terms"),
        ),
    ),

    # ── 3 ──────────────────────────────────────────────────────────────────
    Lesson(
        slug="pick-a-campaign",
        title="Pick a campaign worth your time",
        description=("Where clipping campaigns are, the questions to answer in a brief "
                     "before you clip, the red flags, and why paid clips must be disclosed."),
        lead=("A campaign is your permission to clip and your paycheck. Ten minutes "
              "reading the brief saves a week of clips that never get paid."),
        blocks=(
            ("h", "Where campaigns are"),
            ("list", _WHERE),
            ("h", "The marketplaces, one line each"),
            ("p", "Most pay per 1,000 views of clips you post on your own accounts; some "
                  "split a prize pool between the best clips."),
            ("list", (
                "[Reach](https://reachclipping.com/): streamer and creator campaigns, many "
                "of them prize pools. Keeps 10% of each payout.",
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
            ("h", "How streamers' own programs pay"),
            ("p", "Join the streamer's Discord, clip from their streams or VODs, and submit "
                  "against the rate card they publish. Three kinds are common:"),
            ("req", (
                ("Per view", "Typically $0.50 to $2 per 1,000, often with a 100,000-view "
                             "minimum before payout"),
                ("Per clip", "A flat fee for each accepted, posted clip"),
                ("Bounty pool", "A fixed prize split among the best clips of a stream or week"),
            )),
            ("campaigns",
             ("p", "Highlightz runs campaigns too, with prize pools put up by a streamer "
                   "or by Highlightz itself. Joining is free on any plan. "
                   "[How they work](/blog/" + B.CAMPAIGNS_SLUG + ")."),
             None),
            ("h", "Read the brief first"),
            ("p", "Every campaign sets its own rules. Before you clip, find the answer "
                  "to each of these in the brief:"),
            ("req", (
                ("The rate", "How much per 1,000 views, or how big the pool is and how it is split."),
                ("The minimum", "How many views a clip, or all your clips together, need "
                                "before you are paid anything. Streamer programs often ask "
                                "100,000; the prize pools we checked asked 400,000 to 2,000,000."),
                ("Where views count", "Which apps, and often which countries: some count "
                                      "only viewers in the US, Canada, the UK, Australia or New Zealand."),
                ("The footage", "Which streams you may clip, and what must be in or "
                                "out of the clip."),
                ("The tags", "The hashtags, mentions or sound the campaign requires."),
                ("The fee", "What the marketplace keeps. Reach keeps 10% of each payout."),
                ("The money left", "Whether the budget is nearly spent. A drained budget "
                                   "pays nothing for views that come after."),
            )),
            ("h", "Red flags"),
            ("list", (
                "You are asked to pay to join. Every marketplace named here is free for clippers.",
                "A fixed income is promised. Campaigns pay for views, and nobody controls views.",
                "There are no written rules. If it is not in the brief, it will not be in the payout.",
                "Gambling and crypto campaigns. They pay the most and carry the most risk: "
                "Kick gambling campaigns advertise $10 or more per 1,000 views to promote "
                "casino sponsors, TikTok and YouTube restrict gambling promotion, and many "
                "places regulate it.",
            )),
            ("h", "Paid clips are ads"),
            ("p", "US FTC guidance treats a clip you are paid per view for as an "
                  "endorsement, which has to be disclosed clearly and on the video "
                  "itself. TikTok requires its commercial-content setting on posts that "
                  "promote a brand. Disclose every paid clip, every time."),
        ),
        remember=(
            "The minimum views decide whether you get paid at all. Read it first.",
            "Only clip footage the campaign gives you, or a channel whose program you joined.",
            "Disclose every paid clip, on the video.",
        ),
        do=("Compare the six biggest marketplaces, requirement by requirement.",
            "Compare the platforms", "/blog/clipping-platforms"),
        do_campaigns=("Browse the campaigns running on Highlightz. Joining is free on any plan.",
                      "Browse campaigns", "/login?next=campaigns"),
        sources=(
            Source("Reach Clipping", "https://reachclipping.com/"),
            Source("Content Rewards — Creator Terms", "https://contentrewards.com/terms"),
            Source("Posthype — Clipping and FTC disclosure", "https://www.posthype.news/article/clipping-ftc-disclosure"),
            Source("Lumina — Is clipping legal?", "https://luminaclippers.com/blog/is-clipping-legal"),
            Source("OpenClip — Get paid to clip streamers", "https://openclip.app/guides/get-paid-to-clip-streamers"),
            Source("FindClout — Streamer clipping in 2026", "https://findclout.com/blog/streamer-clipping-guide"),
            Source("DISBOARD — Servers tagged clipping", "https://disboard.org/servers/tag/clipping"),
            Source("Cut.Pro — Clipping campaign platforms compared", "https://cut.pro/en/blog/clipping-campaign-platforms-comparison-2026"),
            Source("Content Rewards — Clipping data, November 2026", "https://contentrewards.com/articles/clipping-data"),
            Source("Clipping Atlas — The best clipping platforms in 2026", "https://clippingatlas.com/blog/best-clipping-platforms"),
            Source("Ssemble — Best clipping platforms 2026", "https://www.ssemble.com/blog/best-clipping-platforms-2026"),
            Source("Sx Bot Docs — Get paid to clip on Discord", "https://docs.sxbot.io/clipify/get-paid-to-clip-on-discord"),
            Source("ClipSpeed — How to make money clipping streamers", "https://www.clipspeed.ai/blog/make-money-clipping-streamers.html"),
            Source("ClipAffiliates — Whop and Vyro alternatives", "https://www.clipaffiliates.com/blog/whop-vyro-clipping-alternatives-2026"),
        ),
    ),

    # ── 3 ──────────────────────────────────────────────────────────────────
    Lesson(
        slug="choose-your-streamers",
        title="Choose the streamers you clip",
        description=("How to choose which streamers to clip: campaigns first, then "
                     "streams full of moments, a schedule you can keep up with, and "
                     "music that will not get your clips claimed."),
        lead=("The streamer decides how many moments you get to work with. Pick "
              "two or three you can follow closely, not ten you cannot."),
        blocks=(
            ("h", "Start where the money is"),
            ("p", "If you clip for campaigns, the campaign picks the streamer. Clip the "
                  "channels with a campaign or a clipping program running, and keep "
                  "the brief open while you watch."),
            ("h", "What makes a good channel to clip"),
            ("list", (
                "Things happen on it. Big reactions, a chat that explodes, wins and "
                "fails, lines people quote. A calm stream can be a great stream and "
                "still give you nothing to clip.",
                "A schedule you can be around for. The first good clip usually gets "
                "the views, so a streamer who is live while you sleep is a streamer "
                "you lose.",
                "Room for you. A mid-size streamer, a few hundred to a few thousand "
                "viewers, has fewer clippers fighting over each moment than the biggest names.",
                "Little copyrighted music. Streamers who play music are the usual "
                "source of Content ID claims, which can send a clip's revenue to "
                "the label or keep it from playing.",
            )),
            ("h", "Respect a streamer who says no"),
            ("p", "Some streamers do not want to be clipped. Highlightz keeps a list of "
                  "channels that have [opted out](/opt-out) and will not watch them. "
                  "Clip people who want the reach, and you never have to worry about "
                  "the ones who do not."),
            ("h", "In Highlightz"),
            ("p", "Open Live Streams, search for the streamer on Twitch or Kick, pick "
                  "the preset closest to what they stream (FPS, MOBA, Just Chatting and "
                  "so on) and press Monitor stream. Highlightz watches the channel while "
                  "it is live: " + str(_limit("free")) + " channel on " + B._entry_label() + ", "
                  + str(_limit("pro")) + " on Pro, " + str(_limit("studio")) + " on Studio."),
            ("shot", "live"),
        ),
        remember=(
            "Clip channels with a campaign running first.",
            "Two or three streamers you can keep up with beat ten you cannot.",
            "Streams with lots of music bring copyright claims.",
        ),
        do=("Add the first streamer you want to clip. Highlightz watches the channel while it is live.",
            "Add a channel", "/login?next=streams"),
        sources=(
            Source("FindClout — Streamer clipping in 2026", "https://findclout.com/blog/streamer-clipping-guide"),
            Source("ClipSpeed — How to make money clipping streamers", "https://www.clipspeed.ai/blog/make-money-clipping-streamers.html"),
            Source("OpenClip — Get paid to clip streamers", "https://openclip.app/guides/get-paid-to-clip-streamers"),
            Source("YouTube Help — Shorts monetization policies", "https://support.google.com/youtube/answer/12504220?hl=en"),
        ),
    ),

    # ── 4 ──────────────────────────────────────────────────────────────────
    Lesson(
        slug="catch-the-moment",
        title="Catch the moment while it is live",
        description=("Why the first clip of a moment gets the views, what makes a moment "
                     "worth clipping, and how much build-up to keep so a stranger gets it."),
        lead=("A clip posted while the stream is still live rides everyone looking for "
              "what just happened. The same clip a day later competes with twenty others."),
        blocks=(
            ("h", "Speed is the job"),
            ("p", "In a per-view campaign the first good post of a moment usually takes "
                  "the views, and budgets run out. Post the big moments while the stream "
                  "is live or the same evening. Everything else can wait for a good time "
                  "to post."),
            ("h", "What a moment is"),
            ("list", (
                "A reaction: the scream, the laugh, the silence after something goes wrong.",
                "A play: the clutch, the comeback, the fail nobody saw coming.",
                "A line: something said that people will quote.",
                "A reveal: a result, an announcement, a guest walking in.",
            )),
            ("h", "Keep the build-up"),
            ("p", "Someone who has never watched the streamer has to understand the clip "
                  "on their own. Five seconds of a scream means nothing; the twenty "
                  "seconds before it are what make the scream land. Most good clips are "
                  "30 seconds to a minute: the set-up, the moment, and the reaction."),
            ("h", "In Highlightz"),
            ("p", "While a channel is live, Highlightz scores it against its own normal "
                  "with a transparent formula, and clips the moments that stand out. "
                  "They land in Clip Review during the stream. Some arrive marked "
                  "Highlight, in purple: usually the higher-quality ones, so watch those "
                  "first. Approve the keepers and reject the rest; each choice tunes "
                  "that channel to your taste."),
            ("shot", "review"),
            ("p", "Missed a stream? The VOD Scanner runs the same scoring over a stream "
                  "that has finished, on Twitch or Kick. It is on Pro and Studio"
                  # No plan, no scan (owner, 2026-12-27): the free scan
                  # belonged to the Free plan.
                  + (", and " + B._entry_label() + " gets " + str(B._entry_vod_scans()) + " scans a month."
                     if B._closed() and B._entry_vod_scans() else
                     "." if B._closed() else
                     ", and a free account gets one free scan.")),
        ),
        remember=(
            "Post the big moments while the stream is live, or the same evening.",
            "Keep the build-up: most good clips run 30 seconds to a minute.",
            "Watch Highlight clips first.",
        ),
        do=("Open Clip Review and approve your first clip.",
            "Open Clip Review", "/login?next=review"),
        sources=(
            Source("TikTok Newsroom — How TikTok recommends videos #ForYou", "https://newsroom.tiktok.com/en-us/how-tiktok-recommends-videos-for-you"),
            Source("YouTube Help — Shorts analytics: viewed vs swiped away", "https://support.google.com/youtube/answer/12942217"),
            Source("Posthype — Clipping and FTC disclosure", "https://www.posthype.news/article/clipping-ftc-disclosure"),
        ),
    ),

    # ── 5 ──────────────────────────────────────────────────────────────────
    Lesson(
        slug="edit-for-the-phone",
        title="Edit for the phone",
        description=("Turn a stream clip into a short people finish: a hook in the first "
                     "second, a blurred background that fills the phone, captions for "
                     "the sound off, and an edit that makes it yours."),
        lead=("Streams are wide, phones are tall, and people decide in a second whether "
              "to keep watching. Four edits fix all three."),
        blocks=(
            ("h", "1. Open on a hook"),
            ("p", "TikTok and Instagram rank on watch time, and YouTube Studio shows how "
                  "many people watched a Short rather than swiping it away. Put the best "
                  "five to ten seconds first, then play the clip from its start, so the "
                  "moment lands twice."),
            ("shipped",
             ("p", "In the Clip Editor: play the clip and press Hook here (or the H key) "
                   "when the moment happens. A pink box marks five to ten seconds on the "
                   "timeline; drag it to move it, drag its right edge to change the "
                   "length, and Play hook shows the finished video: the hook, then the "
                   "clip, with a quick zoom and a whoosh between them."),
             None),
            ("shipped", ("shot", "hook"), None),
            ("p", "In any other editor it is the same by hand: copy the best five to ten "
                  "seconds to the start, add a quick cut or a whoosh, then the clip from "
                  "the beginning. A bold line of text over the first seconds works too."),
            ("h", "2. Fill the phone"),
            ("p", "Cropping the middle of a stream loses the facecam and often the joke; "
                  "shrinking it leaves black bars. Put the whole stream across the middle "
                  "and a blurred, zoomed copy of it above and below."),
            ("shipped",
             ("p", "In the Clip Editor that is the Blur Bars style, one click. Cam + Game "
                   "puts the facecam on top and the game under it instead, and Full Frame "
                   "crops to the action when nothing at the edges matters."),
             None),
            ("shipped", ("shot", "blur"), None),
            ("p", "In CapCut or DaVinci Resolve: start a 9:16 project, put the clip on "
                  "two tracks, scale the lower one up until it fills the frame and blur "
                  "it, and keep the upper one at full width."),
            ("h", "3. Captions for the sound off"),
            ("p", "In a 2019 Verizon Media and Publicis Media survey, 69% of people said "
                  "they watch video with the sound off in public, and 80% said captions "
                  "make them more likely to finish it. Use big, high-contrast words, a few "
                  "at a time, and keep them above the bottom fifth of the screen and away "
                  "from the right edge, where the app's own buttons sit."),
            ("shipped",
             ("p", "The Clip Editor writes them for you: Add captions listens to the clip, "
                   "then you choose the look, where they sit and the word-by-word highlight."),
             None),
            ("shipped", ("shot", "captions"), None),
            ("h", "4. Make it yours"),
            ("p", "Every app pushes down barely-changed uploads of someone else's video. "
                  "TikTok's rewards are for videos that add new ideas, and YouTube asks "
                  "reused content to add significant commentary or value. Your hook, "
                  "your captions, your title and your take are what make a clip yours. "
                  "Your voice or your face reacting adds the most."),
            ("h", "Before you export"),
            ("list", (
                "1080 × 1920, vertical.",
                "Never another app's watermark on it.",
                "Long enough for the build-up, short enough to finish. YouTube Shorts "
                "can run three minutes; TikTok's rewards need more than one.",
            )),
            ("h", "What to edit with"),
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
            )),
            ("p", "Every editor, caption tool and scheduler, with what each costs, is in "
                  "[the tools guide](/blog/editing-and-posting-tools)."),
        ),
        remember=(
            "The best seconds go first.",
            "Fill the phone with a blurred copy, not black bars.",
            "Captions, because most people are watching on mute.",
        ),
        do=("Open a clip in the Editor and make it vertical with a hook and captions.",
            "Open the Editor", "/login?next=uploads"),
        sources=(
            Source("3Play Media — Verizon Media and Publicis Media on captions (2019)", "https://www.3playmedia.com/blog/verizon-media-and-publicis-media-find-viewers-want-captions/"),
            Source("TikTok Newsroom — How TikTok recommends videos #ForYou", "https://newsroom.tiktok.com/en-us/how-tiktok-recommends-videos-for-you"),
            Source("YouTube Help — Shorts analytics: viewed vs swiped away", "https://support.google.com/youtube/answer/12942217"),
            Source("ZoomSphere — Instagram's ranking signals, from Adam Mosseri", "https://www.zoomsphere.com/blog/instagram-algorithm-2026-what-actually-gets-reach"),
            Source("TikTok — Eligible videos", "https://www.tiktok.com/creator-academy/article/monetization-creativity-program-video-eligible"),
            Source("YouTube Help — Channel monetization policies", "https://support.google.com/youtube/answer/1311392?hl=en"),
            Source("YouTube Help — Three-minute Shorts", "https://support.google.com/youtube/answer/15424877?hl=en"),
            Source("Larry Jordan — Vertical video and captions in DaVinci Resolve 20", "https://larryjordan.com/articles/transform-horizontal-to-vertical-video-and-create-captions-in-davinci-resolve-20/"),
            Source("CapCut Help — Why some features need payment", "https://www.capcut.com/help/features-needs-to-paid"),
            Source("Meta for Creators — Edits, a video creation app", "https://creators.facebook.com/blog/edits-video-creation-app"),
        ),
    ),

    # ── 6 ──────────────────────────────────────────────────────────────────
    Lesson(
        slug="post-it-right",
        title="Post it right",
        description=("The cover, the caption and the hashtags, when to post and how often, "
                     "and the posting mistakes that cost clippers their reach."),
        lead=("A good clip posted badly is a clip nobody finds. The cover, the caption, "
              "the hashtags and the timing tell each app who it is for."),
        blocks=(
            ("h", "The cover, the caption, the hashtags"),
            ("list", (
                "The cover: what people choose from in search, on profiles and on the "
                "Shorts shelf. The peak of the moment or a face mid-reaction, with two or "
                "three words that read at the size of a stamp. Pick it yourself rather "
                "than leaving the first frame. YouTube now lets channels upload their own "
                "Shorts thumbnail, starting with Partner Program channels.",
                "The caption: what the clip is, in the words people search for (the "
                "streamer, the game, what happened), ending on a question that is easy "
                "to answer. Comments tell every app that people care: reply to the first "
                "ones, and pin your own one-line take, or the best comment, to the top.",
                "The hashtags: three to five that describe the clip (the streamer, the "
                "game, the kind of moment), plus every tag the campaign requires. "
                "Instagram allows five a post at most since December 2025, and says "
                "hashtags help people find a post rather than spread it. Giant generic "
                "tags such as #fyp say nothing about who the clip is for.",
                "Trends, carefully. A trending sound or format can lift a clip, but a "
                "song under a stream clip can bring a copyright claim.",
            )),
            ("h", "How each app decides who sees a clip"),
            ("p", "None of the apps publish their formulas, and anyone quoting exact "
                  "weights is guessing. What they say, and what the people who study them "
                  "agree on, is consistent: a new post is shown to a small group first, "
                  "how that group reacts decides whether it goes further, and followers "
                  "matter less than you would think."),
            ("req", (
                ("TikTok",
                 "Ranks on what people do with a video (whether they watch it through, "
                 "rewatch, share, comment and like) and on what it is about: its caption, "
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
                 "watch time, likes per reach and sends per reach, with sends (people "
                 "sharing a Reel by message) mattering most for reaching people who do "
                 "not follow you. Instagram also favours originals: since 2022 it "
                 "recommends fewer reposts and aggregator accounts."),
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
            ("p", "For clips, the moment matters more than the clock. Post the big moments "
                  "fast, then use your own analytics, which show when your followers are "
                  "on the app, to place everything else."),
            ("h", "How often"),
            ("list", (
                "At least three to five posts a week on each app, per account. Buffer "
                "found TikTok accounts posting two to five times a week got about 17% "
                "more views per post than once a week, and Instagram accounts posting "
                "three to five times a week about 12% more reach.",
                "More is fine while each clip is good. Metricool's study of nearly "
                "800,000 Shorts found each one did best at two to four a week, but a "
                "channel's total views kept rising with more. Campaign clippers usually "
                "post every day.",
                "A few hours apart, so each clip gets its first test audience to itself.",
                "On a steady schedule. A clip a day does more than seven on Monday.",
            )),
            ("h", "Mistakes that cost reach"),
            ("list", (
                "The same clip twice on one account, or the identical file on several "
                "accounts on the same app. Post it once to each app, with that app's caption.",
                "Another app's watermark on the video.",
                "A song laid under a stream clip. It can bring a copyright claim, and on "
                "YouTube every music track lowers a Short's share of the ad pool.",
                "A paid clip without its disclosure.",
            )),
            ("shipped",
             ("p", "In Highlightz, the Scheduler posts an edited clip to the accounts you "
                   "connect, at the time you choose."),
             None),
        ),
        remember=(
            "Three to five hashtags that describe the clip, plus the campaign's.",
            "Post big moments fast; three to five times a week per app at least.",
            "Never the same file twice on one app.",
        ),
        do=("Connect an account in the Scheduler and plan your next clip.",
            "Open the Scheduler", "/login?next=schedule"),
        sources=(
            Source("Social Media Today — Instagram limits hashtags to five", "https://www.socialmediatoday.com/news/instagram-implements-new-limits-on-hashtag-use/808309/"),
            Source("Social Media Today — YouTube enables custom Shorts thumbnails", "https://www.socialmediatoday.com/news/youtube-enables-custom-shorts-thumbnails/"),
            Source("Buffer — Best time to post on social media", "https://buffer.com/resources/best-time-to-post-social-media/"),
            Source("Sprout Social — Best times to post on social media", "https://sproutsocial.com/insights/best-times-to-post-on-social-media/"),
            Source("Metricool — Best time to post on social networks", "https://metricool.com/best-time-to-post-social-networks/"),
            Source("PostEverywhere — How often to post, by platform", "https://posteverywhere.ai/blog/how-often-to-post-on-social-media"),
            Source("Creatipi — How the Shorts Creator Pool works", "https://www.creatipi.com/blog/youtube-shorts-revenue-sharing-explained/"),
            Source("Posthype — Clipping and FTC disclosure", "https://www.posthype.news/article/clipping-ftc-disclosure"),
            Source("TikTok Newsroom — How TikTok recommends videos #ForYou", "https://newsroom.tiktok.com/en-us/how-tiktok-recommends-videos-for-you"),
            Source("YouTube Help — Shorts analytics: viewed vs swiped away", "https://support.google.com/youtube/answer/12942217"),
            Source("ZoomSphere — Instagram's ranking signals, from Adam Mosseri", "https://www.zoomsphere.com/blog/instagram-algorithm-2026-what-actually-gets-reach"),
            Source("TechCrunch — Instagram's ranking favours original content (2022)", "https://techcrunch.com/2022/04/20/instagram-ranking-system-recommend-original-content/"),
            Source("Dailies Studio — How often to post Shorts", "https://www.dailies-studio.com/en/insights/how-often-to-post-shorts/"),
        ),
    ),


    # ── 8 ──────────────────────────────────────────────────────────────────
    Lesson(
        slug="read-your-numbers",
        title="Read your numbers and fix your clips",
        description=("Which numbers tell you why a clip worked or did not: swipe-aways, "
                     "average watch time, completion and shares, what each one tells you "
                     "to change, and how to test one change at a time."),
        lead=("Every app tells you where people stopped watching. Reading that is how "
              "your tenth clip becomes better than your first, instead of the same."),
        blocks=(
            ("h", "The numbers that matter"),
            ("req", (
                ("Swiped away",
                 "YouTube Studio shows every Short as viewed versus swiped away. Swipes in "
                 "the first second mean the opening did not stop the scroll."),
                ("Average watch time",
                 "How long people stayed, on average. TikTok shows it for every video, next "
                 "to how many watched the whole thing."),
                ("The retention chart",
                 "The line of how many people were still watching, second by second. "
                 "The steep drops are the seconds to fix."),
                ("Shares and sends",
                 "On Instagram, sends per reach is one of the three signals its head names "
                 "above the rest for reaching people who do not follow you."),
            )),
            ("h", "What each one tells you to change"),
            ("list", (
                "Most people leave in the first second: the hook. Put the moment first.",
                "A steep drop in the middle: too much build-up. Cut it shorter.",
                "People watch to the end but nobody shares: the caption. Say what happened "
                "and ask something easy to answer.",
                "Good numbers, few views: the timing or the account's lane. Post the next "
                "one sooner after the stream, on the account it fits.",
            )),
            ("h", "Change one thing at a time"),
            ("p", "If you change the hook, the length and the caption at once, you will never "
                  "know which one worked. Post similar moments with one difference, then "
                  "compare them. Give each a day or two: TikTok's numbers can take 24 to 48 "
                  "hours to fill in."),
            ("h", "Keep the log"),
            ("p", "The log from [Submit, track and get paid](/learn/submit-and-get-paid) is where this adds up. After a few weeks it shows "
                  "which streamers, which apps and which kind of moment do best for you, "
                  "and that is what to make more of."),
        ),
        remember=(
            "Swipes in the first second: fix the hook.",
            "A drop in the middle: cut the build-up shorter.",
            "Change one thing at a time, and wait a day or two to judge it.",
        ),
        do=("Open your Clip Library and post your next clip with one change you want to test.",
            "Open the Library", "/login?next=library"),
        sources=(
            Source("YouTube Help — Shorts analytics: viewed vs swiped away", "https://support.google.com/youtube/answer/12942217"),
            Source("TikTok Creator Academy — Analytics", "https://www.tiktok.com/creator-academy/en/article/tool-analytics-intro"),
            Source("Buffer — TikTok analytics for creators", "https://buffer.com/library/tiktok-analytics/"),
            Source("Metricool Help — TikTok metrics", "https://help.metricool.com/tiktok-metrics-fe7io"),
            Source("ZoomSphere — Instagram's ranking signals, from Adam Mosseri", "https://www.zoomsphere.com/blog/instagram-algorithm-2026-what-actually-gets-reach"),
        ),
    ),

    # ── 9 ──────────────────────────────────────────────────────────────────
    Lesson(
        slug="submit-and-get-paid",
        title="Submit, track and get paid",
        description=("How campaign clips are submitted and counted, why to keep a log of "
                     "every clip, and the reasons clips go unpaid."),
        lead=("Views only become money once the clip is submitted, approved and counted. "
              "Keep a record of every one, because some will go wrong."),
        blocks=(
            ("h", "How a clip gets counted"),
            ("p", "On most marketplaces you post the clip on your own account, then "
                  "submit its link in the campaign. The marketplace reads the views from "
                  "the app, checks them for bots, and counts them until the campaign ends "
                  "or the budget runs out. Some ask you to link the accounts you post "
                  "from first."),
            ("campaigns",
             ("p", "Highlightz Campaigns work the same way: a clip you post for one, from "
                   "Highlightz or anywhere else, is an entry once you add its link, ranked "
                   "on a live leaderboard."),
             None),
            ("h", "Keep a log"),
            ("p", "A spreadsheet is enough. One row per clip:"),
            ("list", (
                "the campaign, the app and the link;",
                "the day you posted and the day you submitted;",
                "the views after a day and after a week;",
                "approved or rejected, and why;",
                "what it paid, and when.",
            )),
            ("p", "After a few weeks the log tells you which streamers, which apps and "
                  "which kind of moment actually pay, which is worth more than any tip."),
            ("h", "Why clips go unpaid"),
            ("list", (
                "Rejected after the views came in, for breaking the brief.",
                "The budget ran out before the views were counted.",
                "Views from outside the countries the campaign counts.",
                "Flagged for bot views. Never buy views or engagement.",
                "Under the minimum views for a payout.",
            )),
            ("p", "Rejections and drained budgets happen on every platform. Spread your "
                  "work across two or three, so one bad week is not your whole month."),
            ("h", "When the money arrives"),
            ("p", "Check the minimum payout and the fee before you start, and keep a "
                  "record of every payment. Earnings from clipping are income, and how "
                  "you report it depends on where you live."),
        ),
        remember=(
            "A clip only counts once its link is submitted.",
            "Log every clip: campaign, link, views, status, pay.",
            "Never buy views. Flagged clips are paid nothing.",
        ),
        do=("Download an approved clip from the Clip Library and post it for a campaign.",
            "Open the Library", "/login?next=library"),
        do_campaigns=("Pick a campaign on Highlightz and enter your first clip by its link.",
                      "Browse campaigns", "/login?next=campaigns"),
        sources=(
            Source("Reach Clipping", "https://reachclipping.com/"),
            Source("Content Rewards — Creator Terms", "https://contentrewards.com/terms"),
            Source("Content Rewards — Clipping data, November 2026", "https://contentrewards.com/articles/clipping-data"),
            Source("Clipping Atlas — The best clipping platforms in 2026", "https://clippingatlas.com/blog/best-clipping-platforms"),
            Source("Cut.Pro — Clipping campaign platforms compared", "https://cut.pro/en/blog/clipping-campaign-platforms-comparison-2026"),
        ),
    ),

    # ── 8 ──────────────────────────────────────────────────────────────────
    Lesson(
        slug="grow-without-getting-banned",
        title="Grow without getting banned",
        description=("How to post more clips on more accounts without losing them: the "
                     "originality rules on TikTok, YouTube and Instagram, copyright, and "
                     "the steadiest clipping income there is."),
        seo_title="Grow a Clipping Account Without Getting Banned",
        lead=("Once clips are paying, the temptation is to post more of the same, "
              "everywhere. Each app has rules that punish exactly that."),
        blocks=(
            ("h", "The originality rules"),
            ("req", (
                ("TikTok",
                 "Videos reproduced from others with only slight changes are not "
                 "eligible for rewards. Five or more ineligible videos in 30 days can "
                 "disqualify the whole account."),
                ("YouTube",
                 "Reused content must add significant commentary or value. A violation "
                 "switches off money for the whole channel, with a 30-day wait to reapply."),
                ("Instagram",
                 "Recommends fewer reposts from aggregator accounts, and shows the "
                 "original when it finds two copies."),
            )),
            ("h", "Copyright"),
            ("list", (
                "Only clip footage a campaign gives you, or a channel whose program you have joined.",
                "A streamer or a record label with Content ID can claim a clip's revenue.",
                "Leave out added music; it is the most common claim.",
            )),
            ("p", "Claims, strikes and fair use in full are in "
                  "[Copyright: claims, strikes and fair use](/learn/copyright-claims-and-strikes)."),
            ("h", "Scale the right way"),
            ("list", (
                "Grow one account per app before you start another.",
                "Give each account its own lane: one streamer, one game or one kind of moment.",
                "More channels, not more copies. Watching more streams gives you more "
                "moments, so each account still gets clips nobody else has.",
                "Use the backlog: a finished stream from last week still has moments in it.",
            )),
            ("h", "The steadiest income"),
            ("p", "Running a streamer's official clip channel, for a flat fee or a share, "
                  "is the steadiest arrangement in clipping, and the safest: the clips are "
                  "posted with the permission of the person who owns them. Once you have "
                  "a log that shows what your clips do, you have something to show a "
                  "streamer when you ask."),
            ("h", "In Highlightz"),
            ("p", "Pro watches " + str(_limit("pro")) + " channels at once and Studio "
                  + str(_limit("studio")) + ", and the VOD Scanner works through the "
                  "streams you missed. The clips are files you keep, so every account "
                  "gets its own edit."),
        ),
        remember=(
            "Barely-changed copies cost you the account, not just the clip.",
            "Grow with more streams, not more copies.",
            "The steadiest income is a streamer's official clip channel.",
        ),
        do=("See what each plan watches, and when it is worth moving up.",
            "See the plans", "/#pricing"),
        sources=(
            Source("TikTok — Eligible videos", "https://www.tiktok.com/creator-academy/article/monetization-creativity-program-video-eligible"),
            Source("MonetizedNow — Appealing an unoriginal-content flag", "https://monetizednow.com/creator-rewards-unoriginal-content-appeal"),
            Source("YouTube Help — Channel monetization policies", "https://support.google.com/youtube/answer/1311392?hl=en"),
            Source("Social Media Today — Inauthentic content clarified", "https://www.socialmediatoday.com/news/youtube-clarifies-monetization-update-inauthentic-repeated-content/752892/"),
            Source("TechCrunch — Instagram's ranking favours original content (2022)", "https://techcrunch.com/2022/04/20/instagram-ranking-system-recommend-original-content/"),
            Source("Engadget — Instagram rewards originals and penalizes aggregators", "https://www.engadget.com/instagrams-algorithm-overhaul-will-reward-original-content-and-penalize-aggregators-130018977.html"),
            Source("Lumina — Is clipping legal?", "https://luminaclippers.com/blog/is-clipping-legal"),
        ),
    ),


    # ── 11 ─────────────────────────────────────────────────────────────────
    Lesson(
        slug="copyright-claims-and-strikes",
        title="Copyright: claims, strikes and fair use",
        description=("The difference between a copyright claim and a strike, what three "
                     "strikes do to a channel, what fair use is and is not, and what to do "
                     "when a clip is claimed."),
        seo_title="Copyright for Clippers: Claims, Strikes and Fair Use",
        lead=("A claim costs you one clip's money. Three strikes can cost you the whole "
              "channel. Knowing which is which decides what you do next."),
        blocks=(
            ("h", "A claim and a strike are not the same"),
            ("req", (
                ("A claim",
                 "Usually an automatic Content ID match. It affects that one video: the "
                 "money can go to the rights holder, or the video can be blocked in places. "
                 "It is not a strike."),
                ("A strike",
                 "Follows a formal request to remove the video. The video comes down. A "
                 "strike expires after 90 days, and the first one means finishing YouTube's "
                 "Copyright School."),
                ("Three strikes",
                 "Three copyright strikes at once and the account, with every channel "
                 "linked to it, is subject to termination."),
            )),
            ("p", "Deleting a video after a strike does not normally remove the strike."),
            ("h", "Fair use is weighed, not promised"),
            ("p", "In the US, fair use is judged on four factors, weighed together: the "
                  "purpose and character of the use, the nature of the original, how much "
                  "of it is used, and the effect on the original's market. No single factor "
                  "decides, and nobody can tell you in advance that a clip is fair use. "
                  "Your commentary and your edit help the first factor; reposting someone "
                  "else's moment as it was does not."),
            ("h", "Where clippers get into trouble"),
            ("list", (
                "Music. A song in the stream or added under the clip is the most common "
                "claim.",
                "Clipping a streamer who said no, or footage a campaign did not give you.",
                "Reposting another clipper's edit, watermark and all.",
                "Long stretches of a stream with nothing of yours added.",
            )),
            ("h", "When a clip is claimed or struck"),
            ("list", (
                "A claim on a clip you had permission for: dispute it, with the "
                "permission, in YouTube Studio.",
                "A claim you cannot answer: leave it, or take the clip down and post a "
                "better one. It does not count against the channel.",
                "A strike: a counter-notification is a legal statement. Send one only if "
                "you are sure you had the right to post it.",
            )),
            ("p", "Permission is the safest route there is: footage a campaign gives you, or "
                  "the official clip channel of a streamer who asked you. "
                  "[Run a streamer's clip channel](/learn/run-a-clip-channel) is about the second."),
            ("note", "General information, not legal advice. YouTube Help and the US Copyright "
                     "Office are the authority."),
        ),
        remember=(
            "A claim costs one clip's money; a strike counts against the channel.",
            "Three copyright strikes and the channel can be ended.",
            "Fair use is weighed case by case. Permission is the safe route.",
        ),
        do=("Clip a streamer whose campaign gives you permission to use the footage.",
            "Add a channel", "/login?next=streams"),
        sources=(
            Source("YouTube Help — Copyright strike basics", "https://support.google.com/youtube/answer/2814000"),
            Source("YouTube Help — Strikes FAQ", "https://support.google.com/youtube/answer/9235777"),
            Source("vidIQ — Copyright claim vs copyright strike", "https://vidiq.com/blog/post/youtube-copyright-claim-copyright-strike/"),
            Source("US Copyright Office — Fair Use Index", "https://www.copyright.gov/fair-use/"),
            Source("US Copyright Office — More information on fair use", "https://www.copyright.gov/fair-use/more-info.html"),
            Source("Penn State — Fair use", "https://copyright.psu.edu/fair-use"),
        ),
    ),

    # ── 12 ─────────────────────────────────────────────────────────────────
    Lesson(
        slug="run-a-clip-channel",
        title="Run a streamer's clip channel",
        description=("How to win and run a streamer's official clip channel: what to show "
                     "before you pitch, what the pitch says, the usual ways it is paid, "
                     "getting access without passwords, and putting it in writing."),
        lead=("Clipping with the streamer's permission, on their channel, is the steadiest "
              "work in clipping. Here is how to get it and keep it."),
        blocks=(
            ("h", "Why it is worth it"),
            ("p", "You are paid by one person who wants the clips, the clips are posted with "
                  "the owner's permission, and copyright claims stop being your problem. The "
                  "catch is that one streamer's schedule becomes yours."),
            ("h", "Before you pitch"),
            ("list", (
                "Clip them for a few weeks on your own account first, so there is something "
                "to show.",
                "Keep the log from [Submit, track and get paid](/learn/submit-and-get-paid): the clips, the apps and the views. Numbers are "
                "the pitch.",
                "Aim at a mid-size streamer, a few hundred to a few thousand viewers. The "
                "biggest names already have a team.",
            )),
            ("h", "The pitch"),
            ("p", "Short, and about them. Send it where they take business messages: the "
                  "email on their channel, or their Discord. Say:"),
            ("list", (
                "who you are, with a link to the clips you have made of them;",
                "what you would do: how many clips a week, on which apps;",
                "what you need: their permission, and access to post;",
                "how you would like to be paid, and a two-week trial to prove it.",
            )),
            ("h", "How it is usually paid"),
            ("req", (
                ("Per clip", "A set fee for each clip posted."),
                ("Monthly", "A set fee for running the channel."),
                ("A share", "A part of what the channel earns. It only pays if the channel does."),
            )),
            ("h", "Access without passwords"),
            ("p", "On YouTube the owner invites you in YouTube Studio, under Settings and "
                  "Permissions. An Editor can upload and publish, a Manager can do almost "
                  "everything, and neither can delete the channel. An invitation lapses after "
                  "30 days. Where an app has no roles like that, let the streamer keep the "
                  "login and two-step verification, and post through a scheduler they connect."),
            ("h", "Put it in writing"),
            ("p", "A short written agreement saves the friendship: what you post and where, "
                  "who owns the channel and the clips, what you are paid and when, and how "
                  "either of you can end it."),
        ),
        remember=(
            "Clip them first; your numbers are the pitch.",
            "Ask for a role on the channel, never a password.",
            "Write down the work, the pay and how it ends.",
        ),
        do=("Add the streamer you want to pitch, and build a few weeks of clips to show them.",
            "Add a channel", "/login?next=streams"),
        sources=(
            Source("YouTube Help — Channel permissions", "https://support.google.com/youtube/answer/9481328?hl=en"),
            Source("OpenClip — Get paid to clip streamers", "https://openclip.app/guides/get-paid-to-clip-streamers"),
            Source("FindClout — Streamer clipping in 2026", "https://findclout.com/blog/streamer-clipping-guide"),
            Source("ClipSpeed — How to make money clipping streamers", "https://www.clipspeed.ai/blog/make-money-clipping-streamers.html"),
        ),
    ),

    # ── 13 ─────────────────────────────────────────────────────────────────
    # The blog's TikTok Creator Rewards and YouTube guides (owner, 2026-12-21:
    # "put all clipping advice in the school"), facts and sources unchanged.
    Lesson(
        slug="paid-by-the-apps",
        title="When TikTok and YouTube pay you",
        description=("What TikTok's Creator Rewards and the YouTube Partner Program "
                     "require, what each pays, what counts as original, the reused-content "
                     "rule and Content ID, Facebook's and Snapchat's programs, and what "
                     "that means for a clip account."),
        seo_title="TikTok Creator Rewards and YouTube for Clippers",
        lead=("TikTok and YouTube pay creators directly, but only big accounts with "
              "original work. Here is every requirement, and why most plain clips of "
              "someone else's stream do not qualify."),
        blocks=(
            ("h", "TikTok Creator Rewards: the requirements"),
            ("req", (
                ("Age", "18 or older"),
                ("Followers", "At least 10,000"),
                ("Views", "At least 100,000 in the last 30 days"),
                ("Video length", "Longer than one minute: a 60-second video does not qualify"),
                ("Per video", "At least 1,000 views from the For You feed"),
                ("Formats", "Not a Duet, Stitch, Photo Mode post or ad"),
                ("Qualified view", "A real account in an eligible region that watches at least 5 seconds"),
            )),
            ("h", "What TikTok counts as original"),
            ("p", "Original content is “designed, filmed, and produced by you”, or content "
                  "that “adds new ideas to preexisting content”. Reposts, watermarked "
                  "content and videos “reproduced from others with only slight "
                  "modifications” (sped up, filtered, fixed text or stickers) are not. "
                  "Captions and transitions alone do not make someone else's stream yours."),
            ("p", "What does add new ideas is you: your voice over the clip with your take, "
                  "your face reacting with real commentary, or an edit that tells a story "
                  "rather than trimming one."),
            ("h", "How TikTok enforces it"),
            ("list", (
                "Each video is reviewed on its own and can be appealed within 80 days; "
                "reviews take about three days.",
                "Five or more ineligible videos in 30 days can disqualify the account.",
                "Pay is $0.40 to $1.00 per 1,000 qualified views, weighted by "
                "originality, watch time, search value and engagement.",
            )),
            ("h", "Getting into the YouTube Partner Program"),
            ("req", (
                ("Today", "1,000 subscribers, plus 4,000 long-form watch hours in 12 months or 10 million Shorts views in 90 days"),
                ("New channels from 1 February 2027", "1,000 subscribers, plus 8,000 watch hours or 20 million Shorts views in 90 days"),
                ("Shorts ads from 1 February 2027", "Every channel needs 10 million qualified Shorts views every 90 days"),
                ("Already in", "Existing members keep their place in the program"),
            )),
            ("h", "What Shorts pay"),
            ("p", "Ads between Shorts go into one pool per country, split by each channel's "
                  "share of engaged views; the channel keeps 45% of its share. Each music "
                  "track in a Short reduces its share. For gaming that works out to about "
                  "$0.02 to $0.08 per 1,000 views, against $2 to $6 for long-form gaming videos."),
            ("p", "Shorts can be up to three minutes for vertical video. Pay is based on "
                  "engaged views, not the public view count, which since 2025 counts every "
                  "start or replay."),
            ("h", "YouTube's reused-content rule"),
            ("p", "Clips, compilations and reactions can be monetized when they add "
                  "“significant original commentary, substantive modifications, or "
                  "educational or entertainment value”. Compilations “with little or no "
                  "narrative” are not. A violation switches off monetization for the whole "
                  "channel, with a 30-day wait to reapply. Since July 2025 YouTube also "
                  "names content that looks “made with a template with little to no variation”."),
            ("h", "Content ID"),
            ("p", "If a streamer or a record label has Content ID, a claim can send a clip's "
                  "ad revenue to them. Shorts between one and three minutes with a claim "
                  "used to be blocked everywhere; from 24 September 2026 they stay playable. "
                  "Streamers who play copyrighted music are the usual source of claims."),
            ("h", "The other apps"),
            ("req", (
                ("Facebook",
                 "Its Content Monetization program for Reels and videos is invite-only; "
                 "you can register interest. Reposts, watermarked videos and compilations "
                 "of other people's clips are not eligible."),
                ("Snapchat",
                 "Its Monetization Program is by invitation too: 18 or older, in an "
                 "eligible country, a Snap Star, posting original content. A Spotlight "
                 "video has to be at least 30 seconds long to earn."),
            )),
            ("h", "What that means for a clip account"),
            ("list", (
                "On TikTok, clips of someone else's stream are usually better as the place "
                "a campaign counts your views than as the thing that pays you.",
                "On YouTube, use Shorts to grow an audience, not as the income.",
                "Earn from long-form: weekly or per-stream compilations with a story to them.",
                "Run an official clip channel with the streamer's permission, which also "
                "settles Content ID.",
            )),
            ("note", "Checked on " + B.CHECKED_ON + ". TikTok's own Creator Rewards page in "
                     "the app and YouTube Help are the authority."),
        ),
        remember=(
            "TikTok pays only original videos over a minute, on accounts with 10,000 followers.",
            "YouTube judges reused content channel by channel: one violation stops it all.",
            "For clips of someone else's stream, campaigns usually pay more than the apps.",
        ),
        do=("Grow the account first: add the streamers you clip and post their moments while they are live.",
            "Add a channel", "/login?next=streams"),
        sources=(
            Source("TikTok — Creator Rewards Program", "https://www.tiktok.com/creator-academy/article/creator-rewards-program"),
            Source("TikTok — Creator Rewards eligibility", "https://www.tiktok.com/creator-academy/article/eligibility"),
            Source("TikTok — Eligible videos", "https://www.tiktok.com/creator-academy/article/monetization-creativity-program-video-eligible"),
            Source("TikTok Newsroom — The new Creator Rewards Program", "https://newsroom.tiktok.com/en-us/introducing-the-new-creator-rewards-program"),
            Source("Elev8or — Creator Rewards RPM 2026", "https://www.elev8or.io/blog/tiktok-creator-rewards-rpm-2026"),
            Source("MonetizedNow — Appealing an unoriginal-content flag", "https://monetizednow.com/creator-rewards-unoriginal-content-appeal"),
            Source("YouTube Help — Channel monetization policies", "https://support.google.com/youtube/answer/1311392?hl=en"),
            Source("YouTube Help — Shorts monetization policies", "https://support.google.com/youtube/answer/12504220?hl=en"),
            Source("YouTube Help — Three-minute Shorts", "https://support.google.com/youtube/answer/15424877?hl=en"),
            Source("Tubefilter — Stricter Shorts ad eligibility (August 2026)", "https://www.tubefilter.com/2026/08/10/youtube-partner-program-ad-eligibility-requirements-shorts/"),
            Source("Social Media Today — Inauthentic content clarified", "https://www.socialmediatoday.com/news/youtube-clarifies-monetization-update-inauthentic-repeated-content/752892/"),
            Source("Creatipi — How the Shorts Creator Pool works", "https://www.creatipi.com/blog/youtube-shorts-revenue-sharing-explained/"),
            Source("AIR Media-Tech — Shorts RPM vs long-form", "https://air.io/en/air-data-findings/youtube-shorts-rpm-vs-long-form-how-much-do-shorts-earn-in-2026"),
            Source("vidIQ — YouTube view count update", "https://vidiq.com/blog/post/youtube-view-count-update/"),
            Source("Snapchat Support — About Snapchat's Monetization Program", "https://help.snapchat.com/hc/en-us/articles/14669003687444-About-Snapchat-s-Monetization-Program"),
            Source("Creator Policy Log — Facebook and Instagram monetization rules", "https://creatorpolicylog.com/platforms/meta/"),
        ),
    ),
)


# The words clippers run into, on the course page (2026-12-21). Plain
# definitions, each figure one a lesson already sources; the link is the
# lesson that says more.
GLOSSARY = (
    ("Brief", "A campaign's rules: the rate, the minimum, which apps and countries count, "
              "the footage, the tags. Read it before you clip.", "pick-a-campaign"),
    ("Per 1,000 views (CPM)", "How most campaigns pay: an amount for every 1,000 counted "
                              "views of your clips.", "how-clippers-get-paid"),
    ("RPM", "What an app actually pays you per 1,000 views after its share, as on YouTube "
            "and TikTok.", "paid-by-the-apps"),
    ("Prize pool", "A fixed amount split between the best clips of a campaign, instead of a "
                   "rate per view.", "pick-a-campaign"),
    ("Minimum", "The views a clip, or all your clips together, need before a campaign pays "
                "anything.", "pick-a-campaign"),
    ("Qualified view", "A view an app counts for pay. On TikTok: a real account in an "
                       "eligible region that watches at least 5 seconds.", "paid-by-the-apps"),
    ("Engaged view", "The views YouTube pays Shorts on, rather than the public count.",
     "paid-by-the-apps"),
    ("Hook", "The first second or two of a clip: the best moment, put first, so people "
             "stay.", "edit-for-the-phone"),
    ("Swiped away", "Someone who scrolled past a Short instead of watching it. YouTube Studio "
                    "shows the share.", "read-your-numbers"),
    ("Retention", "How many people are still watching, second by second.", "read-your-numbers"),
    ("VOD", "A stream's recording, kept after it ends, that can still be clipped.",
     "catch-the-moment"),
    ("Content ID claim", "An automatic match on copyrighted material. It affects one video, "
                         "not the channel.", "copyright-claims-and-strikes"),
    ("Copyright strike", "A removal after a formal request. Three at once can end a "
                         "channel.", "copyright-claims-and-strikes"),
    ("Fair use", "A US defence weighed on four factors, never a permission given in "
                 "advance.", "copyright-claims-and-strikes"),
    ("Clip channel", "A streamer's official clips account, run for them with their "
                     "permission.", "run-a-clip-channel"),
    ("Disclosure", "Marking a paid clip as an ad, on the video. Required for paid "
                   "promotion.", "pick-a-campaign"),
)


# What each lesson is about, in the words people search with: the structured
# data's "keywords", never shown.
KEYWORDS = {
    "how-clippers-get-paid": "how clippers get paid, clipping pay per 1000 views, make money clipping",
    "pick-a-campaign": "clipping campaigns, clipping brief, clipping red flags, FTC disclosure clipping",
    "choose-your-streamers": "which streamers to clip, clipping streamers, Content ID clips",
    "catch-the-moment": "how to clip streams, live clipping, stream highlights",
    "edit-for-the-phone": "edit stream clips vertical, hook, blurred background, captions",
    "post-it-right": "hashtags for clips, best time to post clips, how often to post",
    "submit-and-get-paid": "submit clips campaign, clipping payout, track clips",
    "grow-without-getting-banned": "reused content, unoriginal content, clip channel ban, grow clipping account",
    "paid-by-the-apps": ("TikTok Creator Rewards, TikTok monetization, YouTube Partner Program, "
                         "YouTube Shorts monetization, reused content, Content ID, clip channel, "
                         "Facebook Content Monetization, Snapchat Monetization Program"),
    "set-up-your-accounts": "clip account, clipping account setup, TikTok creator account, link accounts campaign",
    "read-your-numbers": "TikTok analytics, YouTube Shorts analytics, swiped away, average watch time, retention",
    "copyright-claims-and-strikes": ("copyright claim vs strike, YouTube copyright strike, fair use clips, "
                                     "Content ID clips, DMCA clips"),
    "run-a-clip-channel": "clip channel, run a streamer's clip channel, pitch a streamer, YouTube channel permissions",
}


def _pick(block):
    """A ("campaigns", on, off) or ("shipped", on, off) block, resolved."""
    if block[0] == "campaigns":
        return block[1] if B._campaigns_on() else block[2]
    if block[0] == "shipped":
        return block[1] if B._shipped() else block[2]
    return block


def blocks(lesson: Lesson) -> tuple:
    """The lesson's blocks as published right now: switched blocks resolved,
    the ones that say nothing today dropped."""
    out = []
    for b in lesson.blocks:
        b = _pick(b)
        if b:
            out.append(b)
    return tuple(out)


def do_step(lesson: Lesson) -> tuple:
    """(text, label, href): the lesson's step in Highlightz, right now."""
    if lesson.do_campaigns and B._campaigns_on():
        return lesson.do_campaigns
    if lesson.slug == "edit-for-the-phone" and not B._shipped():
        return ("Download a clip you approved and edit it in the editor you use.",
                "Open the Library", "/login?next=library")
    if lesson.slug == "post-it-right" and not B._shipped():
        return ("Download a clip you approved and post it with everything above.",
                "Open the Library", "/login?next=library")
    return lesson.do


def lessons() -> tuple:
    return LESSONS


def lesson(slug: str) -> Lesson | None:
    return next((x for x in LESSONS if x.slug == slug), None)


def paths() -> tuple:
    """Every public course URL: the course page and each lesson. The router,
    the sitemap and the tests read this one list."""
    return ("/learn",) + tuple("/learn/" + x.slug for x in LESSONS)
