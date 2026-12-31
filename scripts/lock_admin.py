"""Lock everybody out of the admin page but you: a new password, and every sign-in ended.

    cd /opt/highlightz && venv/bin/python scripts/lock_admin.py          (looks, changes nothing)
    cd /opt/highlightz && systemctl stop highlightz && venv/bin/python scripts/lock_admin.py now; systemctl start highlightz

For when somebody may have got in and there is no time to be sure. Changing a
password alone does not help: whoever is signed in stays signed in for 30 days.
Changing the key the sign-ins are signed with ends all of them at once, on
every device, whoever they are.

WHAT `now` CHANGES
  .env        DASHBOARD_SECRET_KEY becomes a new random key: everybody has to
              sign in again, customers too (one press on "Continue with
              Twitch"). DASHBOARD_PASSWORD becomes a new random one as well; it
              is only ever used to make a first admin on an empty server, and
              the old one may be known.
  users.json  every admin account that has a password gets a new random one,
              shown ONCE, on this screen.

WHAT IT DOES NOT TOUCH. Clips, channels, plans, Stripe, and the accounts people
connected for posting: those are locked with TOKEN_ENCRYPTION_KEY, a different
key. If that key is not set, the two are the same one, changing it would
disconnect everybody, and this refuses.

THE SITE HAS TO BE STOPPED while it runs, which is why the command stops it
first: the running site saves users.json too, and could put the old password
back. `now` refuses while the site is up. The command starts the site again
whatever happened here.
"""
from __future__ import annotations

import pathlib
import re
import secrets
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.youtube_public import write_keeping_owner       # noqa: E402

ENV = ROOT / ".env"
UNIT = "highlightz"
REFUSED = "NOTHING WAS CHANGED."
# No 0/O, 1/l/I: it will be copied by eye at least once.
ALPHABET = "abcdefghjkmnpqrstuvwxyzACDEFGHJKLMNPQRTUVWXY34679"


def new_password() -> str:
    return "-".join("".join(secrets.choice(ALPHABET) for _ in range(5)) for _ in range(4))


def value(text: str, key: str) -> str:
    """As the settings read it: the last line for the key wins."""
    got = re.findall(r"(?m)^[ \t]*(?:export[ \t]+)?" + key + r"[ \t]*=(.*)$", text)
    return got[-1].strip().strip("'\"") if got else ""


def with_value(text: str, key: str, new: str) -> str:
    """One line for the key, the rest of the file untouched."""
    row = re.compile(r"^[ \t]*(?:export[ \t]+)?" + key + r"[ \t]*=")
    out, done = [], False
    for line in text.split("\n"):
        if row.match(line):
            if not done:
                out.append(f"{key}={new}")
                done = True
            continue
        out.append(line)
    if done:
        return "\n".join(out)
    return text + ("" if text.endswith("\n") or not text else "\n") + f"{key}={new}\n"


def site_is_up() -> bool | None:
    try:
        got = subprocess.run(["systemctl", "is-active", UNIT], capture_output=True, text=True, timeout=30)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None
    return got.stdout.strip() in ("active", "activating", "reloading")


def problem(text: str, users: list[dict], up: bool | None) -> str:
    """Why not to go ahead, or ''."""
    if up:
        return "The site is still running. Use the whole command, which stops it first."
    if up is None:
        return "Could not ask whether the site is running. Run this on the server, as root."
    if not value(text, "TOKEN_ENCRYPTION_KEY"):
        return ("TOKEN_ENCRYPTION_KEY is not set in .env, so the sign-in key also locks everybody's connected "
                "accounts, and changing it would disconnect them all.")
    if value(text, "TOKEN_ENCRYPTION_KEY") == value(text, "DASHBOARD_SECRET_KEY"):
        return "The two keys in .env are the same one, and changing it would disconnect everybody's accounts."
    if not users:
        return "Could not read the accounts (users.json)."
    if not any(u.get("is_admin") for u in users):
        return "There is no admin account, so this is not the file it should be."
    return ""


def lock(env: pathlib.Path, user_store) -> list[str]:
    """Do it. Raises on a write that failed, having said how far it got."""
    out = []
    write_keeping_owner(env, with_value(with_value(env.read_text(), "DASHBOARD_SECRET_KEY", secrets.token_hex(32)),
                                        "DASHBOARD_PASSWORD", secrets.token_urlsafe(24)))
    out.append("DONE: everybody is signed out, on every device.")
    users = user_store._load()
    fresh = []
    for u in users:
        if u.get("is_admin") and u.get("password_hash"):
            word = new_password()
            u["password_hash"], u["salt"] = user_store._hash_password(word)
            u["pw_lookup"], u["pw_lookup_kid"] = user_store.password_lookup(word)
            fresh.append((u["username"], word))
    if fresh:
        user_store._save(users)
        for name, word in fresh:
            saved = next(u for u in user_store._load() if u["username"] == name)
            if not user_store.verify(saved, word):
                raise RuntimeError("the new password was not saved")
            out += ["", f"NEW PASSWORD for {name} (shown once; save it in a password manager, and do not paste it to anybody):",
                    "", f"    {word}", ""]
    else:
        out.append("No admin account has a password, so there was none to change.")
    return out


def main(argv: list[str]) -> int:
    try:
        text = ENV.read_text()
    except OSError as exc:
        print(f"Could not read {ENV}: {exc}. {REFUSED}")
        return 1
    from src.auth import users as user_store
    users = user_store._load()
    if argv[1:] != ["now"]:
        admins = [u for u in users if u.get("is_admin")]
        print(f"{len(admins)} admin account(s), {sum(1 for u in admins if u.get('password_hash'))} with a password.")
        why = problem(text, users, False)
        print(("It cannot be done: " + why) if why else "Ready. The command that does it is at the top of this file.")
        print(REFUSED)
        return 0
    why = problem(text, users, site_is_up())
    if why:
        print(why + " " + REFUSED)
        return 1
    try:
        for line in lock(ENV, user_store):
            print(line)
    except Exception as exc:
        after = ENV.read_text()
        print(("Everybody was signed out, but the password was NOT changed: " if after != text else REFUSED + " ") + str(exc)[:200])
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
