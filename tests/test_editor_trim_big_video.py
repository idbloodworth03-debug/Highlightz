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
    assert "if (Math.min(di, dO) <= HANDLE_GRAB_PX) kind = di <= dO ? 'in' : 'out';" in tl
    # A press does not jump the cut point to the finger.
    assert "if (drag.current === 'in') onIn(t - grab.current);" in tl
    assert "if (drag.current === 'out') onOut(t - grab.current);" in tl
    # The hook's length grip keeps its own small target.
    assert "if (!whole && kind !== 'hooklen') {" in tl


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
    assert "setTimeout(() => { if (v.seeking || v.readyState < 3) setWaiting(true); }, 300);" in ed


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
