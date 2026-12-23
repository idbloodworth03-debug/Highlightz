"""YouTube Live as MOMENTS, not clips (owner, 2026-12-23).

YouTube lets this server read a channel's live page and its chat once signed
in, and refuses it the video even then (checked on prod). Given the choice,
the owner picked "Moments, no file": Highlightz watches a YouTube stream's
chat, flags the moment, and shows it in review as YouTube's own player
starting at that second. There is no clip file, so no download, editor or
posting for a YouTube moment.

Held here:
  * a moment is a stretch of the broadcast: its seconds are counted from when
    the broadcast began, less the viewers' latency and how late chat reaches
    the engine, and a broadcast too long to seek in gets no second at all;
  * the record carries YouTube's embed and watch links and nothing of ours;
  * chat that arrives in lumps is handed to the engine spread out, by each
    message's own time, whatever the server's clock says;
  * a YouTube session starts no recorder and no audio meter and takes no
    hardware slot; a refusal of the SERVER is not "offline" and not a toast;
  * YouTube is offered to nobody until the admin's switch says so, staff
    first; narrowing the switch stops the channels of whoever loses it and
    every open dashboard is told;
  * what a user pastes becomes one channel or one sentence;
  * every door that needs a clip's video refuses a moment, saying why.
"""

import asyncio
import heapq
import inspect
import time

import pytest

from src import youtube_live
from src.chat.platform import youtube_chat as C
from src.ingestion.platform import youtube as Y
from src.ingestion.platform.base import StreamInfo
from src.output import youtube_links as L
from src.processor.clip_processor import ClipProcessor
from src.queue.job_queue import ClipJob, _CHANNEL_RE_Q
from tests.test_admin_panel import client  # noqa: F401  (the admin test client)

VID = "4t4AQ15yj1M"


# ── where in the broadcast ───────────────────────────────────────────────────

def test_a_moment_is_seconds_from_the_start_of_the_broadcast():
    start, end = L.window(fired_at=10_000.0, started_at=4_000.0, behind_s=25.0, pre_roll=30, post_roll=12)
    assert (start, end) == (5945.0, 5987.0), "6000 s in, less 25 s behind, 30 before and 12 after"
    assert L.window(10_000.0, 9_990.0, 25.0, 30, 10) == (0.0, 5.0), "never before the start, never empty"


def test_no_second_when_youtube_did_not_say_or_the_broadcast_is_too_long():
    assert L.window(10_000.0, 0.0, 0.0, 30, 10) == (-1.0, -1.0)
    assert L.window(10_000.0, 20_000.0, 0.0, 30, 10) == (-1.0, -1.0), "a start in the future is not a start"
    long_ago = 10_000.0 - (L.MAX_BROADCAST_S + 60)
    assert L.window(10_000.0, long_ago, 0.0, 30, 10) == (-1.0, -1.0), \
        "a round-the-clock channel 'began' years ago: nobody can be sent to that second"


def test_the_links_are_youtubes_own():
    assert L.embed(VID, 3601.2, 3645.1) == f"https://www.youtube-nocookie.com/embed/{VID}?rel=0&start=3601&end=3646"
    assert L.watch(VID, 3601.2) == f"https://www.youtube.com/watch?v={VID}&t=3601s"
    assert L.embed(VID) == f"https://www.youtube-nocookie.com/embed/{VID}?rel=0", "no second: the broadcast itself"
    assert L.watch(VID) == f"https://www.youtube.com/watch?v={VID}"
    assert L.thumbnail(VID) == f"https://i.ytimg.com/vi/{VID}/hqdefault.jpg"
    assert L.valid_video_id(VID) and not L.valid_video_id("short") and not L.valid_video_id(VID + "/x")


# ── the record ───────────────────────────────────────────────────────────────

def _job(**over):
    base = dict(channel="some.name", platform="youtube", trigger_score=80.0, trigger_signals=[],
                chat_snapshot=[], user_id="nova", source_video_id=VID,
                source_start_s=3601.0, source_end_s=3646.0)
    return ClipJob(**{**base, **over})


def test_the_record_is_a_stretch_of_the_broadcast_and_has_no_file():
    meta = asyncio.run(ClipProcessor().start(_job()))
    d = meta.to_dict()
    assert d["platform"] == "youtube" and d["status"] == "pending"
    assert d["youtube_video_id"] == VID and d["start_seconds"] == 3601.0 and d["end_seconds"] == 3646.0
    assert d["embed_url"].endswith("start=3601&end=3646") and d["platform_url"].endswith("&t=3601s")
    assert d["duration_seconds"] == 45.0 and d["thumbnail_url"].startswith("https://i.ytimg.com/")
    assert d["storage_url"] == "" and d["file_only"] is False and d["twitch_url"] == ""


def test_a_moment_with_no_second_links_to_the_broadcast():
    d = asyncio.run(ClipProcessor().start(_job(source_start_s=-1.0, source_end_s=-1.0,
                                               pre_roll=30, post_roll=10))).to_dict()
    assert d["start_seconds"] == -1.0 and "start=" not in d["embed_url"] and "&t=" not in d["platform_url"]
    assert d["duration_seconds"] == 40.0


def test_a_job_with_no_broadcast_is_refused_not_carded():
    with pytest.raises(RuntimeError):
        asyncio.run(ClipProcessor().start(_job(source_video_id="")))
    with pytest.raises(RuntimeError):
        asyncio.run(ClipProcessor().start(_job(source_video_id="../../etc")))


def test_other_platforms_records_do_not_change_shape():
    from src.processor.metadata import ClipMetadata
    d = ClipMetadata(platform="twitch").to_dict()
    assert "youtube_video_id" not in d and "start_seconds" not in d


def test_the_queue_carries_a_youtube_job_and_a_name_with_a_full_stop():
    again = ClipJob.from_json(_job().to_json())
    assert again.source_video_id == VID and again.source_start_s == 3601.0
    assert _CHANNEL_RE_Q.fullmatch("some.name") and _CHANNEL_RE_Q.fullmatch("xqc")
    assert not _CHANNEL_RE_Q.fullmatch(".hidden") and not _CHANNEL_RE_Q.fullmatch("trailing.")
    assert not _CHANNEL_RE_Q.fullmatch("a/b")
    from src.queue import job_queue
    assert '("twitch", "kick", "youtube")' in inspect.getsource(job_queue.JobQueue.pop)


# ── chat in lumps, handed over spread out ────────────────────────────────────

def _lump(now, ages, hype_at=None):
    """One poll's worth: messages typed `ages` seconds before `now`."""
    acts = [{"addChatItemAction": {"item": {"liveChatTextMessageRenderer": {
        "authorName": {"simpleText": f"u{i}"}, "message": {"runs": [{"text": f"m{i}"}]},
        "timestampUsec": str(int((now - a) * 1e6))}}}} for i, a in enumerate(ages)]
    if hype_at is not None:
        acts.append({"addChatItemAction": {"item": {"liveChatPaidStickerRenderer": {
            "authorName": {"simpleText": "payer"}, "timestampUsec": str(int((now - hype_at) * 1e6))}}}})
    return {"continuationContents": {"liveChatContinuation": {"actions": acts, "continuations": [
        {"invalidationContinuationData": {"continuation": "N", "timeoutMs": 10000}}]}}}


def test_a_lump_is_given_back_its_own_spacing():
    async def nothing(a, t):
        pass
    mon = C.YouTubeChatMonitor("vid", nothing)
    now = time.time()
    events = C.parse_chat_response(_lump(now, [9.0, 6.0, 3.0, 0.5], hype_at=3.0))["events"]
    assert [e[0] for e in events] == ["msg", "msg", "msg", "msg", "hype"]
    mon._queue(events, wait=10.0)
    due = sorted(mon._pending)
    gaps = [round(b[0] - a[0], 1) for a, b in zip(due, due[1:])]
    assert gaps == [3.0, 3.0, 0.0, 2.5], "typed 3 s apart, handed over 3 s apart (the hype with its message)"
    newest_due = due[-1][0]
    assert abs((newest_due - time.time()) - 10.0) < 0.5, "the newest waits one poll, the rest go before it"
    assert mon.delay_s == 10.0, "which is how late the engine hears chat, and the worker is told"


def test_a_wrong_server_clock_changes_nothing():
    """Only differences between stamps are used: a server five minutes fast
    (or slow) spreads the lump exactly the same."""
    async def nothing(a, t):
        pass
    for skew in (-300.0, 0.0, 300.0):
        mon = C.YouTubeChatMonitor("vid", nothing)
        events = C.parse_chat_response(_lump(time.time() + skew, [8.0, 4.0, 0.0]))["events"]
        mon._queue(events, wait=10.0)
        due = sorted(d for d, *_ in mon._pending)
        assert [round(b - a, 1) for a, b in zip(due, due[1:])] == [4.0, 4.0], skew
        assert abs((due[-1] - time.time()) - 10.0) < 0.5, skew


def test_a_message_is_never_held_longer_than_the_cap_and_unstamped_goes_at_once():
    async def nothing(a, t):
        pass
    mon = C.YouTubeChatMonitor("vid", nothing)
    mon._lag = 500.0                      # a stale measure, far too large
    mon._queue([("msg", int(time.time() * 1e6), "a", "late")], wait=10.0)
    mon._queue([("msg", 0, "b", "no stamp")], wait=10.0)
    due = {text: d for d, _, _, _, text in mon._pending}
    assert due["late"] - time.time() <= C.PLAYOUT_MAX_S + 0.5
    assert due["no stamp"] - time.time() < 0.5


def test_messages_reach_the_engine_in_order_as_they_fall_due(monkeypatch):
    seen, hype = [], []

    async def on_message(author, text):
        seen.append(text)

    mon = C.YouTubeChatMonitor("vid", on_message, hype_cb=lambda n: hype.append(n))
    mon._running = True
    now = time.time()
    for i, (kind, due) in enumerate([("msg", now - 1), ("hype", now - 0.5), ("msg", now + 0.2), ("msg", now + 30)]):
        heapq.heappush(mon._pending, (due, i, kind, "a", f"m{i}"))
    asyncio.run(mon._sleep(0.6))
    assert seen == ["m0", "m2"] and hype == [1] and mon.delivered == 2
    assert len(mon._pending) == 1, "what is not due yet waits for a later poll"


# ── the worker ───────────────────────────────────────────────────────────────

def _worker(monkeypatch, info, record=None, calls=None):
    from src.ingestion import stream_worker as SW
    calls = calls if calls is not None else []
    records = {"nova:some.name": record if record is not None else {"channel": "some.name", "platform": "youtube"}}

    class Platform:
        async def get_stream_info(self, channel):
            if isinstance(info, Exception):
                raise info
            return info

        async def is_live(self, channel):
            return True

        async def close(self):
            pass

    async def broadcast(event, user_id=None):
        calls.append(("broadcast", event.get("event"), event.get("status")))

    async def slot(key):
        calls.append(("slot", key))
        return True

    monkeypatch.setattr(SW.host, "streams", lambda: records)
    monkeypatch.setattr(SW.host, "broadcast", broadcast)
    monkeypatch.setattr(SW.host, "acquire_live_slot", slot)
    monkeypatch.setattr(SW.host, "release_live_slot", lambda key: None)
    monkeypatch.setattr(SW.host, "set_status", lambda key, status: calls.append(("status", status)) or True)
    w = SW.StreamWorker(SW.WorkerConfig("some.name", "youtube", user_id="nova"), Platform(), queue=None,
                        shared_buffers={})
    return w, records, calls


LIVE_INFO = StreamInfo(channel="some.name", platform="youtube",
                       stream_url=f"https://www.youtube.com/watch?v={VID}", chat_channel_id=VID,
                       title="t", started_at=1_000_000.0, latency_s=15.0)


def test_a_moment_is_placed_behind_the_trigger_by_latency_and_chat_delay(monkeypatch):
    w, _, _ = _worker(monkeypatch, LIVE_INFO)
    w._stream_info = LIVE_INFO

    class Chat:
        delay_s = 10.0
    w._youtube_chat = Chat()
    got = w._youtube_moment(fired_at=1_000_000.0 + 3600.0, pre_roll=30, post_roll=12)
    assert got == {"source_video_id": VID, "source_start_s": 3545.0, "source_end_s": 3587.0}, \
        "an hour in, less 15 s the viewers are behind and 10 s chat is behind"
    w._stream_info = StreamInfo(channel="c", platform="youtube", stream_url="u", chat_channel_id=VID)
    assert w._youtube_moment(time.time(), 30, 10)["source_start_s"] == -1.0, "no start time: no second"


def test_a_youtube_session_is_chat_only(monkeypatch):
    """No recorder, no audio meter, no hardware slot: YouTube gives this
    server no video, and a session that starts no subprocess is not rationed."""
    from src.ingestion import stream_worker as SW
    from src.ingestion import clip_recorder
    from src.profiles.profile import StreamerProfile
    w, records, calls = _worker(monkeypatch, LIVE_INFO)

    def never(*a, **k):
        raise AssertionError("a YouTube session must not start this")

    async def never_async(*a, **k):
        raise AssertionError("a YouTube session must not start this")

    monkeypatch.setattr(SW, "AudioMeter", never)
    monkeypatch.setattr(clip_recorder, "ensure", never_async)
    built = {}

    class Engine:
        def __init__(self, channel, **kw):
            built.update(kw)

        async def run_evaluation_loop(self):
            await asyncio.sleep(3600)

        def stop(self):
            pass

    async def chat_ends(self):
        return None                      # ends the session at once

    async def no_preset(self, key):
        return None

    class PM:
        async def save(self, p):
            pass

    monkeypatch.setattr(SW, "TriggerEngine", Engine)
    monkeypatch.setattr(SW.StreamWorker, "_run_chat", chat_ends)
    monkeypatch.setattr(SW.StreamWorker, "_resolve_preset", no_preset)
    monkeypatch.setattr(SW, "get_profile_manager", lambda uid: PM())
    w._profile = StreamerProfile(channel="some.name", platform="youtube")
    w._running = True
    asyncio.run(w._run_session())
    assert not [c for c in calls if c[0] == "slot"], "no hardware slot is asked for"
    assert built["buffer"] is None, "the engine runs with no sound"
    rec = records["nova:some.name"]
    assert rec["youtube_video_id"] == VID and rec["youtube_started_at"] == 1_000_000.0
    assert rec["youtube_latency_s"] == 15.0
    assert ("broadcast", "stream_updated", None) in calls, "the dashboard is told which broadcast it is"


def test_a_refused_server_is_not_offline_and_not_a_toast(monkeypatch):
    from src.ingestion import stream_worker as SW
    from src.profiles.profile import StreamerProfile
    w, _, calls = _worker(monkeypatch, Y.YouTubeBlocked("Sign in to confirm you are not a bot"))
    slept = []

    class PM:
        async def load(self, channel, platform=None):
            return StreamerProfile(channel=channel, platform="youtube")

        async def save(self, p):
            pass

    async def sleep(seconds):
        slept.append(seconds)
        w._running = False               # one turn of the loop is enough

    monkeypatch.setattr(SW, "get_profile_manager", lambda uid: PM())
    monkeypatch.setattr(SW.asyncio, "sleep", sleep)
    asyncio.run(w.start())
    events = [c for c in calls if c[0] == "broadcast"]
    assert ("broadcast", "stream_error", None) not in events, "not this user's error, and not every half minute"
    assert ("broadcast", "stream_status", "reconnecting") in events, "and not 'offline': that would be a lie"
    assert slept == [120], "it waits longer than usual before asking YouTube again"


def test_an_offline_youtube_channel_is_looked_at_once_a_minute(monkeypatch):
    from src.ingestion import stream_worker as SW
    from src.ingestion.platform.base import ChannelOffline
    from src.profiles.profile import StreamerProfile
    w, _, calls = _worker(monkeypatch, ChannelOffline("not live"))
    slept = []

    class PM:
        async def load(self, channel, platform=None):
            return StreamerProfile(channel=channel, platform="youtube")

    async def sleep(seconds):
        slept.append(seconds)
        w._running = False

    monkeypatch.setattr(SW, "get_profile_manager", lambda uid: PM())
    monkeypatch.setattr(SW.asyncio, "sleep", sleep)
    asyncio.run(w.start())
    assert slept == [60] and ("broadcast", "stream_status", "offline") in calls


def test_no_viewer_clips_are_asked_of_twitch_for_a_youtube_channel():
    from src.ingestion import stream_worker as SW
    src = inspect.getsource(SW.StreamWorker._record_viewer_clips)
    assert 'if self._config.platform_name != "twitch":' in src


def test_a_manual_moment_is_built_from_the_streams_record():
    from src import main
    src = inspect.getsource(main)
    assert 'if platform not in ("twitch", "kick", "youtube"):' in src
    assert 'stream.get("youtube_video_id")' in src and "youtube_links.window(" in src
    assert "is not live on YouTube right now" in src


# ── who is offered it ────────────────────────────────────────────────────────

def test_the_switch_goes_nobody_staff_everyone():
    admin, early, plain = {"id": "a", "is_admin": True}, {"id": "e", "early_access": True}, {"id": "p"}
    assert youtube_live.mode() == "off"
    assert not any(youtube_live.allowed(u) for u in (admin, early, plain))
    assert youtube_live.set_mode("staff") == "staff" and youtube_live.mode() == "staff"
    assert youtube_live.allowed(admin) and youtube_live.allowed(early) and not youtube_live.allowed(plain)
    youtube_live.set_mode("everyone")
    assert youtube_live.allowed(plain) and not youtube_live.allowed(None)
    assert youtube_live.allowed(plain, at="staff") is False, "who would lose it can be asked before saving"
    with pytest.raises(ValueError):
        youtube_live.set_mode("public")
    assert youtube_live.mode() == "everyone", "a refused change changes nothing"


def _no_youtube(monkeypatch, exists=True, blocked=False, handle="lofigirl"):
    """YouTube as add_stream sees it, without the network."""
    asked = []

    class Fake:
        async def read_live_page(self, channel):
            asked.append(("page", channel))
            if blocked:
                raise Y.YouTubeBlocked("refused")
            if not exists:
                raise ValueError("not found")
            return {"state": "offline"}

        async def handle_for(self, channel_id):
            asked.append(("handle", channel_id))
            if blocked:
                raise Y.YouTubeBlocked("refused")
            return handle

        async def close(self):
            pass

    monkeypatch.setattr(Y, "YouTubePlatform", Fake)
    return asked


def test_youtube_is_refused_until_the_switch_says_so(client, monkeypatch):
    _no_youtube(monkeypatch)
    body = {"channel": "@LofiGirl", "platform": "youtube"}
    r = client.login("boss").post("/streams", json=body)
    assert r.status_code == 403 and "not open on your account" in r.json()["detail"], "off: not even staff"
    youtube_live.set_mode("staff")
    assert client.login("nova").post("/streams", json=body).status_code == 403, "staff only: a paying user waits"
    assert client.login("nova").get("/me").json()["features"]["youtube_live"] is False
    r = client.login("boss").post("/streams", json=body)
    assert r.status_code == 201 and r.json()["channel"] == "lofigirl" and r.json()["platform"] == "youtube"
    assert client.login("boss").get("/me").json()["features"]["youtube_live"] is True
    youtube_live.set_mode("everyone")
    assert client.login("nova").post("/streams", json=body).status_code == 201


def test_what_is_pasted_becomes_one_channel_or_one_sentence(client, monkeypatch):
    youtube_live.set_mode("everyone")
    c = client.login("boss")
    asked = _no_youtube(monkeypatch)
    r = c.post("/streams", json={"channel": "https://www.youtube.com/@Some.Name/live?si=x", "platform": "youtube"})
    assert r.status_code == 201 and r.json()["channel"] == "some.name", "a full stop is part of a YouTube name"
    assert asked == [("page", "some.name")], "YouTube is asked once whether it exists"
    r = c.post("/streams", json={"channel": "https://www.youtube.com/watch?v=" + VID, "platform": "youtube"})
    assert r.status_code == 422 and "not a channel" in r.json()["detail"][0]["msg"]
    uc = "UCSJ4gkVC6NrvII8umztf0Ow"
    r = c.post("/streams", json={"channel": "https://www.youtube.com/channel/" + uc, "platform": "youtube"})
    assert r.status_code == 201 and r.json()["channel"] == "lofigirl", "an id is stored as its @name"
    assert ("handle", uc) in asked
    # The same channel again, however it is written, is the same channel.
    assert c.post("/streams", json={"channel": "@LOFIGIRL", "platform": "youtube"}).status_code == 409


def test_a_channel_that_does_not_exist_is_refused_and_a_refusal_is_not_the_users_mistake(client, monkeypatch):
    youtube_live.set_mode("everyone")
    c = client.login("boss")
    _no_youtube(monkeypatch, exists=False)
    r = c.post("/streams", json={"channel": "@nobodyhere", "platform": "youtube"})
    assert r.status_code == 400 and "no YouTube channel called @nobodyhere" in r.json()["detail"]
    _no_youtube(monkeypatch, handle="")
    r = c.post("/streams", json={"channel": "UCaaaaaaaaaaaaaaaaaaaaaa", "platform": "youtube"})
    assert r.status_code == 400 and "@name" in r.json()["detail"]
    _no_youtube(monkeypatch, blocked=True)
    r = c.post("/streams", json={"channel": "@whenblocked", "platform": "youtube"})
    assert r.status_code == 201, "YouTube refusing the server says nothing about the channel"
    r = c.post("/streams", json={"channel": "UCbbbbbbbbbbbbbbbbbbbbbb", "platform": "youtube"})
    assert r.status_code == 503, "but an id cannot be stored without its name"


def test_twitch_and_kick_names_are_held_to_their_own_rule(client):
    c = client.login("boss")
    for platform in ("twitch", "kick"):
        r = c.post("/streams", json={"channel": "some.name", "platform": platform})
        assert r.status_code == 422, platform
    assert c.post("/streams", json={"channel": "x", "platform": "rumble"}).status_code == 422
    api = client.api
    assert api._clean_channel("Some.Name") == "some.name"
    from fastapi import HTTPException
    for bad in (".x", "x.", "a..b", "a/b", ""):
        with pytest.raises(HTTPException):
            api._clean_channel(bad)


def test_a_youtube_channel_can_be_removed_by_its_dotted_name(client, monkeypatch):
    youtube_live.set_mode("everyone")
    _no_youtube(monkeypatch)
    c = client.login("boss")
    assert c.post("/streams", json={"channel": "@some.name", "platform": "youtube"}).status_code == 201
    assert c.delete("/streams/some.name").status_code in (200, 204)
    assert not [s for s in c.get("/streams").json() if s["channel"] == "some.name"]


def test_youtube_has_no_search_or_live_list(client):
    c = client.login("boss")
    assert c.get("/streams/suggest?platform=youtube").json() == {"recent": [], "popular": []}
    assert c.get("/streams/suggest?platform=youtube&q=lofi").json() == {"results": []}


# ── the admin's switch ───────────────────────────────────────────────────────

def test_narrowing_the_switch_stops_the_channels_of_whoever_loses_it(client, monkeypatch):
    api = client.api
    _no_youtube(monkeypatch)
    said = []
    real = api.broadcast

    async def spy(event, user_id=None):
        said.append((event.get("event"), user_id))
        return await real(event, user_id=user_id)

    monkeypatch.setattr(api, "broadcast", spy)
    # client.login() signs the ONE test client in as somebody else, so the
    # account is named again before each request.
    boss = lambda: client.login("boss")
    nova = lambda: client.login("nova")
    assert nova().post("/admin/youtube/offer", json={"mode": "everyone"}).status_code == 403
    assert boss().post("/admin/youtube/offer", json={"mode": "public"}).status_code == 422
    d = boss().post("/admin/youtube/offer", json={"mode": "everyone"}).json()
    assert d["mode"] == "everyone" and d["offered"] is True and d["stopped"] == 0
    assert ("youtube_live_changed", None) in said, "every open dashboard is told"
    assert boss().post("/streams", json={"channel": "@one", "platform": "youtube"}).status_code == 201
    assert nova().post("/streams", json={"channel": "@two", "platform": "youtube"}).status_code == 201
    assert boss().get("/admin/youtube").json()["channels"] == 2
    said.clear()
    d = boss().post("/admin/youtube/offer", json={"mode": "staff"}).json()
    assert d["stopped"] == 1 and d["channels"] == 1, "nova loses it and her channel stops; staff keep theirs"
    assert ("stream_removed", "nova") in said and ("youtube_live_changed", None) in said
    keys = set(api._streams)
    assert "boss:one" in keys and "nova:two" not in keys
    said.clear()
    assert boss().post("/admin/youtube/offer", json={"mode": "staff"}).json()["stopped"] == 0
    assert not said, "saving the same position again does and says nothing"
    d = boss().post("/admin/youtube/offer", json={"mode": "off"}).json()
    assert d["stopped"] == 1 and d["offered"] is False and "boss:one" not in api._streams


def test_the_admin_page_shows_the_switch_and_a_refusal(client, monkeypatch):
    api = client.api
    h = api.ADMIN_HTML
    assert 'id="yt-modes"' in h and "apiJson('/admin/youtube/offer', 'POST', {mode: to})" in h
    assert "This stops the YouTube channels of every account that loses it" in h
    monkeypatch.setitem(Y.last_blocked, "at", 1_800_000_000.0)
    monkeypatch.setitem(Y.last_blocked, "reason", "Sign in to confirm you are not a bot")
    d = client.login("boss").get("/admin/youtube").json()
    assert d["blocked_at"] == 1_800_000_000.0 and "not a bot" in d["blocked_reason"]
    assert [m["key"] for m in d["modes"]] == ["off", "staff", "everyone"] and d["mode"] == "off"


# ── a moment has no file, and every door says so ─────────────────────────────

def _moment(api, uid="boss", status="pending"):
    d = asyncio.run(ClipProcessor().start(_job(user_id=uid, channel="lofigirl"))).to_dict()
    d["status"] = status
    api._clips[d["id"]] = d
    return d


def test_a_moments_state_is_link_not_a_file_that_went_missing(client):
    api = client.api
    m = _moment(api)
    assert api._file_state(m) == "link"
    out = api._clip_out(m)
    assert out["has_file"] is False and out["fetchable"] is False and out["file_state"] == "link"
    assert out["embed_url"].startswith("https://www.youtube-nocookie.com/embed/")
    listed = [c for c in client.login("boss").get("/clips").json() if c["id"] == m["id"]]
    assert listed and listed[0]["file_state"] == "link" and listed[0]["start_seconds"] == 3601.0


def test_every_door_that_needs_the_video_refuses_a_moment(client, monkeypatch):
    api = client.api
    m = _moment(api)
    c = client.login("boss")
    r = c.post(f"/clips/{m['id']}/fetch")
    assert r.status_code == 409 and r.json()["detail"] == api.YOUTUBE_NO_FILE
    with pytest.raises(api.HTTPException) as e:
        asyncio.run(api._clip_into_library(m["id"], "boss"))
    assert e.value.status_code == 409 and "cannot be downloaded, edited or posted" in e.value.detail
    assert c.get(f"/clips/{m['id']}/file").status_code == 404
    for fn in ("send_clip_to_editor", "publish_schedule_add", "publish_post_now"):
        assert "_clip_into_library(" in inspect.getsource(getattr(api, fn)), \
            f"{fn} goes through the door that refuses a moment"


def test_approving_a_moment_keeps_it_and_starts_nothing_that_needs_a_file(client, monkeypatch):
    api = client.api
    from src.autopilot import runner
    kicked = []
    monkeypatch.setattr(runner, "kick", lambda coro: (kicked.append(coro), coro.close()))
    m = _moment(api)
    r = client.login("boss").post(f"/clips/{m['id']}/approve")
    assert r.status_code == 200 and r.json()["status"] == "approved" and r.json()["file_state"] == "link"
    assert kicked == [], "no library copy and no Autopilot run for a moment"
    api._clips["tw"] = {"id": "tw", "user_id": "boss", "channel": "x", "platform": "twitch",
                        "status": "pending", "created_at": time.time()}
    assert client.login("boss").post("/clips/tw/approve").status_code == 200
    assert len(kicked) == 2, "a clip with a file still gets both"


def test_the_review_queue_can_be_cleared_on_the_youtube_side(client):
    api = client.api
    assert api._clip_platform_filter("YouTube") == "youtube"
    m = _moment(api)
    _moment_other = dict(m, id="tw-keep", platform="twitch")
    api._clips["tw-keep"] = _moment_other
    assert client.login("boss").post("/clips/clear-pending?platform=youtube").status_code == 200
    assert m["id"] not in api._clips and "tw-keep" in api._clips


def test_youtubes_player_may_be_framed(client):
    csp = client.login("boss").get("/me").headers["content-security-policy"]
    assert "frame-src https://clips.twitch.tv https://player.twitch.tv https://www.youtube-nocookie.com;" in csp


def test_the_legal_pages_say_it_only_while_it_is_offered(client):
    c = client.login("boss")
    assert "YouTube moment" not in c.get("/privacy").text and "YouTube moment" not in c.get("/cookies").text
    assert "<!--YOUTUBE_FIELDS-->" not in c.get("/privacy").text
    youtube_live.set_mode("staff")
    p = c.get("/privacy").text
    assert "YouTube video identifier" in p and "do not record or store any video of a YouTube broadcast" in p
    assert "privacy-enhanced mode" in c.get("/cookies").text
    youtube_live.set_mode("off")
    assert "YouTube moment" not in c.get("/privacy").text, "and it leaves with the switch"


# ── the dashboard ────────────────────────────────────────────────────────────

def test_the_dashboard_has_a_youtube_side_only_while_offered():
    from src.dashboard.aurora_html import DASHBOARD_HTML as A
    assert "const ytOn = !!(me && me.features && me.features.youtube_live);" in A
    assert "{ytOn && <button className={'plat-sw-btn '+(activePlatform==='youtube'?'sw-on-youtube':'sw-off')}" in A
    assert "if(activePlatform==='youtube' && me && me.features && !me.features.youtube_live){" in A, \
        "taken away while open: back to Twitch, but only once /me has answered"
    assert "msg.event==='youtube_live_changed'" in A, "the switch reaches open tabs (realtime rule 2)"
    assert "const YT_BLOCKED=['vod','uploads','schedule'];" in A
    assert "else if(activePlatform==='youtube' && YT_BLOCKED.includes(view)) screen=<YouTubeNoFile/>;" in A


def test_a_moment_plays_in_youtubes_player_and_offers_no_file():
    from src.dashboard.aurora_html import DASHBOARD_HTML as A
    assert "const yt = clip.platform === 'youtube';" in A
    assert "(yt ? embed : embed + (embed.indexOf('?')>=0?'&':'?') + 'parent='" in A, \
        "Twitch's parent= is not added to YouTube's address"
    assert "<b>A moment, not a file.</b>" in A and "Open on YouTube" in A
    assert "use the Clip button" in A
    assert "flash('Error: '+errText(e))" in A, "a refusal written for the person is shown as written"
    assert "placeholder={onYouTube ? '@name or youtube.com/@name' : 'search a streamer'}" in A
