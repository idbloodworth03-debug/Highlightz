from dataclasses import dataclass, field
from typing import Any
import time
import uuid


@dataclass
class ClipMetadata:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    channel: str = ""
    platform: str = ""
    trigger_score: float = 0.0
    trigger_signals: list[dict] = field(default_factory=list)
    chat_snapshot: list[str] = field(default_factory=list)
    stream_title: str = ""
    game: str = ""
    created_at: float = field(default_factory=time.time)
    storage_url: str = ""
    duration_seconds: float = 0.0
    status: str = "pending"    # pending | approved | rejected | published
    virality_score: float = 0.0
    clip_title: str = ""
    vertical_url: str = ""
    user_id: str = ""
    # Twitch-hosted clip (Helix Clips API)
    twitch_clip_id: str = ""
    twitch_url: str = ""       # public watch page
    embed_url: str = ""        # iframe embed URL
    thumbnail_url: str = ""
    # Where the clip CAME FROM when there is no platform-hosted clip to link
    # to: on Kick this is the channel page. The card's "Open on Kick" link.
    platform_url: str = ""
    # A KICK HIGHLIGHT: a viewer's clip on Kick (src/ingestion/platform/kick.py,
    # recent_clips). Kick hosts it but offers no embed, so it plays here only
    # once its video is fetched from this HLS playlist (src/clips/fetch.py).
    kick_clip_id: str = ""
    kick_video_url: str = ""
    # THE CLIP IS ONLY THE FILE Highlightz cut from live capture: there is no
    # platform-hosted clip behind it. Every Kick clip is this by nature (and
    # does not set the flag: its platform says so). On Twitch it is set when
    # Twitch would not make the clip and the recording was kept instead
    # (TWITCH_FILE_FALLBACK); `fallback_reason` says which refusal it was
    # (not_authorized, title_automod, classification, twitch_failed).
    file_only: bool = False
    fallback_reason: str = ""
    # A YOUTUBE MOMENT (2026-12-23): the opposite of file_only. YouTube
    # refuses this server the video, so nothing is recorded and there is never
    # a file. The record is a stretch of the broadcast: `embed_url` is
    # YouTube's own player starting at `start_seconds`, `platform_url` opens
    # the same second on YouTube. -1 means the second is not known and both
    # links go to the broadcast itself.
    youtube_video_id: str = ""
    start_seconds: float = -1.0
    end_seconds: float = -1.0
    # Captured from a channel Twitch flags as intended for mature audiences.
    # NOT a judgement about the clip: it decides how the clip is PLAYED. An
    # age-gated clip cannot be shown in our embedded player, because Twitch
    # cannot confirm a viewer's age inside a third-party iframe, so the
    # dashboard sends these straight to Twitch rather than rendering a frame
    # that will sit there black. Read off the Get Streams response the worker
    # already makes for liveness, so it costs no extra Helix call.
    age_restricted: bool = False
    # ── Crowd suggestion (src/trigger/suggested_clips.py) ────────────────────
    # A moment a spike in audience interest surfaced, without consulting our
    # score. trigger_score/virality_score stay 0.0 on these and that is not
    # missing data, it is the point of the feature.
    #
    # THERE IS NO `suggested_by`. It held the Twitch display name of the viewer
    # who made the clip — a person who is not our user — and it was removed on
    # 2026-08-27 because nothing read it: the UI stopped showing the clipper,
    # and no logic ever consulted it. Storing a third party's name that nothing
    # uses is a disclosure obligation bought for free. `clipper_count` is a
    # count, not an identity, and stays.
    suggested: bool = False
    clipper_count: int = 0        # distinct viewers who clipped this moment
    suggested_views: int = 0      # view count when we surfaced it

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "channel": self.channel,
            "platform": self.platform,
            "trigger_score": self.trigger_score,
            "trigger_signals": self.trigger_signals,
            "chat_snapshot": self.chat_snapshot,
            "stream_title": self.stream_title,
            "game": self.game,
            "created_at": self.created_at,
            "storage_url": self.storage_url,
            "duration_seconds": self.duration_seconds,
            "status": self.status,
            "virality_score": self.virality_score,
            "clip_title": self.clip_title,
            "vertical_url": self.vertical_url,
            "user_id": self.user_id,
            "twitch_clip_id": self.twitch_clip_id,
            "twitch_url": self.twitch_url,
            "embed_url": self.embed_url,
            "thumbnail_url": self.thumbnail_url,
            "platform_url": self.platform_url,
            "file_only": self.file_only,
            "fallback_reason": self.fallback_reason,
            "age_restricted": self.age_restricted,
            "suggested": self.suggested,
            "clipper_count": self.clipper_count,
            "suggested_views": self.suggested_views,
            # Only on a Kick Highlight, so no other clip record changes shape.
            **({"kick_clip_id": self.kick_clip_id,
                "kick_video_url": self.kick_video_url}
               if (self.kick_clip_id or self.kick_video_url) else {}),
            # Only on a YouTube moment, for the same reason.
            **({"youtube_video_id": self.youtube_video_id,
                "start_seconds": self.start_seconds,
                "end_seconds": self.end_seconds}
               if self.youtube_video_id else {}),
        }
