"""
Clip processor: picks up a clip job and, on Twitch, creates a clip through
Helix with the requesting user's OAuth token (hosted by Twitch, attributed to
the user). On Kick there is no clip API, so the record is file-only and the
video is whatever the stream worker cut from its live capture buffer. On
YouTube there is no clip API and no video either (YouTube refuses this server
the stream), so the record is a moment: a stretch of the broadcast, played in
YouTube's own player.

The file a user downloads is cut from the live capture buffer by the stream
worker (src/ingestion/clip_recorder.py) and addressed by the same clip_id this
job carries — so the two halves never have to talk to each other, which
matters because this may run in a different process.
"""

import asyncio
import time

import structlog

from src.queue.job_queue import ClipJob
from src.auth import users as user_store
from src.output import twitch_clips
from src.output import youtube_links
from .metadata import ClipMetadata

log = structlog.get_logger(__name__)


class TwitchAuthExpiredError(RuntimeError):
    """The user's Twitch authorisation is gone and cannot be refreshed.

    Distinct from a generic failure because the CALLER has to behave
    differently: this never succeeds until the user signs in again, so retrying
    burns the moment and the "it will try again" message is untrue. Mirrors
    ClipNotAuthorizedError, which exists for the same reason.
    """


class PendingTwitchClip:
    """A clip Twitch accepted (Create Clip answered 202) and is still making.

    `finish()` polls Get Clips until the clip is playable and fills in the
    metadata, or raises ClipNotReadyError when Twitch never makes it.

    WHY THIS IS ITS OWN STEP (2026-10-23). src/main.py runs one clip job at a
    time for every account, channel and platform. Create Clip belongs in that
    line: Twitch captures the 30s before the call, so every second a job waits
    moves its moment out of the clip. The poll does not belong there. It only
    asks whether Twitch has finished, and inside the line a clip Twitch never
    made held every other job for ~56s. On 2026-10-23 a bad hour on one
    channel held the line for 29 minutes, and 9 moments on three channels aged
    past 90s and were dropped. The line now hands this to a background task
    and moves straight on to the next job.
    """

    def __init__(self, meta: ClipMetadata, slug: str, channel: str) -> None:
        self.meta = meta
        self.slug = slug
        self.channel = channel
        # When Twitch accepted it. A refusal recorded after this is newer news
        # than the clip, so the clip's success must not erase it.
        self.requested_at = time.time()

    async def finish(self) -> ClipMetadata:
        clip = await twitch_clips.get_clip(self.slug, channel=self.channel)
        if not clip:
            # Twitch accepted the clip request (202) but the clip never became
            # queryable — the capture failed (broadcast buffer too short, VODs
            # disabled, etc.). Fabricating a clips.twitch.tv/{slug} link here just
            # produces a "Clip is no longer available" page, so fail the job
            # instead and let a future trigger try again.
            raise twitch_clips.ClipNotReadyError(
                f"Twitch clip '{self.slug}' for '{self.channel}' never finished processing — "
                "capture failed (broadcast too short or VODs disabled on the channel)"
            )

        meta = self.meta
        meta.twitch_clip_id   = clip.get("id", self.slug)
        meta.twitch_url       = clip.get("url", f"https://clips.twitch.tv/{self.slug}")
        meta.embed_url        = clip.get("embed_url", f"https://clips.twitch.tv/embed?clip={self.slug}")
        meta.thumbnail_url    = clip.get("thumbnail_url", "")
        meta.duration_seconds = float(clip.get("duration", 0.0) or 0.0)
        if clip.get("title"):
            meta.clip_title = meta.clip_title or clip["title"]

        meta.status = "pending"
        log.info("twitch_clip_ready", clip_id=meta.id, slug=self.slug, url=meta.twitch_url)
        return meta


class ClipProcessor:
    def __init__(self, storage=None, buffers=None) -> None:
        # storage/buffers kept for call-site compatibility; no longer used.
        self._broadcaster_cache: dict[str, str] = {}

    async def process(self, job: ClipJob) -> ClipMetadata:
        """The whole job in one piece: on Twitch, Create Clip AND the wait for
        Twitch to finish it. The clip queue (src/main.py) calls start() and
        finishes Twitch clips off the queue instead."""
        started = await self.start(job)
        if isinstance(started, PendingTwitchClip):
            return await started.finish()
        return started

    async def start(self, job: ClipJob) -> "ClipMetadata | PendingTwitchClip":
        """What has to happen in the queue's order. On Kick that is the whole
        job (a record for the file the stream worker cuts). On Twitch it is
        everything up to and including Create Clip; what comes back is a
        PendingTwitchClip to finish."""
        channel = job.channel

        meta = ClipMetadata(
            id=job.clip_id,
            channel=channel,
            platform=job.platform,
            trigger_score=job.trigger_score,
            trigger_signals=job.trigger_signals,
            chat_snapshot=job.chat_snapshot,
            stream_title=job.stream_title,
            game=job.game,
            virality_score=job.virality_score,
            clip_title=job.clip_title,
            user_id=job.user_id,
            age_restricted=getattr(job, "age_restricted", False),
        )

        if job.platform == "kick":
            return await self._process_kick(job, meta, channel)

        if job.platform == "youtube":
            return self._process_youtube(job, meta, channel)

        if job.platform != "twitch":
            raise RuntimeError(f"Clip creation only supports Twitch, Kick and YouTube (got '{job.platform}')")

        return await self._process_twitch(job, meta, channel)

    async def _process_twitch(self, job: ClipJob, meta: ClipMetadata, channel: str) -> PendingTwitchClip:
        token = await user_store.get_valid_twitch_token(job.user_id)
        if not token:
            raise TwitchAuthExpiredError(
                f"No valid Twitch token for user '{job.user_id}' — re-login required")

        broadcaster_id = self._broadcaster_cache.get(channel)
        if not broadcaster_id:
            broadcaster_id = await twitch_clips.resolve_broadcaster_id(channel)
            if not broadcaster_id:
                raise RuntimeError(f"Could not resolve broadcaster id for '{channel}'")
            if len(self._broadcaster_cache) >= 1000:
                oldest = next(iter(self._broadcaster_cache))
                del self._broadcaster_cache[oldest]
            self._broadcaster_cache[channel] = broadcaster_id

        log.info("creating_twitch_clip", clip_id=meta.id, channel=channel,
                 broadcaster_id=broadcaster_id, user_id=job.user_id)

        # Wait for post_roll seconds before requesting the clip.
        # Twitch's clip API captures roughly the last 60s of broadcast at call time.
        # The trigger engine's monitoring task already waited for excitement to dull,
        # so post_roll here is typically a small tail (≤5 s). Cap at 55 s to leave
        # a 5 s pre-trigger window in the 60 s capture buffer.
        if job.post_roll > 0:
            wait = min(job.post_roll, 55)
            if job.post_roll > 55:
                log.warning("post_roll_capped", requested=job.post_roll, actual=wait)
            await asyncio.sleep(wait)

        # ClipNotAuthorizedError deliberately propagates rather than being
        # folded into the generic failure below: the caller must stop the
        # stream instead of retrying, because every future attempt gets the
        # same permanent 403.
        slug = await twitch_clips.create_clip(token, broadcaster_id)
        if not slug:
            raise RuntimeError(f"Twitch clip creation failed for '{channel}'")
        # Twitch has the request. Whether it finishes is PendingTwitchClip's
        # question, asked off the queue (see its docstring).
        return PendingTwitchClip(meta, slug, channel)

    @staticmethod
    def file_only_record(job: ClipJob, reason: str) -> ClipMetadata:
        """The record for a Twitch moment Twitch would not clip, kept as the
        file the stream worker cuts from live capture (TWITCH_FILE_FALLBACK).

        The same shape as a Kick clip, for the same reason: there is no
        platform-hosted clip, no embed and no watch page, so the record points
        at the channel and the video is /clips/{id}/file. `file_only` is what
        tells every reader of the record so (a Kick clip is known by its
        platform). It makes no call and waits for nothing: whether the file
        exists is the caller's question (src/main.py, `_fall_back`), and the
        record is only stored once it does."""
        tail = job.clip_post_roll or job.post_roll
        return ClipMetadata(
            id=job.clip_id,
            channel=job.channel,
            platform="twitch",
            trigger_score=job.trigger_score,
            trigger_signals=job.trigger_signals,
            chat_snapshot=job.chat_snapshot,
            stream_title=job.stream_title,
            game=job.game,
            virality_score=job.virality_score,
            clip_title=job.clip_title,
            user_id=job.user_id,
            age_restricted=getattr(job, "age_restricted", False),
            platform_url=f"https://www.twitch.tv/{job.channel}",
            duration_seconds=float(job.pre_roll + tail),
            status="pending",
            file_only=True,
            fallback_reason=reason,
        )

    def _process_youtube(self, job: ClipJob, meta: ClipMetadata, channel: str) -> ClipMetadata:
        """A YouTube moment: no clip is made anywhere and nothing is recorded.

        The record names a stretch of the broadcast and carries two links to
        it, both YouTube's own: its embedded player starting at the second
        (`embed_url`), and the watch page at the same second (`platform_url`).
        The same video id keeps working after the broadcast ends, for as long
        as the broadcaster keeps the recording up.

        Nothing to wait for and nothing to ask YouTube, so this is not async
        and cannot hold the queue. A job with no video id (queued while the
        channel's broadcast was not known) is refused: a card that links to
        nothing is worse than no card."""
        vid = (getattr(job, "source_video_id", "") or "").strip()
        if not youtube_links.valid_video_id(vid):
            raise RuntimeError(f"YouTube moment for '{channel}' has no broadcast to point at")
        start = float(getattr(job, "source_start_s", -1.0))
        end = float(getattr(job, "source_end_s", -1.0))
        tail = job.clip_post_roll or job.post_roll
        meta.youtube_video_id = vid
        meta.start_seconds = start if start >= 0 else -1.0
        meta.end_seconds = end if (start >= 0 and end > start) else -1.0
        meta.embed_url = youtube_links.embed(vid, meta.start_seconds, meta.end_seconds)
        meta.platform_url = youtube_links.watch(vid, meta.start_seconds)
        meta.thumbnail_url = youtube_links.thumbnail(vid)
        meta.duration_seconds = round(meta.end_seconds - meta.start_seconds if meta.end_seconds > 0
                                      else float(job.pre_roll + tail), 1)
        meta.status = "pending"
        log.info("youtube_moment_ready", clip_id=meta.id, channel=channel, video_id=vid,
                 start_s=round(meta.start_seconds), end_s=round(meta.end_seconds))
        return meta

    async def _process_kick(self, job: ClipJob, meta: ClipMetadata, channel: str) -> ClipMetadata:
        """A Kick clip is the FILE the stream worker cuts from its live capture
        buffer — nothing else exists. Kick has no public clip-creation API
        (still true, September 2026), so there is no Kick-hosted clip, no
        embed and no watch page; the record points at the channel and the
        video is /clips/{id}/file once the cut lands (same clip id, same
        `clip_file_ready` event as a Twitch clip's file).

        Refused outright when capture is off: a Kick clip record with no
        file behind it is a card that can never play. POST /streams refuses
        a Kick channel for the same reason, so this only trips on a job
        queued before capture was switched off.
        """
        from config.settings import settings
        if not settings.clip_capture_enabled:
            raise RuntimeError(
                "Kick clips need live capture (CLIP_CAPTURE_ENABLED) — Kick has no clip API.")
        # NO WAIT HERE, deliberately. There is no API call to time — Kick has
        # no clip endpoint — so the only thing a sleep bought was not showing
        # a card before the moment had finished.
        #
        # That is not worth what it costs. run_clip_processor handles jobs
        # SERIALLY and drops any that reach 90s old, so every second spent
        # sleeping here is a second every queued moment ages. At the old
        # 4-second tail that was invisible; at the preset's real tail (22-32s)
        # three Kick clips in a row would push the third past the stale
        # cutoff and report it to the user as a missed moment.
        #
        # The gap it leaves is one the product already handles: the record
        # exists with no file for as long as the cut takes, exactly like a
        # Twitch clip waiting on its fetch, and `clip_file_ready` fills it in.
        tail = job.clip_post_roll or job.post_roll
        meta.platform_url = f"https://kick.com/{channel}"
        meta.duration_seconds = float(job.pre_roll + tail)
        meta.status = "pending"
        log.info("kick_clip_ready", clip_id=meta.id, channel=channel,
                 note="file-only; cut by the stream worker from live capture")
        return meta
