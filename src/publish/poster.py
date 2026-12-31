"""Posts a queued clip to every platform its owner has connected.

A few accounts at a time, and within one account one item and one platform at
a time, on the event loop. That is deliberate for a 1-vCPU box that is also
scoring live streams: the uploads are network-bound and stream from disk in
1 MB blocks, so they cost almost no CPU, and the cap means a burst of due posts
cannot open twenty upload sockets at once. It was strictly one at a time until
TikTok could be scheduled (2026-12-31): a TikTok post waits up to three minutes
for TikTok to finish with the video, and one person's wait must not make
everybody else's six o'clock post late.

The outcome of every attempt is written to the item's `results` BEFORE the
next platform is tried, and each write is broadcast, so a tab watching the
card sees "Posting to YouTube… ✓ Posted · Posting to TikTok…" as it
happens, and a restart mid-item loses at most the platform in flight — which
is then simply retried, because a platform is only skipped once its result
says `posted`.

`notify` is how the poster reaches the sockets without importing the
dashboard (which imports the queue); api.py passes `broadcast`.
"""

from __future__ import annotations

import asyncio
import time
from typing import Awaitable, Callable

import structlog

from src.publish import connections, providers, schedule as sched

log = structlog.get_logger(__name__)

Notify = Callable[[dict, str | None], Awaitable[None]]      # user id, or None for every socket

# How many accounts the due-time worker posts for at once (see above).
ACCOUNTS_AT_ONCE = 3

# Items being posted right now, so a "Post now" click during the worker's
# pass (or two clicks) cannot upload the same clip twice.
_inflight: set[str] = set()


def _open_to(user_id: str) -> Callable[[str], bool]:
    """Is this platform open to this account? (src/publish/release.py:
    PUBLIC_PLATFORMS for ordinary accounts, every configured one for staff
    and early-access accounts.) An account that cannot be looked up is
    treated as an ordinary one."""
    from src.publish import release
    try:
        from src.auth import users as user_store
        user = user_store.get_by_id(user_id)
    except Exception as exc:
        log.warning("poster_account_lookup_failed", error=str(exc)[:120])
        user = None
    return lambda platform: release.open_for(platform, user)


def tiktok_approved(item: sched.Item) -> bool:
    """Has the person made TikTok's choices for THIS video, for the TikTok
    account connected now? Made on the posting screen (post it now) or on the
    clip's panel in the Scheduler (post it at its time). The scheduled ones
    carry the account they were made for: what was agreed for one account must
    not go out on another connected since."""
    chose = item.options.get("tiktok") or {}
    if not chose:
        return False
    meant_for = chose.get("account_id")
    if not meant_for:
        return True
    conn = connections.get(item.user_id, "tiktok")
    return bool(conn and conn.account_id == meant_for)


def _tiktok_needs(item: sched.Item | None) -> str:
    """What a card that asks for TikTok is still waiting for, "" if nothing.
    Only for an account that has TikTok connected: without that it is a card
    its owner posts by hand, as it always was."""
    if item is None or "tiktok" not in item.platforms or "tiktok" in item.results:
        return ""
    conn = connections.get(item.user_id, "tiktok")
    if conn is None or not _open_to(item.user_id)("tiktok"):
        return ""
    if conn.last_error:
        return "Not posted: TikTok needs reconnecting. Connect it in Settings, then press Retry."
    if not item.options.get("tiktok"):
        return "Not posted: choose who can see it on TikTok, then press Retry."
    if not tiktok_approved(item):
        return ("Not posted: a different TikTok account is connected now. Choose who can "
                "see it on this one, then press Retry.")
    return ""


def auto_platforms(item: sched.Item) -> list[str]:
    """The platforms this item will be posted to by the server: chosen on
    the card AND connected AND open to this account AND not already posted.

    OPEN TO THIS ACCOUNT (owner, 2026-11-19: "make sure instagram is off for
    users since it is not complete"). Connecting a platform that is not
    public yet was always refused, and so was "Post now". But the gate was at
    those two doors only. An account that ALREADY held a connection (made
    while it was an early-access tester, or while the platform was briefly
    public) kept being posted to by everything that comes through here: the
    due-time worker, Autopilot's queue, a retry, "Post" on a queue card. This
    is the one place all of those ask, so this is where it is closed. Staff
    and early-access accounts are open to everything configured, as
    everywhere, so testing and the platforms' own app reviews keep working."""
    connected = connections.connected_platforms(item.user_id)
    done = item.posted_on()
    is_open = _open_to(item.user_id)
    # TIKTOK NEEDS THE PERSON'S OWN CHOICES FOR EACH VIDEO. Its Direct Post
    # rules put them (who can view, comments/duets/stitches, commercial-content
    # disclosure, the music-usage agreement) on the person, every time. An item
    # carries `options["tiktok"]` only when they made them for this clip: on the
    # posting screen, or on its panel in the Scheduler (owner, 2026-12-31:
    # "everyone on the pro ... scheduling to yt and tiktok"). Without them
    # TikTok is skipped here: by the due-time worker, by a retry, by a "Post
    # now" on a queue card. Autopilot has nobody to ask, so never TikTok.
    return [p for p in item.platforms
            if p in connected and p not in done and is_open(p)
            and (p != "tiktok" or tiktok_approved(item))]


async def _say(notify: Notify | None, item: sched.Item) -> None:
    if notify is None:
        return
    try:
        await notify({"event": "schedule_updated", "item": item.public()}, item.user_id)
    except Exception as exc:                        # a dead socket is not a failed post
        log.warning("poster_notify_failed", error=str(exc))


async def _campaign_entry(item: sched.Item, platform: str, notify: Notify | None) -> None:
    """A post that landed for a campaign is an entry in it: the campaign keeps
    its own copy (src/campaigns/results), so tidying the queue or deleting the
    clip cannot take it off the leaderboard. Every board shows entrants, so
    every tab that can see the marketplace re-reads it. Never raises: the post
    is out, and an exception here would mark it failed and post it again."""
    try:
        from src.campaigns import results
        results.record_entry(item, platform)
    except Exception:
        log.exception("campaign_entry_not_recorded", item=item.id, platform=platform,
                      campaign=item.campaign_id)
        return
    if notify is not None:
        try:
            await notify({"event": "campaigns_changed"}, None)
        except Exception as exc:
            log.warning("poster_notify_failed", error=str(exc))


async def post_item(item: sched.Item, notify: Notify | None = None) -> sched.Item | None:
    """Post one item to every platform it is due on. Returns the item as it
    stands afterwards, or None if there was nothing to do."""
    from src.uploads import library as upload_lib

    targets = auto_platforms(item)
    if not targets or item.id in _inflight:
        return None
    _inflight.add(item.id)
    uid = item.user_id
    try:
        up = upload_lib.get(item.upload_id, uid)
        path = upload_lib.path_for(up) if up else None
        if not path or not path.exists():
            for p in targets:
                item = sched.mark_result(item.id, uid, p, sched.R_FAILED,
                                         error="The clip's file is no longer on the server.")
            await _say(notify, item)
            return item
        size = path.stat().st_size

        for p in targets:
            provider = providers.get(p)
            conn = connections.get(uid, p)
            if provider is None or conn is None:
                continue
            item = sched.mark_result(item.id, uid, p, sched.R_POSTING)
            await _say(notify, item)
            try:
                await providers.ensure_fresh(provider, conn)
                # Only when there ARE some: a provider that never asked (YouTube,
                # Instagram) keeps its old signature.
                extra = {"options": item.options[p]} if item.options.get(p) else {}
                res = await provider.post(conn, path, size, item.caption, item.fmt,
                                          item.duration_s, **extra)
                item = sched.mark_result(item.id, uid, p, sched.R_POSTED, url=res.url,
                                         remote_id=res.remote_id, note=res.note)
                log.info("post_published", item=item.id, platform=p, url=res.url)
                if item.campaign_id:
                    await _campaign_entry(item, p, notify)
            except providers.ProviderError as exc:
                item = sched.mark_result(item.id, uid, p, sched.R_FAILED,
                                         error=exc.message, retryable=exc.retryable)
                if exc.reauth:
                    connections.set_error(uid, p, exc.message)
                    if notify is not None:
                        await notify({"event": "publish_connections_changed"}, uid)
                log.warning("post_failed", item=item.id, platform=p, error=exc.message,
                            reauth=exc.reauth, retryable=exc.retryable)
            except Exception as exc:                # a bug must not stall the queue
                item = sched.mark_result(item.id, uid, p, sched.R_FAILED,
                                         error=f"Unexpected error: {exc}"[:300],
                                         retryable=True)
                log.exception("post_crashed", item=item.id, platform=p)
            await _say(notify, item)
        # A card can ask for TikTok and be missing what TikTok needs while the
        # rest of it goes out. It used to read "Posted" with TikTok left out and
        # nothing said; now that line says what it is waiting for.
        why = _tiktok_needs(item)
        if why:
            item = sched.mark_result(item.id, uid, "tiktok", sched.R_FAILED, error=why)
            await _say(notify, item)
        return item
    finally:
        _inflight.discard(item.id)


async def post_due(notify: Notify | None = None, now: float | None = None) -> int:
    """One pass of the worker: post everything that is due and has somewhere
    to go. Returns how many items were attempted."""
    waiting: dict[str, list[sched.Item]] = {}
    for item in sched.due_for_posting(now):
        if not auto_platforms(item):
            continue
        if item.status == sched.FAILED and not _retry_due(item, now):
            continue
        waiting.setdefault(item.user_id, []).append(item)
    gate = asyncio.Semaphore(ACCOUNTS_AT_ONCE)

    async def one_account(items: list[sched.Item]) -> int:
        n = 0
        async with gate:
            for item in items:
                # It may have waited behind others: removed, moved to another
                # time or already posted by hand in the meantime is not posted.
                clock = time.time() if now is None else now
                if (sched.get(item.id, item.user_id) is not item or not 0 < item.due_at <= clock
                        or item.status not in (sched.PENDING, sched.FAILED)):
                    continue
                try:
                    await post_item(item, notify)
                except Exception:               # one account's trouble is not everybody's
                    log.exception("post_item_crashed", item=item.id)
                n += 1
        return n

    return sum(await asyncio.gather(*(one_account(v) for v in waiting.values())))


RETRY_AFTER_S = 15 * 60


def _retry_due(item: sched.Item, now: float | None) -> bool:
    """Whether a FAILED item gets another automatic go: only if every
    failure was the retryable kind (a quota, a 5xx — never "the caption is
    too long"), only every RETRY_AFTER_S so a used-up quota is not hammered
    every 30 seconds, and only inside the same grace window a reminder gets.
    Past that the card's Retry button is the way back."""
    now = time.time() if now is None else now
    # Only where it could go again by itself: a card still waiting for its TikTok
    # choices must not cost the YouTube half its retry.
    again = auto_platforms(item)
    failed = [r for p, r in item.results.items() if p in again and r.get("status") == sched.R_FAILED]
    if not failed or not all(r.get("retryable") for r in failed):
        return False
    if now > item.due_at + sched.GRACE_S:
        return False
    return now - max(r.get("at", 0) for r in failed) >= RETRY_AFTER_S


def start_now(item: sched.Item, notify: Notify | None = None) -> bool:
    """Kick a post off in the background for a "Post now" click. False if
    there is nothing to post (no connected platform left)."""
    if not auto_platforms(item) or item.id in _inflight:
        return False
    asyncio.create_task(post_item(item, notify), name=f"post-{item.id}")
    return True
