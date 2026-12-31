"""Is somebody guessing at the sign-in, did they get in, and who has been in the admin page?

    cd /opt/highlightz && venv/bin/python scripts/login_check.py

The web server's log cannot answer "did it work" by itself: the sign-in form
answers a right password and a wrong one with the same redirect. Three things
give it away. A page that needs an account answers 200 only to somebody who is
signed in. /admin answers 200 only to an admin account. And a tool that
follows the redirect goes on to the app after a right password, and back to
the form after a wrong one.

READ-ONLY. It reads nginx's own logs (all of them, the zipped ones too) and
users.json. It changes nothing, restarts nothing and signs in to nothing. The
logs are read a line at a time: there are millions of them, and the server is
small.

WHAT IT PRINTS
  who opened an admin page: every address, with how often, when, and what it
      CHANGED there. You know your own; one you do not know is the finding.
  the moments round it, line by line, for an address that also pressed
      sign-in over and over: that is how it got in.
  who guessed: the addresses that were ever signed in, one by one, and the
      rest as one line.
  the accounts that can open the admin page, and whether a password account
      uses one of the passwords everybody tries first. Never a password.

WHAT IT CANNOT SEE: anything older than the logs nginx keeps, and a right
password whose session was never used from the same address by a tool that did
not follow the redirect. So "no sign of it" is not proof.
"""
import glob
import gzip
import os
import pathlib
import re
import sys
from datetime import datetime, timezone

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

LOGS = "/var/log/nginx/access.log*"
GUESSES = 30          # sign-in presses in the logs before an address is a guesser
LINE = re.compile(r'^(\S+) \S+ \S+ \[([^\]]+)\] "([A-Z]+) (\S+)[^"]*" (\d{3}) (\d+|-)(?: "[^"]*" "([^"]*)")?')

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


def opened(method: str, code: int) -> bool:
    """Whether the answer means the page opened. OPTIONS does not count: it is
    a browser asking what it may send, and it gets the same 200 "OK" for the
    admin page as for an address that does not exist, signed in or not. Read as
    a page it was a break-in that never happened (2026-12-31)."""
    return method != "OPTIONS" and 200 <= code < 300


def is_in(path: str, roots) -> bool:
    return any(path == r or path.startswith(r + "/") for r in roots)


def lines(paths, wanted=None, seen=None):
    """(when, address, method, path, query, answer, bytes, program), a line at
    a time, in the order each file has them. `wanted(line)` is a cheap look
    that skips the lines nobody needs taken apart, which is nearly all of
    them; `seen` counts every line read."""
    stamps: dict[str, float] = {}
    for p in paths:
        opener = gzip.open if str(p).endswith(".gz") else open
        with opener(p, "rt", errors="replace") as f:
            for line in f:
                if seen is not None:
                    seen["n"] += 1
                if wanted is not None and not wanted(line):
                    continue
                m = LINE.match(line)
                if not m:
                    continue
                ip, at, method, target, code, size, agent = m.groups()
                when = stamps.get(at)
                if when is None:
                    try:
                        when = datetime.strptime(at, "%d/%b/%Y:%H:%M:%S %z").timestamp()
                    except ValueError:
                        continue
                    if len(stamps) > 5000:
                        stamps.clear()
                    stamps[at] = when
                path, _, query = target.partition("?")
                yield when, ip, method, path, query, int(code), int(size) if size.isdigit() else 0, agent or ""


def front_pages(paths, asked: list[tuple[str, float]]) -> dict[tuple[str, float], str]:
    """For (address, when it pressed sign-in): which page it was sent on to.

    "/" is the app to somebody signed in and the public front page to everybody
    else, and the log only has the size. So the size is held against what
    people who WERE signed in got from "/" in the hours round it: the app is
    one fixed file between two deploys, so it is the same size for all of them
    (to a few bytes: compression frames)."""
    if not asked:
        return {}
    a, b = min(t for _, t in asked) - 7200, max(t for _, t in asked) + 7200
    rows = [r for r in lines(paths, lambda line: '"GET / ' in line or '"GET /me ' in line) if a <= r[0] <= b]
    rows.sort(key=lambda r: r[0])
    last, app, public = {}, set(), set()
    for when, ip, _m, path, _q, code, size, _a in rows:
        if path == "/" and code == 200:
            last[ip] = (when, size)
        elif path == "/me" and ip in last and when - last[ip][0] <= 30:
            # The app asks for /me as it opens; 401 there is somebody signed out.
            (app if code == 200 else public).add(last.pop(ip)[1])
    out = {}
    for ip, t in asked:
        size = next((r[6] for r in rows if r[1] == ip and r[3] == "/" and 0 <= r[0] - t <= 3), 0)
        near = any(abs(size - s) <= 40 for s in app)
        out[(ip, t)] = ("no page was sent, so the log cannot say which" if not size else
                        f"{size}b, THE SIZE OF THE APP: THIS PASSWORD WAS RIGHT" if near else
                        f"{size}b, not the size of the app" if app else f"{size}b, nobody signed in to compare with")
    return out


def tally(paths) -> tuple[dict[str, dict], dict]:
    """What each address did, and the span of the logs."""
    by: dict[str, dict] = {}
    span = {"n": 0, "first": 0.0, "last": 0.0}
    # An address counts from its first press of sign-in, or its first page that
    # needs an account; the millions of others are read past.
    starts = re.compile(r'"[A-Z]+ (?:' + "|".join(re.escape(p) for p in ("/login",) + PRIVATE + ADMIN) + r")[/? ]")

    def wanted(line: str) -> bool:
        return line[:line.find(" ")] in by or starts.search(line) is not None

    for when, ip, method, path, query, code, _size, _agent in lines(paths, wanted, span):
        span["first"] = min(span["first"] or when, when)
        span["last"] = max(span["last"], when)
        pressed = method == "POST" and path.rstrip("/") == "/login"
        ok = opened(method, code)
        kind = ("admin" if ok and is_in(path, ADMIN) else
                "private" if (ok and is_in(path, PRIVATE)) else "")
        d = by.get(ip)
        if d is None:
            if not (pressed or kind):
                continue                      # an ordinary visitor: millions of them
            d = by[ip] = {"ip": ip, "tries": 0, "first": 0.0, "last": 0.0, "private": {}, "admin": {}, "changes": {},
                          "p_first": 0.0, "p_last": 0.0, "a_first": 0.0, "a_last": 0.0, "callbacks": [],
                          "pressed_at": 0.0, "sent_on": [], "sent_back": 0}
        if d["pressed_at"] and method == "GET" and not pressed:
            # The first page after pressing the button: the form again, or the app.
            if when - d["pressed_at"] <= 3:
                if path == "/login":
                    d["sent_back"] += 1
                elif path == "/":
                    d["sent_on"].append(d["pressed_at"])
            d["pressed_at"] = 0.0
        if pressed:
            d["tries"] += 1
            d["first"] = min(d["first"] or when, when)
            d["last"] = max(d["last"], when)
            d["pressed_at"] = when if code == 302 else 0.0
        if path in ("/auth/twitch/callback", "/auth/kick/callback") and "code=" in query:
            d["callbacks"].append(when)
        if kind:
            d[kind][path] = d[kind].get(path, 0) + 1
            a = "a" if kind == "admin" else "p"
            d[a + "_first"] = min(d[a + "_first"] or when, when)
            d[a + "_last"] = max(d[a + "_last"], when)
            if kind == "admin" and method not in ("GET", "HEAD"):
                what = method + " " + re.sub(r"/(?=[^/]*[0-9A-Z])[A-Za-z0-9_-]{12,}(?=/|$)", "/(id)", path)
                d["changes"][what] = d["changes"].get(what, 0) + 1
    return by, span


def moments(paths, ip: str, want, before: int = 60, after: int = 60, most: int = 45) -> list[str]:
    """What one address did in the minute each side of every time `want(row)`
    is true. The query string is left out, bar the sign-in form's own reason."""
    rows = list(lines(paths, lambda line: line.startswith(ip + " ")))
    rows.sort(key=lambda r: r[0])
    hits = [r[0] for r in rows if want(r)]
    out = []
    for when, _ip, method, path, query, code, size, agent in rows:
        if any(-before <= when - h <= after for h in hits):
            why = re.search(r"(?:^|&)error=([a-z_]+)", query)
            mark = " <-- THIS" if want((when, _ip, method, path, query, code, size, agent)) else ""
            out.append(f"    {datetime.fromtimestamp(when, timezone.utc):%b %d %H:%M:%S}  {method} {path}"
                       + (f"?error={why.group(1)}" if why else "") + f"  {code}  {size}b  {agent[:28]}{mark}")
    if len(out) > most:
        k = next((n for n, l in enumerate(out) if l.endswith("<-- THIS")), 0)
        a = max(0, min(k - most // 2, len(out) - most))
        out = [f"    ({len(out)} lines, the {most} round the first one)"] + out[a:a + most]
    return out


def is_admin_page(row) -> bool:
    return is_in(row[3], ADMIN) and opened(row[2], row[5])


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
    return f"{datetime.fromtimestamp(t, timezone.utc):%b %d %H:%M} UTC" if t else "-"


def few(counts: dict, most: int) -> str:
    top = sorted(counts.items(), key=lambda x: -x[1])
    return ", ".join(f"{p} x{c}" for p, c in top[:most]) + (f" and {len(top) - most} more" if len(top) > most else "")


def report(paths, users, guesses: int = GUESSES) -> list[str]:
    by, span = tally(paths)
    if not span["n"]:
        return ["Could not read any lines from " + LOGS + ". Run it as root, on the server."]
    out = [f"Read {span['n']} requests, {day(span['first'])} to {day(span['last'])}.", "",
           "1. WHO OPENED AN ADMIN PAGE (only an admin account can)"]
    inside = sorted((d for d in by.values() if d["admin"]), key=lambda d: -d["a_last"])
    if not inside:
        out.append("  Nobody, in these logs.")
    for d in inside[:30]:
        odd = d["tries"] > guesses
        out.append(f"  {d['ip']}  {sum(d['admin'].values())} times, {day(d['a_first'])} to {day(d['a_last'])}"
                   + ("   <-- THIS ONE WAS ALSO GUESSING PASSWORDS" if odd else ""))
        out.append("      changed: " + (few(d["changes"], 8) or "nothing"))
    if len(inside) > 30:
        out.append(f"  and {len(inside) - 30} more addresses")
    for d in inside:
        if d["tries"] > guesses:
            out += ["", f"  THE MINUTES ROUND IT, {d['ip']}:"] + moments(paths, d["ip"], is_admin_page)

    found = sorted((d for d in by.values() if d["tries"] > guesses), key=lambda d: -d["tries"])
    signed = [d for d in found if d["private"] or d["admin"]]
    rest = [d for d in found if not (d["private"] or d["admin"])]
    out += ["", f"2. WHO WAS GUESSING ({len(found)} addresses, {sum(d['tries'] for d in found)} tries)"]
    for d in signed:
        who = account_of(d, users)
        out += ["", f"  {d['ip']}  {d['tries']} tries, {day(d['first'])} to {day(d['last'])}. WAS SIGNED IN AT SOME POINT.",
                f"      pages that need an account: {sum(d['private'].values())}, {day(d['p_first'])} to {day(d['p_last'])}: {few(d['private'], 6) or 'none'}",
                f"      came back from Twitch or Kick {len(d['callbacks'])} time(s)" + (", as " + ", ".join(who) if who else "")
                + ("; already signed in before its first guess" if d["p_first"] and d["p_first"] < d["first"] else "")]
    if rest:
        out += ["", f"  The other {len(rest)}: {sum(d['tries'] for d in rest)} tries, {day(min(d['first'] for d in rest))} to "
                    f"{day(max(d['last'] for d in rest))}. No page that needs an account opened from any of them."]
    on = [(d, t) for d in found for t in d["sent_on"]]
    back = sum(d["sent_back"] for d in found)
    out += ["", f"  After pressing sign-in they were sent back to the form {back} times, and on to the front page {len(on)} times"
                + (" (a right password looks like that; so does simply opening the front page next):" if on else ".")]
    on = sorted(on, key=lambda x: x[1])[:12]
    if on:                                    # only the files still being written to by then
        paths = [p for p in paths if os.path.getmtime(p) >= on[0][1] - 7200]
    which = front_pages(paths, [(d["ip"], t) for d, t in on])
    for d, t in on:
        out.append(f"      {day(t)}  {d['ip']}  {which[(d['ip'], t)]}")
    # Somebody signed in is in the first list; the minutes round it are for the rest.
    for ip in list(dict.fromkeys(d["ip"] for d, _ in on))[:4]:
        times = {t for d, t in on if d["ip"] == ip}
        out += ["", f"  THE SECONDS ROUND IT, {ip}:"] + moments(
            paths, ip, lambda r, times=times: r[0] in times and r[2] == "POST" and r[3].rstrip("/") == "/login", 15, 30, 24)
    return out


def accounts(users) -> list[str]:
    """Everybody who can open the admin page or the training tools."""
    out = ["", "3. WHO CAN OPEN THE ADMIN PAGE (tell Claude if you do not know one)"]
    staff = [u for u in users if u.get("is_admin") or u.get("is_labeler")]
    for u in staff:
        how = [n for n, k in (("a password", "password_hash"), ("Twitch", "twitch_id"), ("Kick", "kick_id")) if u.get(k)]
        out.append(f"  {u.get('username')}  {'ADMIN' if u.get('is_admin') else 'trainer only'}, signs in with {' or '.join(how) or 'nothing'}, "
                   f"made {day(float(u.get('created_at') or 0))}, last Twitch or Kick sign-in {day(float(u.get('last_login_at') or 0))}")
    return out if staff else out + ["  Nobody."]


def passwords(users_mod, users, common=COMMON) -> list[str]:
    """What the accounts that have a password look like from outside."""
    pw = [u for u in users if u.get("password_hash")]
    admins = [u for u in pw if u.get("is_admin")]
    out = ["", f"4. ACCOUNTS WITH A PASSWORD: {len(pw)}, of which {len(admins)} can open the admin page"]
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
    for line in report(sorted(glob.glob(LOGS)), users) + accounts(users) + passwords(user_store, users):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
