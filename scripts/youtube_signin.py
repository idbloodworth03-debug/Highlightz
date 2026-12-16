"""Save a SPARE YouTube account's sign-in cookies on the server (2026-12-16).

    cd /opt/highlightz && venv/bin/python scripts/youtube_signin.py

YouTube refuses this server unless it is signed in (see docs/HANDOFF.md,
"YouTube Live"). This asks for the cookies.txt file exported from a browser
signed in to a spare account, checks it, and saves it where the YouTube code
reads it (settings.youtube_cookies_file), readable by the service only.

It refuses, and says NOTHING WAS CHANGED, when what was pasted is not a
cookies file, has no YouTube cookies, or is from a signed-out browser. It
never prints a cookie.
"""

import os
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

MAX_LINES = 2000


def say(msg=""):
    print(msg, flush=True)


def refuse(why):
    say()
    say(f"REFUSED: {why}")
    say("NOTHING WAS CHANGED.")
    sys.exit(1)


def read_paste(stream) -> str:
    """Lines until the paste is over: end of input, or an empty line once at
    least one cookie line has arrived (the header has blank lines of its own)."""
    lines, cookie_lines = [], 0
    while len(lines) < MAX_LINES:
        line = stream.readline()
        if not line:
            break
        line = line.rstrip("\r\n")
        if not line.strip():
            if cookie_lines:
                break
            lines.append(line)
            continue
        lines.append(line)
        if not line.lstrip().startswith("#") or line.lstrip().startswith("#HttpOnly_"):
            cookie_lines += 1
    return "\n".join(lines) + "\n"


def check(text: str) -> tuple[dict, list[str]]:
    """The YouTube cookies in `text`, and what is wrong with them (empty when
    nothing is)."""
    from src.ingestion.platform.youtube import is_signed_in, parse_cookies_txt
    cookies = parse_cookies_txt(text)
    problems = []
    if not cookies:
        problems.append("that is not a cookies.txt file with youtube.com cookies in it. "
                        "Export it from youtube.com with the browser extension, then paste the whole file.")
    elif not is_signed_in(cookies):
        problems.append("those cookies are from a browser that is NOT signed in to YouTube. "
                        "Sign in to the spare account first, then export again.")
    return cookies, problems


def save(text: str, path: pathlib.Path) -> None:
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o640)
    with os.fdopen(fd, "w") as f:
        f.write(text)
    try:
        import grp
        os.chown(str(tmp), 0, grp.getgrnam("highlightz").gr_gid)
    except (KeyError, PermissionError, ImportError, OSError):
        pass        # dev machine: no service group, nothing to hand it to
    os.replace(tmp, path)


def main():
    from src.ingestion.platform.youtube import cookies_path
    path = cookies_path()
    say("Paste the whole cookies.txt file from the spare YouTube account now.")
    say("(It finishes by itself after the last line. If it waits, press Enter.)")
    say()
    text = read_paste(sys.stdin)
    cookies, problems = check(text)
    if problems:
        refuse(problems[0])
    save(text, path)
    say()
    say(f"Saved {len(cookies)} YouTube cookies from a signed-in account to {path}.")
    say(f"({time.strftime('%Y-%m-%d %H:%M')}. Sign-ins last weeks, not forever: run this again "
        "with a fresh export if the YouTube check starts saying 'blocked'.)")


if __name__ == "__main__":
    main()
