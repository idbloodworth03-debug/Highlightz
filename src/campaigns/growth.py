"""The streamer growth hub (owner, 2026-12-04): "a hub for the streamer we are
clipping in the campaign and we have a tracker for all their socials that we
will update manually. This will help with testimony and showing people how
much they grow from running a campaign. Make it cover youtube, instagram, and
tiktok and also either their twitch or kick whichever that they have. I want a
lot of benchmarks like average views at the time, followers, average likes,
everything like this so we can really show the streamers how much they grew
before and after running the campaign."

WHO IS IN IT. Every streamer a campaign names is listed by itself (matched by
their stream platform and channel name), and an admin can add one by hand
before any campaign names them, to record where they started. A profile is
stored once anything about it is saved.

WHAT IS RECORDED. Snapshots, typed in by an admin from each platform: one per
platform per date ("measured on"), with any of that platform's numbers
(METRICS) and a note. Nothing is fetched: the numbers are what the admin saw.
"12.4K", "1.2M" and "12,400" are all read as numbers.

BEFORE AND AFTER. Against the campaign the profile is linked to (the latest
campaign that names them unless an admin picks another): "before" is the last
snapshot on or before the campaign's start date, or the first one if none is
that early (flagged, because it is not a true baseline); "now" is the latest.
Each number's change and percentage are worked out here, and so is an
engagement rate for the three social platforms ((likes + comments) per view,
from the same averages; shares are left out because YouTube and Instagram do
not show them publicly, and a rate is only worked out when both are there, so
two readings always compare like with like). The testimony text is built from the
same comparison.

STORE. streamer_growth.json beside the campaigns, written atomically. Admins
only: nothing here is shown outside the admin page.
"""

from __future__ import annotations

import csv
import io
import json
import re
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import structlog

from config.settings import settings
from src.auth._jsonstore import atomic_write_json

log = structlog.get_logger(__name__)

_INDEX = Path(settings.local_storage_path) / "streamer_growth.json"

SOCIAL = ("youtube", "instagram", "tiktok")
STREAM = ("twitch", "kick")
PLATFORMS = SOCIAL + STREAM
LABELS = {"youtube": "YouTube", "instagram": "Instagram", "tiktok": "TikTok", "twitch": "Twitch", "kick": "Kick"}

# The benchmarks, per platform, in the order they are shown. Averages are over
# the most recent posts (the label says how many), so a later snapshot compares
# like with like.
_STREAM_METRICS = [
    ("followers", "Followers"),
    ("avg_viewers", "Average viewers"),
    ("peak_viewers", "Peak viewers"),
    ("avg_chatters", "Average chatters"),
    ("subs", "Subscribers"),
    ("hours_streamed_30d", "Hours streamed, last 30 days"),
    ("hours_watched_30d", "Hours watched, last 30 days"),
    ("streams_30d", "Streams, last 30 days"),
]
METRICS: dict[str, list[tuple[str, str]]] = {
    "youtube": [
        ("followers", "Subscribers"),
        ("total_views", "Total channel views"),
        ("posts", "Videos"),
        ("avg_views", "Average views, last 10 videos"),
        ("avg_likes", "Average likes, last 10 videos"),
        ("avg_comments", "Average comments, last 10 videos"),
        ("avg_shares", "Average shares, last 10 videos"),
        ("views_28d", "Views, last 28 days"),
        ("watch_hours_28d", "Watch time hours, last 28 days"),
        ("subs_gained_28d", "Subscribers gained, last 28 days"),
    ],
    "instagram": [
        ("followers", "Followers"),
        ("following", "Following"),
        ("posts", "Posts"),
        ("avg_views", "Average reel views, last 10 reels"),
        ("avg_likes", "Average likes, last 10 posts"),
        ("avg_comments", "Average comments, last 10 posts"),
        ("avg_shares", "Average shares, last 10 posts"),
        ("avg_saves", "Average saves, last 10 posts"),
        ("reach_30d", "Accounts reached, last 30 days"),
        ("profile_visits_30d", "Profile visits, last 30 days"),
    ],
    "tiktok": [
        ("followers", "Followers"),
        ("following", "Following"),
        ("total_likes", "Total likes"),
        ("posts", "Videos"),
        ("avg_views", "Average views, last 10 videos"),
        ("avg_likes", "Average likes, last 10 videos"),
        ("avg_comments", "Average comments, last 10 videos"),
        ("avg_shares", "Average shares, last 10 videos"),
        ("avg_saves", "Average saves, last 10 videos"),
        ("views_28d", "Video views, last 28 days"),
        ("profile_views_28d", "Profile views, last 28 days"),
    ],
    "twitch": _STREAM_METRICS,
    "kick": _STREAM_METRICS,
}
# Worked out, never typed: (likes + comments) per view, as a percent.
ENGAGEMENT = ("engagement", "Engagement rate (likes and comments per view)")

NAME_MAX, ACCOUNT_MAX, NOTES_MAX, NOTE_MAX, SNAPSHOTS_MAX = 60, 200, 4000, 500, 2000
_NAME_RE = re.compile(r"^[A-Za-z0-9_.]{1,60}$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_ID_RE = re.compile(r"^[a-f0-9]{12}$")

_rows: dict[str, dict] = {}
_loaded = False


class GrowthError(ValueError):
    """Something the admin has to fix; the message is shown to them."""


# ── load / save ──────────────────────────────────────────────────────────────

def _load() -> None:
    global _loaded
    if _loaded:
        return
    _loaded = True
    try:
        data = json.loads(_INDEX.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return
    except Exception:
        log.error("streamer_growth_file_unreadable", path=str(_INDEX))
        return
    for p in (data.get("streamers") or {}).values() if isinstance(data, dict) else []:
        if isinstance(p, dict) and p.get("id"):
            _rows[p["id"]] = p


def _save() -> None:
    atomic_write_json(_INDEX, {"streamers": _rows})


# ── who is in it ─────────────────────────────────────────────────────────────

def key_of(platform: str, name: str) -> str:
    return f"{platform}:{str(name or '').strip().lstrip('@').lower()}"


def _campaign_rows() -> list[dict]:
    from src import campaigns as camp
    camp._load()
    return list(camp._campaigns.values())


def _named_in() -> dict[str, list[dict]]:
    """Every streamer a campaign names, with those campaigns (newest start first)."""
    out: dict[str, list[dict]] = {}
    for c in _campaign_rows():
        for s in c.get("streamers") or []:
            out.setdefault(key_of(s.get("platform"), s.get("name")), []).append(c)
    for cs in out.values():
        cs.sort(key=lambda c: -float(c.get("start_at") or 0))
    return out


def _campaign_brief(c: dict) -> dict:
    from src import campaigns as camp
    return {"id": c["id"], "title": c["title"], "start_at": c["start_at"], "end_at": camp.judged_from(c),
            "status": camp.status_of(c), "published": bool(c.get("published"))}


def _blank(sid: str, named: list[dict]) -> dict:
    platform, _, login = sid.partition(":")
    s = next((s for c in named for s in c.get("streamers") or []
              if key_of(s.get("platform"), s.get("name")) == sid), {})
    return {"id": sid, "name": s.get("name") or login, "stream_platform": platform,
            "accounts": {}, "campaign_id": "", "notes": "", "snapshots": [], "created_at": 0, "updated_at": 0}


# ── reading numbers ──────────────────────────────────────────────────────────

def parse_number(v, what: str) -> float | None:
    """A number as an admin copies it off a profile: "12,400", "12.4K",
    "1.2M", "3B". Blank is None. Anything else, or below zero, is refused."""
    if v is None:
        return None
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        n = float(v)
    else:
        s = str(v).strip().replace(",", "").replace(" ", "")
        if not s:
            return None
        mult = 1.0
        if s[-1:].lower() in ("k", "m", "b"):
            mult = {"k": 1e3, "m": 1e6, "b": 1e9}[s[-1].lower()]
            s = s[:-1]
        try:
            n = float(s) * mult
        except ValueError:
            raise GrowthError(f"{what}: {v!r} is not a number (12400, 12,400 and 12.4K all work).")
    if n != n or n < 0 or n > 1e13:
        raise GrowthError(f"{what}: give a number of 0 or more.")
    return round(n, 2)


def _date(v) -> str:
    s = str(v or "").strip()
    if not _DATE_RE.match(s):
        raise GrowthError("Pick the date the numbers were read.")
    try:
        d = date.fromisoformat(s)
    except ValueError:
        raise GrowthError("Pick the date the numbers were read.")
    if d > datetime.now(timezone.utc).date() + timedelta(days=1):
        raise GrowthError("That date is in the future.")
    return s


def _day(ts: float) -> str:
    return datetime.fromtimestamp(float(ts), timezone.utc).date().isoformat()


# ── writing ──────────────────────────────────────────────────────────────────

def save_profile(raw: dict, admin_id: str) -> dict:
    """Create or update a streamer's profile: their accounts, the campaign to
    compare against and notes. A new one needs their stream platform and
    channel name; those are what match them to campaigns, so they stay."""
    _load()
    if not isinstance(raw, dict):
        raise GrowthError("Send the profile as an object.")
    sid = str(raw.get("id") or "")
    named = _named_in()
    if sid:
        if sid not in _rows and sid not in named:
            raise GrowthError("There is no such streamer.")
        p = _rows.get(sid) or _blank(sid, named.get(sid, []))
    else:
        plat = raw.get("stream_platform")
        if plat not in STREAM:
            raise GrowthError("Pick Twitch or Kick, where they stream.")
        name = str(raw.get("name") or "").strip().lstrip("@")
        if not _NAME_RE.match(name):
            raise GrowthError("Type their channel name as it is on " + LABELS[plat] + " (letters, numbers, _ and .).")
        sid = key_of(plat, name)
        if sid in _rows:
            raise GrowthError(name + " is already in the hub.")
        p = _blank(sid, named.get(sid, []))
        p["name"] = name
    accounts = raw.get("accounts") if isinstance(raw.get("accounts"), dict) else {}
    p["accounts"] = {k: str(accounts.get(k) or "").strip()[:ACCOUNT_MAX] for k in SOCIAL
                     if str(accounts.get(k) or "").strip()}
    cid = str(raw.get("campaign_id") or "")
    if cid and cid not in {c["id"] for c in _campaign_rows()}:
        raise GrowthError("That campaign no longer exists.")
    p["campaign_id"] = cid
    p["notes"] = str(raw.get("notes") or "").strip()[:NOTES_MAX]
    now = time.time()
    p["created_at"] = p.get("created_at") or now
    p["updated_at"] = now
    _rows[sid] = p
    _save()
    log.info("streamer_growth_profile_saved", streamer=sid, by=admin_id)
    return view(sid)


def delete_profile(sid: str) -> bool:
    _load()
    if _rows.pop(sid, None) is None:
        return False
    _save()
    return True


def _profile_for_write(sid: str) -> dict:
    _load()
    if sid in _rows:
        return _rows[sid]
    named = _named_in()
    if sid not in named:
        raise GrowthError("There is no such streamer.")
    p = _blank(sid, named[sid])
    p["created_at"] = time.time()
    _rows[sid] = p
    return p


def _clean_snapshot(p: dict, raw: dict) -> dict:
    if not isinstance(raw, dict):
        raise GrowthError("Send the numbers as an object.")
    plat = raw.get("platform")
    allowed = list(SOCIAL) + [p.get("stream_platform")]
    if plat not in allowed:
        raise GrowthError("Pick one of their platforms.")
    when = _date(raw.get("date"))
    given = raw.get("metrics") if isinstance(raw.get("metrics"), dict) else {}
    labels = dict(METRICS[plat])
    m = {}
    for k, label in METRICS[plat]:
        n = parse_number(given.get(k), label)
        if n is not None:
            m[k] = n
    unknown = [k for k in given if k not in labels and str(given.get(k) or "").strip()]
    if unknown:
        raise GrowthError("Not a " + LABELS[plat] + " number here: " + ", ".join(sorted(unknown)) + ".")
    if not m:
        raise GrowthError("Type in at least one number.")
    return {"platform": plat, "date": when, "m": m, "note": str(raw.get("note") or "").strip()[:NOTE_MAX]}


def add_snapshot(sid: str, raw: dict, admin_id: str) -> dict:
    p = _profile_for_write(sid)
    if len(p["snapshots"]) >= SNAPSHOTS_MAX:
        raise GrowthError(f"A streamer can have up to {SNAPSHOTS_MAX} sets of numbers.")
    snap = {"id": uuid.uuid4().hex[:12], **_clean_snapshot(p, raw), "by": admin_id, "at": time.time()}
    p["snapshots"].append(snap)
    p["updated_at"] = time.time()
    _save()
    log.info("streamer_growth_snapshot_added", streamer=sid, platform=snap["platform"], by=admin_id)
    return view(sid)


def update_snapshot(sid: str, snap_id: str, raw: dict, admin_id: str) -> dict:
    _load()
    p = _rows.get(sid)
    snap = next((s for s in (p or {}).get("snapshots") or [] if s["id"] == snap_id), None)
    if not snap:
        raise GrowthError("Those numbers are not there any more.")
    snap.update(_clean_snapshot(p, raw), by=admin_id, at=time.time())
    p["updated_at"] = time.time()
    _save()
    return view(sid)


def delete_snapshot(sid: str, snap_id: str) -> dict:
    _load()
    p = _rows.get(sid)
    if not p or not any(s["id"] == snap_id for s in p["snapshots"]):
        raise GrowthError("Those numbers are not there any more.")
    p["snapshots"] = [s for s in p["snapshots"] if s["id"] != snap_id]
    p["updated_at"] = time.time()
    _save()
    return view(sid)


# ── before and after ─────────────────────────────────────────────────────────

def engagement(m: dict) -> float | None:
    """(likes + comments) per view, as a percent, from the averages; only
    when all three were read, so two readings compare like with like."""
    views = m.get("avg_views")
    if not views or m.get("avg_likes") is None or m.get("avg_comments") is None:
        return None
    return round((m["avg_likes"] + m["avg_comments"]) / views * 100, 2)


def _values(plat: str, snap: dict) -> dict:
    v = dict(snap["m"])
    if plat in SOCIAL:
        e = engagement(snap["m"])
        if e is not None:
            v[ENGAGEMENT[0]] = e
    return v


def phase(day: str, c: dict | None) -> str:
    """before / during / after the campaign, by the day the numbers were read."""
    if not c:
        return ""
    from src import campaigns as camp
    start, end = _day(c["start_at"]), _day(camp.judged_from(c))
    return "before" if day < start else "during" if day <= end else "after"


def compare(p: dict, c: dict | None) -> dict:
    """Per platform: the baseline, the latest, and each number's change."""
    out = {}
    start = _day(c["start_at"]) if c else None
    for plat in list(SOCIAL) + [p.get("stream_platform")]:
        snaps = sorted((s for s in p.get("snapshots") or [] if s["platform"] == plat),
                       key=lambda s: (s["date"], s["at"]))
        if not snaps:
            continue
        early = [s for s in snaps if start and s["date"] <= start]
        before = early[-1] if early else snaps[0]
        latest = snaps[-1]
        b, a = _values(plat, before), _values(plat, latest)
        rows = []
        for k, label in METRICS[plat] + ([ENGAGEMENT] if plat in SOCIAL else []):
            if k not in b and k not in a:
                continue
            x, y = b.get(k), a.get(k)
            change = round(y - x, 2) if x is not None and y is not None else None
            pct = round(change / x * 100, 1) if change is not None and x else None
            rows.append({"key": k, "label": label, "before": x, "now": y, "change": change, "pct": pct,
                         "points": k == ENGAGEMENT[0]})
        out[plat] = {"before": {"id": before["id"], "date": before["date"]},
                     "now": {"id": latest["id"], "date": latest["date"]},
                     "true_baseline": bool(early), "same": before is latest, "rows": rows}
    return out


def _fmt(n: float | None, points: bool = False) -> str:
    if n is None:
        return ""
    if points:
        return f"{n:,.2f}".rstrip("0").rstrip(".") + "%"
    return f"{n:,.1f}".rstrip("0").rstrip(".") if n != int(n) else f"{int(n):,}"


def _long_day(day: str) -> str:
    d = date.fromisoformat(day)
    return d.strftime("%B ") + str(d.day) + d.strftime(", %Y")


def testimony(p: dict, c: dict | None, cmp: dict) -> str:
    """Plain sentences for a testimonial or a pitch, from the comparison."""
    head = p["name"]
    if c:
        head += (" ran a Highlightz clipping campaign, “" + c["title"] + "”, from "
                 + _long_day(_day(c["start_at"])) + " to " + _long_day(_day(c["end_at"])) + ".")
    else:
        head += "'s growth, as recorded in the Highlightz growth hub."
    lines = [head]
    for plat, x in cmp.items():
        if x["same"]:
            continue
        parts = []
        for r in x["rows"]:
            if r["change"] is None:
                continue
            what = r["label"].split(",")[0].lower() if not r["points"] else "engagement rate"
            moved = _fmt(r["before"], r["points"]) + " to " + _fmt(r["now"], r["points"])
            if r["points"]:
                moved += " (" + ("+" if r["change"] >= 0 else "") + _fmt(r["change"]).rstrip("%") + " points)"
            elif r["pct"] is not None:
                moved += " (" + ("+" if r["pct"] >= 0 else "") + f"{r['pct']:,.1f}".rstrip("0").rstrip(".") + "%)"
            parts.append(what + " " + moved)
        if parts:
            late = "" if x["true_baseline"] or not c else " (the first numbers were read after it started)"
            lines.append(LABELS[plat] + ", " + _long_day(x["before"]["date"]) + " to " + _long_day(x["now"]["date"])
                         + late + ": " + "; ".join(parts) + ".")
    if len(lines) == 1:
        lines.append("Add numbers from two different dates to see the change.")
    return "\n".join(lines)


# ── the page ─────────────────────────────────────────────────────────────────

def _linked_campaign(p: dict, named: list[dict]) -> dict | None:
    by_id = {c["id"]: c for c in _campaign_rows()}
    if p.get("campaign_id") and p["campaign_id"] in by_id:
        return by_id[p["campaign_id"]]
    return named[0] if named else None


def view(sid: str) -> dict:
    """One streamer, as the hub shows them."""
    _load()
    named = _named_in()
    p = _rows.get(sid) or (_blank(sid, named[sid]) if sid in named else None)
    if p is None:
        raise GrowthError("There is no such streamer.")
    mine = named.get(sid, [])
    c = _linked_campaign(p, mine)
    cmp = compare(p, c)
    snaps = sorted(p.get("snapshots") or [], key=lambda s: (s["date"], s["at"]))
    return {
        "id": sid, "name": p["name"], "stream_platform": p["stream_platform"],
        "stream_url": ("https://www.twitch.tv/" if p["stream_platform"] == "twitch" else "https://kick.com/") + p["name"],
        "accounts": p.get("accounts") or {}, "notes": p.get("notes") or "",
        "campaign_id": p.get("campaign_id") or "",
        "campaign": _campaign_brief(c) if c else None,
        "campaigns": [_campaign_brief(x) for x in mine],
        "snapshots": [{**s, "phase": phase(s["date"], c), "engagement": engagement(s["m"]) if s["platform"] in SOCIAL else None}
                      for s in snaps],
        "compare": cmp,
        "testimony": testimony(p, c, cmp),
        "stored": sid in _rows, "updated_at": p.get("updated_at") or 0,
    }


def listing() -> dict:
    """Everyone in the hub (stored, or named by a campaign), most recently
    updated first, then by name; and what the page needs to draw the forms."""
    _load()
    ids = set(_rows) | set(_named_in())
    rows = [view(i) for i in ids]
    rows.sort(key=lambda r: (-(r["updated_at"] or 0), r["name"].lower()))
    return {"streamers": rows, "labels": LABELS, "social": list(SOCIAL), "stream": list(STREAM),
            "metrics": {k: [list(x) for x in v] for k, v in METRICS.items()}, "engagement": list(ENGAGEMENT),
            "campaigns": [_campaign_brief(c) for c in sorted(_campaign_rows(), key=lambda c: -float(c["start_at"]))]}


def csv_text(sid: str) -> str:
    """Every set of numbers for one streamer, one row each: for a spreadsheet."""
    v = view(sid)
    buf = io.StringIO()
    w = csv.writer(buf)
    keys = []
    for plat in list(SOCIAL) + list(STREAM):
        for k, label in METRICS[plat]:
            if k not in keys:
                keys.append(k)
    w.writerow(["streamer", "platform", "measured on", "campaign phase"] + keys + ["engagement rate %", "note"])
    for s in v["snapshots"]:
        w.writerow([v["name"], LABELS[s["platform"]], s["date"], s["phase"]]
                   + [_cell(s["m"].get(k)) for k in keys]
                   + [_cell(s["engagement"]), _csv_safe(s.get("note") or "")])
    return buf.getvalue()


def _cell(n) -> str:
    if n is None:
        return ""
    return str(int(n)) if float(n) == int(n) else str(n)


def _csv_safe(t: str) -> str:
    """A note opened in a spreadsheet is never a formula."""
    return "'" + t if t[:1] in ("=", "+", "-", "@") else t
