"""`latest` picks the newest upload, so the comparison runs with nothing to edit."""
import os
import time
from pathlib import Path

from src.maintenance import caption_model_test as cmt


def test_latest_is_the_newest_video_in_uploads(tmp_path, monkeypatch):
    monkeypatch.setattr(cmt.settings, "local_storage_path", str(tmp_path))
    up = tmp_path / "uploads"
    old = up / "a" / "old.mp4"; new = up / "b" / "new.mp4"; side = up / "b" / "meta.json"
    for p in (old, new, side):
        p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b"x")
    t = time.time()
    os.utime(old, (t - 100, t - 100)); os.utime(new, (t - 10, t - 10)); os.utime(side, (t, t))
    (up / "b" / "new.caption.wav").write_bytes(b"x")
    assert cmt._find("latest") == new


def test_latest_with_no_uploads_finds_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(cmt.settings, "local_storage_path", str(tmp_path))
    assert cmt._find("latest") is None
