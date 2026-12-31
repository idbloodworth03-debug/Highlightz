"""The search pages for "clipping bot" (owner, 2026-12-09: "How can I get my
site to come up on google when people search common things like 'twitch
clipping bot' or 'clipping bot'", then "yes do it").

Three public pages, one per thing people type: /twitch-clipping-bot,
/kick-clipping-bot and /auto-clipper. Same split as /compare: the claims
live here, src/dashboard/bot_html.py lays them out.

THE RULES FOR WHAT THESE PAGES SAY, because they exist to be found by
strangers and will be read before anything else on the site:
  * Every number comes from the real plans (PLAN_LIMITS, the price helpers,
    watch_hours), never typed here, so a price change reaches these pages
    the same day it reaches the pricing.
  * Posting is described only as far as it is live (src/publish/release),
    and the editor and Scheduler only once they ship (compare_content), the
    same switches the landing page and /compare obey.
  * "A transparent formula, not AI." How Highlight clips are found is never
    said here or anywhere.
  * A "clip bot" in most people's minds is a chat bot that makes a clip on
    !clip. Highlightz is not that, and the pages say so plainly rather than
    letting a reader find out after signing up.
"""

from __future__ import annotations

from dataclasses import dataclass

SITE = "https://highlightz.app"


@dataclass(frozen=True)
class Page:
    slug:     str
    title:    str          # <title>: the phrase first, the brand last
    desc:     str          # meta description
    kicker:   str
    h1:       str
    lead:     str
    keywords: str          # structured data only; never stuffed into copy


# ── facts, computed ──────────────────────────────────────────────────────────

def _limits():
    from src.billing.plans import PLAN_LIMITS
    return PLAN_LIMITS


def closed() -> bool:
    """Free has closed (2026-12-26, plans.free_closed): the smallest plan is
    then Basic and none of these pages may offer a free plan."""
    from src.billing.plans import free_closed
    return free_closed()


def entry() -> str:
    """The smallest plan's key: "free", or "basic" once Free has closed."""
    from src.billing.plans import ENTRY_PLAN
    return ENTRY_PLAN if closed() else "free"


def entry_label() -> str:
    return str(_limits()[entry()]["label"])


def entry_price(style: str = "words") -> str:
    from src.billing.plans import ENTRY_PLAN, price_text
    return price_text(ENTRY_PLAN, style)


def channels(plan: str) -> int:
    if plan == "free":
        plan = entry()                  # the smallest plan there is now
    return int(_limits()[plan]["max_streams"])


def start_words() -> str:
    """How a page's description ends: the way in, as it is today."""
    return f"From {entry_price()}." if closed() else "Free to start, no card."


def free_time() -> str:
    """'5 live hours a week', or whatever the Free allowance is today."""
    from src.billing import watch_hours
    return watch_hours.public_words("short")


def price(plan: str) -> str:
    """ "$15 a month (down from $25 a month)" while the plan sells below its
    old price, as the struck-through price does everywhere else on the site."""
    from src.dashboard.compare_content import _price_text
    from src.billing.plans import was_text
    was = was_text(plan, "words")
    return _price_text(plan, "words") + (f" (down from {was})" if was else "")


def _vod_clips() -> bool:
    """A scan's Twitch moments arrive as clips cut from the VOD (2026-12-18),
    while CLIP_FETCH_ENABLED is on."""
    from config.settings import settings
    return bool(settings.clip_fetch_enabled)


def shipped() -> bool:
    from src.dashboard.compare_content import _shipped
    return _shipped()


_PRODUCTS = {"youtube": "YouTube Shorts", "instagram": "Instagram Reels", "x": "X"}


def posts_by_itself() -> tuple:
    """Where Autopilot posts with nobody pressing anything, as the public
    pages may say it: live, posting publicly, and not TikTok (a person chooses
    who can see each clip there, so Autopilot never posts to it)."""
    from src.publish import release
    if not shipped() or release.youtube_private():
        return ()
    live = set(release.advertised_live())
    return tuple(p for p in release.auto_live() if p in live)


def _join(names) -> str:
    names = list(names)
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def editing_sentence() -> str:
    """What happens after a clip is caught, in the tense the release allows."""
    if not shipped():
        return ("Every clip is a video file you can download, edit and post wherever "
                "you like. A Clip Editor and a Scheduler are on the way.")
    s = ("On Pro, the Clip Editor turns a clip vertical in one press, and the "
         "Scheduler holds it for the accounts you connect.")
    auto = posts_by_itself()
    if auto:
        s += (" Switch on Autopilot, and automatic adding in the Scheduler, and every clip "
              "you approve is reframed and posted "
              "to " + _join(_PRODUCTS[p] for p in auto) + " by itself.")
    return s


def plans_sentence() -> str:
    return ((f"{entry_label()} is {entry_price()} for {channels('free')} channel, with no time limit. "
             if closed() else
             f"Free watches {channels('free')} channel with no card ({free_time()}). ")
            + f"Pro is {price('pro')} for {channels('pro')} channels at once, and Studio "
            f"is {price('studio')} for {channels('studio')}.")


SIGNALS = (
    "chat going from talking to flooding",
    "the words you pick landing in chat",
    "a wall of one emote",
    "chat's mood lurching",
    "the stream getting loud",
    "viewers flooding in",
    "a quiet moment that breaks into chaos",
)


def signals_sentence() -> str:
    return ("Every second it blends " + _words(len(SIGNALS)) + " live signals — "
            + ", ".join(SIGNALS[:-1]) + " and " + SIGNALS[-1]
            + " — into one score, and checks it against that channel's own threshold. "
              "A transparent formula, not AI: you can watch the score move and see "
              "which signals fired on every clip.")


def _words(n: int) -> str:
    return {1: "one", 3: "three", 7: "seven", 10: "ten", 30: "thirty"}.get(n, str(n))


# ── the three pages ──────────────────────────────────────────────────────────

PAGES = {
    "twitch-clipping-bot": Page(
        slug="twitch-clipping-bot",
        title="Twitch Clipping Bot — Auto-Clip Any Twitch Stream Live | Highlightz",
        desc=("Highlightz is a Twitch clipping bot that watches live channels for you and "
              "makes the clip the moment chat and the stream go off. No !clip command, no "
              "mod rights, nothing left running on your PC. Free to start, no card."),
        kicker="Twitch clipping bot",
        h1="The Twitch clipping bot that watches the stream for you",
        lead=("Highlightz watches live Twitch channels on our servers and makes the clip the "
              "moment something happens: chat floods, the stream gets loud, viewers pile in. "
              "Nobody has to type !clip, it doesn't need mod rights, and it works on any "
              "channel, yours or someone else's."),
        keywords=("twitch clipping bot, twitch clip bot, clip bot, clipping bot, auto clip "
                  "twitch, twitch auto clipper, automatic twitch clips, twitch highlight bot"),
    ),
    "kick-clipping-bot": Page(
        slug="kick-clipping-bot",
        title="Kick Clipping Bot — Auto-Clip Kick Streams Live | Highlightz",
        desc=("A Kick clipping bot that watches live Kick channels and cuts the clip from the "
              "broadcast the moment it happens. Kick has no clip API, so Highlightz saves the "
              "video file for you. Free to start, no card."),
        kicker="Kick clipping bot",
        h1="A clipping bot for Kick, where there is no clip button to press",
        lead=("Kick has no clip API, so a chat command can't make a Kick clip. Highlightz "
              "watches the live Kick broadcast on our servers and cuts the video file itself "
              "the moment the stream goes off, then hands it to you to approve, edit and post."),
        keywords=("kick clipping bot, kick clip bot, kick clipper, auto clip kick, kick "
                  "auto clipper, clip kick streams, kick highlights"),
    ),
    "auto-clipper": Page(
        slug="auto-clipper",
        title="Auto Clipper for Live Twitch & Kick Streams | Highlightz",
        desc=("Highlightz is an auto clipper for live streams: it watches Twitch and Kick "
              "channels, clips the big moments as they happen and turns them into vertical "
              "videos ready to post. A transparent formula, not AI. Free to start, no card."),
        kicker="Auto clipper",
        h1="An auto clipper that clips while the stream is still live",
        lead=("Most auto clippers wait for the stream to end and work through the VOD. "
              "Highlightz watches Twitch and Kick channels live and makes the clip while the "
              "moment is still happening, so your post can go up before anyone else's."),
        keywords=("auto clipper, automatic clipper, auto clip streams, stream clipper, "
                  "clipping bot, twitch auto clipper, kick auto clipper, live clipping"),
    ),
}

ORDER = ("twitch-clipping-bot", "kick-clipping-bot", "auto-clipper")


def paths() -> tuple:
    return tuple("/" + s for s in ORDER)


def page(slug: str) -> Page | None:
    """The page, with its description's last words as they are today: "Free
    to start, no card." until Free closes, the starting price after."""
    p = PAGES.get(slug)
    if p is None or not closed():
        return p
    from dataclasses import replace
    return replace(p, desc=p.desc.replace("Free to start, no card.", start_words()))


def steps(slug: str) -> tuple:
    """(title, body) for "How it works", worded for the page's platform."""
    add = (f"Any live channel, yours or anybody's: {channels('free')} on {entry_label()}, "
           f"{channels('pro')} on Pro, {channels('studio')} on Studio, all watched at the "
           "same time. Nothing runs on your PC, so you can close the tab.")
    if slug == "twitch-clipping-bot":
        made = ("When the score crosses the line, the clip is created through Twitch's "
                "official Clips API with your own account, exactly as if you'd pressed "
                "Twitch's Clip button, and Highlightz keeps a video file of it for you too.")
        first = ("Add a Twitch channel", add)
    elif slug == "kick-clipping-bot":
        made = ("Kick has no clip API, so there is no Kick-hosted clip to make. The moment "
                "the score crosses, Highlightz cuts the video file straight from the live "
                "broadcast, and that file is your clip.")
        first = ("Add a Kick channel", add)
    else:
        made = ("The moment the score crosses, the clip is made: on Twitch through Twitch's "
                "official Clips API with your account, on Kick as a video file cut from the "
                "live broadcast.")
        first = ("Add Twitch or Kick channels", add)
    return (
        first,
        ("It scores the stream every second", signals_sentence()),
        ("The clip is made on the spot", made),
        ("You approve it, edit it, post it",
         "Clips land in your review queue. Approve the keepers and reject the misses: "
         "rejections raise that channel's bar and approvals lower it, so it learns your "
         "taste. " + editing_sentence()),
    )


def versus(slug: str) -> tuple:
    """(kicker, title, [(point, body)]): how it differs from what else the
    search turns up, in the page's terms. Honest about when the other kind is
    the better fit."""
    if slug == "twitch-clipping-bot":
        return ("Not a chat bot", "Why it isn't a !clip command", (
            ("A chat bot waits for someone to type.",
             "Most Twitch clip bots sit in a streamer's chat and make a clip when a viewer "
             "types !clip. By the time anyone types, the moment has usually passed, and the "
             "bot has to be added to that channel first."),
            ("Highlightz isn't in chat at all.",
             "It reads the stream and its chat the way a viewer does and decides for itself "
             "when to clip, on channels you don't own and without asking anyone for mod "
             "rights. The channel's own Twitch clip settings still apply."),
            ("If you're the streamer and want viewers to clip, a chat bot is fine.",
             "That's a different job: a command for your own community. Highlightz is for "
             "catching the moments without anybody having to notice them first."),
        ))
    if slug == "kick-clipping-bot":
        return ("Why Kick is different", "There is no clip API to call", (
            ("Twitch has an API for making clips. Kick doesn't.",
             "So a Kick bot can't press a clip button on your behalf. Highlightz records the "
             "live broadcast in a short rolling buffer and saves the moment as a video file."),
            ("You get the file, not a link.",
             "It plays in your Clip Library and downloads in one press"
             + (", and it opens in the Clip Editor" if shipped() else "")
             + ", so there is nothing to fetch from Kick later."),
            ("Past streams too.",
             "On Pro the VOD Scanner runs the same scoring over Kick and Twitch streams that "
             "have already ended"
             + (", and every hit arrives as its own clip, cut from the VOD with the "
                "build-up."
                if _vod_clips() else ", and every hit links to its timestamp.")),
        ))
    return ("Live, not later", "Why it watches live instead of the VOD", (
        ("The first good post gets the views.",
         "In a per-view campaign or a trending moment, posting an hour later can mean posting "
         "after everybody else. Clipping live is what gets you there first."),
        ("You pay for channels, not minutes.",
         "No credits to burn through and no packs to buy again: Pro and Studio watch every "
         "second of every channel in the plan."),
        ("Uploads and podcasts are someone else's job.",
         "If your source is recorded video rather than live streams, a VOD-based tool is the "
         "better fit; our comparison with Opus Clip and Eklipse says where each one wins."),
    ))


def faq(slug: str) -> tuple:
    """(question, answer) pairs; answers may hold <a> links, nothing else."""
    platform = {"twitch-clipping-bot": "Twitch", "kick-clipping-bot": "Kick"}.get(slug, "Twitch or Kick")
    out = [
        ("Do I need to own the channel or be a mod?",
         f"No. Add any live {platform} channel. Clipping other people's streams is what most "
         "people use it for, and what clipping campaigns pay for."),
        ("Do I have to keep my PC or a browser tab open?",
         "No. The watching happens on our servers. Add a channel and close the tab; if the "
         "channel isn't live yet it's checked again every 30 seconds until it is."),
        ("Is it AI?",
         "No. It runs on a transparent formula you can read, and every clip shows which "
         "signals fired and how strongly."),
        ("How many channels can it watch at once?",
         f"{channels('free')} on {entry_label()}, {channels('pro')} on Pro, {channels('studio')} on "
         "Studio, at the same time, each scored against its own normal."),
        ("What does it cost?",
         plans_sentence() + " Cancel any time and every clip you approved stays yours."),
    ]
    if slug == "twitch-clipping-bot":
        out.insert(1, ("Is this allowed on Twitch?",
                       "Clips are created through Twitch's official Clips API with your "
                       "authorized account, the same mechanism as Twitch's own Clip button. "
                       "Streamers can also <a href=\"/opt-out\">opt out</a> at any time, and "
                       "an opted-out channel can't be added by anyone."))
    elif slug == "kick-clipping-bot":
        out.insert(1, ("Can I sign in with Kick?",
                       "Yes, with Kick or with Twitch. To clip Twitch channels from a Kick "
                       "account, connect Twitch once in Settings, because a Twitch clip is "
                       "made under your own Twitch login."))
        out.insert(2, ("Can a streamer stop being clipped?",
                       "Yes. Streamers can <a href=\"/opt-out\">opt out</a> at any time, and "
                       "an opted-out channel can't be added by anyone."))
    else:
        out.insert(1, ("Does it make vertical videos?",
                       editing_sentence() if shipped() else
                       "A Clip Editor is on the way; today every clip is a file you can edit "
                       "in any editor."))
    return tuple(out)


RELATED = (
    ("/twitch-clipping-bot", "Twitch clipping bot"),
    ("/kick-clipping-bot", "Kick clipping bot"),
    ("/auto-clipper", "Auto clipper for live streams"),
    ("/blog/best-twitch-clipping-bots", "The kinds of clipping bot, and which to pick"),
    ("/compare", "How we compare to Opus Clip and Eklipse"),
    ("/tutorial", "The full walkthrough"),
)


def related(slug: str) -> tuple:
    return tuple(r for r in RELATED if r[0] != "/" + slug)


SHOTS = (
    ("landing/tour-live.webp", "Highlightz watching several live channels at once", 1200, 750),
    ("landing/tour-review.webp", "The review queue, where caught clips land during a stream", 1200, 750),
)

CLOSER = {
    "title": "Catch the next one live.",
    "cta": "Start clipping free",
}


def closer_note() -> str:
    if closed():
        return f"{entry_label()} · {channels('free')} channel · {entry_price('slash')} · no time limit"
    return f"Free plan · {channels('free')} channel · no card · {free_time()}"


def closer_cta() -> str:
    return "Start clipping" if closed() else CLOSER["cta"]
