"""Autopilot's worker: approved clip in, edited clip out, and a scheduled
post too when the account has switched that on in the Scheduler.

Two ways in, both from api.py: `maybe_run(clip)` right after an approval,
and `maybe_run_by_id(clip_id)` when a clip's file lands (the file can arrive
after the approval — the cut waits for the moment's tail). Both are safe to
call more than once: the clip carries its own `autopilot` record and a clip
that is already rendering, scheduled or posted is left alone.

What is written where, in order, so a restart mid-run loses at most one
step and never double-posts:

    clip["autopilot"] = {status: "rendering"}        → tab shows the badge
    ffmpeg render → uploads library (source="render") → the file exists
    schedule item (source="autopilot")                → the calendar shows it
    clip["autopilot"] = {status: "scheduled", item_id, due_at}

THE SCHEDULER'S OWN SWITCH (owner, 2026-12-28: "you only get clips in the
scheduler if you turn it on in the scheduler otherwise dont put them there").
With the account's `scheduler_auto` preference off, which is the default, the
last two lines are not written: the render is saved to the library and the
record is

    clip["autopilot"] = {status: "edited", upload_id}

A finished edit either way: no pass takes the clip again, "Clear queue"
leaves it alone, and switching the preference on later queues only the clips
edited from then on.

A failure at any step lands as {status: "failed", error} on the clip, with
the reason, and the card says so. Retries are the user's: "Run Autopilot
on my approved clips" clears failed records and tries again.
"""

from __future__ import annotations

import asyncio
import re
import time
from pathlib import Path

import structlog

from config.settings import settings
from src.autopilot import caption_for, next_due, title_for
from src.autopilot import render as ap_render

log = structlog.get_logger(__name__)


def _plan_seconds(plan) -> float:
    from src.autopilot.plan import plan_duration
    return round(plan_duration(plan), 2)

_inflight: set[str] = set()
# Clips approved this long ago or less are eligible for the bulk "run now".
RUN_NOW_WINDOW_S = 30 * 24 * 3600
RUN_NOW_MAX = 25
MAX_BATCHES = 10            # 250 clips in one pass, then it stops rather than run away
# Users whose backlog is being worked through right now, so switching Autopilot
# on twice, or pressing the button mid-run, does not start a second pass over
# the same clips.
_backlogs: set[str] = set()
# Clips the user removed while they were being edited: the render in hand runs
# to its end (it cannot be un-run cheaply) but its result is thrown away rather
# than saved and scheduled. And users who pressed "Clear queue", so a pass that
# is mid-way stops after the clip in hand.
_cancelled: set[str] = set()
_stops: set[str] = set()
# A clip still marked "rendering" this long after it started is not being
# rendered: the worst honest case is a 170s edit at the 10x allowance (~28 min)
# plus the caption step, so past this the record is a leftover, and a pass
# takes the clip again instead of skipping it forever. (One genuinely in this
# process is protected separately by `_inflight`.)
STALE_RENDER_S = 45 * 60


def eligible(clip: dict, cfg: dict) -> bool:
    """Approved, on Autopilot, and not already handled."""
    if not cfg.get("enabled") or clip.get("status") != "approved":
        return False
    st = (clip.get("autopilot") or {}).get("status")
    return st in (None, "", "waiting_file")


def queues_edits(uid: str) -> bool:
    """Does this account want its edited clips put in the Scheduler by
    themselves? The Scheduler screen's switch (prefs `scheduler_auto`), off
    unless they turned it on there."""
    from src.auth import users as user_store
    return bool(user_store.prefs_for(uid).get("scheduler_auto"))


async def _tell_not_queued(uid: str, notify) -> None:
    """Said ONCE, in the bell, to an account Autopilot used to queue posts
    for: its edits now stop at the Clip Library until the Scheduler's switch
    is on. Somebody who never had a post queued by Autopilot has nothing to be
    surprised by, and the Autopilot section says the same to everyone."""
    from src.auth import users as user_store
    from src.publish import schedule as sched
    try:
        if not any(i.source == "autopilot" for i in sched.for_user(uid)):
            return
        if not user_store.told_scheduler_switch_once(uid):
            return
        user_store.add_notices({uid: {
            "title": "Autopilot no longer fills your Scheduler by itself",
            "body": ("Autopilot still edits every clip you accept and saves it to your Clip "
                     "Library. To have edited clips queued and posted again, turn on "
                     "\"Add edited clips automatically\" at the top of the Scheduler.")}})
        await notify({"event": "inbox_changed"}, uid)
    except Exception as exc:
        log.warning("autopilot_switch_notice_failed", user_id=uid, error=str(exc))


def _safe_name(raw: str) -> str:
    return (re.sub(r"[^A-Za-z0-9 ._-]", "", raw)[:60].strip(" .") or "clip")


async def _captions_for(path: Path, language: str = "en") -> list:
    """[(start, end, text)] from the server's Whisper pass in the account's
    `language`, cached on disk beside the file the way the editor's captions
    are. Any failure is an empty list: captions are a bonus, never the reason
    a post is missed."""
    from src.captions import transcribe as cap
    try:
        payload = cap.load_for(path, language)
        if payload is None:
            payload = await cap.transcribe(path, language=language)
            cap.save(path, payload)
        return [(s["start"], s["end"], s["text"]) for s in (payload.get("segments") or [])
                if s.get("text")]
    except Exception as exc:
        log.warning("autopilot_captions_skipped", error=str(exc))
        return []


def render_name(clip: dict) -> str:
    return _safe_name(f"{clip.get('channel', 'clip')}-{clip.get('clip_title') or clip.get('stream_title') or 'highlight'}") + "-9x16.mp4"


async def save_render(uid: str, clip: dict, dst: Path, name: str | None = None):
    """Move a finished render into the user's library, then delete the
    working copy either way. Shared by Autopilot and the admin test button,
    so both land a render in the same place with the same name."""
    from src.uploads import library as upload_lib

    async def _chunks():
        with dst.open("rb") as fh:
            while True:
                b = fh.read(1024 * 1024)
                if not b:
                    break
                yield b
    try:
        return await upload_lib.save_stream(uid, name or render_name(clip), _chunks(), source="render")
    finally:
        dst.unlink(missing_ok=True)


class _Removed(Exception):
    """The user took the clip out of Autopilot while it was being edited."""


async def process_clip(clip: dict, cfg: dict, notify, *, connected: set[str]) -> dict:
    """Render, save, schedule. Returns the clip's autopilot record."""
    from src.dashboard import api
    from src.clips import files as clip_files
    from src.uploads import library as upload_lib
    from src.publish import schedule as sched

    cid, uid = clip["id"], clip["user_id"]
    if cid in _inflight:
        return clip.get("autopilot") or {}
    _inflight.add(cid)

    async def mark(rec: dict) -> None:
        if cid in _cancelled:
            return                      # removed by the user: leave it "skipped"
        clip["autopilot"] = rec
        api._save_clips()
        await notify({"event": "clip_updated", "clip": api._clip_out(clip)}, uid)

    try:
        src = clip_files.path_for(cid)
        if not src or not src.exists():
            await mark({"status": "waiting_file", "at": time.time()})
            return clip["autopilot"]
        await mark({"status": "rendering", "at": time.time()})

        duration = float(clip.get("duration_seconds") or 0.0)
        caption_note = ""
        out_dir = Path(settings.local_storage_path) / "autopilot"
        dst = out_dir / f"{cid}.mp4"
        from src.auth import users as user_store
        from src.autopilot import auto_edit
        from src import language as _language
        # Captions and the title in the account's language (src/language.py).
        lang = _language.for_user_id(uid)
        if auto_edit.uses_new_edit(user_store.get_by_id(uid)):
            # ADMINS: the plan-based edit (blur frame, slides + whoosh, the
            # user's hook if they picked one), owner 2026-09-23: "implemented
            # to the admins right now so we can test it out".
            started = time.time()

            async def on_stage(name: str) -> None:
                # Removed while it waited or wrote captions: stop here instead
                # of rendering a clip nobody wants (2-3 CPU minutes on this box,
                # holding the one render slot the next clip is waiting for).
                if cid in _cancelled:
                    raise _Removed()
                # "Writing captions…" then "Rendering…", so a slow step is
                # SEEN, not a card frozen on "Editing…".
                await mark({"status": "rendering", "stage": name, "at": started})

            plan = await auto_edit.make(clip, dst, captions=bool(cfg.get("edit_captions", True)),
                                        mode=cfg.get("mode") or "clipper",
                                        template=cfg.get("edit_template") or "suggested",
                                        title=title_for({**cfg, "title": cfg.get("edit_title", False)}, clip, lang),
                                        on_stage=on_stage, language=lang)
            duration = _plan_seconds(plan)
            caption_note = getattr(plan, "caption_note", "") or ""
        else:
            captions = []
            if cfg.get("captions") and settings.captions_enabled:
                captions = await _captions_for(src, lang)
            if cid in _cancelled:
                raise _Removed()
            from src.billing.plans import uid_priority_level
            await ap_render.render(src, dst, cfg["template"], title=title_for(cfg, clip, lang),
                                   captions=captions, duration=duration,
                                   priority=uid_priority_level(uid))

        if cid in _cancelled:
            dst.unlink(missing_ok=True)
            return clip.get("autopilot") or {}
        up = await save_render(uid, clip, dst)

        if not queues_edits(uid):
            # The Scheduler's switch is off: the edit is theirs, in the Clip
            # Library and the Editor, and nothing is queued.
            await notify({"event": "upload_added", "upload": up.public(),
                          "quota": upload_lib.quota(uid)}, uid)
            rec = {"status": "edited", "at": time.time(), "upload_id": up.id}
            if caption_note:
                rec["note"] = caption_note
            await mark(rec)
            log.info("autopilot_edited", clip_id=cid, user_id=uid, upload=up.id)
            await _tell_not_queued(uid, notify)
            return clip["autopilot"]

        platforms = [p for p in cfg["platforms"] if p in connected]
        due = next_due(cfg, time.time(), sched.last_due_from(uid, "autopilot"))
        item = sched.add(uid, up.id, up.filename, caption_for(cfg, clip, lang), platforms, due,
                         duration_s=duration, ratio="9:16", fmt="mp4", source="autopilot")
        await notify({"event": "schedule_added", "item": item.public()}, uid)
        await notify({"event": "upload_added", "upload": up.public(),
                      "quota": upload_lib.quota(uid)}, uid)
        rec = {"status": "scheduled", "at": time.time(), "item_id": item.id,
               "due_at": due, "platforms": platforms}
        if caption_note:
            rec["note"] = caption_note
        await mark(rec)
        log.info("autopilot_scheduled", clip_id=cid, user_id=uid, item=item.id,
                 due_at=due, platforms=platforms)
        return clip["autopilot"]
    except _Removed:
        dst.unlink(missing_ok=True)
        log.info("autopilot_removed_mid_edit", clip_id=cid)
        return clip.get("autopilot") or {}
    except ap_render.RenderError as exc:
        await mark({"status": "failed", "at": time.time(), "error": exc.args[0]})
    except Exception as exc:
        log.exception("autopilot_crashed", clip_id=cid)
        await mark({"status": "failed", "at": time.time(),
                    "error": f"Unexpected error: {exc}"[:200]})
    finally:
        _inflight.discard(cid)
        _cancelled.discard(cid)
    return clip.get("autopilot") or {}


async def maybe_run(clip: dict) -> None:
    """The approval hook. Quiet when Autopilot is off, the plan is not Pro,
    or the clip is already handled."""
    from src.auth import users as user_store
    from src.billing.plans import limits_for
    from src.dashboard import api
    from src.publish import connections
    user = user_store.get_by_id(clip.get("user_id") or "")
    if not user or not limits_for(user)["uploads"]:
        return
    cfg = user_store.autopilot_for(user["id"])
    if not eligible(clip, cfg):
        return
    await process_clip(clip, cfg, api.broadcast,
                       connected=connections.connected_platforms(user["id"]))


async def maybe_run_by_id(clip_id: str) -> None:
    """The file-arrived hook."""
    from src.dashboard import api
    clip = api._clips.get(clip_id)
    if clip:
        await maybe_run(clip)


_tasks: set[asyncio.Task] = set()


def kick(coro) -> None:
    """Fire-and-forget from a request handler or a hook. The task is held
    (the loop keeps only a weak reference) and a crash in it is logged, so a
    hook can never break, or wait on, the caller."""
    task = asyncio.create_task(coro)
    _tasks.add(task)

    def _done(t: asyncio.Task) -> None:
        _tasks.discard(t)
        if not t.cancelled() and t.exception() is not None:
            log.warning("autopilot_hook_failed", error=str(t.exception()))
    task.add_done_callback(_done)


def _collect(uid: str, now: float, *, retry_failed: bool, skip: set[str]) -> list[dict]:
    """The approved clips a pass should take next, oldest first, capped."""
    from src.dashboard import api
    from src.clips import files as clip_files
    todo = []
    for c in api._clips.values():
        if c.get("user_id") != uid or c.get("status") != "approved" or c["id"] in skip:
            continue
        if now - float(c.get("approved_at") or c.get("created_at") or 0) > RUN_NOW_WINDOW_S:
            continue
        rec = c.get("autopilot") or {}
        st = rec.get("status")
        if st in ("scheduled", "edited", "skipped"):
            continue
        if st == "failed" and not retry_failed:
            continue
        if st == "rendering" and now - float(rec.get("at") or 0) < STALE_RENDER_S:
            continue
        p = clip_files.path_for(c["id"])
        if not p or not p.exists():
            continue
        todo.append(c)
    todo.sort(key=lambda c: float(c.get("approved_at") or 0))
    return todo[:RUN_NOW_MAX]


async def run_now(uid: str, *, force: bool = True, retry_failed: bool = True) -> int:
    """The bulk button, and what switching Autopilot ON does: every recently
    approved clip with a file that Autopilot has not scheduled, oldest first.

    It works in batches of RUN_NOW_MAX until nothing is left, so 54 accepted
    clips are all gone through, not the first 25 (owner, 2026-09-29: it ran all
    night and 54 were still untouched). The first batch also retries clips that
    failed; later ones do not, and no clip is taken twice in one pass, so a
    clip that keeps failing cannot loop the pass.

    `force` is the button's: pressed while Autopilot is off it still runs, as
    it always has. Switching Autopilot on passes force=False, so turning it
    back OFF while the pass is in flight stops it after the clip in hand."""
    from src.auth import users as user_store
    from src.dashboard import api
    from src.publish import connections
    if uid in _backlogs:
        return 0
    _backlogs.add(uid)
    _stops.discard(uid)
    try:
        done, seen, first = 0, set(), retry_failed
        log.info("autopilot_pass_started", user_id=uid, force=force)
        for _batch in range(MAX_BATCHES):
            todo = _collect(uid, time.time(), retry_failed=first, skip=seen)
            first = False
            if not todo:
                break
            for c in todo:
                seen.add(c["id"])
                c["autopilot"] = {}                 # a failed one gets another go
            for c in todo:
                # Re-read every time: switching Autopilot OFF mid-run has to
                # stop the run, not just the next approval.
                live = user_store.autopilot_for(uid)
                if not live.get("enabled") and not force:
                    return done
                if uid in _stops:
                    return done             # "Clear queue" was pressed
                if (c.get("autopilot") or {}).get("status") == "skipped":
                    continue                # removed while it waited its turn
                await process_clip(c, {**live, "enabled": True}, api.broadcast,
                                   connected=connections.connected_platforms(uid))
                done += 1
        return done
    finally:
        _backlogs.discard(uid)
        log.info("autopilot_pass_done", user_id=uid)


async def remove_clip(uid: str, clip: dict, notify) -> str:
    """Take one clip out of Autopilot ("x out clips they changed their mind
    about", owner 2026-09-29). Returns what happened:

      "removed"  it will not be edited, or its edit and queued post are gone;
      "posted"   it has already gone out, or is going out right now, so it is
                 left exactly as it is;
      "edited"   it is a finished edit in the Clip Library with nothing
                 queued (the Scheduler's switch was off), so there is nothing
                 of Autopilot's left to take back: the edit is deleted from
                 the Clip Library like any other.

    Whatever stage it was at: a waiting clip is marked `skipped` so no pass
    takes it; one being edited has its result thrown away when the render
    ends; one already in the Scheduler has that queued post AND its rendered
    file removed (the file only exists for Autopilot, and holds upload quota).
    Nothing that has posted is ever touched.
    """
    from src.dashboard import api
    from src.publish import schedule as sched
    from src.uploads import library as upload_lib
    rec = clip.get("autopilot") or {}
    if rec.get("status") == "edited":
        return "edited"
    if rec.get("status") == "scheduled":
        item = sched.get(rec.get("item_id") or "", uid)
        if item is not None:
            if item.status == sched.POSTING or item.posted_on() or item.status == sched.POSTED:
                return "posted"
            sched.remove(item.id, uid)
            await notify({"event": "schedule_removed", "item_id": item.id}, uid)
            if item.upload_id and upload_lib.delete(item.upload_id, uid):
                for dropped in sched.drop_upload(item.upload_id, uid):
                    await notify({"event": "schedule_removed", "item_id": dropped}, uid)
                await notify({"event": "upload_removed", "upload_id": item.upload_id,
                              "quota": upload_lib.quota(uid)}, uid)
    if clip["id"] in _inflight:
        # Only when a render of it really is running in THIS process. A clip
        # merely marked "rendering" by a process that has since died has
        # nothing to cancel, and a leftover entry here would silence every later
        # update to it.
        _cancelled.add(clip["id"])
    clip["autopilot"] = {"status": "skipped", "at": time.time()}
    api._save_clips()
    await notify({"event": "clip_updated", "clip": api._clip_out(clip)}, uid)
    return "removed"


async def restore_clip(uid: str, clip: dict, notify) -> None:
    """Put a removed (or failed) clip back: it is handled again, right away if
    Autopilot is on."""
    from src.auth import users as user_store
    from src.dashboard import api
    clip["autopilot"] = {}
    api._save_clips()
    await notify({"event": "clip_updated", "clip": api._clip_out(clip)}, uid)
    if user_store.autopilot_for(uid).get("enabled"):
        kick(maybe_run(clip))          # in the background: the click must not wait for the edit


async def retry_clip(uid: str, clip: dict, notify) -> None:
    """The Retry button on a failed clip (owner, 2026-09-30). Edits it again
    now, whether or not Autopilot is switched on (it is the person asking),
    in the background; progress arrives as clip_updated like any edit."""
    from src.auth import users as user_store
    from src.dashboard import api
    from src.publish import connections
    clip["autopilot"] = {}
    api._save_clips()
    await notify({"event": "clip_updated", "clip": api._clip_out(clip)}, uid)
    cfg = {**user_store.autopilot_for(uid), "enabled": True}
    kick(process_clip(clip, cfg, notify, connected=connections.connected_platforms(uid)))


async def retry_failed(uid: str, notify) -> int:
    """"Retry all": every failed clip of this user gets another go, oldest
    first, in one background pass. Returns how many were queued."""
    from src.dashboard import api
    n = 0
    for c in list(api._clips.values()):
        if c.get("user_id") != uid or c.get("status") != "approved":
            continue
        if (c.get("autopilot") or {}).get("status") != "failed":
            continue
        c["autopilot"] = {}
        await notify({"event": "clip_updated", "clip": api._clip_out(c)}, uid)
        n += 1
    if n:
        api._save_clips()
        # A pass already running takes them in its next batch; otherwise this
        # starts one. Failed records are already cleared, so no retry flag.
        kick(run_now(uid, force=True, retry_failed=False))
    return n


async def clear_queue(uid: str, notify) -> dict:
    """Clear everything Autopilot has not finished for this user: the clips
    waiting their turn, the one being edited, failures, and every queued post it
    made that has not gone out. Posted clips are left alone. Stops a pass that
    is mid-way. Autopilot itself stays on or off as it was."""
    from src.dashboard import api
    from src.clips import files as clip_files
    _stops.add(uid)
    now = time.time()
    removed = kept = 0
    for c in list(api._clips.values()):
        if c.get("user_id") != uid or c.get("status") != "approved":
            continue
        st = (c.get("autopilot") or {}).get("status") or ""
        if st in ("skipped", "edited"):
            continue                    # removed already, or a finished edit
        if not st or st == "waiting_file":
            # Only clips a pass WOULD have taken; an old or file-less one was
            # never in the queue.
            if now - float(c.get("approved_at") or c.get("created_at") or 0) > RUN_NOW_WINDOW_S:
                continue
            p = clip_files.path_for(c["id"])
            if not p or not p.exists():
                continue
        result = await remove_clip(uid, c, notify)
        if result == "removed":
            removed += 1
        else:
            kept += 1
    return {"removed": removed, "kept_posted": kept}



# ── the sweeper: Autopilot keeps itself going ────────────────────────────────
#
# Owner, 2026-09-30: "I just need the auto pilot to work". Autopilot used to
# run only on events: an approval, a file arriving, switching it on, the
# button. Any one of those that was missed (a deploy restart mid-pass, a clip
# approved before its file existed and never fetched, a hook that errored)
# left accepted clips sitting with no record forever, and the tab looked
# frozen. Production had 21 such clips on an account with Autopilot ON.
#
# So every SWEEP_EVERY_S, for every account with Autopilot on and the plan
# for it, this starts a pass if there is anything to take and no pass is
# already running, and asks for the file of accepted clips that have none.
# Failed clips are NOT retried here (a clip that always fails would take the
# box's one render slot every two minutes); the button still retries them.

SWEEP_EVERY_S = 120
FETCH_PER_SWEEP = 3             # streamlink downloads started per sweep
FETCH_RETRY_S = 3600            # a clip whose fetch failed is asked again after this
_fetch_tried: dict[str, float] = {}


def _missing_files(uid: str, now: float) -> list[dict]:
    """Accepted clips Autopilot would take but that have no file yet."""
    from src.dashboard import api
    from src.clips import files as clip_files
    out = []
    for c in api._clips.values():
        if c.get("user_id") != uid or c.get("status") != "approved":
            continue
        if now - float(c.get("approved_at") or c.get("created_at") or 0) > RUN_NOW_WINDOW_S:
            continue
        if (c.get("autopilot") or {}).get("status") not in (None, "", "waiting_file"):
            continue
        p = clip_files.path_for(c["id"])
        if p and p.exists():
            continue
        out.append(c)
    out.sort(key=lambda c: -float(c.get("approved_at") or 0))   # newest first
    return out


def _fetch_missing(uid: str, now: float) -> int:
    from src.dashboard import api
    from src.clips import fetch as clip_fetch
    started = 0
    for c in _missing_files(uid, now):
        if started >= FETCH_PER_SWEEP:
            break
        if not clip_fetch.fetchable(c) or clip_fetch.in_flight(c["id"]):
            continue
        if now - _fetch_tried.get(c["id"], 0) < FETCH_RETRY_S:
            continue
        _fetch_tried[c["id"]] = now
        api._start_fetch(c)             # on success: on_clip_file_ready → maybe_run
        started += 1
    return started


async def sweep_once(now: float | None = None) -> list[str]:
    """One sweep. Returns the users a pass was started for."""
    from src.auth import users as user_store
    from src.autopilot import normalize
    from src.billing.plans import limits_for
    now = time.time() if now is None else now
    started = []
    for u in user_store._load():
        uid = u.get("id")
        if not uid or not normalize(u.get("autopilot") or {}).get("enabled"):
            continue
        if not limits_for(u).get("uploads"):
            continue
        fetched = _fetch_missing(uid, now)
        if fetched:
            log.info("autopilot_fetching_files", user_id=uid, count=fetched)
        if uid in _backlogs:
            continue
        if _collect(uid, now, retry_failed=False, skip=set()):
            kick(run_now(uid, force=False, retry_failed=False))
            started.append(uid)
    return started


async def sweep_task() -> None:
    await asyncio.sleep(30)             # let startup finish loading clips
    while True:
        try:
            await sweep_once()
        except Exception as exc:
            log.warning("autopilot_sweep_error", error=str(exc))
        await asyncio.sleep(SWEEP_EVERY_S)
