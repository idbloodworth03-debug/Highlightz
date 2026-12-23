from abc import ABC, abstractmethod
from dataclasses import dataclass


class ChannelOffline(ValueError):
    """The channel exists but is not broadcasting right now.

    NOT an error. Most monitored channels are offline most of the time, and a
    clipper queueing up tomorrow's roster adds every one of them offline — it is
    the single most common outcome in the whole system.

    It had no type of its own, so it came through as a bare ValueError and got
    treated as a failure three times over: tenacity retried it (three Helix
    calls to be told the same thing), the worker logged a full traceback at
    ERROR, and the user was shown "a stream hit an error". Four offline channels
    produced a scary toast every ~34 seconds each and roughly 25MB of journal
    a day, none of which described a real problem.

    Subclasses ValueError deliberately: every platform's is_live() already does
    `except ValueError`, and so do callers outside this package. Narrowing the
    type must not change what any of them catch.
    """


@dataclass
class StreamInfo:
    channel: str
    platform: str
    stream_url: str          # HLS/DASH URL for streamlink/ffmpeg
    chat_channel_id: str     # platform-specific chat identifier
    title: str = ""
    game: str = ""
    viewer_count: int = 0
    # The broadcaster's own "intended for mature audiences" flag. Twitch returns
    # it on every Get Streams response, which we already call for liveness — so
    # this costs no extra request and nothing against the shared rate limit. It
    # is NOT the same thing as the content-classification refusal that stops
    # clips being created: a mature channel often clips fine, and the refusal
    # can hit a channel that is not flagged. This says "what we capture here
    # will be age-gated", which is what decides whether a clip is worth posting.
    is_mature: bool = False
    # Kick only: the channel owner's user id, which is what Kick's chat
    # webhooks are subscribed by (src/chat/platform/kick_events.py).
    broadcaster_id: str = ""
    # YouTube only (2026-12-23). A YouTube moment has no file: it is a second
    # in the broadcast, shown in YouTube's own player. That second is counted
    # from when the broadcast began, and viewers see the picture `latency_s`
    # after it is sent, so chat reacts that much late.
    started_at: float = 0.0
    latency_s: float = 0.0


class BasePlatform(ABC):
    """Resolves a channel name to a live StreamInfo."""

    @abstractmethod
    async def get_stream_info(self, channel: str) -> StreamInfo:
        ...

    @abstractmethod
    async def is_live(self, channel: str) -> bool:
        ...
