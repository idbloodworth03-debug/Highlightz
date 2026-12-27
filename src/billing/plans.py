"""
Membership tiers.

  free    — $0, no card, 5 live hours a week (FREE_WATCH_HOURS_WEEK) then $1/h: 1 monitored stream, 20 pending clips,
            5 suggested clips. No VOD scanner, no Clip Editor. CLOSED once
            FREE_CLOSED_AT is set (2026-12-26): see "FREE IS CLOSING" below.
  basic   — $5/month (owner, 2026-12-21: "Free will now 5$ a month and the
            hours things will go away"): what Free was, paid for, with no
            weekly hour limit and no pause when you are away. Sold from the
            moment Free closes.
  starter — $10/month: 3 monitored streams, 50 pending clips. NO LONGER SOLD
            (owner, 2026-11-03: "remove the $10 tier from the site"). Existing
            Starter subscribers keep it, at their price, until they change it.
  pro     — $25/month: 10 monitored streams, 200 pending clips, VOD scanner,
            Clip Editor. Shown as "Most popular".
  studio  — $250 (owner, 2026-11-03: "a new tier that is $250, this needs
            to be better than the highest tier"), billed every month at first
            and every YEAR once STUDIO_INTERVAL=year (owner, 2026-11-24: "change
            the 250$ one to be a yearly subscription now too instead ... keep
            the same price"; see period()): everything in Pro, plus 30
            streams, 1,000 pending clips, 200 Highlight clips, FRONT OF THE LINE
            (reserved live slots, its clips cut first), clip videos KEPT the
            full 30 days (never cleared early to make room), NO FEE on the
            campaigns it runs, and direct support.

THE 7-DAY TRIAL IS GONE (2026-08-26) AND FREE IS THE FRONT DOOR AGAIN.

The trial replaced the free tier because an app-managed free week with no card
converted badly. Card-up-front fixed the conversion problem and created a worse
one: the card IS the wall. Somebody who wants to find out whether the detector
works on their channel has to commit payment details first, and most will not —
so the top of the funnel was the thing being optimised away.

Free is now permanent and deliberately thin. It is not a sampler with a clock
on it; it is the smallest version of the product that still proves the product
works. One stream, twenty clips in the queue, and the crowd suggestions — which
are the part most likely to produce a moment worth paying for, so they get their
own budget rather than competing for the twenty.

WHAT THIS MEANS FOR EXISTING TRIALS: nothing. `trialing` still resolves to pro,
so anyone Stripe is currently running a trial for finishes it on the terms they
signed up under and converts or lapses exactly as before. Only NEW checkouts
stop carrying trial days.

WHY FREE IS DELIBERATELY THIN. Every monitored stream runs a streamlink+ffmpeg
audio meter on a single shared vCPU — that is the scarce resource in this whole
product, not disk or bandwidth. One stream per free user is what makes a large
free population survivable at all. Raising it is not a config tweak; read the
capacity note in HANDOFF first.

FREE IS CLOSING (owner, 2026-12-21 and 2026-12-26). Once FREE_CLOSED_AT is set
(scripts/free_to_basic.py), the paragraphs above describe the past:

  - an account created after that moment has no free plan. Without a
    subscription it resolves to `locked` (it can sign in, look round and pick
    a plan; it cannot watch a channel or scan a past stream: owner,
    2026-12-27, "dont let them get a free scan");
  - an account that already existed keeps Free, exactly as it was, for
    FREE_GRACE_DAYS (14) more: "give the people using it 2 weeks to keep it
    free after that they have to pay". Then it resolves to `locked` too. Its
    channels are HELD, not deleted, and its clips stay (api._enforce_stream_limit);
  - everywhere below that says "lands on free", read "lands on the floor":
    Free while this account still has it, `locked` once it does not (floor()).

Before FREE_CLOSED_AT is set none of this applies and Free is the front door.

PLAN RESOLUTION (get_plan) — the ordering matters and each rule is load-bearing:
  1. Admins and labelers get 'pro'. The training team needs the full product
     without a subscription.
  2. A trial ('trialing') gets 'pro' — Stripe trials still in flight and
     admin-granted comps both land here.
  3. WITHOUT an active subscription you get 'free'. Not locked out: never
     subscribed, cancelled, lapsed and finished-trial all land on the same
     tier, and that is the point of reopening it. Silently keeping their stored
     `plan` would hand a former subscriber Pro forever, which is why the stored
     value is only consulted below this line.
  4. WITH an active subscription, the stored `plan` (set by the Stripe webhook
     from the subscription's price id) decides.
  5. An active subscription with NO stored plan is a legacy single-price
     ($15-era) subscriber. They are grandfathered as 'pro' — they paid for full
     access and a pricing change must never strip features from an existing
     customer. This is the ONLY case where a missing plan means paid, which is
     why it is checked last and requires status == 'active'.
"""

import time

FREE_PLAN = "free"
LEGACY_PAID_PLAN = "pro"      # what a pre-tiers subscriber is grandfathered to

# The zero-access plan. NOTHING RESOLVES TO IT ANY MORE except a missing user
# record — free is the floor for every real account now. It is kept because
# `not user` still has to mean "no access" (a deleted account holding a live
# session), and because expressing that as a plan with zero limits is what lets
# every existing check — add_stream, the pending cap, the VOD gate, the Clip
# Editor gate — refuse naturally by asking limits_for(), instead of each
# growing its own special case that one of them would forget.
LOCKED_PLAN = "locked"

# HOW MANY CROWD SUGGESTIONS MAY BE WAITING AT ONCE, and why this is a separate
# budget rather than a slice of max_pending.
#
# Suggestions are moments the DETECTOR MISSED, surfaced because viewers clipped
# them (src/trigger/suggested_clips.py). They used to share the pending queue,
# which meant they competed with the clips a user pays for — and a full queue
# drops the newest arrival, so a chatty channel's suggestions could be the
# reason a triggered clip never landed. That was held off with a 50% reserve.
#
# A separate budget makes the same guarantee structurally instead of by
# arithmetic: a suggestion can never occupy a slot a real clip wanted, because
# it is not drawing from the same pool at all. It also lets the free tier do
# what it is for — twenty of our clips AND five suggested ones, rather than
# five eating into the twenty.
#
# RAISED 2026-08-26, 3/15/50 -> 5/25/75. These are moments a human framed, so
# they hold up better than the detector's own picks and the product leans on
# them deliberately. Note which number actually throttles delivery: for anyone
# who reviews their queue it is MAX_PER_HOUR in suggested_clips.py, not this —
# raising this alone would only let more pile up unreviewed, so both moved.
# A LARGE INT RATHER THAN math.inf, and that is not a style preference. This
# number is serialised into the /me payload, and json.dumps(float("inf"))
# emits the bare token `Infinity`, which is not valid JSON — the browser's
# JSON.parse throws on it, so every fetch of /me would fail and the dashboard
# would come up empty for exactly the account that has to be able to fix
# things. An int serialises cleanly and compares the same way against a queue
# nobody will ever fill.
UNLIMITED_PENDING = 1_000_000_000

_SUGGESTED = "max_suggested"


def vod_scans_month(limits: dict) -> int:
    """How many VOD scans a month this plan includes without the scanner
    itself: 5 on Basic, 0 everywhere else."""
    return int(limits.get("vod_scans_month", 0) or 0)


def vod_text(limits: dict) -> str:
    """A plan's VOD Scanner cell, as every plan table prints it: "Yes" with
    the scanner, "5 a month" with an allowance, "1 free scan" with neither.
    The free scan belonged to the Free plan (owner, 2026-12-27: "dont let
    them get a free scan"), so once Free has closed a plan with neither
    says "No"."""
    if limits.get("vod"):
        return "Yes"
    n = vod_scans_month(limits)
    if n:
        return f"{n} a month"
    return "No" if free_closed() else "1 free scan"


def highlights_text(limits: dict) -> str:
    """A plan's Highlight clip budget as the pages print it: a number, or
    "Unlimited" (Pro and Studio since 2026-12-08), never the sentinel."""
    n = int(limits.get(_SUGGESTED, 0) or 0)
    return "Unlimited" if n >= UNLIMITED_PENDING else str(n)

# ── The weekly library allowance ──────────────────────────────────────────────
# max_pending caps the REVIEW QUEUE — how many undecided clips may be waiting.
# This caps the LIBRARY — how many clips you may KEEP in a rolling seven days.
# They are different questions and a user can hit either one first.
#
# ROLLING SEVEN DAYS, not a calendar week. A Monday reset means everyone who
# joins on a Saturday gets a two-day first "week", and it produces a stampede
# every Monday morning. A rolling window treats every account the same on the
# day it signs up.
#
# COUNTED FROM WHAT IS IN THE LIBRARY, so deleting a clip gives the slot back.
# The alternative — counting approvals from the append-only ledger — is a truer
# rate limit and cannot be worked around, but it means a user with five clips
# in an empty library is told they are out of room, which reads as a bug. The
# cap is on what you STORE, so it counts what is stored.
_LIB_WEEK = "max_library_week"

# WHETHER A HIGHLIGHT MAY TAKE A SLOT OFF A TRIGGERED CLIP.
#
# Free only, on purpose. Highlight clips are moments a human framed and they
# hold up better than the detector's own picks, so on the one tier where the
# queue is genuinely tight they are worth more than the weakest triggered clip
# sitting next to them. Every paid tier has room for both and never needs the
# trade — Starter holds fifty triggered clips and twenty-five Highlights, and
# a queue that full is a review backlog rather than a capacity problem.
#
# This is a NARROW re-introduction of eviction, which was removed in 2026-08-03
# because a full queue silently destroying the user's existing clips is
# hostile. What makes it defensible here: it only ever displaces a triggered
# clip, only for something rated higher, only on free, only the weakest one,
# and it tells the tab it happened. See notify_clip_ready.
_HL_PRIORITY = "highlight_priority"

# WHETHER CHANNELS PAUSE WHEN THE ACCOUNT GOES QUIET (owner, 2026-10-15).
#
# The idle reaper pauses an account's channels after two hours without the
# person using the site (eight until 2026-11-19; api._IDLE_STREAM_TIMEOUT); the
# next visit resumes them. Free only. Somebody on
# Starter or Pro is paying for Highlightz to watch while they sleep — a Pro
# customer's channels sat paused while the streamer they follow went live —
# so a paid plan, trials and staff included (they resolve to one), keeps
# watching for as long as the channel is in the list. The live-slot cap still
# bounds what the box runs at once.
#
# Before this the reaper's early exit for non-paying accounts sat ABOVE its
# idle check (a leftover from when lapsing stopped everything), so the rule
# ran backwards: free never paused and paid always did.
_IDLE_PAUSE = "pauses_when_idle"

# STUDIO'S FOUR (owner, 2026-11-03), each a flag so every check reads
# limits_for() like the rest, and a trial or admin grant of Studio carries
# them too.
#   priority        FRONT OF THE LINE. Its channels may take the live slots
#                   held back from everyone else (api.acquire_live_slot), and
#                   its clips are cut ahead of the queue (main.py).
#   keep_files      Its clip videos are never cleared early to make room
#                   (files.trim_to_cap): they stay the full age ceiling.
#   no_campaign_fee The campaigns it runs carry no fee, flat or percentage
#                   (campaigns.requests.quote / pricing).
#   direct_support  A direct line to the owner, shown in Settings.
_PRIORITY = "priority"
_KEEP_FILES = "keep_files"
_NO_CAMPAIGN_FEE = "no_campaign_fee"
_SUPPORT = "direct_support"
# PRO GOES AHEAD TOO (owner, 2026-11-18: "can we make pro get priority now
# too"). When the server is busy there is one order everywhere a line forms
# (a live slot, a clip being cut, a render): Studio, then Pro, then everybody
# else. `priority` above stays Studio's alone, so "front of the line" is
# still true of exactly the plan it is sold on; `ahead` is true of every plan
# that goes before the accounts that are not paying for it, Studio included.
# uid_priority_level() turns the two into the number the code compares.
# Starter is not sold and keeps what it was sold with.
_AHEAD = "ahead"
LEVEL_NONE, LEVEL_AHEAD, LEVEL_FRONT = 0, 1, 2
# WATCHING IS METERED ON FREE (owner, 2026-11-19: "the free tiers only
# getting 5 hours a week and they can pay for more"). How many hours is the
# setting FREE_WATCH_HOURS_WEEK; what is counted and how hours are bought is
# src/billing/watch_hours.py. Every other plan watches without a meter.
_METERED = "meters_watching"

# VOD SCANS ON A PLAN WITH NO SCANNER (owner, 2026-12-26: "lets make it so
# people get 5 VOD scans a month on the basic membership"). How many past
# streams the plan may scan in any VOD_SCAN_WINDOW_S; 0 on a plan without the
# allowance. Pro and Studio have the scanner itself (`vod`) and no count; an
# account on Free still has its one free scan, and one with no plan has none
# (api._free_vod_available).
# ROLLING THIRTY DAYS, not a calendar month, for the reason the library week
# rolls: a reset on the 1st hands somebody who joins on the 28th ten scans in
# a week. Each scan comes back thirty days after it was used.
_VOD_MONTH = "vod_scans_month"
VOD_SCAN_WINDOW_S = 30 * 86400

_STANDARD = {_PRIORITY: False, _KEEP_FILES: False, _NO_CAMPAIGN_FEE: False, _SUPPORT: False,
             _AHEAD: False, _METERED: False, _VOD_MONTH: 0}

PLAN_LIMITS: dict[str, dict] = {
    # "Trial ended" was accurate while every account began with a free week.
    # It is not any more, and with free reopened nothing lands here at all —
    # the label survives for the one caller that can still reach it.
    "locked":  {"label": "No plan", "price": 0, "max_streams": 0,
                "max_pending": 0, _SUGGESTED: 0, _LIB_WEEK: 0,
                "vod": False, "uploads": False, _HL_PRIORITY: False, _IDLE_PAUSE: True,
                **_STANDARD},
    # THE FRONT DOOR. No card, no clock. Deliberately the smallest version of
    # the product that still proves it works: one channel, twenty clips in the
    # queue, and five suggested clips on top of those — see _SUGGESTED.
    "free":    {"label": "Free", "price": 0, "max_streams": 1,
                "max_pending": 20, _SUGGESTED: 5, _LIB_WEEK: 30,
                "vod": False, "uploads": False, _HL_PRIORITY: True, _IDLE_PAUSE: True,
                **{**_STANDARD, _METERED: True}},
    # WHAT FREE WAS, PAID FOR (owner, 2026-12-21: "Free will now 5$ a month
    # and the hours things will go away"). Free's numbers on purpose, so the
    # people moving from Free find what they had. Two differences, both
    # because it is paid: no weekly hour meter, and it keeps watching while
    # you are away like every paid plan (see _IDLE_PAUSE). The queue is as
    # tight as Free's, so a Highlight may still take the weakest clip's slot.
    "basic":   {"label": "Basic", "price": 5, "max_streams": 1,
                "max_pending": 20, _SUGGESTED: 5, _LIB_WEEK: 30,
                "vod": False, "uploads": False, _HL_PRIORITY: True, _IDLE_PAUSE: False,
                **{**_STANDARD, _VOD_MONTH: 5}},
    # Not sold any more (SELLABLE_PLANS); kept whole for the subscribers on it.
    "starter": {"label": "Starter", "price": 10, "max_streams": 3,
                "max_pending": 50, _SUGGESTED: 25, _LIB_WEEK: 100,
                "vod": False, "uploads": False, _HL_PRIORITY: False, _IDLE_PAUSE: False,
                **_STANDARD},
    # Pro is the tier with no ceiling on what you keep, which is most of why
    # somebody moves up from Starter.
    # Unlimited Highlight clips (owner, 2026-12-08: "let pro get unlimited
    # highlight clips from now on"); the per-channel hourly cap in
    # suggested_clips.py still bounds how fast they can arrive.
    "pro":     {"label": "Pro", "price": 25, "max_streams": 10,
                "max_pending": 200, _SUGGESTED: UNLIMITED_PENDING, _LIB_WEEK: UNLIMITED_PENDING,
                "vod": True, "uploads": True, _HL_PRIORITY: False, _IDLE_PAUSE: False,
                **{**_STANDARD, _AHEAD: True}},
    # Everything in Pro and more of it, plus the four above.
    # Unlimited too: Studio is everything in Pro and more, never less.
    "studio":  {"label": "Studio", "price": 250, "max_streams": 30,
                "max_pending": 1000, _SUGGESTED: UNLIMITED_PENDING, _LIB_WEEK: UNLIMITED_PENDING,
                "vod": True, "uploads": True, _HL_PRIORITY: False, _IDLE_PAUSE: False,
                _PRIORITY: True, _KEEP_FILES: True, _NO_CAMPAIGN_FEE: True, _SUPPORT: True,
                _AHEAD: True, _METERED: False, _VOD_MONTH: 0},
}

# PRO IS $15 A MONTH AND STUDIO $100 A YEAR (owner, 2026-12-08), each with its
# old price struck through beside it. NOT for good any more (owner,
# 2026-12-21): both go back up on PRICE_RISE_DAY, and a subscription bought
# before then keeps its price (src/dashboard/price_news.py). The numbers come from
# PRO_PRICE and STUDIO_PRICE, which scripts/pro_price_15.py and
# scripts/studio_price_100.py write in the same .env write as the new Stripe
# price, so until each runs the site says (and Stripe bills) the old one.
# Anything that is not a whole number from 1 to the old price reads as the
# old price: the page must never advertise a figure nobody chose.
PRO_LIST_PRICE = 25
STUDIO_LIST_PRICE = 250
LIST_PRICES = {"pro": PRO_LIST_PRICE, "studio": STUDIO_LIST_PRICE}


def _set_price(plan: str) -> int:
    old = LIST_PRICES[plan]
    try:
        from config.settings import settings
        v = int(getattr(settings, plan + "_price"))
    except Exception:
        return old
    return v if 1 <= v <= old else old


def _pro_price() -> int:
    return _set_price("pro")


PLAN_LIMITS["pro"]["price"] = _set_price("pro")
PLAN_LIMITS["studio"]["price"] = _set_price("studio")


def was_price(plan: str) -> int | None:
    """The price struck through beside this plan's, or None: the old price
    (Pro $25, Studio $250) while the plan sells for less."""
    old = LIST_PRICES.get(plan)
    if old is not None and PLAN_LIMITS[plan]["price"] < old:
        return old
    return None


# Every tier somebody may be PAYING for, sold or not: what entitlement, MRR and
# the webhook recognise.
PAID_PLANS = ("basic", "starter", "pro", "studio")
# What can be BOUGHT or switched to while Free is open, in the order the
# pricing shows them. Starter is out (owner, 2026-11-03); its subscribers keep
# it, but no checkout, plan switch or offer can put anyone new on it.
# ASK sellable(), NOT THIS: once Free has closed, Basic is sold too.
SELLABLE_PLANS = ("pro", "studio")
# The plan sold in Free's place from the moment Free closes.
ENTRY_PLAN = "basic"


# ── Free is closing ──────────────────────────────────────────────────────────
# One setting decides all of it (FREE_CLOSED_AT, written by
# scripts/free_to_basic.py with Basic's price id; see the note at the top).
# Read on every call, not at import, so the grace period ends by the clock
# with no restart.

def free_closed_at() -> float:
    """When Free closed, in unix seconds; 0 while it is open."""
    try:
        from config.settings import settings
        at = float(settings.free_closed_at or 0)
    except Exception:
        return 0.0
    return at if at > 0 else 0.0


def free_closed() -> bool:
    """Has Free closed to new accounts? From this moment Basic is sold in its
    place and every page says so."""
    return free_closed_at() > 0


def free_ends_at() -> float:
    """When the accounts that had Free lose it: FREE_GRACE_DAYS after it
    closed. 0 while Free is open."""
    at = free_closed_at()
    if not at:
        return 0.0
    try:
        from config.settings import settings
        days = max(0, int(settings.free_grace_days))
    except Exception:
        days = 14
    return at + days * 86400


def had_free(user: dict | None) -> bool:
    """Did this account exist when Free closed? Those are the accounts the
    two weeks are for. Compared on created_at, which every way of signing up
    records; a record without one is an old account (the same reading as
    watch_hours.grandfathered)."""
    at = free_closed_at()
    if not at or not user:
        return False
    created = user.get("created_at")
    if not isinstance(created, (int, float)) or isinstance(created, bool) or created <= 0:
        return True
    return float(created) < at


def keeps_free(user: dict | None, now: float | None = None) -> bool:
    """Is this account inside its two weeks of Free after the close?"""
    if not had_free(user):
        return False
    return (time.time() if now is None else now) < free_ends_at()


def floor(user: dict | None, now: float | None = None) -> str:
    """The plan of an account that is not paying: Free while Free is open or
    this account still has it, `locked` once it does not."""
    if not free_closed() or keeps_free(user, now):
        return FREE_PLAN
    return LOCKED_PLAN


def sellable() -> tuple:
    """What can be bought or switched to NOW, in the order the pricing shows
    it: Basic, Pro and Studio once Free has closed; Pro and Studio before."""
    return (ENTRY_PLAN,) + SELLABLE_PLANS if free_closed() else SELLABLE_PLANS


def free_state(user: dict | None, now: float | None = None) -> dict | None:
    """What the dashboard tells this account about the end of Free, or None
    when there is nothing to tell (Free is open, or the account is on a plan):
      {"ends_at", "days_left"}   on Free, inside the two weeks;
      {"ended_at"}               had Free, the two weeks are over;
      {"never": True}            signed up after Free closed.
    Each carries `entry`, the plan sold in Free's place, with its price."""
    if not user or not free_closed():
        return None
    plan = get_plan(user)
    if plan not in (FREE_PLAN, LOCKED_PLAN):
        return None
    now = time.time() if now is None else now
    entry = {"plan": ENTRY_PLAN, "label": PLAN_LIMITS[ENTRY_PLAN]["label"],
             "price": price_text(ENTRY_PLAN), "price_words": price_text(ENTRY_PLAN, "words"),
             # What the VOD screen tells an account with no plan it would get.
             "vod_scans": vod_scans_month(PLAN_LIMITS[ENTRY_PLAN])}
    if plan == FREE_PLAN:
        left = max(0.0, free_ends_at() - now)
        return {"ends_at": free_ends_at(), "days_left": int(-(-left // 86400)), "entry": entry}
    if had_free(user):
        return {"ended_at": free_ends_at(), "entry": entry}
    return {"never": True, "entry": entry}
# The column marked "Most popular" on the pricing (owner, 2026-11-03).
POPULAR_PLAN = "pro"


def uid_has_priority(uid: str) -> bool:
    """Whether this account goes to the front of the line (Studio's
    `priority`): reserved live slots, its clips cut first, its renders next.
    Never raises; a lookup failure is simply no priority."""
    if not uid:
        return False
    try:
        from src.auth import users as user_store
        return bool(limits_for(user_store.get_by_id(uid)).get(_PRIORITY))
    except Exception:
        return False


def uid_priority_level(uid: str) -> int:
    """This account's place in the line when the server is busy: 2 Studio
    (the front), 1 Pro (ahead of everybody who is not paying for it), 0
    everyone else. Trials, staff and admin grants resolve to a plan like
    everything else, so they stand where that plan stands. Never raises; a
    lookup failure is simply the back of the line."""
    if not uid:
        return LEVEL_NONE
    if uid_has_priority(uid):
        return LEVEL_FRONT
    try:
        from src.auth import users as user_store
        return LEVEL_AHEAD if limits_for(user_store.get_by_id(uid)).get(_AHEAD) else LEVEL_NONE
    except Exception:
        return LEVEL_NONE


def next_plan(plan: str) -> str | None:
    """The tier an upgrade prompt offers from this one: always one that is on
    sale (so never Starter), None from the top. Free, Basic and Starter move
    to Pro, Pro to Studio. "locked" maps like free so no account loses its
    prompt, until Free has closed: then an account with no plan is offered
    Basic, the way in."""
    if plan == LOCKED_PLAN and free_closed():
        return ENTRY_PLAN
    return {"locked": "pro", "free": "pro", "basic": "pro", "starter": "pro", "pro": "studio"}.get(plan)
# What a legacy ($15-era, single-price) subscriber actually pays. Their price
# id predates the tiers and is not stored on the record, so the admin MRR
# used to leave them out and call itself a floor. Owner (2026-09-16): count
# them at $15 so the figure is the real MRR. Change here if Stripe says
# otherwise — nothing else hard-codes it.
LEGACY_PRICE = 15
DEFAULT_PLAN = FREE_PLAN


# ── How often a plan is billed ───────────────────────────────────────────────
# Studio became a YEARLY subscription at the same $250 (owner, 2026-11-24).
# Every page that prints a price reads the period from here, so the words can
# never say "a year" while Stripe bills a month, or the other way round: the
# setting is written by scripts/setup_studio_yearly.py in the same step as the
# yearly price id, and until then Studio is the monthly plan it always was.
PERIODS = ("month", "year")


def period(plan: str) -> str:
    """'month' or 'year': how often this plan is billed for a NEW subscriber.
    Only Studio can be yearly (STUDIO_INTERVAL); everything else is monthly.
    Someone already on Studio monthly keeps it (STRIPE_PRICE_ID_STUDIO_MONTHLY)."""
    if plan == "studio":
        try:
            from config.settings import settings
            v = str(settings.studio_interval or "").strip().lower()
        except Exception:
            v = ""
        return v if v in PERIODS else "month"
    return "month"


def price_text(plan: str, style: str = "slash") -> str:
    """A plan's price with its period, the one way every page writes it.
      slash  "$25/month"   "$250/year"
      words  "$25 a month" "$250 a year"
      short  "$25/mo"      "$250/yr"
    """
    price = PLAN_LIMITS[plan]["price"]
    per = period(plan)
    if style == "words":
        return f"${price} a {per}"
    if style == "short":
        return f"${price}/" + ("yr" if per == "year" else "mo")
    return f"${price}/{per}"


def was_text(plan: str, style: str = "slash") -> str:
    """The struck-through price in price_text's styles, or "" when there is none."""
    was = was_price(plan)
    if was is None:
        return ""
    per = period(plan)
    if style == "words":
        return f"${was} a {per}"
    if style == "short":
        return f"${was}/" + ("yr" if per == "year" else "mo")
    return f"${was}/{per}"


def billed_monthly(user: dict) -> float:
    """What a paying subscriber is charged a month, for MRR.

    Stripe's own figure when the webhook or the hourly sweep has recorded it
    (`monthly_price`, from stripe_billing.monthly_amount). Before either has,
    the list price of the stored tier, or LEGACY_PRICE for a pre-tiers
    subscriber with no stored tier.

    The stored tier alone is not enough (2026-10-28): the webhook maps the
    legacy $15 price id to 'pro', so a grandfathered subscriber whose
    subscription sent any event since then reads as Pro, and the MRR priced
    them at $25. Entitlement and price are different questions.
    """
    m = user.get("monthly_price")
    if isinstance(m, (int, float)) and not isinstance(m, bool) and m >= 0:
        return float(m)
    stored = user.get("plan")
    if stored in PAID_PLANS:
        # A yearly list price is a twelfth of itself a month. (Best effort:
        # an old monthly Studio subscriber read before Stripe's figure is
        # recorded is under-counted until the hourly sweep writes it.)
        price = float(PLAN_LIMITS[stored]["price"])
        return round(price / 12, 2) if period(stored) == "year" else price
    return float(LEGACY_PRICE)

# The pending-clip cap for admins: effectively none.
#
# Statuses that mean "this person is currently paying us" (or has been granted
# the equivalent). Anything else — none, inactive, expired, cancelled, a typo
# from a future Stripe change — falls through to free rather than to paid,
# because failing open on billing is the expensive direction.
ACTIVE_STATUSES = ("active", "trialing")

# Stripe states that mean "we are still trying to collect", NOT "they left".
#
#   past_due   — a charge failed and Stripe is retrying. Smart Retries run for
#                up to about two weeks before giving up.
#   incomplete — the FIRST payment has not confirmed yet. This is the normal
#                opening state for 3DS/SCA cards: the customer clicks subscribe,
#                Stripe sends `incomplete`, then `active` seconds later.
#
# Both used to fall through to `locked` — zero streams — and fire a "your
# subscription has ended" toast. For past_due that cut off a customer we were
# still billing, for the whole retry window. For incomplete it told somebody
# their subscription had ended *while they were buying it*.
#
# This was not always so harsh, and nobody changed the billing code to make it
# so: before the trial cutover, a non-active status landed on `free` (one
# stream). Adding `locked` turned a soft landing into a total shutout for every
# status in this list.
#
# `unpaid` and `incomplete_expired` are deliberately NOT here — those are Stripe
# having given up, which is a real end.
#
# WHAT THIS LIST STILL MEANS, AND WHAT IT STOPPED MEANING (owner, 2026-11-16:
# "for the people whose cards are failing we need to do something about that
# so they don't have access to the site"). Both statuses are still "Stripe
# holds a subscription for them": nobody is told their subscription ENDED and
# nobody is sold a second one. But `past_due` no longer keeps the plan. See
# CARD_FAILING below: a failing card is on Free until the charge goes through.
GRACE_STATUSES = ("past_due", "incomplete")

# A CARD THAT IS FAILING DOES NOT KEEP THE PLAN. Until 2026-11-16 a past_due
# subscriber kept the tier they were being billed for through the whole of
# Stripe's retry window, on the reasoning above ("a customer we were still
# billing"). In practice that is weeks of Pro for nothing: on that date two
# accounts were past due and running ten-channel plans. The owner's decision
# reverses it: no payment, no paid plan. They land on Free like anybody who is
# not paying, their stored tier is KEPT, and the moment Stripe collects the
# status goes back to `active` and get_plan returns the tier again. What the
# server does to their channels meanwhile (held, not deleted) is in
# api._enforce_stream_limit.
CARD_FAILING = "past_due"


# Where an account has got to on the way from "connected Twitch" to "paying",
# newest stage last. Lives here rather than in the admin panel because the
# diagnostic script and the panel must never disagree about what stage somebody
# is at — that is precisely the confusion this exists to end.
#
# STAGE IS NOT THE SAME QUESTION AS PLAN. get_plan answers "what may they do";
# this answers "how far did they get, and is that where they meant to stop".
FUNNEL_STAGES = (
    "staff",             # admin/trainer — never in the funnel
    "legacy",            # pre-cutover account on its own terms
    "signed_up",         # connected Twitch, on the free tier
    "checkout_started",  # reached Stripe's card form, no subscription yet
    "checkout_dropped",  # a Stripe customer exists but no subscription
    "trialing",          # card on file, not yet charged
    "paying",            # charged
    "past_due",          # card failing, Stripe retrying
    "lapsed",            # had access, does not now
)

FUNNEL_LABELS = {
    "staff":            "Staff",
    "legacy":           "Legacy account",
    # NOT "never opened checkout". That wording is left over from when free
    # was closed and a signup with no payment really was an incomplete
    # journey. Free is a real tier now, so this is where a lot of people are
    # MEANT to end up — describing it as a failure to pay is both wrong and
    # the reason the admin table was flagging healthy accounts.
    "signed_up":        "On the free tier",
    "checkout_started": "Left at the card form",
    "checkout_dropped": "Checkout abandoned",
    "trialing":         "On trial",
    "paying":           "Paying",
    "past_due":         "Card failing",
    "lapsed":           "Lapsed",
}


# The stages that mean somebody set out to pay and did not arrive. These are
# the rows worth a second line in the admin table and the ones the "Stalled"
# chip is for.
#
# `signed_up` IS DELIBERATELY NOT HERE. It was, while free was closed: an
# account that had signed up and not paid had nothing, so it was a stall. Now
# it is the free tier working as intended, and leaving it in meant every
# healthy free user carried a "never opened checkout" note and flooded the one
# list you go to when somebody says they paid and have no access.
FUNNEL_STALLED = ("checkout_started", "checkout_dropped")


def funnel_stage(user: dict | None) -> str:
    """How far this account got. See FUNNEL_STAGES.

    Reads only local state, so it is cheap enough for a table of every user and
    truthful about what the APP believes. When the app and Stripe disagree —
    the paid-but-locked-out case — this reports the app's side, which is the
    side the customer is experiencing. scripts/why_no_access.py is the tool
    that compares the two.
    """
    if not user:
        return "signed_up"
    if user.get("is_admin") or user.get("is_labeler"):
        return "staff"
    status = user.get("subscription_status") or "none"
    if status == "trialing" and trial_expired(user):
        # A finished trial is not a trial in flight. Left as "trialing" it
        # inflates the trialing count in the funnel with people who are no
        # longer converting, and hides them from the lapsed bucket where the
        # follow-up actually belongs.
        status = "expired"
    if status == "trialing":
        return "trialing"
    if status == "active":
        return "paying"
    if status in GRACE_STATUSES:
        # incomplete means the FIRST payment never confirmed — they are still
        # inside checkout, not a customer whose card started failing later.
        return "past_due" if status == "past_due" else "checkout_dropped"
    # No access. Which kind of no-access is the interesting part.
    if user.get("grandfathered") or user.get("pre_card_cutover"):
        # Their terms are frozen; "lapsed" would read as something we should
        # chase, and they may be sitting exactly where they intend to.
        return "legacy"
    if user.get("stripe_customer_id"):
        return "lapsed" if status in ("canceled", "inactive", "expired") \
            else "checkout_dropped"
    if user.get("checkout_started_at"):
        return "checkout_started"
    return "signed_up"


def trial_expired(user: dict | None, now: float | None = None) -> bool:
    """Has this user's trial run out?

    THE ONE PLACE THAT DECIDES. This condition used to live only inside the
    dashboard auth middleware, which runs on the REQUESTING user — so it only
    ever fired when the trialing user themselves made a request. Somebody whose
    trial ended and who never came back was exactly the person it never ran
    for, and their stored status stayed `trialing` indefinitely: the admin table
    read "Trial ends" against a date already in the past, and get_plan below
    still resolved them to pro.

    `trial_ends_at > 0` IS LOAD-BEARING, not a tidy-up — the same trap the
    middleware documents. `_ends_at` is 0 for "we do not know when this ends",
    and a bare `ends_at < now` reads 0 as "expired in 1970", so it would expire
    every trial with no stored end date. That shape is not hypothetical: a
    card-up-front Stripe trial whose webhook has not landed yet, or landed
    without a trial_end, has exactly it. Expiring those would revoke a customer
    at the instant they paid.

    Failing open is right here regardless. A trialing status with no end date
    means we do not know when it ends; Stripe does, and it holds their card.
    """
    if not user or user.get("subscription_status") != "trialing":
        return False
    ends_at = float(user.get("trial_ends_at") or 0)
    if ends_at <= 0:
        return False
    return (time.time() if now is None else now) >= ends_at


def get_plan(user: dict | None) -> str:
    """Resolve the effective plan for a user dict (public or full)."""
    if not user:
        # No user in hand — a deleted account still holding a live session, or a
        # lookup that missed. The least access, not the free tier: both real
        # callers pass get_by_id(uid), which returns None exactly when the
        # account is gone, and handing that case a stream slot is failing open
        # on billing. (An empty dict is falsy and lands here too, which is the
        # correct answer for it.)
        return LOCKED_PLAN
    if user.get("is_admin") or user.get("is_labeler"):
        return "pro"

    status = user.get("subscription_status")
    if status == "trialing" and trial_expired(user):
        # The trial is over. Before this line the answer here was "pro" until
        # the user next made a request and the middleware rewrote their stored
        # status — so anything that reads limits WITHOUT them making a request
        # (the admin table, the background per-plan caps) kept treating a
        # finished trial as Pro.
        status = "expired"
    if status == "trialing":
        # A trial granted with an explicit tier honours it, so an admin can comp
        # someone Starter for a month. Without one it stays Pro — that is the
        # original behaviour (a trial showcases the full product), and it is
        # what every trial granted before tiers were selectable resolves to.
        plan = user.get("plan")
        return plan if plan in PAID_PLANS else "pro"
    if status == CARD_FAILING:
        # The card is failing: Free until the charge goes through (owner,
        # 2026-11-16; see CARD_FAILING). The stored tier is untouched, so
        # `active` brings it straight back.
        return floor(user)
    if status in GRACE_STATUSES:
        # `incomplete`: the FIRST payment has not confirmed. Somebody who
        # already holds a tier keeps it for the seconds a 3DS confirmation
        # takes. With no stored tier nobody has paid anything, and granting
        # access here would hand Pro to anyone who opens a checkout and
        # abandons it, for the ~23 hours Stripe waits before
        # `incomplete_expired`.
        plan = user.get("plan")
        if plan in PAID_PLANS:
            return plan
        return floor(user)
    if status != "active":
        # Never subscribed, cancelled, lapsed, or a finished trial — all four
        # land on free now, which is the whole point of reopening it.
        #
        # This used to read `FREE_PLAN if user.get("grandfathered") else
        # LOCKED_PLAN`, because free was legacy-only and a new account that had
        # not paid was meant to have nothing. With free as the front door the
        # distinction is gone: `grandfathered` no longer changes what anybody
        # may do. The flag is left on the accounts that carry it — funnel_stage
        # still reads it to avoid chasing legacy users as "lapsed" — but no
        # access decision depends on it any more.
        #
        # FREE HAS A FLOOR UNDER IT NOW (2026-12-26). While Free is open, or
        # this account is inside its two weeks, that is still Free. After
        # that, and for every account created after the close, it is
        # `locked`: see floor().
        return floor(user)

    plan = user.get("plan")
    if plan in PAID_PLANS:
        return plan
    return LEGACY_PAID_PLAN     # grandfathered $15-era subscriber


def limits_for(user: dict | None) -> dict:
    """The limits actually in force for this user.

    ADMINS HAVE NO PENDING-CLIP CAP. Everything that enforces the cap —
    pending_room() before the Twitch clip is created, the second check in
    notify_clip_ready, the queue meter and the /me payload — reads it from
    here, so lifting it in this one place lifts it everywhere rather than
    leaving a path that still refuses at 200.

    Done here rather than by giving admins their own entry in PLAN_LIMITS: the
    plan NAME is load-bearing elsewhere (billing copy, upgrade prompts,
    is_paid, the Stripe reconciler all switch on it), and inventing an "admin"
    plan would make every one of those places grow a case for a plan nobody is
    billed for. get_plan() keeps saying "pro" and only the number changes.

    Returns a COPY. PLAN_LIMITS holds one shared dict per plan, so building the
    override by mutating the value would rewrite the cap for every pro user on
    the box, permanently and invisibly.
    """
    limits = PLAN_LIMITS[get_plan(user)]
    if user and user.get("is_admin"):
        # Both ceilings, not just the queue. An admin who could not keep a clip
        # because of a weekly library cap would be blocked from the exact thing
        # staff do most — working through a real queue to check the product.
        return {**limits, "max_pending": UNLIMITED_PENDING,
                _LIB_WEEK: UNLIMITED_PENDING}
    return limits


def pauses_when_idle(user: dict | None) -> bool:
    """May the idle reaper pause this account's channels? Free and locked yes;
    Starter and Pro (paid, comped, trialing, in a payment grace period) and
    staff no. See _IDLE_PAUSE."""
    return bool(limits_for(user).get(_IDLE_PAUSE, True))


def is_paid(user: dict | None) -> bool:
    """Whether this user is on a paying tier. Use for upgrade prompts — NOT for
    access control, which should ask limits_for() what is actually allowed."""
    return get_plan(user) in PAID_PLANS
