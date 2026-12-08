"""The Clip Editor's scrub preview, cut on the server (src/uploads/storyboard.py).

Owner, 2026-12-08: "you have to wait so long for the video to load each time
you try to move the hook or try to move any of the other bars". The editor
shows these small frames while a drag waits on the real one.
"""

import asyncio
import json
import shutil
import subprocess

import pytest

from src.uploads import storyboard as SB

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg is not installed here")


def test_one_frame_a_second_in_the_sources_shape():
    p = SB.plan(182.0, 1280, 720)
    assert p["fps"] == 1.0 and p["count"] == 182 and (p["tw"], p["th"]) == (160, 90)
    tall = SB.plan(30.0, 1080, 1920)
    assert (tall["tw"], tall["th"]) == (160, 284), "a vertical upload is squashed"
    long = SB.plan(3 * 3600.0, 1920, 1080)
    assert long["count"] <= SB.MAX_FRAMES + 1 and long["fps"] < 1


def test_it_decodes_keyframes_only():
    cmd = SB.command(__import__("pathlib").Path("/x/a.mp4"), SB.plan(60, 1280, 720), "/t/s%03d.jpg")
    assert cmd[cmd.index("-skip_frame") + 1] == "nokey"
    assert cmd.index("-skip_frame") < cmd.index("-i"), "the option has to come before the input"
    assert "fps=1.000000,scale=160:90,tile=10x10" in cmd


@needs_ffmpeg
def test_a_real_file_becomes_sheets_and_is_cached(tmp_path):
    src = tmp_path / "a.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=30:duration=25",
                    "-g", "60", "-pix_fmt", "yuv420p", str(src)], check=True)
    out = asyncio.run(SB.build(src))
    assert out["count"] == 25 and out["cols"] == 10 and len(out["sheets"]) == 1
    assert out["sheets"][0].startswith("data:image/jpeg;base64,")
    assert SB.cache_path(src).exists()
    assert json.loads(SB.cache_path(src).read_text()) == out
    # Read from the cache the second time: no ffmpeg.
    called = []
    real = asyncio.create_subprocess_exec

    async def spy(*a, **k):
        called.append(a[0])
        return await real(*a, **k)
    SB.asyncio.create_subprocess_exec = spy
    try:
        assert asyncio.run(SB.build(src)) == out
    finally:
        SB.asyncio.create_subprocess_exec = real
    assert called == []


def test_an_unreadable_file_gives_nothing_rather_than_an_error(tmp_path):
    src = tmp_path / "bad.mp4"; src.write_bytes(b"not a video")
    assert asyncio.run(SB.build(src)) == {}


def test_the_sidecar_goes_with_the_upload(monkeypatch, tmp_path):
    from src.uploads import library as lib
    monkeypatch.setattr(lib, "_ROOT", tmp_path / "uploads")
    monkeypatch.setattr(lib, "_INDEX", tmp_path / "uploads.json")
    lib.load()

    async def chunks():
        yield b"\x00\x00\x00\x20ftypisom" + b"\x00" * 64
    up = asyncio.run(lib.save_stream("a", "clip.mp4", chunks()))
    side = SB.cache_path(lib.path_for(up))
    side.write_text("{}")
    lib.delete(up.id, "a")
    assert not side.exists(), "the storyboard outlived its upload"
    lib._uploads.clear()


def test_the_route_is_owner_scoped_like_the_filmstrip():
    from pathlib import Path
    api = Path("src/dashboard/api.py").read_text()
    body = api[api.index('@app.get("/uploads/{upload_id}/storyboard")'):]
    body = body[:body.index("@app.get", 10)]
    assert "_require_upload_access(uid)" in body and "upload_lib.get(upload_id, uid)" in body
