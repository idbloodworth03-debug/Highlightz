"""scripts/youtube_public.py: the one switch for public YouTube uploads
(2026-12-07, after Google wrote that public uploads need no audit)."""
import importlib.util
import os
import pathlib

_spec = importlib.util.spec_from_file_location(
    "youtube_public", pathlib.Path(__file__).resolve().parent.parent / "scripts/youtube_public.py")
yp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(yp)


def test_it_replaces_the_line_and_keeps_everything_else():
    text = "A=1\nYOUTUBE_AUDITED=false\nB=2\n"
    assert yp.with_value(text, True) == "A=1\nYOUTUBE_AUDITED=true\nB=2\n"


def test_it_adds_the_line_when_there_is_none():
    assert yp.with_value("A=1\n", True) == "A=1\nYOUTUBE_AUDITED=true\n"
    assert yp.with_value("A=1", True) == "A=1\nYOUTUBE_AUDITED=true\n"


def test_duplicates_collapse_to_one_line():
    out = yp.with_value("YOUTUBE_AUDITED=false\nA=1\nYOUTUBE_AUDITED=false\n", True)
    assert out.count("YOUTUBE_AUDITED") == 1 and yp.current(out) is True and "A=1" in out


def test_current_reads_it_like_the_settings_do():
    assert yp.current("YOUTUBE_AUDITED=true\n") is True
    assert yp.current("YOUTUBE_AUDITED='True'\n") is True
    assert yp.current("YOUTUBE_AUDITED=false\n") is False
    assert yp.current("A=1\n") is False


def test_looking_changes_nothing(tmp_path, capsys):
    env = tmp_path / ".env"; env.write_text("A=1\n")
    assert yp.main([], env_path=env, restart=lambda: (True, "x")) == 0
    assert env.read_text() == "A=1\n"
    assert "PRIVATE" in capsys.readouterr().out


def test_an_unknown_word_changes_nothing(tmp_path, capsys):
    env = tmp_path / ".env"; env.write_text("A=1\n")
    assert yp.main(["public"], env_path=env) == 2
    assert env.read_text() == "A=1\n" and "NOTHING WAS CHANGED" in capsys.readouterr().out


def test_not_root_changes_nothing(tmp_path, capsys, monkeypatch):
    env = tmp_path / ".env"; env.write_text("A=1\n")
    monkeypatch.setattr(os, "geteuid", lambda: 1000)
    assert yp.main(["on"], env_path=env) == 2
    assert env.read_text() == "A=1\n" and "NOTHING WAS CHANGED" in capsys.readouterr().out


def test_on_writes_keeps_the_mode_and_restarts(tmp_path, monkeypatch):
    env = tmp_path / ".env"; env.write_text("A=1\nYOUTUBE_AUDITED=false\n"); os.chmod(env, 0o640)
    monkeypatch.setattr(os, "geteuid", lambda: 0)
    monkeypatch.setattr(yp, "_as_the_site_reads_it", lambda: "True")
    restarted = []
    assert yp.main(["on"], env_path=env, restart=lambda: (restarted.append(1) or (True, "restarted"))) == 0
    assert env.read_text() == "A=1\nYOUTUBE_AUDITED=true\n"
    assert oct(env.stat().st_mode & 0o777) == oct(0o640)
    assert restarted == [1]
