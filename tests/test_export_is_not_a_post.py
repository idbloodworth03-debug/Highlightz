"""Exporting a clip does not put it in the Scheduler (owner, 2026-12-24:
"dont make it auto upload to the scheduler when you download a clip").

The Editor's Export downloads the video and saves the render to the Editor
library. Until this day it also added every render to the Scheduler's queue
by itself (for Pro), so downloading a clip to keep left an item waiting to
be posted that nobody had asked for. It is a button now, Add to Scheduler,
pressed or not.

Held here:
  * the export step makes no call to the Scheduler;
  * the render is still saved (the phone's Save video and Add to Scheduler
    both need the server's copy);
  * Add to Scheduler sends that saved render, once, and only when pressed;
  * nothing in the dashboard or on the public pages still says an export
    lands in the Scheduler by itself.
"""

from src.dashboard.aurora_html import DASHBOARD_HTML as H


def _between(a: str, b: str) -> str:
    i = H.index(a)
    return H[i:H.index(b, i)]


def test_the_export_step_does_not_call_the_scheduler():
    export = _between("const runExport = async () => {", "const clipSecs = ")
    assert "/publish/schedule" not in export
    assert "added to your Scheduler" not in export
    assert "fetch('/uploads?source=render', { method: 'POST', body: fd })" in export, \
        "the render is still saved to the Editor library"
    assert "setDone('Exported and saved to your Editor library.'" in export
    assert "if (!IS_IOS) download(blob, ext);" in export, "and it still downloads"


def test_add_to_scheduler_is_a_button_that_sends_the_saved_render():
    add = _between("const addToScheduler = async () => {", "// Every wait in the export is time-boxed.")
    assert "if (!outFile || !outFile.id || sched) return;" in add, "nothing to send, or already asked"
    assert "fetch('/publish/schedule', { method: 'POST'," in add
    assert "upload_id: outFile.id" in add and "duration_s: outFile.secs, ratio: outFile.ratio, fmt: outFile.ext" in add, \
        "what was exported, not whatever the editor shows by the time it is pressed"
    assert "setOutFile({ blob, ext, name, ratio, secs: editSecs });" in H
    assert "onClick={addToScheduler}" in H and "'Add to Scheduler'" in H
    assert "disabled={!outFile.id || sched === 'adding'}" in H, "it waits for the save, and cannot be pressed twice"
    assert H.count("addToScheduler") == 2, "defined once, used once: no other path calls it"


def test_a_new_export_starts_unasked():
    export = _between("const runExport = async () => {", "const clipSecs = ")
    assert "setSched('');" in export


def test_the_scheduler_no_longer_says_exports_arrive_by_themselves():
    for gone in ("Anything you export in the Editor lands here.",
                 "Export a clip in the Clip Editor and it\n              lands here",
                 "Everything you have exported, posted for you",
                 "Post it from the Scheduler"):
        assert gone not in H, gone
    assert "Press Add a clip, or Add to Scheduler" in H
    assert "schedule:['Scheduler','Your clips, posted for you at the time you set']" in H


def test_the_public_pages_do_not_promise_it_either():
    from pathlib import Path
    src = Path(__file__).resolve().parent.parent.joinpath("src/dashboard/api.py").read_text()
    assert "every clip you export" not in src
    assert "The Scheduler takes any clip you send it" in src
    assert "The Scheduler holds the clips you send it" in src
