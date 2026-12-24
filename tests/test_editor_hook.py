"""The Clip Editor's hook: a moment from the clip, played first.

Owner, 2026-12-08: "the hook part is gone in the editor. I want people to be
able to select a moment during the video they can show in the beginning to grab
the viewers attention make it so they can set a hook and have it played at the
beginning."

The finished video is PIECES played back to back: the hook (5-10 s from
anywhere in the clip), then the cut. The pure helpers that define the pieces
are run in node here — what plays when, where Play starts, how each piece is
painted, which sounds belong to which piece — because a regex cannot tell a
working `pickSeg` from one with its branches swapped. The rest is pinned by
shape: the strip's pink box, the side panel, both exporters taking the pieces.

Verified end to end in Chromium before this shipped (a time-coded source,
hook 14.4-22.4 s, cut 2-9 s): the frame-accurate export was 15.0 s, its frames
read back as source 14.7 / 18.3 / 22.0 then 2.1 / 5.1 / 8.7 at 0.2 / 4.0 / 7.8
/ 8.2 / 11.0 / 14.8 s, with sound on both sides of the join; the recorder
fallback (WebCodecs removed) produced the same order; the preview ran
14.4 -> 22.3 then jumped to 2.0; Auto Edit posted {"start":14.4,"end":22.4}.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

SRC = Path("src/dashboard/aurora_html.py").read_text()
JS = SRC.split('<script type="text/babel">')[1]
NODE = shutil.which("node") or "/opt/node22/bin/node"

needs_node = pytest.mark.skipif(not Path(NODE).exists(), reason="node is not installed here")


def _cut(start: str, end: str) -> str:
    a = JS.index(start)
    return JS[a:JS.index(end, a)]


def _helpers() -> str:
    hook = _cut("const HOOK_MIN = 5", "/* ── Timeline ──")
    sfx = _cut("function sfxPlanFor(", "function drawCaption(")
    m = re.search(r"\nfunction edTime\(s\) \{.*?\n\}\n", JS, re.S)
    assert m, "edTime moved"
    return hook + "\n" + sfx + "\n" + m.group(0)


def _run(body: str):
    code = _helpers() + "\nconsole.log(JSON.stringify((() => {" + body + "})()));"
    out = subprocess.run([NODE, "-e", code], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


# ── the pieces ───────────────────────────────────────────────────────────────

@needs_node
def test_the_hook_is_5_to_10_seconds_and_inside_the_clip():
    r = _run("""return {
      none: hookWindow(null, 30), short: hookWindow({start: 1, len: 8}, 4),
      eight: hookWindow({start: 12, len: 8}, 30),
      long: hookWindow({start: 0, len: 25}, 30), tiny: hookWindow({start: 0, len: 2}, 30),
      past: hookWindow({start: 27, len: 8}, 30), clip6: hookWindow({start: 0, len: 8}, 6) };""")
    assert r["none"] is None and r["short"] is None, "a clip under 5 s has no hook"
    assert r["eight"] == {"start": 12, "end": 20, "len": 8}
    assert r["long"]["len"] == 10 and r["tiny"]["len"] == 5, "5-10 s is the server's rule too"
    assert r["past"] == {"start": 22, "end": 30, "len": 8}, "a hook past the end is pulled back"
    assert r["clip6"]["len"] == 6 and r["clip6"]["end"] == 6, "a hook longer than the clip is cut to it"


def test_the_hook_bounds_are_the_servers():
    """One hook works for every style because the browser keeps the same
    5-10 s that src/autopilot/plan.py validates for Auto Edit."""
    from src.autopilot import plan as P
    m = re.search(r"const HOOK_MIN = (\d+), HOOK_MAX = (\d+)", JS)
    assert m and (float(m.group(1)), float(m.group(2))) == (P.HOOK_MIN_S, P.HOOK_MAX_S)


@needs_node
def test_the_hook_plays_first_then_the_cut():
    r = _run("""
      const hw = hookWindow({start: 14.4, len: 8}, 24);
      const s = editSegments(2, 9, hw), plain = editSegments(2, 9, null);
      return { s, len: editLength(s), plain, plainLen: editLength(plain) };""")
    hook, main = r["s"]
    assert hook["hook"] and hook["at"] == 0 and (hook["a"], hook["b"]) == (14.4, 22.4)
    assert not main["hook"] and main["at"] == 8 and (main["a"], main["b"]) == (2, 9)
    assert abs(r["len"] - 15) < 1e-9
    assert r["plain"] == [{"a": 2, "b": 9, "at": 0, "hook": False}] and r["plainLen"] == 7, \
        "without a hook the edit is the cut, exactly as before"


@needs_node
def test_play_starts_at_the_top_or_carries_on_where_it_was():
    r = _run("""
      const s = editSegments(2, 9, hookWindow({start: 5, len: 8}, 24));   // hook 5-13 overlaps the cut
      const plain = editSegments(2, 9, null);
      return {
        parkedAtIn: pickSeg(s, 2, 1),          // opened, trimmed or exported: play the video from the top
        parkedAtInPlayingHook: pickSeg(s, 2, 0),
        midCut: pickSeg(s, 4, 1),
        overlapHook: pickSeg(s, 7, 0),         // in both: the piece that was playing wins
        overlapMain: pickSeg(s, 7, 1),
        hookOnly: pickSeg(s, 11, 1),           // only the hook holds 11 s
        outside: pickSeg(s, 20, 1),
        plainIn: pickSeg(plain, 2, 0), plainOut: pickSeg(plain, 20, 0),
        idxHook: segIndex(s, 'hook'), idxMain: segIndex(s, 'main'), idxPlainHook: segIndex(plain, 'hook'),
      };""")
    assert r["parkedAtIn"] == -1 and r["parkedAtInPlayingHook"] == -1
    assert r["midCut"] == 1
    assert r["overlapHook"] == 0 and r["overlapMain"] == 1
    assert r["hookOnly"] == 0
    assert r["outside"] == -1
    assert r["plainIn"] == 0 and r["plainOut"] == -1, "no hook: Play behaves as it always did"
    assert (r["idxHook"], r["idxMain"], r["idxPlainHook"]) == (0, 1, 0)


@needs_node
def test_each_piece_is_painted_for_where_it_sits():
    r = _run("""
      const s = editSegments(2, 9, hookWindow({start: 14.4, len: 8}, 24));
      const plain = editSegments(2, 9, null);
      return { hook: segLook(s[0], true, 'fade', true), main: segLook(s[1], true, 'fade', true),
               plain: segLook(plain[0], false, 'fade', true) };""")
    assert r["hook"] == {"inPt": 14.4, "outPt": None, "transIn": "fade", "textAnim": True}, \
        "the hook opens the video and must not fade out into the cut"
    assert r["main"] == {"inPt": 2, "outPt": 9, "transIn": "zoom", "textAnim": False}, \
        "the cut after a hook is the video carrying on: a punch, title already up"
    assert r["plain"] == {"inPt": 2, "outPt": 9, "transIn": "fade", "textAnim": True}


@needs_node
def test_a_whoosh_crosses_the_join_and_each_piece_gets_its_own_sounds():
    r = _run("""
      const plan = sfxPlanFor(7, 'pop', 'ding', 0.6, 8);
      const s = editSegments(2, 9, hookWindow({start: 14.4, len: 8}, 24));
      return { plan, hook: sfxWithin(plan, s, 0), main: sfxWithin(plan, s, 1),
               old: sfxPlanFor(7, 'pop', 'ding', 0.6) };""")
    kinds = [(p["kind"], round(p["at"], 2)) for p in r["plan"]]
    assert kinds == [("pop", 0), ("whoosh", 7.85), ("ding", 14.65)]
    assert [p["kind"] for p in r["hook"]] == ["pop", "whoosh"]
    assert [p["kind"] for p in r["main"]] == ["ding"]
    assert [(p["kind"], round(p["at"], 2)) for p in r["old"]] == [("pop", 0), ("ding", 6.65)], \
        "no hook: the plan is what it was"


@needs_node
def test_times_print_their_real_tenth():
    """14.4 + 8 printed as 0:22.3: 22.4 % 1 is 0.3999999999999986 and edTime
    floored it."""
    r = _run("return [edTime(14.4 + 8), edTime(22.4), edTime(2.3), edTime(65.37), edTime(0), edTime(null)];")
    assert r == ["0:22.4", "0:22.4", "0:02.3", "1:05.3", "0:00.0", "0:00.0"]


# ── the editor ───────────────────────────────────────────────────────────────

def _editor() -> str:
    a = JS.index("function ClipEditor(")
    return JS[a:JS.index("/* ── Scheduler", a)]


def test_the_strip_has_the_pink_box():
    tl = _cut("function EdTimeline(", "function ClipEditor(")
    assert 'className="ed-hook" data-h="hook"' in tl and 'data-h="hooklen"' in tl
    assert "onHook(st); onSeek(st);" in tl, "the preview does not follow the box"
    assert "Math.max(HOOK_MIN, Math.min(HOOK_MAX, dur - hook.start, t - hook.start))" in tl
    assert "if ((was === 'hook' || was === 'hooklen') && onHookDone) onHookDone();" in tl
    css = SRC[SRC.index(".ed-hook{"):SRC.index(".ed-hook{") + 300]
    assert "z-index:1" in css, "the box would cover the trim handles"


def test_the_side_panel_sets_moves_plays_and_removes_the_hook():
    ed = _editor()
    i = ed.index('<div className="ed-sec-t">Hook</div>')
    panel = ed[i:i + 2600]
    for what in ("onClick={hookHere}", "onClick={playHook}", "onClick={clearHook}",
                 "HOOK_LENS.filter(n => n <= dur)", "plays first"):
        assert what in panel, f"{what} is missing from the hook panel"
    # Every style: it sits above the Auto Edit / ordinary split.
    assert i < ed.index("{tpl === 'auto' ? <AutoEditSide/> : <>")
    assert "else if (e.key === 'h' || e.key === 'H') hookHere();" in ed


def test_the_preview_plays_the_pieces_in_order():
    ed = _editor()
    assert "const nx = (i + 1) % L.segs.length;" in ed
    assert "let i = pickSeg(segs, v.currentTime, segIndex(segs, phaseRef.current));" in ed
    assert "...segLook(segs[segIndex(segs, phaseRef.current)], segs.length > 1, transIn, textAnim) });" in ed


def test_both_exporters_render_the_pieces():
    fa = _cut("async function exportFrameAccurate(", "/* ── Export audio ────")
    assert "for (const seg of segs) {" in fa
    assert "keyFrame: first || n % (fps * 2) === 0" in fa, "the join is not a keyframe"
    audio = _cut("async function _encodeAudioOffline(", "async function exportFrameAccurate(")
    assert "src.start(s.at, Math.max(0, s.a), secs);" in audio
    ed = _editor()
    rec = ed[ed.index("const exportRecorder = async () => {"):ed.index("const runExport = async () => {")]
    assert rec.index("try { rec.pause(); } catch (e) {}") < rec.index("try { rec.resume(); } catch (e) {}"), \
        "the seek between pieces would be recorded"
    run = ed[ed.index("const runExport = async () => {"):ed.index("const clipSecs = Math.max(0, outPt - inPt);")]
    assert "v, c, paint: paintAt, segs, outW" in run
    # The length is kept with the export and sent when Add to Scheduler is
    # pressed (2026-12-24: an export no longer adds itself to the Scheduler).
    assert "setOutFile({ blob, ext, name, ratio, secs: editSecs });" in run, \
        "the Scheduler would get the cut's length, not the video's"
    assert "duration_s: outFile.secs" in ed
    assert "Export · {shape[2]} {ratio} · {editSecs.toFixed(1)}s" in ed
