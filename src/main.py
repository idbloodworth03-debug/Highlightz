"""
Highlightz — single-process entry point.

Runs concurrently:
  - FastAPI dashboard (uvicorn)
  - Redis pub/sub listener → spawns StreamWorkers
  - Inline clip processor loop (no separate worker process needed)
"""

import asyncio
import collections
import json
import time
import structlog
import uvicorn
from redis.asyncio import from_url as redis_from_url

from config.settings import settings
from src.dashboard import api as dashboard_api
from src.autopilot import runner as _autopilot_runner
from src.ingestion import headroom as _headroom
from src.maintenance import loop_profile as _loop_profile
from src.dashboard.api import app as dashboard_app
from src.ingestion.stream_worker import StreamWorker, WorkerConfig
from src.ingestion.platform.twitch import TwitchPlatform
from src.ingestion.platform.youtube import YouTubePlatform
from src.ingestion.platform.kick import KickPlatform
from src.chat.platform import kick_events as _kick_events
from src.queue.job_queue import JobQueue
from src.processor.clip_processor import ClipProcessor, PendingTwitchClip, TwitchAuthExpiredError
from src.output import twitch_clips

log = structlog.get_logger(__name__)

# A tally of channels Twitch refuses to clip, so 'is this everywhere or one
# channel' is answerable without knowing which day to grep.
from src.stats import clip_refusals as _refusals  # noqa: E402

from src.ingestion import workers as _ingest_workers  # noqa: E402
from src.ingestion.workers import (  # noqa: E402,F401
    PLATFORM_MAP, SHARED_BUFFERS, _worker_instances, _workers,
    reap_orphan_capture_task, spawn_worker, stop_worker)

_queue: JobQueue | None = None


# ── Open files, and coming back from a freeze ────────────────────────────────
#
# THE 2026-10-29 FREEZE. Every connection, pipe and file the server holds is
# one descriptor, and a systemd service starts with a soft limit of 1024. That
# evening Kick's chat webhooks (one POST per message, 13 channels, 20-45k per
# 10 minutes) outran the server, the requests in flight piled up past 1024, and
# accept() failed with EMFILE ~13,000 times in 15 minutes: the site answered
# nobody until the box was rebooted. The process never died, so Restart=always
# never fired. Three guards: this limit, the Kick fast path in front of the
# site's middleware (api.KickWebhookFastPath), and deploy/healthcheck.sh, which
# restarts the service when /health stops answering and leaves a marker that
# the next start reports (an error, so it reaches the owner's alert email).

NOFILE_TARGET = 65536
HEALTH_MARKER = "health_restart.json"      # in local_storage_path, from healthcheck.sh


def raise_open_file_limit(target: int = NOFILE_TARGET) -> tuple[int, int]:
    """Raise this process's soft open-file limit to `target`, or to the hard
    limit if that is lower. Any process may raise its soft limit up to its
    hard one (production's is 524288), so this needs no unit change. Never
    lowers it and never raises: returns the (soft, hard) now in force, or
    (-1, -1) if it could not be read."""
    try:
        import resource
        soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
        want = target if hard == resource.RLIM_INFINITY else min(target, hard)
        if soft != resource.RLIM_INFINITY and soft < want:
            resource.setrlimit(resource.RLIMIT_NOFILE, (want, hard))
        return resource.getrlimit(resource.RLIMIT_NOFILE)
    except Exception:
        return (-1, -1)


def take_health_restart_marker(folder: str | None = None) -> dict | None:
    """The note healthcheck.sh leaves when it restarted a server that had
    stopped answering: read once, then removed. None when there is none."""
    from pathlib import Path
    path = Path(folder or settings.local_storage_path) / HEALTH_MARKER
    try:
        text = path.read_text()
    except FileNotFoundError:
        return None
    except Exception:
        text = ""
    try:
        path.unlink()
    except Exception:
        pass
    try:
        data = json.loads(text)
    except ValueError:
        data = {}
    return data if isinstance(data, dict) else {}


# ── Worker management ─────────────────────────────────────────────────────────
# spawn_worker, stop_worker, the registries and the orphan reaper live in
# src/ingestion/workers.py since 2026-11-18 (THE SPLIT, stage 2: an ingest
# worker process runs them too, and it cannot import this file). The names
# are imported at the top, so main.spawn_worker is still this function and
# restore_streams / listen_for_new_streams below call it as before.

async def restore_streams(skip=None) -> int:
    """At startup, start a worker for every saved channel except paused ones.

    Paused channels used to be started too. The worker then overwrote the
    record's "paused" with "offline" or "live", which the user's tab showed,
    and a live one took a live slot and spawned its capture. Five minutes
    later the idle reaper found them unpaused and paused them all again, at
    once. That burst was the "Unclosed client session" x15 in the first alert
    email, a few minutes after a deploy (2026-10-20). It happened on every
    deploy.

    Skipping them changes nothing else. _paused_users is rebuilt from the same
    records, so the user's next visit resumes them, and the reaper's first pass
    resumes the channels of a paid account.
    """
    n = 0
    for stream in list(dashboard_api._streams.values()):
        if stream.get("status") == "paused":
            continue
        if skip is not None and skip(stream.get("channel", "")):
            continue                # THE SPLIT: a worker process is sent this one
        await spawn_worker(stream["channel"], stream.get("platform", "twitch"),
                           stream.get("user_id", ""), stream.get("preset", "default"))
        n += 1
    return n


# ── Redis pub/sub listener ────────────────────────────────────────────────────

async def listen_for_new_streams(redis) -> None:
    pubsub = redis.pubsub()
    await pubsub.subscribe("superclipbot:new_streams", "superclipbot:remove_streams")
    log.info("listening_for_stream_registrations")
    async for message in pubsub.listen():
        if message["type"] != "message":
            continue
        try:
            payload = json.loads(message["data"])
            channel_name = message["channel"]
            if channel_name == "superclipbot:new_streams":
                msg_user_id = payload.get("user_id", "")
                if msg_user_id:
                    from src.auth import users as _user_store
                    if not _user_store.get_by_id(msg_user_id):
                        log.warning("stream_msg_unknown_user", user_id=msg_user_id)
                        continue
                await spawn_worker(
                    payload["channel"],
                    payload.get("platform", "twitch"),
                    msg_user_id,
                    payload.get("preset", "default"),
                )
            elif channel_name == "superclipbot:remove_streams":
                await stop_worker(payload["channel"], payload.get("user_id", ""))
        except Exception as exc:
            log.error("stream_registration_error", error=str(exc))


# ── Inline clip processor loop ────────────────────────────────────────────────

# A clip job targets a specific moment that Twitch's capture buffer only holds
# for ~60s. Past that the POST /clips either grabs the wrong window (still live)
# or 404s "Channel offline." (stream ended). 90s gives the processor headroom for
# normal jitter while guaranteeing a backlog can never replay stale moments.
MAX_CLIP_JOB_AGE_SECS = 90.0


# Backoff for when REDIS is unreachable. blpop normally blocks for its timeout,
# so a healthy idle loop spins about five times a minute. When Redis is down it
# raises immediately instead, and without a pause the loop retried 6,500 times a
# second in testing, writing a full traceback each time — on a 1vCPU box that is
# CPU starvation and a disk-filling log, from a Redis blip.
_QUEUE_RETRY_START = 1.0
_QUEUE_RETRY_MAX   = 30.0


# Channels currently backed off because Twitch automod refused the clip title.
# {channel: unix_ts_when_we_try_again}
#
# WHY A BACKOFF AND NOT A STOP. The rejected title is the BROADCASTER'S stream
# title, not ours — Helix Create Clip takes only a broadcaster_id. So it fails
# identically on every attempt while that title stands, and starts working the
# moment they rename the stream. Stopping the channel would strand a user whose
# streamer fixes it two minutes later; retrying every trigger burnt 265 attempts
# in six hours on a box that is CPU-bound at six concurrent streams, each one
# costing a post-roll sleep and a slot on the serial processor.
_TITLE_AUTOMOD_BACKOFF_S = 600.0
_title_automod_until: dict[str, float] = {}

# Same shape, different cause: Twitch refusing to classify the broadcast. SHORTER
# than the automod window because the two clear differently — an automod title
# stays wrong until the streamer renames the stream, while classification often
# resolves by itself a minute or two into a broadcast. Five minutes is long
# enough to stop burning a post-roll sleep and a Helix call on every trigger,
# short enough that a channel which sorts itself out is clipping again soon.
_CLASSIFICATION_BACKOFF_S = 300.0
_classification_until: dict[str, float] = {}


async def _tell_refused(user_id: str) -> None:
    """Push the refusal notice to a user's open tabs.

    The `clip_failed` toast beside each of these callers is a one-off message
    that scrolls away; this is what keeps the standing banner on their screen
    honest. Both exist because the toast fires once per backoff window and the
    banner has to still be there ten minutes later when they come back and
    wonder why the queue is empty.

    Never fatal. A diagnostic notice is not worth taking the clip processor
    down for, which is the same rule the tally itself follows.
    """
    if not user_id:
        return
    try:
        await dashboard_api.broadcast({"event": "refusals_changed"},
                                      user_id=user_id)
    except Exception:
        pass


# ── Twitch clips Twitch is still making, finished OFF the queue ──────────────
#
# Since 2026-10-23. The queue below runs one job at a time for every account,
# channel and platform. It used to wait inside each Twitch job for Get Clips to
# show the clip (~50s when Twitch never makes it), and on 2026-10-23 a bad hour
# on jynxzi held the whole line for 29 minutes: waits reached 90s, and 9
# moments on three channels were dropped as stale. Now the queue stops at
# Create Clip (the time-critical call), hands the rest to a task here, and
# starts the next job at once. A lost clip now costs only itself.
#
# What the queue did after the poll happens here, through the same helpers,
# so the two paths cannot drift: refusals cleared and announced, the clip
# stored and announced, the failure logged and toasted, the file discarded
# unless kept.
_POLL_SLOTS = 6            # Get Clips polls at once: 6 x 24 calls a minute at most
_FINISH_TIMEOUT_S = 120.0  # get_clip gives up by itself after ~50s; this is the net
_finishing: set[asyncio.Task] = set()       # strong refs: a bare task can be collected
# user_id -> clips created on Twitch and not yet stored or lost. The queue-full
# check counts them: each may land in the review queue any second, and the cap
# is checked before Create Clip so that a full queue never leaves an orphan
# clip on the user's Twitch account.
_twitch_in_flight: dict[str, int] = {}


# ── When Twitch will not make the clip: keep our own recording ──────────────
#
# Owner, 2026-11-18: "can we have some sort of clipping being done for streams
# that cant be clipped on twitch", then "B but make it only as a back up if
# those cases happen otherwise use the normal clipping method".
#
# TWITCH IS ALWAYS ASKED FIRST. Only when it refuses (the broadcaster has
# clipping restricted or off, the title fails automod, the channel is
# unclassified) or fails (Create Clip errors, the clip never finishes) is the
# moment kept as the file the stream worker cuts from live capture: the shape
# every Kick clip has. Behind TWITCH_FILE_FALLBACK (off by default), needs
# capture, never for a broadcaster who opted out
# (dashboard_api.twitch_fallback_usable). With the switch off nothing in this
# file behaves differently from before it existed.
#
# THE CLIP IS STORED ONLY ONCE ITS VIDEO IS WHOLE (`_fall_back`). A Kick clip
# gets its card first and its video a minute later; here there is something
# to lose by doing that, because the recording can fail (a buffer miss, a
# recorder that is down) and a card with nothing behind it is a dud. So the
# card arrives with its video, about as long after the moment as the cut
# takes, or not at all.
#
# A CHANNEL TWITCH KEEPS REFUSING IS NOT ASKED EVERY TIME. Title and
# classification refusals already had a window in which the moment was simply
# skipped; with the fallback the moment is recorded instead. A restricted
# channel gets a window too, per account (the restriction is about who is
# asking: a follower may clip where a stranger may not), after which Twitch is
# asked once more, so the day the user follows the channel, or the streamer
# lifts it, real Twitch clips come back by themselves.
_NOT_AUTHORIZED_RETRY_S = 3600.0
_not_authorized_until: dict[tuple[str, str], float] = {}
# A restricted channel whose recording never arrives is the old problem again
# (scoring, firing, producing nothing), so after this many in a row it is
# stopped, as every restricted channel was before the fallback.
_FALLBACK_MISSES_TO_STOP = 3
_fallback_misses: dict[tuple[str, str], int] = {}
# How long past the moment the cut is due the file is waited for, and the
# least it is waited for when the cut was due long ago.
_FALLBACK_FILE_MARGIN_S = 45.0
_FALLBACK_MIN_WAIT_S = 10.0
FALLBACK_TWITCH_FAILED = "twitch_failed"


def _fallback_on(job) -> bool:
    """May this job be kept as our own recording if Twitch will not clip it?"""
    return bool(job is not None and getattr(job, "platform", "") == "twitch"
                and dashboard_api.twitch_fallback_usable(getattr(job, "channel", "")))


def _is_manual(job) -> bool:
    """The "Clip now" button: the web process queues it, no stream worker cuts
    a file for it, so its recording never arrives and that says nothing about
    the channel."""
    return any((s or {}).get("type") == "MANUAL" for s in (getattr(job, "trigger_signals", None) or []))


async def _stop_not_clippable(channel: str, uid: str) -> None:
    """Stop a channel Twitch will never clip for this account, and say why.
    Removing it also frees the slot, which matters on a plan capped at 3 or
    10 streams."""
    if channel:
        try:
            await dashboard_api.stop_stream_internal(channel, uid)
        except Exception:
            log.warning("not_clippable_stop_failed", channel=channel)
    if uid:
        try:
            await dashboard_api.broadcast(
                {"event": "clip_failed", "channel": channel or "that channel",
                 "message": (f"{channel} has clipping restricted on Twitch, so we "
                             f"can't create clips there. Monitoring stopped.")},
                user_id=uid,
            )
        except Exception:
            pass


def _start_fallback(job, reason: str) -> None:
    """Hand a job Twitch would not clip to `_fall_back`, off the queue. From
    here that task owns the moment's file and its place in the in-flight
    count (a recording about to land is a review-queue slot, like a Twitch
    clip still being made)."""
    _twitch_in_flight[job.user_id] = _twitch_in_flight.get(job.user_id, 0) + 1
    task = asyncio.create_task(_fall_back(job, reason), name=f"finish-clip-{job.clip_id[:8]}")
    _finishing.add(task)
    task.add_done_callback(_finishing.discard)


async def _fallback_missed(job, reason: str) -> None:
    """No recording arrived for a moment Twitch would not clip."""
    key = (job.user_id, job.channel)
    if reason == _refusals.NOT_AUTHORIZED and not _is_manual(job):
        misses = _fallback_misses.get(key, 0) + 1
        _fallback_misses[key] = misses
        if misses >= _FALLBACK_MISSES_TO_STOP:
            _fallback_misses.pop(key, None)
            _not_authorized_until.pop(key, None)
            log.warning("clip_channel_not_clippable", channel=job.channel, user_id=job.user_id,
                        recording="none arrived")
            await _stop_not_clippable(job.channel, job.user_id)
        return
    if reason in (_refusals.TITLE_AUTOMOD, _refusals.CLASSIFICATION):
        # The standing notice already says Twitch is refusing this channel.
        # Before the fallback these moments were skipped without a word, and
        # a toast for each one is the 265-in-six-hours problem again.
        return
    await _tell_clip_failed(job)


async def _fall_back(job, reason: str) -> None:
    """Keep one moment as the file the stream worker cuts from live capture,
    because Twitch would not make the clip. Waits for the cut to FINISH, then
    stores a file-only clip (the same record a Kick clip has, marked
    `file_only`); no file in time means no clip, said the way that reason was
    said before."""
    kept = False
    try:
        tail = job.clip_post_roll or job.post_roll
        due = float(job.created_at) + tail + settings.clip_capture_segment_s * 2 + 1.0
        wait = max(_FALLBACK_MIN_WAIT_S, due - time.time() + _FALLBACK_FILE_MARGIN_S)
        if not await dashboard_api.wait_for_clip_file(job.clip_id, wait):
            log.warning("twitch_fallback_no_file", clip_id=job.clip_id, channel=job.channel,
                        user_id=job.user_id, reason=reason, waited_s=round(wait))
            await _fallback_missed(job, reason)
            return
        meta = ClipProcessor.file_only_record(job, reason)
        kept = bool(await dashboard_api.notify_clip_ready(meta.to_dict()))
        if kept:
            _fallback_misses.pop((job.user_id, job.channel), None)
            log.info("twitch_fallback_clip", clip_id=job.clip_id, channel=job.channel,
                     user_id=job.user_id, reason=reason)
            # The record did not exist when the cut finished: tell the tab the
            # video is there, and do what that cue does for a record now.
            await _announce_stored_file(job)
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        _log_clip_error(job, exc)
        await _tell_clip_failed(job)
    finally:
        left = _twitch_in_flight.get(job.user_id, 0) - 1
        if left > 0:
            _twitch_in_flight[job.user_id] = left
        else:
            _twitch_in_flight.pop(job.user_id, None)
        if not kept:
            _discard_clip_file(job)


# A KICK CLIP ARRIVES WITH ITS VIDEO (owner, 2026-12-08: "when a clip lands
# it has like 5-10 seconds before I can view it"). A Kick clip is nothing but
# the file the stream worker cuts, which lands after the moment's tail has
# been broadcast and buffered; the card used to appear at the trigger and sit
# on "Cutting the video now" until then. It is now stored the way the Twitch
# fallback stores a recording (`_fall_back`): once the cut is whole, off the
# queue so the next job is not held up, and counted in flight meanwhile so the
# queue cap still holds. No video in time means no card, said as a failed
# clip: a Kick card with nothing behind it could never play.
#
# Not for the Clip button (`_is_manual`): no stream worker cuts a file for a
# manual job, so waiting for one would only lose it.
def _start_kick_store(job, meta) -> None:
    _twitch_in_flight[job.user_id] = _twitch_in_flight.get(job.user_id, 0) + 1
    task = asyncio.create_task(_store_kick_when_cut(job, meta),
                               name=f"finish-clip-{job.clip_id[:8]}")
    _finishing.add(task)
    task.add_done_callback(_finishing.discard)


async def _store_kick_when_cut(job, meta) -> None:
    kept = False
    try:
        tail = job.clip_post_roll or job.post_roll
        due = float(job.created_at) + tail + settings.clip_capture_segment_s * 2 + 1.0
        wait = max(_FALLBACK_MIN_WAIT_S, due - time.time() + _FALLBACK_FILE_MARGIN_S)
        if not await dashboard_api.wait_for_clip_file(job.clip_id, wait):
            log.warning("kick_clip_no_file", clip_id=job.clip_id, channel=job.channel,
                        user_id=job.user_id, waited_s=round(wait))
            await _tell_clip_failed(job)
            return
        kept = await _clip_succeeded(job, meta)
        if kept:
            await _announce_stored_file(job)
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        _log_clip_error(job, exc)
        await _tell_clip_failed(job)
    finally:
        left = _twitch_in_flight.get(job.user_id, 0) - 1
        if left > 0:
            _twitch_in_flight[job.user_id] = left
        else:
            _twitch_in_flight.pop(job.user_id, None)
        if not kept:
            _discard_clip_file(job)


async def _announce_stored_file(job) -> None:
    """A record stored AFTER its video landed. The cut's own clip_file_ready
    went out before the card existed, so the open tab dropped it, and the
    clip_ready that carries the card says nothing about a file: without this
    the card sat on "Cutting the video now" over a video already on disk.
    Then what the cut's cue does for a record (its picture, the library copy,
    Autopilot), which found no record the first time."""
    try:
        await dashboard_api.broadcast({"event": "clip_file_ready", "clip_id": job.clip_id},
                                      user_id=job.user_id)
    except Exception:
        pass
    await dashboard_api.on_clip_file_ready(job.clip_id)


def _log_clip_error(job, exc: BaseException) -> None:
    """The ERROR for a clip job that failed. Call it inside the except block:
    it formats the exception being handled.

    Twitch never finishing a clip is not an error of ours (see
    ClipNotReadyError): get_clip has already logged it as the warning
    twitch_clip_not_ready, so a burst still alerts. Logged here as an error,
    each one emailed the owner."""
    if isinstance(exc, twitch_clips.ClipNotReadyError):
        return
    import traceback as _tb
    log.error("clip_processor_error", error=str(exc),
              channel=getattr(job, "channel", "?") if job else "?",
              user_id=getattr(job, "user_id", "?") if job else "?",
              traceback=_tb.format_exc())


async def _tell_clip_failed(job) -> None:
    """Surface a failed clip to the user's open tab. Without this a triggered
    clip that fails to capture (ghost clip, rate-limit, token expiry) silently
    never appears, with no explanation — the realtime contract requires the
    user to learn about it live."""
    _uid = getattr(job, "user_id", "") if job else ""
    if not _uid:
        return
    _ch = getattr(job, "channel", "") or "your stream"
    try:
        await dashboard_api.broadcast(
            {"event": "clip_failed", "channel": _ch,
             "message": f"A clip from {_ch} couldn't be captured — it'll try again on the next moment."},
            user_id=_uid,
        )
    except Exception:
        pass


def _discard_clip_file(job) -> None:
    """EVERY way out that did not keep a clip — queue full, a stale backlog, a
    Twitch refusal, an error, a duplicate — leaves a video file the stream
    worker is about to cut (or has cut) with no record pointing at it. Discard
    it rather than let it take the space of a file somebody can download
    (2026-10-13: 27 such files from one channel in a day)."""
    try:
        from src.clips import files as _clip_files
        _clip_files.discard(job.clip_id)
    except Exception as exc:
        log.warning("clip_file_discard_failed", clip_id=job.clip_id, error=str(exc))


async def _clip_succeeded(job, meta, since: float | None = None) -> bool:
    """A clip came out. Returns whether it was KEPT (notify_clip_ready's
    answer: False for a duplicate, or a queue that filled in the race).

    First, whatever Twitch was refusing about this channel is over. Without
    this the tally only ever grows and a channel that recovered weeks ago
    still reads as broken — which would make the admin list useless within a
    month. Everyone who was warned about it is told to re-read, so the notice
    leaves their screen the moment the channel recovers instead of on their
    next page load. The uids come back from clear() because it just deleted
    the only record of who they were. `since` is when Twitch accepted the
    clip: a refusal recorded after that is newer than this success and stays.
    """
    for _was_warned in _refusals.clear(job.channel, older_than=since):
        try:
            await dashboard_api.broadcast(
                {"event": "refusals_changed"}, user_id=_was_warned)
        except Exception:
            pass
    return bool(await dashboard_api.notify_clip_ready(meta.to_dict()))


async def _finish_twitch_clip(job, pending: PendingTwitchClip,
                              slots: asyncio.Semaphore) -> None:
    """Wait for Twitch to finish one clip, off the queue, then do what the
    queue used to do after its poll."""
    kept = False
    fell_back = False
    try:
        async with slots:
            meta = await asyncio.wait_for(pending.finish(), timeout=_FINISH_TIMEOUT_S)
        kept = await _clip_succeeded(job, meta, since=pending.requested_at)
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        _log_clip_error(job, exc)
        if _fallback_on(job):
            # Twitch took the request and never made the clip. The recording
            # of the moment was cut long ago; keep that instead of losing it.
            fell_back = True
        else:
            await _tell_clip_failed(job)
    finally:
        left = _twitch_in_flight.get(job.user_id, 0) - 1
        if left > 0:
            _twitch_in_flight[job.user_id] = left
        else:
            _twitch_in_flight.pop(job.user_id, None)
        if fell_back:
            _start_fallback(job, FALLBACK_TWITCH_FAILED)    # it owns the file now
        elif not kept:
            _discard_clip_file(job)


async def run_clip_processor() -> None:
    processor = ClipProcessor()
    # Made here, not at import: an asyncio primitive belongs to the event loop
    # that first uses it.
    slots = asyncio.Semaphore(_POLL_SLOTS)
    log.info("clip_processor_started")
    queue_backoff = _QUEUE_RETRY_START
    while True:
        job = None
        kept = False
        handed_off = False     # finished off the queue; it owns the file now
        try:
            job = await _queue.pop(timeout=5)
            queue_backoff = _QUEUE_RETRY_START   # the queue answered; reset
            if job is None:
                continue
            age = time.time() - job.created_at
            if age > MAX_CLIP_JOB_AGE_SECS:
                # The moment is gone — clipping now would 404 (offline) or capture
                # the wrong window. Drop it so the processor catches up to real time
                # instead of grinding through a stale backlog.
                log.warning("clip_job_stale_dropped", clip_id=job.clip_id,
                            channel=job.channel, age_s=round(age, 1))
                # Tell them. This is a moment we did not clip, exactly like a
                # full queue, and it was invisible: the only trace was this log
                # line, so the user saw a highlight go by with no clip and no
                # explanation. The reason differs from queue_full — upgrading
                # does not fix a backlog — so it is passed through and the
                # frontend says something different.
                await dashboard_api.notify_clip_missed(job.user_id, job.channel,
                                                       reason="backlog")
                continue
            # Queue full? Do not clip at all. Checked HERE, before the Helix
            # call, for two reasons: creating the clip and then discarding our
            # record would leave an orphan on the user's Twitch account that
            # never appears in Highlightz, and it would spend a Helix call from
            # a budget shared with every other user.
            _used, _cap = dashboard_api.pending_room(job.user_id)
            # Plus clips already created and still being finished off the
            # queue: each is a review-queue slot the moment it lands.
            _used += _twitch_in_flight.get(job.user_id, 0)
            if _used >= _cap:
                log.info("clip_skipped_queue_full", channel=job.channel,
                         user_id=job.user_id, pending=_used, cap=_cap)
                await dashboard_api.notify_clip_missed(job.user_id, job.channel)
                continue

            # Backed off for automod? Skip before the post-roll sleep and the
            # Helix call, which is the entire point — those are what this is
            # trying not to spend.
            _until = _title_automod_until.get(job.channel, 0.0)
            if _until > time.time():
                if _fallback_on(job):
                    _start_fallback(job, _refusals.TITLE_AUTOMOD)
                    handed_off = True
                    continue
                log.info("clip_skipped_title_automod", channel=job.channel,
                         user_id=job.user_id,
                         retry_in_s=round(_until - time.time()))
                continue
            if _until:
                # Window elapsed: drop the entry rather than leaving the dict to
                # grow, and let this job through to find out if the streamer has
                # renamed the stream.
                _title_automod_until.pop(job.channel, None)
                log.info("clip_title_automod_retrying", channel=job.channel)

            # And the same for an unclassified channel, for the same reason:
            # skipping BEFORE the post-roll sleep and the Helix call is the
            # whole saving.
            _ccl_until = _classification_until.get(job.channel, 0.0)
            if _ccl_until > time.time():
                if _fallback_on(job):
                    _start_fallback(job, _refusals.CLASSIFICATION)
                    handed_off = True
                    continue
                log.info("clip_skipped_classification", channel=job.channel,
                         user_id=job.user_id,
                         retry_in_s=round(_ccl_until - time.time()))
                continue
            if _ccl_until:
                _classification_until.pop(job.channel, None)
                log.info("clip_classification_retrying", channel=job.channel)

            # A channel that restricts clipping, for THIS account. Only ever
            # set with the fallback on (without it the channel was stopped).
            # Inside the window the moment is recorded without asking Twitch;
            # after it Twitch is asked again, which is how real clips come
            # back when the user follows the channel or the streamer lifts it.
            _na_key = (job.user_id, job.channel)
            _na_until = _not_authorized_until.get(_na_key, 0.0)
            if _na_until > time.time() and _fallback_on(job):
                _start_fallback(job, _refusals.NOT_AUTHORIZED)
                handed_off = True
                continue
            if _na_until:
                _not_authorized_until.pop(_na_key, None)
                log.info("clip_not_authorized_retrying", channel=job.channel,
                         user_id=job.user_id)

            log.info("processing_clip_job", clip_id=job.clip_id, channel=job.channel,
                     user_id=job.user_id, platform=job.platform, age_s=round(age, 1))
            # Budget: post_roll sleep (≤55s) + create_clip's retries (a 429
            # backs off up to 30s a time) + overhead. The wait for Twitch to
            # finish the clip is no longer in here.
            started = await asyncio.wait_for(processor.start(job), timeout=180.0)
            if isinstance(started, PendingTwitchClip):
                # Twitch has it; whether it finishes is asked off the queue
                # (_finish_twitch_clip), and the next job starts now.
                _twitch_in_flight[job.user_id] = _twitch_in_flight.get(job.user_id, 0) + 1
                task = asyncio.create_task(_finish_twitch_clip(job, started, slots),
                                           name=f"finish-clip-{job.clip_id[:8]}")
                _finishing.add(task)
                task.add_done_callback(_finishing.discard)
                handed_off = True
                continue
            if job.platform == "kick" and not _is_manual(job):
                # Its card waits for its video: see _store_kick_when_cut.
                _start_kick_store(job, started)
                handed_off = True
                continue
            kept = await _clip_succeeded(job, started)
        except asyncio.CancelledError:
            break
        except TwitchAuthExpiredError:
            # Same shape as ClipNotAuthorizedError and for the same reason: this
            # NEVER succeeds until the user re-authorises, so retrying is waste
            # and the generic "it'll try again on the next moment" message is a
            # lie that leaves them waiting for clips that cannot come.
            _uid = getattr(job, "user_id", "") if job else ""
            _ch  = getattr(job, "channel", "") if job else ""
            log.warning("clip_token_expired", channel=_ch, user_id=_uid)
            if _ch:
                try:
                    await dashboard_api.stop_stream_internal(_ch, _uid)
                except Exception:
                    log.warning("token_expired_stop_failed", channel=_ch)
            if _uid:
                try:
                    await dashboard_api.broadcast(
                        {"event": "clip_failed", "channel": _ch or "that channel",
                         "message": ("Your Twitch connection has expired, so we "
                                     "cannot create clips. Sign out and back in "
                                     "to reconnect. Monitoring stopped.")},
                        user_id=_uid,
                    )
                except Exception:
                    pass
            continue
        except twitch_clips.ClipTitleRejectedError:
            # Not our title, not our token, not fixable from here — see the
            # exception's docstring. Back the channel off, say what is actually
            # wrong, and keep monitoring so it recovers by itself when the
            # streamer renames the stream.
            _uid = getattr(job, "user_id", "") if job else ""
            _ch  = getattr(job, "channel", "") if job else ""
            _first = _ch not in _title_automod_until
            if _ch:
                _title_automod_until[_ch] = time.time() + _TITLE_AUTOMOD_BACKOFF_S
            log.warning("clip_title_automod_backoff", channel=_ch, user_id=_uid,
                        backoff_s=_TITLE_AUTOMOD_BACKOFF_S, first=_first)
            _refusals.record(_ch, _refusals.TITLE_AUTOMOD, _uid)
            await _tell_refused(_uid)
            # ONCE per backoff window, not once per moment. The old generic path
            # sent a toast on every failure, which on this channel meant 265 of
            # them in six hours, all saying something untrue about trying again.
            _rec = _fallback_on(job)
            if _uid and _first:
                try:
                    await dashboard_api.broadcast(
                        {"event": "clip_failed", "channel": _ch or "that channel",
                         "message": (f"Twitch is rejecting clips on {_ch} because its "
                                     f"stream title did not pass Twitch's automod. "
                                     f"Nothing is wrong with your account — "
                                     + ("until the streamer changes their title, "
                                        "Highlightz keeps its own recording of each "
                                        "moment instead." if _rec else
                                        "clipping resumes on its own once the streamer "
                                        "changes their title."))},
                        user_id=_uid,
                    )
                except Exception:
                    pass
            if _rec:
                _start_fallback(job, _refusals.TITLE_AUTOMOD)
                handed_off = True
            continue
        except twitch_clips.ClipClassificationError:
            # Twitch will not classify this broadcast, so Create Clip refuses.
            # Not permanent — it clears when Twitch resolves the rating or the
            # streamer sets their labels — so the channel keeps being monitored
            # and simply backs off. The message names who can fix it, because
            # the answer is neither us nor the user: it is the broadcaster.
            _uid = getattr(job, "user_id", "") if job else ""
            _ch  = getattr(job, "channel", "") if job else ""
            _first = _ch not in _classification_until
            if _ch:
                _classification_until[_ch] = time.time() + _CLASSIFICATION_BACKOFF_S
            log.warning("clip_classification_backoff", channel=_ch, user_id=_uid,
                        backoff_s=_CLASSIFICATION_BACKOFF_S, first=_first)
            _refusals.record(_ch, _refusals.CLASSIFICATION, _uid)
            await _tell_refused(_uid)
            # ONCE per window. The generic path said "it'll try again on the
            # next moment" on every single trigger, which on a channel in this
            # state is untrue every time it is said.
            _rec = _fallback_on(job)
            if _uid and _first:
                try:
                    await dashboard_api.broadcast(
                        {"event": "clip_failed", "channel": _ch or "that channel",
                         "message": (f"Twitch will not clip {_ch} right now: it has "
                                     f"not determined the channel's content "
                                     f"classification. This usually means the "
                                     f"streamer needs to set their Content "
                                     f"Classification Labels on Twitch. Nothing is "
                                     f"wrong with your account, "
                                     + ("and until Twitch sorts it out Highlightz "
                                        "keeps its own recording of each moment "
                                        "instead." if _rec else
                                        "and clipping resumes by itself once Twitch "
                                        "sorts it out."))},
                        user_id=_uid,
                    )
                except Exception:
                    pass
            if _rec:
                _start_fallback(job, _refusals.CLASSIFICATION)
                handed_off = True
            continue
        except twitch_clips.ClipNotAuthorizedError:
            # The broadcaster has clipping restricted. This will NEVER succeed,
            # so retrying is pure waste: before this branch existed the bot
            # spent whole streams scoring correctly, firing hundreds of times
            # and producing nothing, while the user saw an empty queue and
            # reasonably concluded the product was broken.
            #
            # Stop the stream and say why. Removing it also frees the slot,
            # which matters on a plan capped at 3 or 10 streams.
            _uid = getattr(job, "user_id", "") if job else ""
            _ch  = getattr(job, "channel", "") if job else ""
            if _fallback_on(job):
                # TWITCH_FILE_FALLBACK: the channel keeps being monitored and
                # each moment is kept as our own recording. Twitch is asked
                # again after the window (see _not_authorized_until).
                _first = (_uid, _ch) not in _not_authorized_until
                _not_authorized_until[(_uid, _ch)] = time.time() + _NOT_AUTHORIZED_RETRY_S
                log.warning("clip_channel_restricted_recording", channel=_ch, user_id=_uid,
                            retry_twitch_in_s=_NOT_AUTHORIZED_RETRY_S, first=_first)
                _refusals.record(_ch, _refusals.NOT_AUTHORIZED, _uid)
                await _tell_refused(_uid)
                if _uid and _first:
                    try:
                        await dashboard_api.broadcast(
                            {"event": "clip_failed", "channel": _ch or "that channel",
                             "message": (f"{_ch} has clipping restricted on Twitch, so "
                                         f"Twitch will not make clips there for your "
                                         f"account. Highlightz keeps its own recording "
                                         f"of each moment instead. Following or "
                                         f"subscribing to the channel on Twitch may "
                                         f"lift the restriction; Twitch clips come "
                                         f"back by themselves if it does.")},
                            user_id=_uid,
                        )
                    except Exception:
                        pass
                _start_fallback(job, _refusals.NOT_AUTHORIZED)
                handed_off = True
                continue
            log.warning("clip_channel_not_clippable", channel=_ch, user_id=_uid)
            _refusals.record(_ch, _refusals.NOT_AUTHORIZED, _uid)
            await _tell_refused(_uid)
            await _stop_not_clippable(_ch, _uid)
            continue
        except Exception as exc:
            _log_clip_error(job, exc)
            if job is None:
                # The failure was in pop(), not in processing a job — Redis is
                # unreachable. Pause before retrying, escalating to a cap.
                await asyncio.sleep(queue_backoff)
                queue_backoff = min(queue_backoff * 2, _QUEUE_RETRY_MAX)
                continue
            if _fallback_on(job):
                # Create Clip failed for a reason of Twitch's or ours (it has
                # been logged above). The recording of the moment is still
                # being cut; keep that rather than lose the moment.
                _start_fallback(job, FALLBACK_TWITCH_FAILED)
                handed_off = True
            else:
                await _tell_clip_failed(job)
        finally:
            # Not kept means the file goes (_discard_clip_file says why). A
            # `continue` above still runs this. A clip handed off is not this
            # loop's to judge: _finish_twitch_clip discards it if it is lost.
            if job is not None and not kept and not handed_off:
                _discard_clip_file(job)


# ── Dashboard ─────────────────────────────────────────────────────────────────

async def sweep_dead_clips_task() -> None:
    """Periodic task: remove clips that were deleted on Twitch's side after we
    captured them (some channels' mods mass-delete clips), so the review queue
    and library never show dead 'clip is no longer available' links.
    First pass shortly after boot, then every 6 hours."""
    from src.output import twitch_clips
    await asyncio.sleep(300)   # let startup settle; app token etc. ready
    while True:
        try:
            removed = await dashboard_api.sweep_dead_twitch_clips(
                twitch_clips.get_existing_clip_ids)
            if removed:
                log.info("dead_clip_sweep_done", removed=removed)
        except asyncio.CancelledError:
            break
        except Exception as exc:
            log.error("dead_clip_sweep_error", error=str(exc))

        # Captured video, on the same clock. Two jobs: files past the
        # retention ceiling, and orphans whose clip record is gone — the
        # record was the only handle on the file, so an orphan is disk that
        # nothing can ever free through the UI.
        #
        # The live id set is read INSIDE the try. If enumerating records fails
        # we pass nothing rather than an empty set: `sweep(None)` skips the
        # orphan half, where sweep(set()) would read as "no clip exists" and
        # delete every file on the disk.
        try:
            from src.clips import files as clip_files
            live_ids = {c["id"] for c in dashboard_api._clips.values() if c.get("id")}
            swept = clip_files.sweep(live_ids=live_ids)
            # And then by size, which age alone never reaches: a store that
            # fills before its files are 30 days old would otherwise sit at the
            # cap with every new cut skipped. Second, not first, so the free
            # deletions (expired, orphaned) happen before anything still in use
            # is considered.
            # Approved clips evict LAST. Passed explicitly here because this
            # loop already has the records in hand; the cut-path callers let
            # trim_to_cap look the set up itself.
            approved = {c["id"] for c in dashboard_api._clips.values()
                        if c.get("id") and c.get("status") == "approved"}
            swept += clip_files.trim_to_cap(keep_ids=approved)
            if swept:
                log.info("clip_file_sweep_done", removed=swept)
        except asyncio.CancelledError:
            break
        except Exception as exc:
            log.error("clip_file_sweep_error", error=str(exc))

        await asyncio.sleep(6 * 3600)


# How long a clip stays in Highlightz, by what the user did with it.
#
# WHAT IS ACTUALLY BEING DELETED, which differs by kind and is worth being
# precise about before shortening anything:
#
#   live clips  — Highlightz does not host video. The clip was created on
#                 Twitch through Helix with the user's own token, so expiry
#                 removes OUR record and the clip stays on their Twitch
#                 account. Ageing one out costs them a row in a queue, not
#                 the clip.
#   VOD moments — NOT a created clip. The record is a timestamp into the VOD
#                 (twitch_url is /videos/<id>?t=<secs>), so deleting it does
#                 lose the finding, recoverable only by rescanning. It still
#                 gets the same 7 days, because the thing it points AT is on a
#                 shorter clock than we are: Twitch keeps VODs 7 days for most
#                 channels, 14 for Affiliates, 60 for Partners. A month-old
#                 moment mostly links to a VOD that no longer exists.
#
# PENDING IS SHORTER THAN APPROVED ON PURPOSE. Approved means the user looked
# at it and kept it, so it is theirs for a month. Pending means nobody has
# looked at it in a week, and a review queue full of week-old moments is not a
# queue anybody works through — it is what makes people stop opening the tab.
# Expiring them also frees room against max_pending, so a stale backlog stops
# costing the user clips they would rather have caught today.
CLIP_RETENTION = {
    "approved": 30 * 86400,
    "pending":   7 * 86400,
}
# Rejected clips are absent deliberately: /reject deletes them at the moment of
# rejection, so there is never an aged rejected clip for this to find. Any
# status not listed here is never expired — see the float("inf") default, which
# is what keeps a new status from silently inheriting a deletion policy.


async def auto_delete_old_clips() -> None:
    """Daily task: expire clips past their retention to free disk and queue room.

    SWEEPS SHORTLY AFTER BOOT, THEN DAILY. The loop used to sleep for a full day
    BEFORE its first pass, which meant it only ever ran on a process that had
    been up for 24 uninterrupted hours. During any active development period —
    where a deploy restarts the service several times a day — the sweep never
    executed at all and the clips directory only ever grew. Deleting is
    idempotent, so running it on every boot is safe; the short initial delay
    just keeps it out of the way while workers are starting.

    NOTHING IS RECORDED IN stream_stats. An expired clip is not an approval and
    it is emphatically not a rejection — the user never rendered a verdict on
    it. Writing either would move the keep rate shown to streamers on the
    strength of clips nobody ever looked at, which is the same trap
    notify_clip_missed exists to avoid.
    """
    import time
    await asyncio.sleep(180)          # let startup settle, then sweep
    while True:
        try:
            now = time.time()
            # Identify and remove all stale clips under a single lock acquisition
            async with dashboard_api._data_lock:
                to_delete = [
                    c for c in list(dashboard_api._clips.values())
                    if now - c.get("created_at", now)
                    > CLIP_RETENTION.get(c.get("status"), float("inf"))
                ]
                for clip in to_delete:
                    dashboard_api._clips.pop(clip["id"], None)
                if to_delete:
                    dashboard_api._save_clips()
            # File deletion and broadcast outside the lock
            for clip in to_delete:
                dashboard_api._delete_clip_file(clip)
                await dashboard_api.broadcast(
                    {"event": "clip_removed", "clip_id": clip["id"]},
                    user_id=clip.get("user_id"),
                )
            if to_delete:
                by_status = collections.Counter(c.get("status") for c in to_delete)
                log.info("auto_deleted_old_clips", count=len(to_delete),
                         **{f"expired_{k}": v for k, v in by_status.items()})
        except Exception as exc:
            log.error("auto_delete_error", error=str(exc))
        # At the END of the body, not the start: the sweep has already run once
        # by the time we get here. Moving it without adding this back would
        # turn the loop into a busy spin on a single shared vCPU.
        await asyncio.sleep(86400)


# What has to know the moment the site is told to stop, before anything else
# happens (the ingest pool: its workers get the same SIGTERM and go at once,
# and that must not read as them dying; src/ingestion/pool.py, "the site
# stopping"). Called from inside the signal handler, so each one only sets a
# flag. main()'s finally block is no place for this: uvicorn re-raises the
# signal once its shutdown is done and the process ends before it runs.
_on_stop: list = []


def on_site_stopping(fn) -> None:
    _on_stop.append(fn)


def _site_stopping() -> None:
    for fn in list(_on_stop):
        try:
            fn()
        except Exception:
            pass


def make_server(config: "uvicorn.Config") -> "uvicorn.Server":
    """The uvicorn server, with its stop-signal handler telling _on_stop
    first. uvicorn installs `self.handle_exit` when it starts serving, so an
    instance attribute set here is the handler it uses."""
    server = uvicorn.Server(config)
    uvicorn_exit = server.handle_exit

    def handle_exit(sig, frame) -> None:
        _site_stopping()
        uvicorn_exit(sig, frame)
    server.handle_exit = handle_exit
    return server


async def run_dashboard() -> None:
    config = uvicorn.Config(
        dashboard_app,
        host=settings.dashboard_host,
        port=settings.dashboard_port,
        log_level="warning",
    )
    # After Config: building it re-applies uvicorn's logging setup.
    from src import alerts
    alerts.install_uvicorn_tap()
    server = make_server(config)
    await server.serve()


# ── Main ──────────────────────────────────────────────────────────────────────

async def main() -> None:
    global _queue

    # The level on every line, so an error can be told from routine output
    # (it was missing until 2026-10-20), the traceback of a log.exception, and
    # the alert tap that emails the owner when something breaks (src/alerts).
    from src import alerts
    structlog.configure(
        processors=[
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.add_log_level,
            structlog.processors.format_exc_info,
            alerts.processor,
            structlog.processors.JSONRenderer(),
        ]
    )
    alerts.install_stdlib_taps()

    soft, hard = raise_open_file_limit()
    if 0 <= soft < 4096:
        log.warning("open_file_limit_low", soft=soft, hard=hard)
    else:
        log.info("open_file_limit", soft=soft, hard=hard)
    # The limits this box resolved to, where the journal can show them: they
    # follow the cores and the disk, so a resize changes them on this restart.
    from config.settings import capacity_summary
    log.info("capacity_limits", **capacity_summary(settings))
    restarted = take_health_restart_marker()
    if restarted is not None:
        # An error, so the alert tap emails the owner: the site had stopped
        # answering and the health check restarted it.
        log.error("site_restarted_unresponsive",
                  **{k: restarted.get(k) for k in ("at", "fails", "open_files") if k in restarted})

    # Studio's clips are cut first, then Pro's, then everybody else's
    # (plans.uid_priority_level).
    from src.billing.plans import uid_priority_level
    _queue = JobQueue(priority_of=uid_priority_level)
    _ingest_workers.set_queue(_queue)       # where spawn_worker's workers push moments
    await _queue.connect()

    redis = await redis_from_url(settings.redis_url, decode_responses=True)

    # Give dashboard a publisher so adding/removing streams triggers workers
    async def _publish_new_stream(channel: str, platform: str, preset: str, user_id: str = "") -> None:
        await redis.publish(
            "superclipbot:new_streams",
            json.dumps({"channel": channel, "platform": platform, "preset": preset, "user_id": user_id}),
        )

    async def _publish_remove_stream(channel: str, user_id: str = "") -> None:
        await redis.publish(
            "superclipbot:remove_streams",
            json.dumps({"channel": channel, "user_id": user_id}),
        )

    # THE SPLIT: with INGEST_WORKERS set, "start/stop watching" goes to the
    # worker process that owns the channel instead of to Redis for this one.
    ingest = None
    if settings.ingest_workers > 0:
        from src.dashboard.ingest import Ingest
        ingest = Ingest(settings.ingest_workers, only=settings.ingest_only)
        on_site_stopping(ingest.site_stopping)

        # A channel the workers handle goes to its worker; any other (a trial
        # on a few channels, INGEST_ONLY) goes the way it always did.
        async def _route_new(channel: str, platform: str, preset: str, user_id: str = "") -> None:
            if ingest.handles(channel):
                await ingest.publish_new(channel, platform, preset, user_id)
            else:
                await _publish_new_stream(channel, platform, preset, user_id)

        async def _route_remove(channel: str, user_id: str = "") -> None:
            if ingest.handles(channel):
                await ingest.publish_remove(channel, user_id)
            else:
                await _publish_remove_stream(channel, user_id)

        dashboard_api.set_stream_publisher(_route_new, _route_remove)
        dashboard_api.set_profile_gateway(ingest)
        dashboard_api.set_ingest_readers(ingest.loop_for, ingest.status)
        log.warning("ingest_split_on", workers=settings.ingest_workers,
                    only=sorted(ingest.only) if ingest.only else "every channel",
                    note="see THE SPLIT in docs/HANDOFF.md before using this in production")
    else:
        dashboard_api.set_stream_publisher(_publish_new_stream, _publish_remove_stream)

    # TWITCH_FILE_FALLBACK: say once, at start, that it is on, because it
    # changes what a refusal from Twitch does (see "When Twitch will not make
    # the clip" above). On without capture it can do nothing, and that is an
    # error worth an email rather than a switch quietly doing nothing.
    if settings.twitch_file_fallback:
        if settings.clip_capture_enabled:
            log.warning("twitch_file_fallback_on",
                        note="a Twitch moment Twitch will not clip is kept as our own "
                             "recording; Twitch is still asked first")
        else:
            log.error("twitch_file_fallback_needs_capture",
                      fix="TWITCH_FILE_FALLBACK is on but CLIP_CAPTURE_ENABLED is not, so "
                          "there is no recording to keep and it does nothing. Turn "
                          "capture on, or take TWITCH_FILE_FALLBACK out of .env")

    async def _force_clip(channel: str, user_id: str = "") -> None:
        from src.queue.job_queue import ClipJob
        stream_key = f"{user_id}:{channel}" if user_id else channel
        stream = dashboard_api._streams.get(stream_key, {})
        platform = stream.get("platform", "twitch")
        # A Kick clip is the file cut from live capture (no Kick clip API), so
        # a manual clip there is only possible while capture is on. Say so
        # rather than queueing a job the processor will refuse.
        if platform == "kick" and not settings.clip_capture_enabled:
            if user_id:
                try:
                    await dashboard_api.broadcast(
                        {"event": "clip_failed", "channel": channel,
                         "message": "Kick clips are captured from the live broadcast, "
                                    "and live capture is switched off on this server."},
                        user_id=user_id,
                    )
                except Exception:
                    pass
            return
        if platform not in ("twitch", "kick", "youtube"):
            return
        moment = {}
        if platform == "youtube":
            # A YouTube moment is a stretch of the broadcast, not a file, so a
            # manual one needs to know which broadcast and when it began. The
            # worker puts both on the record when the channel goes live
            # (_note_youtube_broadcast); without them the channel is not live.
            from src.output import youtube_links
            vid = str(stream.get("youtube_video_id") or "")
            if stream.get("status") != "live" or not youtube_links.valid_video_id(vid):
                if user_id:
                    try:
                        await dashboard_api.broadcast(
                            {"event": "clip_failed", "channel": channel,
                             "message": f"{channel} is not live on YouTube right now, "
                                        "so there is no moment to mark."},
                            user_id=user_id,
                        )
                    except Exception:
                        pass
                return
            # The person pressing the button is watching the broadcast, and
            # sees it its latency late.
            start, end = youtube_links.window(
                time.time(), float(stream.get("youtube_started_at") or 0.0),
                float(stream.get("youtube_latency_s") or 0.0), 60, 10)
            moment = {"source_video_id": vid, "source_start_s": start, "source_end_s": end}
        job = ClipJob(
            channel=channel,
            platform=platform,
            trigger_score=100.0,
            trigger_signals=[{"type": "MANUAL", "value": 1.0, "metadata": {}}],
            chat_snapshot=[],
            stream_title=stream.get("channel", channel),
            game="",
            pre_roll=60,
            post_roll=10,
            user_id=user_id,
            **moment,
        )
        await _queue.push(job)

    dashboard_api.set_force_clip_callback(_force_clip)

    # Seed admin account from existing password if no users exist yet
    from src.auth import users as user_store
    user_store.ensure_admin_exists(settings.dashboard_password)
    # One-time, idempotent: everyone who existed before the self-serve trial
    # replaced the free tier keeps free access permanently. Must run BEFORE any
    # request is served, or a legacy user could be told their trial ended.
    user_store.grandfather_existing_accounts()
    # One-time, idempotent: everyone who signed up while the trial needed no
    # card keeps their existing terms. Must run BEFORE any request is served —
    # an unmarked pre-cutover account that reaches checkout first would be
    # handed the new terms instead of its own.
    user_store.mark_pre_card_cutover_accounts()
    # Seed the trial ledger from accounts that predate it, or every existing
    # user could still delete-and-return for another free week.
    from src.auth import trial_ledger as _trial_ledger
    _trial_ledger.backfill_from_existing_accounts()
    # Give back the free weeks the old backfill took by mistake — it recorded
    # EVERY account, so any post-cutover signup that did not go straight through
    # checkout lost its trial to the next restart and met a bill instead. Runs
    # after mark_pre_card_cutover_accounts, whose flag is what tells the two
    # groups apart, and is idempotent once the entries are gone.
    _trial_ledger.prune_wrongly_burned_trials()

    tasks = [
        asyncio.create_task(run_dashboard(), name="dashboard"),
        asyncio.create_task(listen_for_new_streams(redis), name="stream-listener"),
        asyncio.create_task(run_clip_processor(), name="clip-processor"),
        asyncio.create_task(auto_delete_old_clips(), name="auto-delete"),
        asyncio.create_task(sweep_dead_clips_task(), name="dead-clip-sweep"),
        asyncio.create_task(dashboard_api.sweep_videoless_kick_clips_task(),
                            name="videoless-kick-sweep"),
        # Tells open tabs when the size cap clears a clip's video.
        asyncio.create_task(dashboard_api.cleared_videos_task(), name="cleared-videos"),
        asyncio.create_task(reap_orphan_capture_task(), name="capture-orphan-reaper"),
        asyncio.create_task(dashboard_api.idle_stream_reaper(), name="idle-reaper"),
        # Free, queue full: paused when away, and after 15 minutes at capacity
        # with nothing accepted or rejected even with the tab open. Asked
        # every minute so that fifteen means fifteen.
        asyncio.create_task(dashboard_api.queue_full_watch(), name="queue-full-watch"),
        # Free's weekly watching hours: counted once a minute, paused at zero,
        # started again when hours are bought or the week turns over.
        asyncio.create_task(dashboard_api.watch_hours_task(), name="watch-hours"),
        asyncio.create_task(dashboard_api.schedule_due_task(), name="schedule-due"),
        # Campaigns go live, close and finish their grace period on the clock;
        # this tells every open marketplace when one does.
        asyncio.create_task(dashboard_api.campaign_clock_task(), name="campaign-clock"),
        # Reach's live campaigns, shown under ours in the marketplace
        # (src/campaigns/reach.py): read every 10 minutes. Never raises.
        asyncio.create_task(dashboard_api.reach_campaigns_task(), name="reach-campaigns"),
        asyncio.create_task(_autopilot_runner.sweep_task(), name="autopilot-sweep"),
        # Webhooks are the only writer of subscription state, so a delivery
        # missed during a deploy would otherwise be wrong forever.
        asyncio.create_task(dashboard_api.subscription_reconcile_task(),
                            name="billing-reconcile"),
        # Kick chat webhooks: drop the subscription of a channel nobody lists
        # any more, or Kick keeps POSTing its whole chat here for nothing.
        asyncio.create_task(_kick_events.prune_task(
            lambda: {str(s.get("channel") or "").lower()
                     for s in list(dashboard_api._streams.values())
                     if s.get("platform") == "kick"}),
            name="kick-events-prune"),
        # Email the owner when something breaks (src/alerts). Never raises.
        asyncio.create_task(alerts.run(), name="alerts"),
        # Tell Bing and the other IndexNow engines about new and changed
        # public pages (src/dashboard/indexnow.py). Never raises.
        asyncio.create_task(dashboard_api.indexnow_task(), name="indexnow"),
        # Answers scripts/loop_profile.py: "what is the one loop busy with?"
        # (src/maintenance/loop_profile.py). One look a second. Never raises.
        # With the split the report is this process's table (and the channels
        # that still run HERE) followed by one table per ingest worker.
        asyncio.create_task(_loop_profile.watch_task(
            lambda: sum(1 for s in list(dashboard_api._streams.values())
                        if s.get("status") == "live"
                        and not (ingest is not None and ingest.handles(s.get("channel") or ""))),
            others=ingest.loop_profiles if ingest is not None else None),
            name="loop-profile-watch"),
        # What the server measures of itself every two seconds: the loop, the
        # processors, memory. With LIVE_AUTO_BASE set the live limit follows
        # it (src/ingestion/headroom.py); either way the admin page shows it
        # and the owner is emailed if the loop stays overloaded. Never raises.
        # With the split, each worker's loop is watched for the same alarm.
        asyncio.create_task(_headroom.run(
            lambda: list(dashboard_api._live_slots),
            loops=ingest.loop_readings if ingest is not None else None),
            name="headroom"),
    ]

    # Restore streams that were running before the last shutdown. With the
    # split, starting the pool does it: each worker is sent its channels as
    # it comes up (Ingest.on_ready), now and after any restart of it.
    if ingest is not None:
        await ingest.start()
        await restore_streams(skip=ingest.handles)      # the rest, here, as always
    else:
        await restore_streams()

    log.info("superclipbot_started", version="1.0.0")
    try:
        await asyncio.gather(*tasks)
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
    finally:
        # Stop workers gracefully before cancelling their tasks
        for w in list(_worker_instances.values()):
            w.stop()
        for t in tasks:
            t.cancel()
        worker_tasks = list(_workers.values())
        await asyncio.gather(*tasks, *worker_tasks, return_exceptions=True)
        _workers.clear()
        _worker_instances.clear()
        if ingest is not None:
            await ingest.stop()
        await _queue.close()
        await redis.aclose()
        log.info("superclipbot_stopped")


if __name__ == "__main__":
    asyncio.run(main())
