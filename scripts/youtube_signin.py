"""Save a SPARE YouTube account's sign-in cookies on the server (2026-12-16).

    cd /opt/highlightz && venv/bin/python scripts/youtube_signin.py

The easier way is the admin page's YouTube tab (2026-12-23): choose the
exported file there and press Save. This script stays for when the site
itself is down.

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
    nothing is). The admin page's upload uses the same check."""
    from src.ingestion.platform.youtube import check_cookies_text
    return check_cookies_text(text)


def save(text: str, path: pathlib.Path) -> None:
    from src.ingestion.platform.youtube import save_cookies_text
    save_cookies_text(text, path)


def main():
    from src.ingestion.platform.youtube import server_cookies_path
    path = server_cookies_path()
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
