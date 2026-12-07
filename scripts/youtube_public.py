"""Make YouTube uploads go out public, or private again, with nothing to edit.

    cd /opt/highlightz && venv/bin/python scripts/youtube_public.py          (looks, changes nothing)
    cd /opt/highlightz && venv/bin/python scripts/youtube_public.py on       (public)
    cd /opt/highlightz && venv/bin/python scripts/youtube_public.py off      (private again)

WHY (2026-12-07). The site asked YouTube for `private` on every upload while
YOUTUBE_AUDITED was off, because the notes said YouTube locks an unaudited
app's uploads to private. Google's reply to the YouTube API Services form
(the owner's inbox, 2026-12-07) says otherwise: "No audit needed for public
uploads: ... change it to public", and uploads now cost 1 unit each in a
separate bucket of 100 a day. `on` sets YOUTUBE_AUDITED=true, which makes the
uploader ask for public and removes the "private until Google finishes
reviewing" sentence from every page. If YouTube still answers that a video is
not public, the Scheduler card says so (src/publish/providers/youtube.py).

WHAT IT TOUCHES. .env: only the YOUTUBE_AUDITED line (replaced, or added at
the end). The file keeps its owner, group and mode: it must stay
640 root:highlightz, or the service crash-loops (docs/HANDOFF.md). Written to
a temporary file beside it and moved into place, so it is never half written.
Then the site is restarted, and the setting is read back the way the site
reads it. Anything not right before writing: NOTHING WAS CHANGED.
"""
from __future__ import annotations

import os
import pathlib
import re
import subprocess
import sys
import tempfile

KEY = "YOUTUBE_AUDITED"
UNIT = "highlightz"
REFUSED = "NOTHING WAS CHANGED."
_LINE = re.compile(r"^\s*(?:export\s+)?" + KEY + r"\s*=.*$", re.M)
_TRUE = {"1", "true", "yes", "on"}


def current(text: str) -> bool:
    """The value as the settings would read it: the last line wins."""
    val = ""
    for m in _LINE.finditer(text):
        val = m.group(0).split("=", 1)[1].strip().strip("'\"").lower()
    return val in _TRUE


def with_value(text: str, on: bool) -> str:
    """The file with one YOUTUBE_AUDITED line saying `on`, everything else as it was."""
    line = f"{KEY}={'true' if on else 'false'}"
    if _LINE.search(text):
        first = [True]

        def keep_first(m):
            if first[0]:
                first[0] = False
                return line
            return "\x00drop\x00"
        out = _LINE.sub(keep_first, text)
        return "\n".join(l for l in out.split("\n") if l != "\x00drop\x00")
    return text + ("" if text.endswith("\n") or not text else "\n") + line + "\n"


def write_keeping_owner(path: pathlib.Path, text: str) -> None:
    st = path.stat()
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".env.")
    try:
        with os.fdopen(fd, "w") as f:
            f.write(text)
        os.chmod(tmp, st.st_mode & 0o777)
        os.chown(tmp, st.st_uid, st.st_gid)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _restart() -> tuple[bool, str]:
    try:
        got = subprocess.run(["systemctl", "restart", UNIT], capture_output=True, text=True, timeout=120)
    except FileNotFoundError:
        return False, "systemctl is not on this machine, so the site was NOT restarted"
    except subprocess.TimeoutExpired:
        return False, "the restart did not finish in two minutes; look at: systemctl status highlightz"
    if got.returncode != 0:
        return False, "the restart did not work: " + (got.stderr or got.stdout).strip()[:300]
    return True, "the site was restarted"


def _as_the_site_reads_it() -> str:
    got = subprocess.run([sys.executable, "-c",
                          "from config.settings import settings as s; print(s.youtube_audited)"],
                         capture_output=True, text=True, timeout=60)
    return (got.stdout or got.stderr).strip().splitlines()[-1] if (got.stdout or got.stderr) else "?"


def main(argv: list[str], env_path: pathlib.Path = pathlib.Path(".env"), restart=_restart) -> int:
    want = argv[0] if argv else ""
    if want not in ("", "on", "off"):
        print(f"Unknown word {want!r}: use on, off, or nothing to look. {REFUSED}")
        return 2
    try:
        text = env_path.read_text()
    except OSError:
        print(f"Could not read {env_path.resolve()}. Run this as root, in /opt/highlightz. {REFUSED}")
        return 2
    now = current(text)
    print(f"YouTube uploads are now asked to be: {'PUBLIC' if now else 'PRIVATE'} ({KEY}={'true' if now else 'false'})")
    if not want:
        print("To make them public:  cd /opt/highlightz && venv/bin/python scripts/youtube_public.py on")
        print("To make them private: cd /opt/highlightz && venv/bin/python scripts/youtube_public.py off")
        return 0
    on = want == "on"
    if on == now:
        print("Already set that way. Nothing to do.")
        return 0
    if os.geteuid() != 0:
        print(f"This has to run as root (it rewrites .env and restarts the site). {REFUSED}")
        return 2
    new = with_value(text, on)
    others = lambda t: [l for l in t.splitlines() if not _LINE.match(l)]
    if current(new) != on or others(new) != others(text):
        print(f"The new .env did not come out as expected. {REFUSED}")
        return 2
    write_keeping_owner(env_path, new)
    ok, said = restart()
    print(f"Wrote {KEY}={'true' if on else 'false'} to .env; {said}.")
    print("The site reads it as:", _as_the_site_reads_it())
    print("Posts to YouTube now go out " + ("PUBLIC." if on else "PRIVATE (with the note on every page)."))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
