"""Turn on public TikTok posting, once TikTok itself says it is allowed.

    cd /opt/highlightz && venv/bin/python scripts/tiktok_public.py          (looks, changes nothing)
    cd /opt/highlightz && venv/bin/python scripts/tiktok_public.py check    (asks TikTok, changes nothing)
    cd /opt/highlightz && venv/bin/python scripts/tiktok_public.py on       (asks TikTok, then goes live)
    cd /opt/highlightz && venv/bin/python scripts/tiktok_public.py off      (private again)

WHY IT ASKS FIRST. TikTok has two approvals and their emails read alike. On
2026-10-05 the first one (the app review) was taken for the second (the
Direct Post audit), TIKTOK_AUDITED went to true, and every TikTok post was
refused for six weeks before anybody noticed (docs/HANDOFF.md, 2026-11-19).
So `on` does not take anyone's word for it. It uses the owner's own connected
TikTok account to open one upload with a public setting, which is the exact
request TikTok refuses while the audit is outstanding, and stops there. No
video is sent, so there is nothing to publish and nothing appears on the
account; TikTok drops an upload nobody finishes. Accepted: the audit is
through. Anything else: NOTHING WAS CHANGED, with TikTok's own words.

WHAT `on` CHANGES. The TIKTOK_AUDITED line in .env (owner, group and mode
kept), one in-app update to every account (once: a second run does not send
it again), then a restart, which moves every public page from "TikTok coming
soon" to live. `off` puts the line back and takes the update down.

WHAT IT DOES NOT CHANGE. A clip only goes to TikTok with its owner's own
choices for that video: made on the posting screen, or in the Scheduler for a
clip that goes out at a time (owner, 2026-12-31). Autopilot has nobody to ask,
so it does not post there.
"""
from __future__ import annotations

import asyncio
import os
import pathlib
import re
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from scripts.youtube_public import _restart, write_keeping_owner       # noqa: E402

KEY = "TIKTOK_AUDITED"
REFUSED = "NOTHING WAS CHANGED."
_LINE = re.compile(r"^[ \t]*(?:export[ \t]+)?" + KEY + r"[ \t]*=.*$", re.M)
_TRUE = {"1", "true", "yes", "on"}
PROBE_BYTES = 1024 * 1024          # the size announced for the upload that is never sent

TITLE = "TikTok posting and scheduling is live"
BODY = """You can now post your clips straight to TikTok from Highlightz, and they go out public.

1. Open Settings and connect your TikTok account.
2. To post right away, press Post on a clip in your Clip Library and tick TikTok.
3. To schedule it, open the clip in the Scheduler, tick TikTok, choose who can see it, and give it a time. It goes out by itself then.

TikTok asks you to choose who can see each video, so Autopilot does not post there.

Clips you posted to TikTok through Highlightz before today went out private. You can make those public inside TikTok.

Posting and scheduling to YouTube and TikTok are included with Pro and Studio."""


def current(text: str) -> bool:
    """The value as the settings would read it: the last line wins."""
    val = ""
    for m in _LINE.finditer(text):
        val = m.group(0).split("=", 1)[1].strip().strip("'\"").lower()
    return val in _TRUE


def with_value(text: str, on: bool) -> str:
    """The file with one TIKTOK_AUDITED line saying `on`, the rest untouched."""
    line = f"{KEY}={'true' if on else 'false'}"
    out, done = [], False
    for row in text.split("\n"):
        if _LINE.match(row):
            if not done:
                out.append(line)
                done = True
            continue
        out.append(row)
    if done:
        return "\n".join(out)
    return text + ("" if text.endswith("\n") or not text else "\n") + line + "\n"


# ── asking TikTok ────────────────────────────────────────────────────────────

def _owner_connection(now: float | None = None):
    """(connection, "") for an admin's own TikTok, or (None, what to do).
    Never a customer's account."""
    from src.auth import users as user_store
    from src.publish import connections
    now = time.time() if now is None else now
    admins = user_store.admin_ids()
    mine = [c for c in connections.all_connections() if c.platform == "tiktok" and c.user_id in admins]
    if not mine:
        return None, ("None of the admin accounts has TikTok connected. On highlightz.app open "
                      "Settings, connect your own TikTok, then run this again.")
    good = [c for c in mine if not c.last_error and (not c.expires_at or c.expires_at - now > 120)]
    if not good:
        # The site refreshes the login and must be the one to: TikTok can hand
        # out a new refresh token each time, and the running site would go on
        # using the old one if this script spent it.
        return None, ("Your TikTok login on Highlightz needs a refresh. On highlightz.app open the "
                      "Clip Library, press Post on any clip and tick TikTok (you do not have to post), "
                      "then run this again. If it asks you to reconnect, do that in Settings first.")
    return good[0], ""


async def ask_tiktok(conn) -> tuple[str, str]:
    """("yes" | "no" | "unknown", what TikTok said). Opens one upload with the
    most public setting the account offers and sends nothing to it."""
    from src.publish.providers import _http
    from src.publish.providers.tiktok import _CREATOR, _INIT, _PRIVACY_ORDER
    auth = {"Authorization": "Bearer " + conn.access_token,
            "Content-Type": "application/json; charset=UTF-8"}

    def err(r):
        body = r.json() or {}
        e = body.get("error") or {}
        code = str(e.get("code") or "")
        return body.get("data") or {}, ("" if r.ok and code in ("", "ok") else code or f"HTTP {r.status}"), \
            str(e.get("message") or "")
    try:
        r = await _http.request("POST", _CREATOR, headers=auth, json={})
        info, code, msg = err(r)
        if code:
            return "unknown", f"TikTok would not describe the account ({code}: {msg})".strip()
        level = next((p for p in _PRIVACY_ORDER if p in (info.get("privacy_level_options") or [])
                      and p != "SELF_ONLY"), "")
        if not level:
            return "unknown", ("This TikTok account only offers private posts, so it cannot tell. "
                               "Make the account public in TikTok and run this again.")
        r = await _http.request("POST", _INIT, headers=auth, json={
            "post_info": {"title": "", "privacy_level": level,
                          "disable_duet": True, "disable_comment": True, "disable_stitch": True},
            "source_info": {"source": "FILE_UPLOAD", "video_size": PROBE_BYTES,
                            "chunk_size": PROBE_BYTES, "total_chunk_count": 1}})
        data, code, msg = err(r)
    except Exception as exc:                       # network, malformed reply
        return "unknown", f"Could not reach TikTok: {exc}"[:300]
    if not code and data.get("publish_id"):
        return "yes", f"TikTok accepted a post visible to {level}."
    if "unaudited" in code or "integration guidelines" in msg.lower():
        return "no", f"TikTok said: {msg or code} ({code})"
    return "unknown", f"TikTok said: {msg or 'nothing useful'} ({code or 'no error code'})"


def _ask() -> tuple[str, str]:
    conn, todo = _owner_connection()
    if conn is None:
        return "unknown", todo
    return asyncio.run(ask_tiktok(conn))


# ── telling everyone ─────────────────────────────────────────────────────────

def announce() -> str:
    """One in-app update for every account, unless it is already up."""
    from src.dashboard import announcements as ann
    if any(a.get("title") == TITLE for a in ann.active()):
        return "The in-app update was already sent, so it was not sent again."
    existed = ann._FILE.exists()
    ann.create(TITLE, BODY, days=14, by="tiktok_public.py", kind="update")
    if not existed and os.geteuid() == 0:
        # A brand-new file would belong to root, and the site could not read it.
        st = ann._FILE.parent.stat()
        os.chown(ann._FILE, st.st_uid, st.st_gid)
    if not any(a.get("title") == TITLE for a in ann.active()):
        return "The in-app update could NOT be saved. Send it from Admin, Announce."
    return "The in-app update is up for every account for 14 days (Admin, Announce shows it)."


def unannounce() -> str:
    from src.dashboard import announcements as ann
    ids = [a["id"] for a in ann.active() if a.get("title") == TITLE]
    for i in ids:
        ann.retire(i)
    return "The in-app update was taken down." if ids else ""


def _as_the_site_reads_it() -> str:
    got = subprocess.run([sys.executable, "-c",
                          "from config.settings import settings as s; print(s.tiktok_audited)"],
                         capture_output=True, text=True, timeout=60)
    lines = (got.stdout or got.stderr).strip().splitlines()
    return lines[-1] if lines else "?"


def _open_to_everyone() -> bool:
    """TikTok also has to be on the list of platforms accounts may connect."""
    from src.publish import release
    return "tiktok" in release.public_platforms()


def main(argv: list[str], env_path: pathlib.Path = pathlib.Path(".env"), restart=_restart,
         ask=_ask, tell=announce, untell=unannounce) -> int:
    want = argv[0] if argv else ""
    if want not in ("", "check", "on", "off"):
        print(f"Unknown word {want!r}: use check, on, off, or nothing to look. {REFUSED}")
        return 2
    try:
        text = env_path.read_text()
    except OSError:
        print(f"Could not read {env_path.resolve()}. Run this as root, in /opt/highlightz. {REFUSED}")
        return 2
    now = current(text)
    print(f"TikTok posts now go out: {'PUBLIC, as each person chooses' if now else 'PRIVATE'} "
          f"({KEY}={'true' if now else 'false'})")
    if not want:
        print("To ask TikTok if public is allowed: cd /opt/highlightz && venv/bin/python scripts/tiktok_public.py check")
        print("To go live:                         cd /opt/highlightz && venv/bin/python scripts/tiktok_public.py on")
        return 0
    if want == "off":
        if not now:
            print("Already off. Nothing to do.")
            return 0
    else:
        said_ok, said = ask()
        print("Asked TikTok (no video was sent):", said)
        if said_ok == "no":
            print("TikTok has NOT lifted the restriction on this app yet. The approval that counts is the")
            print("Direct Post audit: developers.tiktok.com, Manage apps, the app, Content Posting API.")
            print("If the email just came, give it a few hours and run this again.")
        if said_ok != "yes":
            print(REFUSED)
            return 1
        print("TikTok allows public posts from Highlightz.")
        if want == "check":
            print(f"{REFUSED} To go live: cd /opt/highlightz && venv/bin/python scripts/tiktok_public.py on")
            return 0
        if not _open_to_everyone():
            print("But PUBLIC_PLATFORMS in .env does not list tiktok, so accounts could not connect it. " + REFUSED)
            return 1
    on = want == "on"
    if os.geteuid() != 0:
        print(f"This has to run as root (it rewrites .env and restarts the site). {REFUSED}")
        return 2
    if on != now:
        new = with_value(text, on)

        def others(t):
            return [x for x in t.splitlines() if not _LINE.match(x)]
        if current(new) != on or others(new) != others(text):
            print(f"The new .env did not come out as expected. {REFUSED}")
            return 2
        write_keeping_owner(env_path, new)
        print(f"Wrote {KEY}={'true' if on else 'false'} to .env.")
    else:
        print("The switch was already on.")
    note = tell() if on else untell()
    if note:
        print(note)
    ok, said = restart()
    print(said[:1].upper() + said[1:] + ".")
    reads = _as_the_site_reads_it()
    print("The site reads it as:", reads)
    if not ok or reads != str(on):
        print("NOT FINISHED: the site is not reading the switch yet. Paste everything above into the chat.")
        return 1
    print("DONE: TikTok is live on the site and in the app. Post one clip to your own TikTok to see it."
          if on else "DONE: TikTok posts go out private again, and the pages say coming soon.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
