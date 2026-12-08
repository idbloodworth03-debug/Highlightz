"""The Clip Editor on a big video: the trim handles can always be grabbed, and
the stage never goes black while the video catches up.

Owner, 2026-12-08, on a 3-minute 1280x720 clip: "I went to trim the video and
it would not move and then I changed the aspect ratio and everything went
black", then "I think it is because it is a big video because it eventually
worked but I need this to work faster and not bug for the user".

Reproduced in Chromium on a 3-minute file over a throttled connection, before
the fix:
  - the start handle sat under the playhead (z-index 3 over 2) on open, and the
    end handle half outside the strip, clipped by its overflow: pressing either
    scrubbed the playhead and the cut stayed 0:00-3:02;
  - React rewrote the canvas's width/height on a shape change, which clears it,
    and with the video still fetching the part the playhead had moved to there
    was no frame to paint: black until the fetch finished.
After: both handles drag (cut 0:43.8-1:50.8 in the same run), the last picture
is kept through a shape change mid-fetch (centre pixel 31,42,221 instead of
0,0,0,0), and a "Loading the video..." pill shows until the frame is ready.
"""

import re
from pathlib import Path

SRC = Path("src/dashboard/aurora_html.py").read_text()
JS = SRC.split('<script type="text/babel">')[1]


def _timeline() -> str:
    return JS[JS.index("function EdTimeline("):JS.index("function ClipEditor(")]


def _editor() -> str:
    a = JS.index("function ClipEditor(")
    return JS[a:JS.index("/* ── Scheduler", a)]


def test_a_handle_is_taken_by_distance_not_by_what_is_on_top():
    tl = _timeline()
    assert "const HANDLE_GRAB_PX = 18;" in JS
    assert "if (Math.min(di, dO) <= HANDLE_GRAB_PX) return di <= dO ? 'in' : 'out';" in tl
    # A press does not jump the cut point to the finger.
    assert "const x = Math.max(0, Math.min(t - grab.current, outPt - 0.3));" in tl
    assert "const x = Math.min(dur, Math.max(t - grab.current, inPt + 0.3));" in tl
    # Nothing on the strip takes pointer events: where a press lands decides.
    assert "const kind = e.target.dataset.h" not in tl and "let kind = kindAt(e);" in tl


def test_the_handles_are_drawn_inside_the_strip():
    assert ".ed-hd.l{margin-left:0;place-items:center start}" in SRC
    assert ".ed-hd.r{margin-left:-24px;place-items:center end}" in SRC


def test_react_does_not_size_the_canvas():
    """Rewriting width/height clears a canvas; the paint loop owns its size."""
    ed = _editor()
    assert "<canvas ref={canvRef}/>" in ed
    assert not re.search(r"<canvas ref=\{canvRef\}[^>]*width=", ed)


def test_the_last_picture_is_kept_through_a_resize_while_the_video_fetches():
    ed = _editor()
    loop = ed[ed.index("const draw = () => {"):ed.index("const onMeta = () => {")]
    i = loop.index("if (v.readyState < 2 && c.width > 2 && c.height > 2) {")
    assert i < loop.index("c.width = tw; c.height = th; dirtyRef.current = true;")
    assert "snap.getContext('2d').drawImage(c, 0, 0);" in loop


def test_a_loading_note_shows_while_the_video_catches_up():
    ed = _editor()
    assert "{dur > 0 && waiting && !busy && <div className=\"ed-loading wait\"><b><span/>Loading the video…</b></div>}" in ed
    for ev in ("['seeking', start]", "['waiting', start]", "['seeked', stop]", "['canplay', stop]"):
        assert ev in ed, ev
    assert "if (!(v.seeking || v.readyState < 3)) return;" in ed and "timer = setTimeout(check, 300);" in ed
    # ...but not over a storyboard frame, which already shows the moment.
    assert "if (sbShowing.current) { timer = setTimeout(check, 250); return; }" in ed
    assert "sbShowing.current = !!sb;" in ed


def test_upload_videos_stream_through_nginx_and_stay_in_the_browser():
    """Every seek is a range "from here to the end"; nginx buffers proxied
    responses by default and pulled the rest of the file into a temp file for
    each one. X-Accel-Buffering: no streams it through instead, and a private
    cache lets a reopened clip skip the download (an upload never changes
    under its id)."""
    api = Path("src/dashboard/api.py").read_text()
    body = api[api.index("async def get_upload_file("):api.index("async def get_upload_file(") + 3500]
    assert '"X-Accel-Buffering": "no"' in body
    assert '"Cache-Control": "private, max-age=86400"' in body


# ── 2026-12-08: three things on the timeline, and no waiting while dragging ──
# Owner: "make it easier to select the hook and move it across the clip also
# make it easier to distiguish whether you are trimming the clip, moving the
# hook, or moving the bar ... the biggest thing is you have to wait so long for
# the video to load each time you try to move the hook or try to move any of
# the other bars". Measured in Chromium on a 3-minute 8 Mbps file over a 12 Mbps
# line: with the storyboard the stage showed the dragged-to moment 2-5 ms after
# the drag stopped; without it, 0.7 s for the hook and not within 12 s for a
# held playhead drag.

def test_the_hook_has_its_own_row_and_a_press_anywhere_in_it_places_the_hook():
    tl = _timeline()
    assert '<div className="ed-hrow" ref={hookRowRef}' in tl
    assert "if (hookOn && hr && e.clientY >= hr.top - 4) {" in tl
    assert "if (!hook) return 'hooknew';" in tl and "? 'hook' : 'hookjump';" in tl
    assert "const st = Math.max(0, Math.min(dur - len, t - len / 2));" in tl, "the hook is not centred on the finger"
    assert "if (onHookAt) onHookAt(st, len);" in tl
    ed = _editor()
    assert "hookOn={dur >= HOOK_MIN}" in ed
    assert "onHookAt={(s0, len)=>setHook({start: Math.round(s0 * 10) / 10, len})}" in ed


def test_the_three_look_different_and_the_line_above_says_what_is_moving():
    tl = _timeline()
    for legend in ("Trim: drag the handles", "Hook: press or drag in the pink row",
                   "Playhead: drag anywhere on the strip"):
        assert legend in tl, legend
    for said in ("'Trimming the start · '", "'Trimming the end · '", "'Moving the hook · '",
                 "'Hook length · '", "'Playhead · '"):
        assert said in tl, said
    assert ".ed-say[data-mode] .now{display:inline-flex}" in SRC
    assert ".ed-ph u{" in SRC, "the playhead has no knob"
    assert ".ed-hrow{" in SRC and "border:1px dashed rgba(249,67,255,.45)" in SRC
    # The cursor tells what a press would take, before pressing.
    assert "ref.current.style.cursor = CURSOR[kindAt(e)] || 'pointer';" in tl


def test_the_storyboard_stands_in_while_a_seek_waits():
    ed = _editor()
    assert "fetch('/uploads/' + clip.id + '/storyboard')" in ed
    assert "const SB_AFTER_MS = 120;" in JS
    loop = ed[ed.index("const draw = () => {"):ed.index("const onMeta = () => {")]
    assert "const t = (pending && tgt != null) ? tgt : v.currentTime;" in loop, \
        "the playhead and clock wait for the video instead of following the finger"
    assert "paintFrame(c.getContext('2d'), sb, o);" in loop
    assert "performance.now() - seekAtRef.current > SB_AFTER_MS" in loop
    assert "!L.busy" in loop[loop.index("const sb = "):loop.index("const sb = ") + 200], \
        "a storyboard frame could end up in an export"
    # Read after its definition: in the object literal it was undefined.
    assert "latest.current.sbFrame = sbFrame;" in ed
    assert "targetRef.current = x; dirtyRef.current = true;" in ed


# Then (owner, 2026-12-08, screenshot of the storyboard frame under "Loading
# the video..."): "stioll taking too long to load". Every seek on the server's
# copy waits for the network. The editor downloads the whole file once in the
# background and switches to that copy, where a seek is only a decode.
# Measured in Chromium (100 Mbps, 60 ms, 184 MB file): the exact frame after a
# click 0.3-0.5 s from the server, 0.1-0.2 s from the local copy; a held drag
# 50 ms; the switch kept the cut, the hook and the playhead; an export made
# afterwards had the source's sound and fetched nothing from the server.

def test_the_whole_video_is_downloaded_once_in_folded_pieces():
    helper = JS[JS.index("// THE WHOLE VIDEO, LOCAL"):JS.index("function ClipEditor(")]
    body = helper[helper.index("async function edReadBody("):helper.index("async function edFetchWhole(")]
    assert "if (bufN >= ED_LOCAL_FOLD) { parts.push(new Blob(buf));" in body, \
        "the file would sit in memory twice while downloading"
    assert "if (stop()) { reader.cancel()" in body, "closing the editor must stop the download"
    assert "if (want && len !== want) { tick(-len); return null; }" in body, \
        "a cut-short piece must not be used"
    whole = helper[helper.index("async function edFetchWhole("):]
    assert "const ED_PIECE = 8 << 20, ED_AT_ONCE = 3;" in helper
    assert "if (!total || total > cap)" in whole
    assert "for (let k = 1; k < ED_AT_ONCE; k++) jobs.push(worker());" in whole
    assert "if (first.status !== 206) {" in whole, "a server that ignores Range must still work"
    assert "if (failed || gone() || parts.some(x => !x)) return null;" in whole
    assert "saveData" in helper and "(pointer: coarse)" in helper


# Then "it still takes a long time to download". Production (owner's paste):
# 8 CPUs, load 0.5, the newest editor videos 30-52 MB, so the time is the
# transfer. A video is now downloaded at most once.

def test_a_video_just_uploaded_here_is_not_downloaded_back():
    assert "edMemPut(up.id, file, 'upload'); edCachePut(up.id, file);" in JS
    ed = _editor()
    start = ed[ed.index("const [startSrc] = useState(() => {"):ed.index("const pinch = useRef(null);")]
    assert "const m = ED_MEM.get(clip.id);" in start and "URL.createObjectURL(m.blob)" in start
    # Same bytes as the server's copy: nothing on the way in rewrites them.
    lib = Path("src/uploads/library.py").read_text()
    save = lib[lib.index("async def save_stream("):lib.index("def _drop_sidecars(")]
    assert "f.write(chunk)" in save and "os.replace(tmp, final)" in save
    assert "ffmpeg" not in save, "the stored file is no longer the uploaded one: drop edMemPut on upload"


def test_a_downloaded_video_is_kept_in_the_browser_and_cleared_on_sign_out():
    ed = _editor()
    eff = ed[ed.index("let blob = await edCacheGet(clip.id)"):ed.index("return () => { gone = true; };\n  }, [dur, clip.id]);")]
    assert "edMemPut(clip.id, blob, 'download'); edCachePut(clip.id, blob);" in eff
    assert "URL.revokeObjectURL(localUrl.current)" in ed
    assert "edCacheForget(clip.id);" in ed, "a copy that will not play would be kept"
    assert JS.count("Promise.all([edCacheClear(), fetch('/logout',{method:'POST'})])") == 2
    assert "await edCacheClear(); window.location.href='/login';" in JS   # account deleted
    assert "edCacheForget(m.upload_id);" in JS and "edCacheForget(id);" in JS
    helper = JS[JS.index("async function edCachePut("):JS.index("function edCacheForget(")]
    assert "while (idx.length && total > cap)" in helper, "the store would grow without end"


def test_the_editor_switches_to_the_local_copy_without_losing_the_edit():
    ed = _editor()
    loop = ed[ed.index("const draw = () => {"):ed.index("const onMeta = () => {")]
    sw = loop[loop.index("if (localUrl.current && !swapRef.current"):loop.index("v.src = localUrl.current;")]
    for quiet in ("!L.busy", "!dragging.current", "!v.seeking", "pendingSeek.current == null"):
        assert quiet in sw, quiet
    assert "targetRef.current = at; pendingSeek.current = at;" in sw, "the playhead would jump to 0"
    assert "const sb = (!L.busy && !swapRef.current &&" in loop
    assert "if (v.readyState >= 2 && !swapRef.current) {" in loop, "frame 0 would flash mid-switch"
    assert "swapRef.current = null;            // and a switch to the local copy is done" in ed
    # The preview loops, so a playing editor switches too and plays on.
    assert "resume: !v.paused" in sw
    assert "if (sw && sw.resume && latest.current.playing && !latest.current.busy) v.play()" in ed
    assert "if (!v || swapRef.current) return;     // the local copy: same video, keep the edit" in ed, \
        "loadedmetadata would reset the trim to the whole video"
    assert "if (v.seeking || swapRef.current) pendingSeek.current = x;" in ed
    # A local copy that will not play goes back to the server's, same spot.
    err = ed[ed.index("const onErr = () => {"):ed.index("v.addEventListener('error', onErr);")]
    assert "v.src = clip.url;" in err and "pendingSeek.current = at;" in err
    # Set start / Set end / Hook here read where the playhead was sent.
    assert "onClick={()=>setInAt(nowT())}" in ed and "onClick={()=>setOutAt(nowT())}" in ed
    assert ".ed-dl{" in SRC and "Instant editing" in ed


def test_blob_video_is_allowed_and_the_export_reuses_the_download():
    api = Path("src/dashboard/api.py").read_text()
    assert "\"media-src 'self' blob:; \"" in api, "the CSP refuses to play the local copy"
    assert "srcUrl: localBlob.current || clip.url" in _editor()
    assert "srcUrl instanceof Blob ? srcUrl.arrayBuffer()" in JS


# Then "Still seeing this loading video problem as soon as I start trimming the
# video": the download starts as the editor opens, which is when trimming
# starts, and took the line from the seeks.

def test_the_download_gives_way_to_seeks_and_resumes_where_it_stopped():
    helper = JS[JS.index("async function edFetchWhole("):JS.index("function ClipEditor(")]
    assert "if (busy()) { dropped = true; ac.abort(); break; }" in helper, \
        "pieces in flight keep the line while a seek waits"
    assert "headers: { Range: 'bytes=' + (a + have) + '-' + z }" in helper, "a dropped piece restarts from 0"
    assert "calm = busy() ? 0 : calm + 50;" in helper and "const ED_CALM_MS = 300;" in JS
    assert "if (!dropped && !stop() && ++fails > 2)" in helper, "a drop must not count as a failure"
    ed = _editor()
    assert "const busy = () => !!v && (v.seeking || pendingSeek.current != null || dragging.current);" in ed
    assert "() => gone, busy, info)" in ed


def test_each_editor_reports_how_its_local_copy_went():
    ed = _editor()
    for how in ("how: m.how === 'upload' ? 'upload' : 'tab'", "how: blob ? how : (gone ? 'closed' : 'none')",
                "how: 'switch'", "how: 'play_error'"):
        assert how in ed, how
    api = Path("src/dashboard/api.py").read_text()
    route = api[api.index('@app.post("/editor-stat"'):api.index("# ── Feedback")]
    assert 'log.info("editor_local"' in route, "a warning that repeats emails the owner (src/alerts)"
    assert "_current_user_id(request)" in route and "if how not in _EDITOR_STAT_HOW:" in route
    assert "if count >= _EDITOR_STAT_MAX:" in route

