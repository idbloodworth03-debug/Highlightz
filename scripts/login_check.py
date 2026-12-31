"""Is somebody guessing at the sign-in, and did they get in?

    cd /opt/highlightz && venv/bin/python scripts/login_check.py

The web server's log cannot answer "did it work" by itself: the sign-in form
answers a right password and a wrong one with the same redirect. What gives it
away is what opened afterwards. A page that needs an account answers 200 only
to somebody who is signed in.

READ-ONLY. It reads nginx's own logs (all of them, the zipped ones too) and
users.json. It changes nothing, restarts nothing and signs in to nothing.

WHAT IT PRINTS, for every address that pressed the sign-in button more than
GUESSES times: how often, from when to when, how many private pages opened,
and how many of those were admin pages. Then, for the accounts that have a
password: how many there are, and whether any of them uses a password from the
short list everybody tries first. Never a password.

WHAT IT CANNOT SEE: anything older than the logs nginx keeps.
"""
import glob
import gzip
import pathlib
import re
import sys
from datetime import datetime

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

LOGS = "/var/log/nginx/access.log*"
GUESSES = 30          # sign-in presses in the logs before an address is listed
LINE = re.compile(r'^(\S+) \S+ \S+ \[([^\]]+)\] "([A-Z]+) (\S+)[^"]*" (\d{3}) ')

# Pages that answer 200 only to somebody signed in. A page that is on neither
# list is not counted, so a new public page can never read as a break-in.
PRIVATE = ("/me", "/clips", "/streams", "/profiles", "/stats", "/vod", "/campaigns", "/publish", "/uploads",
           "/feedback", "/prefs", "/training", "/announcements", "/onboarding", "/autopilot", "/tutorial/content",
           "/openapi.json", "/docs", "/redoc")
ADMIN = ("/admin",)
# What everybody tries first, plus this product's own name.
COMMON = ("highlightz highlightz1 highlightz123 highlightz! highlights highlight highlightz2026 highlightz2025 highlightz.app "
          "admin admin1 admin123 admin1234 administrator password password1 password123 passw0rd p@ssw0rd p@ssword "
          "123456 1234567 12345678 123456789 1234567890 12345 1234 111111 000000 123123 654321 qwerty qwerty123 qwertyuiop "
          "abc123 letmein welcome welcome1 iloveyou monkey dragon football baseball master sunshine princess shadow "
          "superman batman trustno1 login test test123 test1234 guest root toor changeme change_me secret default "
          "twitch twitch123 streamer clips clips123 clipper dashboard demo reviewer").split()


def is_in(path: str, roots) -> bool:
    return any(path == r or path.startswith(r + "/") for r in roots)


def read(paths) -> list[tuple]:
    """(when, address, method, path, query, answer), oldest first."""
    rows = []
    for p in paths:
        opener = gzip.open if str(p).endswith(".gz") else open
        with opener(p, "rt", errors="replace") as f:
            for line in f:
                m = LINE.match(line)
                if not m:
                    continue
                ip, at, method, target, code = m.groups()
                try:
                    when = datetime.strptime(at, "%d/%b/%Y:%H:%M:%S %z").timestamp()
                except ValueError:
                    continue
                path, _, query = target.partition("?")
                rows.append((when, ip, method, path, query, int(code)))
    rows.sort(key=lambda r: r[0])
    return rows


def judge(rows, guesses: int = GUESSES) -> list[dict]:
    """One entry per address that pressed sign-in more than `guesses` times."""
    by: dict[str, dict] = {}
    for when, ip, method, path, query, code in rows:
        d = by.setdefault(ip, {"ip": ip, "tries": 0, "first": 0.0, "last": 0.0, "private": {}, "admin": {},
                               "first_private": 0.0, "last_private": 0.0, "callbacks": [], "seen": when, "end": when})
        d["end"] = when
        if method == "POST" and path.rstrip("/") == "/login":
            d["tries"] += 1
            d["first"] = d["first"] or when
            d["last"] = when
        if path in ("/auth/twitch/callback", "/auth/kick/callback") and "code=" in query:
            d["callbacks"].append(when)
        if 200 <= code < 300 or (code == 101 and is_in(path, ("/ws",))):
            kind = "admin" if is_in(path, ADMIN) else "private" if is_in(path, PRIVATE + ("/ws",)) else ""
            if kind:
                d[kind][path] = d[kind].get(path, 0) + 1
                d["first_private"] = d["first_private"] or when
                d["last_private"] = when
    return sorted((d for d in by.values() if d["tries"] > guesses), key=lambda d: -d["tries"])


def account_of(d: dict, users: list[dict]) -> list[str]:
    """The accounts whose own sign-in time matches a Twitch or Kick sign-in
    finished from this address, to within 20 seconds."""
    names = []
    for u in users:
        times = [float(u.get(k) or 0) for k in ("created_at", "last_login_at")]
        if any(t and abs(t - c) <= 20 for t in times for c in d["callbacks"]):
            names.append(str(u.get("username") or u.get("id")))
    return names


def day(t: float) -> str:
    return datetime.utcfromtimestamp(t).strftime("%b %d %H:%M UTC") if t else "-"


def report(rows, users) -> list[str]:
    out = []
    found = judge(rows)
    if not rows:
        return ["Could not read any lines from " + LOGS + ". Run it as root, on the server."]
    out.append(f"Read {len(rows)} requests, {day(rows[0][0])} to {day(rows[-1][0])}.")
    if not found:
        out.append(f"Nobody pressed sign-in more than {GUESSES} times.")
    for d in found:
        out += ["", f"ADDRESS {d['ip']}", f"  pressed sign-in  {d['tries']} times, {day(d['first'])} to {day(d['last'])}; last seen {day(d['end'])}"]
        if not d["private"] and not d["admin"]:
            out.append("  GOT IN?          NO. No page that needs an account ever opened for it.")
            continue
        n = sum(d["private"].values()) + sum(d["admin"].values())
        out.append(f"  GOT IN?          IT WAS SIGNED IN. {n} private pages opened, {day(d['first_private'])} to {day(d['last_private'])}.")
        out.append("  admin pages      " + (("OPENED: " + ", ".join(f"{p} x{c}" for p, c in sorted(d["admin"].items(), key=lambda x: -x[1])[:12])) if d["admin"] else "none opened"))
        top = sorted(d["private"].items(), key=lambda x: -x[1])[:10]
        out.append("  other pages      " + (", ".join(f"{p} x{c}" for p, c in top) or "none"))
        who = account_of(d, users)
        before = d["first_private"] < d["first"]
        out.append("  how              " + (
            f"with Twitch or Kick, {len(d['callbacks'])} time(s)" + (", as " + ", ".join(who) if who else "") if d["callbacks"]
            else "NOT with Twitch or Kick in these logs, so either an older sign-in or a PASSWORD")
            + ("; signed in before the first guess" if before else ""))
    return out


def passwords(users_mod, users, common=COMMON) -> list[str]:
    """What the accounts that have a password look like from outside."""
    pw = [u for u in users if u.get("password_hash")]
    admins = [u for u in pw if u.get("is_admin")]
    out = ["", f"ACCOUNTS WITH A PASSWORD: {len(pw)}, of which {len(admins)} can open the admin page"]
    weak = set()
    slow = 0
    for word in common:
        matched, unchecked = users_mod.password_candidates(word)
        if matched is not None and users_mod.verify(matched, word):
            weak.add(matched["username"])
        for u in unchecked:
            slow += 1
            if slow <= 400 and users_mod.verify(u, word):      # 0.12 s each: at most 50 s
                weak.add(u["username"])
    if weak:
        out.append("  EASY TO GUESS    " + ", ".join(sorted(weak)) + "  <- change this today: it is one of the first anybody tries")
    else:
        out.append("  easy to guess    none of them uses one of the " + str(len(common)) + " passwords tried first")
    if slow > 400:
        out.append("  (stopped early: too many accounts to try every common password)")
    return out


def main() -> int:
    from src.auth import users as user_store
    users = user_store._load()
    for line in report(read(sorted(glob.glob(LOGS))), users) + passwords(user_store, users):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
