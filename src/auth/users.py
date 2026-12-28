"""
Lightweight user management — stored as JSON, no database required.
Passwords hashed with PBKDF2-SHA256 + per-user salt.
Twitch OAuth users have no password — identified by twitch_id.
Their Twitch access/refresh tokens are encrypted at rest.
"""

import base64
import copy
import hashlib
import hmac
import json
import logging
import os
import pickle
import secrets

# The trial length lives with the plans, so the signup path and the landing
# page cannot disagree about how many days a new user gets.
import shutil
import tempfile
import time
from pathlib import Path

from config.settings import settings
from src.auth._jsonstore import atomic_write_json

_USERS_FILE = Path(settings.local_storage_path) / "users.json"


# ── Token encryption ───────────────────────────────────────────────────────
# Twitch OAuth tokens are encrypted at rest with a key derived from either
# TOKEN_ENCRYPTION_KEY (dedicated, preferred) or the session secret (legacy).
# If `cryptography` is unavailable, falls back to storing the raw value
# (the users file is already chmod 0600).
def _fernet():
    try:
        from cryptography.fernet import Fernet
    except Exception:
        _ulog.warning("cryptography_unavailable: tokens stored unencrypted — pip install cryptography")
        return None
    if not settings.token_encryption_key:
        _ulog.warning(
            "TOKEN_ENCRYPTION_KEY_not_set: falling back to session secret for token encryption"
        )
    secret = settings.token_encryption_key or settings.dashboard_secret_key
    key = base64.urlsafe_b64encode(hashlib.sha256(secret.encode()).digest())
    return Fernet(key)


def _encrypt(value: str) -> str:
    if not value:
        return ""
    f = _fernet()
    if f is None:
        return value
    return f.encrypt(value.encode()).decode()


def _decrypt(value: str) -> str:
    if not value:
        return ""
    f = _fernet()
    if f is None:
        return value
    try:
        return f.decrypt(value.encode()).decode()
    except Exception as exc:
        _ulog.warning("token_decrypt_failed (possible key rotation): %s", exc)
        return ""


def _hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    if salt is None:
        salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000)
    return dk.hex(), salt


_ulog = logging.getLogger(__name__)

_BACKUP_FILE = Path(settings.local_storage_path) / "users.json.bak"

# ── Reading the file once, not on every lookup (audit, 2026-10-20) ────────────
# Every lookup used to re-read and re-parse the whole file. get_by_id runs in
# the auth middleware on every request and several times inside most handlers,
# on the event loop that also scores live channels: ~10 ms a lookup at 1,000
# users, ~37 ms at 3,000. Now the parsed users are kept with the exact bytes
# they came from. A lookup reads the file (cheap: it is in the page cache),
# compares bytes, and parses only when they changed — by _save, a maintenance
# script or another process. Bytes, not mtimes: a timestamp only moves every
# few ms, and a same-size rewrite inside that tick would read as unchanged.
#
# NOTHING CACHED IS HANDED OUT. _load returns a fresh copy (unpickled — about
# 2.5x faster than parsing the JSON) and get_by_id a deep copy of one record,
# so callers mutate what they get exactly as before. A snapshot is never
# changed once built; a new file means a new snapshot, swapped in whole.
_snap: dict | None = None
_snap_count = 0          # numbers each snapshot, for version()


def _snapshot() -> dict | None:
    """The parsed users for the file as it is now; None when the file is
    missing or unusable, and the slow path (backup fallback, logging) decides."""
    global _snap, _snap_count
    path = _USERS_FILE
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    s = _snap
    if s is not None and s["path"] == path and s["raw"] == raw:
        return s
    try:
        data = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(data, list):
        return None
    index: dict[str, dict] = {}
    for u in data:
        if isinstance(u, dict) and "id" in u and u["id"] not in index:
            index[u["id"]] = u
    _snap_count += 1
    s = {"path": path, "raw": raw, "index": index,
         "admins": frozenset(uid for uid, u in index.items() if u.get("is_admin")),
         "blob": pickle.dumps(data, protocol=pickle.HIGHEST_PROTOCOL), "n": _snap_count}
    _snap = s
    return s


def version() -> int:
    """A number that changes whenever the users file does (0 while it is
    unusable). For results worked out from user records and kept until they
    change: the campaign leaderboards."""
    s = _snapshot()
    return s["n"] if s is not None else 0


def display_names(user_ids) -> dict[str, str]:
    """{user id: the name they are shown by} for the accounts that exist, in
    one read of the file: Twitch login, else Kick name, else username. An id
    missing from the result is an account that is gone. Names only, so nothing
    cached is handed out."""
    s = _snapshot()
    index = s["index"] if s is not None else {u.get("id"): u for u in _load()}
    out = {}
    for uid in user_ids:
        u = index.get(uid)
        if u is not None:
            out[uid] = u.get("twitch_login") or u.get("kick_slug") or u.get("username") or "a clipper"
    return out


def admin_ids() -> frozenset:
    """The ids of every admin account, in one read of the file. For counts
    that leave admins out: who joined a campaign (an admin joining to try it
    is not a clipper taking part)."""
    s = _snapshot()
    if s is not None:
        return s["admins"]
    return frozenset(u.get("id") for u in _load() if u.get("is_admin"))


def _load() -> list[dict]:
    s = _snapshot()
    if s is not None:
        return pickle.loads(s["blob"])
    return _load_uncached()


def _load_uncached() -> list[dict]:
    for path in (_USERS_FILE, _BACKUP_FILE):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                if path == _BACKUP_FILE:
                    _ulog.warning("users_loaded_from_backup path=%s", path)
                return data
        except FileNotFoundError:
            continue
        except json.JSONDecodeError as exc:
            _ulog.error("users_json_corrupt path=%s error=%s", path, exc)
            continue
    return []


def _save(users: list[dict]) -> None:
    """Atomic, 0600, previous owner preserved — see src/auth/_jsonstore.py for
    why that last part matters (a root-run admin script once made this file
    unreadable to the service and took the whole site down)."""
    atomic_write_json(_USERS_FILE, users, backup_path=_BACKUP_FILE)
    _ulog.debug("users_saved count=%d", len(users))


# The two kick_* entries are deliberate even though nothing writes them any
# more: records created before the Kick OAuth flow was removed still carry the
# encrypted values until the purge script has run, and _public() is what keeps
# them out of every API response in the meantime. Drop them from this tuple only
# once no user record contains either field.
_SECRET_FIELDS = ("password_hash", "salt", "pw_lookup", "pw_lookup_kid",
                  "tw_access", "tw_refresh", "kick_access", "kick_refresh")


def _public(user: dict) -> dict:
    return {k: v for k, v in user.items() if k not in _SECRET_FIELDS}


def get_all() -> list[dict]:
    return [_public(u) for u in _load()]


def get_by_id(user_id: str) -> dict | None:
    s = _snapshot()
    if s is None:
        return next((u for u in _load() if u["id"] == user_id), None)
    u = s["index"].get(user_id)
    return copy.deepcopy(u) if u is not None else None


def get_by_username(username: str) -> dict | None:
    return next((u for u in _load() if u["username"].lower() == username.lower()), None)


def get_by_twitch_id(twitch_id: str) -> dict | None:
    return next((u for u in _load() if u.get("twitch_id") == twitch_id), None)


def verify(user: dict, password: str) -> bool:
    if not user.get("password_hash") or not user.get("salt"):
        return False
    dk, _ = _hash_password(password, user["salt"])
    return secrets.compare_digest(dk, user["password_hash"])


# ── Which account is this password? ──────────────────────────────────────────
# POST /login takes a password and nothing else (the reviewers' instructions
# name that form, so it stays that way), so the server has to work out which
# password account a password belongs to. It used to run the slow hash
# (PBKDF2, ~0.12 s) against every password account in turn, on the event loop:
# ten wrong guesses froze the whole site, clip detection included, for over
# five seconds (audit, 2026-10-20).
#
# So each password account also carries `pw_lookup`, an HMAC of its password
# under a key derived from the server secret. A guess is fingerprinted once
# (microseconds) and compared with those, and the slow hash runs only for the
# one account whose fingerprint matches — a wrong guess costs no slow hash at
# all. The fingerprint is useless without the server secret, which is in .env,
# not in users.json or the backups. The slow hash still decides every sign-in.
#
# `pw_lookup_kid` names the key a fingerprint was made with. An account made
# before fingerprints existed, or fingerprinted under a key since rotated, has
# no current one: it is checked the slow way, and fingerprinted the next time
# it signs in (api._password_account).

def _lookup_key() -> bytes:
    secret = settings.token_encryption_key or settings.dashboard_secret_key
    return hmac.new(secret.encode(), b"highlightz password lookup v1", hashlib.sha256).digest()


def password_lookup(password: str) -> tuple[str, str]:
    """(fingerprint, key id) for a password."""
    key = _lookup_key()
    return (hmac.new(key, password.encode(), hashlib.sha256).hexdigest(),
            hashlib.sha256(key).hexdigest()[:12])


def password_candidates(password: str) -> tuple[dict | None, list[dict]]:
    """(the account whose fingerprint matches, the accounts with no current
    fingerprint). Cheap — no slow hash. The first is the only account this
    password can be; the second is everything that must still be checked the
    slow way, and is empty once every password account has signed in since
    fingerprints existed."""
    tag, kid = password_lookup(password)
    unchecked = []
    for u in _load():
        if not u.get("password_hash"):
            continue
        if u.get("pw_lookup_kid") == kid and u.get("pw_lookup"):
            if hmac.compare_digest(u["pw_lookup"], tag):
                return u, []
            continue                    # fingerprinted, and not with this password
        unchecked.append(u)
    return None, unchecked


def remember_password_lookup(user_id: str, password: str) -> None:
    """Fingerprint an account that just proved this password is its own."""
    tag, kid = password_lookup(password)
    users = _load()
    for u in users:
        if u["id"] == user_id and u.get("password_hash"):
            if u.get("pw_lookup") == tag and u.get("pw_lookup_kid") == kid:
                return
            u["pw_lookup"], u["pw_lookup_kid"] = tag, kid
            _save(users)
            return


def password_in_use(password: str) -> bool:
    """Is this password already some password account's? Sign-in is
    password-only (POST /login matches the first account it verifies
    against), so two accounts sharing one would log the second person in as
    the first. Checked when an admin creates a password account."""
    matched, unchecked = password_candidates(password)
    if matched is not None:
        return verify(matched, password)
    return any(verify(u, password) for u in unchecked)


def create(username: str, password: str, is_admin: bool = False) -> dict:
    users = _load()
    if any(u["username"].lower() == username.lower() for u in users):
        raise ValueError(f"Username '{username}' already exists")
    dk, salt = _hash_password(password)
    tag, kid = password_lookup(password)
    user: dict = {
        "id":                   secrets.token_urlsafe(16),
        "username":             username,
        "password_hash":        dk,
        "salt":                 salt,
        "pw_lookup":            tag,
        "pw_lookup_kid":        kid,
        "is_admin":             is_admin,
        "avatar_url":           "",
        "stripe_customer_id":   None,
        "subscription_status":  "active" if is_admin else "none",
        "created_at":           time.time(),
    }
    users.append(user)
    _save(users)
    return user


def upsert_twitch_user(
    twitch_id: str,
    login: str,
    username: str,
    avatar_url: str = "",
    access_token: str = "",
    refresh_token: str = "",
    expires_in: int = 0,
    is_admin: bool = False,
) -> dict:
    """Find or create a user by Twitch ID, storing encrypted OAuth tokens.

    Returns the public user dict (no secrets)."""
    users = _load()
    expires_at = time.time() + max(int(expires_in) - 60, 0)  # refresh 60s early
    enc_access  = _encrypt(access_token)
    enc_refresh = _encrypt(refresh_token)

    now      = time.time()
    existing = next((u for u in users if u.get("twitch_id") == twitch_id), None)
    if existing:
        existing["username"]    = username
        existing["twitch_login"] = login
        existing["avatar_url"]  = avatar_url
        # Only elevate to admin — never downgrade. This prevents ADMIN_TWITCH_ID
        # being unset (or wrong) from silently stripping admin on every Twitch login.
        if is_admin:
            existing["is_admin"] = True
        if access_token:
            existing["tw_access"]     = enc_access
            existing["tw_refresh"]    = enc_refresh
            existing["tw_expires_at"] = expires_at
        if is_admin:
            existing["subscription_status"] = "active"
        # No access is ever granted on login — subscriptions come from Stripe
        # Checkout, and free trials only from an explicit admin grant.
        _save(users)
        return _public(existing)

    # Brand-new account. NO ACCESS IS GRANTED HERE ANY MORE.
    #
    # The 7 free days still exist, but they are Stripe's now, not ours: the user
    # goes through Checkout, enters a card, and Stripe bills nothing until day
    # 7. This branch used to hand out `trialing` + a trial_ends_at with no card
    # on file, so a trial ending meant asking someone to come back and pay.
    #
    # `none`, deliberately, NOT `expired`. get_plan sends both to `locked`, so
    # access is identical — but the paywall reads this string to choose its
    # copy, and `expired` selects "Your free trial has ended", which is a lie
    # told to somebody who has not started one. `none` falls through to the
    # welcome variant.
    #
    # The trial ledger is no longer written here. A signup is not a trial any
    # more; the free week is claimed at checkout and burned in the webhook when
    # a trialing subscription actually appears. Signing up and never entering a
    # card must not spend somebody's one free week.
    user: dict = {
        "id":                   secrets.token_urlsafe(16),
        "username":             username,
        "password_hash":        None,
        "salt":                 None,
        "is_admin":             is_admin,
        "twitch_id":            twitch_id,
        "twitch_login":         login,
        "avatar_url":           avatar_url,
        "tw_access":            enc_access,
        "tw_refresh":           enc_refresh,
        "tw_expires_at":        expires_at,
        "stripe_customer_id":   None,
        "subscription_status":  "active" if is_admin else "none",
        "trial_ends_at":        0,
        # Explicitly NOT grandfathered: this account never had the free tier, so
        # with no subscription it locks rather than falling back to free.
        "grandfathered":        False,
        # Explicitly NOT pre-cutover: this account signed up under card-required
        # terms and is subject to them. See mark_pre_card_cutover_accounts.
        "pre_card_cutover":     False,
        "created_at":           now,
    }
    users.append(user)
    _save(users)
    return _public(user)


def mark_pre_card_cutover_accounts() -> int:
    """Mark every account that predates card-required signup.

    Signing up used to grant 7 free days with no card. It now sends you to
    Stripe Checkout to put a card on file. The instruction for everyone already
    here is that nothing changes, and this flag is what makes that true — it is
    read wherever the new terms would otherwise reach backwards:

      * _checkout_trial_days gives them 0, so a subscription they start bills
        immediately, exactly as it does today. Not a punishment: they already
        had their free access, and handing them a second free week would be a
        change to their terms too.
      * Their in-flight app-managed trials are untouched. This function does not
        look at subscription_status and does not clear trial_ends_at, so a user
        three days into a no-card trial keeps all seven and needs no card.

    Runs once at boot and is idempotent: an account already carrying the flag is
    skipped, and new accounts are created with it explicitly False, so a second
    run can never grandfather somebody who signed up after the cutover.

    Deliberately NOT a date comparison, for the same reason grandfather_existing_
    accounts is not one: created_at cannot separate a pre-cutover account from a
    post-cutover one once the boundary moment has passed and the process has
    restarted. Only a mark written once, at the boundary, can.
    """
    users = _load()
    marked = 0
    for u in users:
        if "pre_card_cutover" not in u:
            u["pre_card_cutover"] = True
            marked += 1
    if marked:
        _save(users)
        _ulog.info("marked %d accounts as predating card-required signup", marked)
    return marked


def grandfather_existing_accounts() -> int:
    """Mark every account that predates the self-serve trial as grandfathered.

    The free tier was replaced by a 7-day trial. Without this, `get_plan` would
    drop every non-paying account that already existed onto the locked plan the
    moment this deploys — including people mid-session and, worse, subscribers
    who had merely lapsed, who up to now kept using the product on free.

    Runs once at boot and is idempotent: an account that already carries the
    flag is skipped, and new accounts are created with it explicitly False, so
    a second run can never hand a new user the legacy free tier.

    Deliberately NOT a date comparison. A lapsed NEW subscriber and a legacy
    free user can sit on the identical subscription_status, and created_at
    cannot separate them once the cutover moment has passed — only an explicit
    mark, written once, can.
    """
    users = _load()
    marked = 0
    for u in users:
        if "grandfathered" not in u:
            u["grandfathered"] = True
            marked += 1
    if marked:
        _save(users)
        _ulog.info("grandfathered %d existing accounts onto the legacy free tier", marked)
    return marked


def _store_refreshed_tokens(user_id: str, access_token: str, refresh_token: str, expires_in: int) -> None:
    users = _load()
    for u in users:
        if u["id"] == user_id:
            u["tw_access"]     = _encrypt(access_token)
            u["tw_refresh"]    = _encrypt(refresh_token)
            u["tw_expires_at"] = time.time() + max(int(expires_in) - 60, 0)
            break
    _save(users)


class TwitchTokenTransientError(RuntimeError):
    """The refresh could not be completed, but nothing says the token is bad.

    Separated from "returns None" because the two mean opposite things to the
    caller and only one of them is the user's problem. None means Twitch told
    us the refresh token is dead and the user genuinely has to sign in again,
    which stops their streams. This means we could not reach Twitch, or Twitch
    had a bad minute — the token may well be fine, and the right response is to
    let the next moment try again rather than to stop every stream the user has
    and tell them to re-login.
    """


async def get_valid_twitch_token(user_id: str) -> str | None:
    """Return a currently-valid Twitch access token for the user, refreshing it
    via the stored refresh token if it has expired.

    Returns None when the user has no linked Twitch account, or when Twitch
    says the refresh token itself is no longer good — both mean re-login.
    Raises TwitchTokenTransientError when the refresh merely failed to happen.
    """
    user = get_by_id(user_id)
    if not user or not user.get("tw_access"):
        return None

    if time.time() < user.get("tw_expires_at", 0):
        return _decrypt(user["tw_access"])

    refresh = _decrypt(user.get("tw_refresh", ""))
    if not refresh:
        _ulog.warning("twitch_refresh_missing user_id=%s "
                      "detail=token_expired_and_no_refresh_token_stored", user_id)
        return None
    from src.auth import twitch_oauth
    try:
        tokens = await twitch_oauth.refresh_access_token(refresh)
    except Exception as exc:
        # WAS `except Exception: return None`, WITH NO LOG. That is how six
        # stream stoppages reached production with no recorded cause: every
        # failure — a revoked token, a DNS blip, a 500 from Twitch — produced
        # the identical silent None, and the caller turned all of them into
        # "your Twitch connection has expired, monitoring stopped".
        status = getattr(exc, "status", None)
        # 400/401 is Twitch answering, and the answer is that this refresh
        # token is finished — revoked, already rotated, or the app was
        # disconnected. That one really is a re-login.
        if status in (400, 401):
            _ulog.warning("twitch_refresh_rejected user_id=%s status=%s error=%s "
                          "detail=refresh_token_no_longer_valid_user_must_reauthorise",
                          user_id, status, str(exc)[:200])
            return None
        _ulog.warning("twitch_refresh_failed_transient user_id=%s status=%s "
                      "error_type=%s error=%s "
                      "detail=could_not_reach_twitch_token_may_still_be_fine",
                      user_id, status, type(exc).__name__, str(exc)[:200])
        raise TwitchTokenTransientError(
            f"Twitch token refresh failed for {user_id}: {type(exc).__name__}") from exc
    access = tokens.get("access_token", "")
    new_refresh = tokens.get("refresh_token", refresh)
    _store_refreshed_tokens(user_id, access, new_refresh, tokens.get("expires_in", 0))
    if not access:
        _ulog.warning("twitch_refresh_empty user_id=%s "
                      "detail=twitch_returned_200_with_no_access_token", user_id)
    return access or None


def set_miss_notice_dismissed(user_id: str, when: float) -> None:
    """Remember that the user closed the queue-full notice.

    Persisted rather than kept in the tab, so dismissing it once dismisses it
    everywhere and it does not reappear on the next page load — which is what
    made the notice feel broken.
    """
    users = _load()
    for u in users:
        if u["id"] == user_id:
            u["miss_notice_dismissed_at"] = when
            _save(users)
            return


# The two places a refusal is shown, and they are tracked SEPARATELY on
# purpose. An operator closing the banner on their own dashboard — where it
# appears because they monitor that channel themselves — must not also strike
# it off the control room's list, and acknowledging it in the control room must
# not silence the account-level warning. Same mechanism, two independent keys.
_REFUSAL_SCOPES = {"user": "refusals_dismissed", "admin": "refusals_acked"}


def set_refusal_dismissed(user_id: str, channel: str, when: float,
                          scope: str = "user") -> None:
    """Remember that this person closed the notice about one refusing channel.

    Per channel, not one flag for the whole notice: dismissing "kaicenat has
    clipping restricted" must not also hide a different channel breaking
    tomorrow.

    Stored as a timestamp rather than a boolean, so the notice can come back
    when there is something new to say — the reader compares it against the
    channel's last refusal. Same shape, and the same reason, as
    `miss_notice_dismissed_at`.
    """
    key = _REFUSAL_SCOPES.get(scope)
    if not channel or not key:
        return
    users = _load()
    for u in users:
        if u["id"] == user_id:
            d = dict(u.get(key) or {})
            d[channel.lower()] = when
            # Bounded: a channel dismissed long ago is deleted from the tally
            # the moment it clips again, so its entry here would otherwise sit
            # forever. Keep the most recent handful — anything older cannot
            # still be suppressing a live row.
            if len(d) > 50:
                d = dict(sorted(d.items(), key=lambda kv: kv[1])[-50:])
            u[key] = d
            _save(users)
            return


# ── Autopilot (src/autopilot) ─────────────────────────────────────────────────

def autopilot_for(user_id: str) -> dict:
    """This account's Autopilot settings, normalised. Empty/absent = off."""
    from src.autopilot import normalize
    u = get_by_id(user_id) or {}
    return normalize(u.get("autopilot") or {})


def set_autopilot(user_id: str, cfg: dict) -> dict:
    from src.autopilot import normalize
    clean = normalize(cfg)
    users = _load()
    for u in users:
        if u["id"] == user_id:
            u["autopilot"] = clean
            _save(users)
            break
    return clean


# ── Preferences (Settings tab, 2026-09-16) ───────────────────────────────────
# Small, explicit, defaulted: every key has a value even for an account that
# never opened Settings, so callers read prefs_for(uid)["x"] without guards.
PRESET_NAMES = ("default", "small", "fps", "moba", "chess", "casino", "irl", "variety", "sports")
PREF_DEFAULTS = {
    "default_preset": "default",   # preset the add-channel box starts on
    "auto_editor":    True,        # approved clips copy into the Clip Editor
    "notify_clips":   False,       # browser notification when a clip lands
    "reduce_motion":  False,       # skip the sweep and the wake animation
    "language":       "en",        # captions and hook titles; see src/language.py
    # THE SCHEDULER'S OWN SWITCH (owner, 2026-12-28: "Make it so that you only
    # get clips in the scheduler if you turn it on in the scheduler otherwise
    # dont put them there"). OFF: nothing reaches the Scheduler by itself;
    # Autopilot edits a clip and leaves it in the Clip Library, and an export
    # waits for its Add to Scheduler button. ON: Autopilot queues each edit
    # as it always did, and the Editor adds an export when it is saved.
    # Flipped on the Scheduler screen and nowhere else.
    "scheduler_auto": False,
    # ── onboarding (asked once, after Twitch is attached) ────────────────
    # What they are here for. Sets the Autopilot mode. Both modes post one
    # clip per video since 2026-09-23, so it does not change the cut today
    # (src/autopilot/plan.py, limits_for).
    "use_case":       "",          # "" until asked; then clipper | streamer
    # What they want out of it. Asked for the owner's knowledge and NOTHING
    # else — nothing in the product branches on this, and it is reported
    # only in aggregate by scripts/growth_report.py. Kept as a fixed
    # vocabulary rather than free text so it can be counted.
    "goals":          [],
    "onboarded_at":   0.0,         # 0 means the questions have not been asked
}

# Why they are here. Deliberately two, because it is the only onboarding
# answer that changes behaviour and a third would be a third code path.
USE_CASES = ("clipper", "streamer")

# What they want out of it (owner, 2026-09-21: "just for my own knowledge").
GOALS = (
    "more_clips",     # more clips, more often
    "automation",     # clips arrive, get edited and posted with no work
    "better_edits",   # clips that look professionally edited
    "save_time",      # spend less time editing
    "grow_channel",   # grow my own channel
    "earn_money",     # make money posting clips
)


def normalize_prefs(raw: dict | None) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    out = dict(PREF_DEFAULTS)
    dp = str(raw.get("default_preset", out["default_preset"]) or "").lower()
    out["default_preset"] = dp if dp in PRESET_NAMES else "default"
    for k in ("auto_editor", "notify_clips", "reduce_motion", "scheduler_auto"):
        if k in raw:
            out[k] = bool(raw[k])
    from src import language
    out["language"] = language.normalize(raw.get("language"))
    uc = str(raw.get("use_case", "") or "").lower()
    out["use_case"] = uc if uc in USE_CASES else ""
    # Order-preserving and de-duplicated, so a count of these is a count of
    # people rather than a count of clicks.
    goals, seen = [], set()
    for g in (raw.get("goals") or []) if isinstance(raw.get("goals"), list) else []:
        g = str(g or "").lower()
        if g in GOALS and g not in seen:
            seen.add(g)
            goals.append(g)
    out["goals"] = goals
    try:
        out["onboarded_at"] = max(0.0, float(raw.get("onboarded_at", 0) or 0))
    except (TypeError, ValueError):
        out["onboarded_at"] = 0.0
    return out


def prefs_for(user_id: str) -> dict:
    u = get_by_id(user_id) or {}
    return normalize_prefs(u.get("prefs"))


def set_prefs(user_id: str, patch: dict) -> dict:
    """Merge a partial update into the stored prefs. Unknown keys are dropped
    by normalize_prefs; the result is the full, normalised prefs."""
    users = _load()
    clean = None
    for u in users:
        if u["id"] == user_id:
            merged = dict(u.get("prefs") or {})
            merged.update(patch if isinstance(patch, dict) else {})
            clean = normalize_prefs(merged)
            u["prefs"] = clean
            _save(users)
            break
    return clean if clean is not None else normalize_prefs(patch)


def told_scheduler_switch_once(user_id: str) -> bool:
    """True the first time it is asked for this account, False ever after.
    Autopilot uses it to say ONCE, in the bell, that its edits no longer go
    into the Scheduler by themselves (runner._tell_not_queued)."""
    users = _load()
    for u in users:
        if u["id"] == user_id:
            if u.get("scheduler_switch_told_at"):
                return False
            u["scheduler_switch_told_at"] = time.time()
            _save(users)
            return True
    return False


def refusal_dismissed_at(user: dict, channel: str, scope: str = "user") -> float:
    """When this person last closed the notice for `channel`, or 0."""
    key = _REFUSAL_SCOPES.get(scope)
    if not user or not channel or not key:
        return 0.0
    try:
        return float((user.get(key) or {}).get(channel.lower()) or 0)
    except (TypeError, ValueError):
        return 0.0


def mark_announcement_seen(user_id: str, aid: str) -> None:
    """The user dismissed an announcement. On the user record, so it stays
    dismissed on every device and after every reload. Bounded: announcements
    expire within MAX_DAYS, so an id older than the newest fifty can no longer
    be suppressing anything that is still showing."""
    if not aid:
        return
    users = _load()
    for u in users:
        if u["id"] == user_id:
            seen = [x for x in (u.get("announcements_seen") or []) if x != aid]
            seen.append(aid)
            u["announcements_seen"] = seen[-50:]
            _save(users)
            return


def set_ref_once(user_id: str, ref: str) -> bool:
    """Attribute a user to a referrer, FIRST TOUCH ONLY.

    Never overwrites. Someone who arrives through Tommy's link, returns a week
    later through Ian's and subscribes still counts as Tommy's — otherwise the
    person who posted most recently harvests everyone else's work and the
    weekly table stops telling you which lane actually produces users.
    """
    users = _load()
    for u in users:
        if u["id"] == user_id:
            if u.get("ref"):
                return False
            u["ref"] = ref
            u["ref_at"] = time.time()
            _save(users)
            return True
    return False


# ── Where they found us (owner, 2026-10-26) ─────────────────────────────────
# "When new users sign up with a free account lets make them take a quick like
# 1 or 2 question quiz asking them where they found us before they can
# continue in the process." Asked once, of accounts created after it shipped,
# in front of everything on their first visit. NOTHING in the product branches
# on the answer: like `goals`, it exists to be counted (the admin Onboarding
# tab, scripts/growth_report.py). A fixed vocabulary so it can be counted,
# plus an optional line in their own words ("which subreddit?").
FOUND_VIA = (
    "tiktok", "youtube", "instagram", "twitter", "reddit", "discord",
    "twitch", "google", "ai", "friend", "other",
)
# "Somewhere else" says nothing without the where, so it alone needs the line.
FOUND_VIA_NEEDS_DETAIL = ("other",)
FOUND_VIA_DETAIL_MAX = 120


def ask_found_via(user_id: str) -> bool:
    """Mark a brand-new account as due the question. Called from the sign-up
    branch of each OAuth callback, the one moment an account is known to be
    new, so nobody who signed up before this shipped is ever asked. Returns
    True when the mark was made."""
    users = _load()
    for u in users:
        if u["id"] == user_id:
            if u.get("found_via_asked_at"):
                return False
            u["found_via_asked_at"] = time.time()
            _save(users)
            return True
    return False


def found_via_due(user: dict | None) -> bool:
    """Asked at sign-up and not answered yet: what puts the quiz on screen."""
    return bool(user and user.get("found_via_asked_at") and not user.get("found_via"))


def found_via_of(user: dict | None) -> dict | None:
    """The stored answer as {source, detail, at}, or None."""
    if not user or not user.get("found_via"):
        return None
    return {"source": user["found_via"], "detail": user.get("found_via_detail") or "",
            "at": float(user.get("found_via_at") or 0)}


def clean_found_via_detail(text) -> str:
    """One line of their own words: whitespace collapsed, control characters
    dropped, capped. Only admins ever see it, through the admin page's esc()."""
    s = " ".join(str(text or "").split())
    s = "".join(ch for ch in s if ch.isprintable())
    return s[:FOUND_VIA_DETAIL_MAX].strip()


def set_found_via(user_id: str, source, detail="") -> dict | None:
    """Store where this account found us. FIRST ANSWER ONLY, like the
    referral: a second tab or a replayed request cannot change what was said.

    Returns the stored answer (the earlier one when there already was one), or
    None for an unknown account. Raises ValueError for an answer outside the
    vocabulary, or for "other" with nothing saying where.
    """
    source = str(source or "").strip().lower()
    if source not in FOUND_VIA:
        raise ValueError("Pick one of the answers.")
    detail = clean_found_via_detail(detail)
    if source in FOUND_VIA_NEEDS_DETAIL and len(detail) < 2:
        raise ValueError("Tell us where you found us.")
    users = _load()
    for u in users:
        if u["id"] == user_id:
            if not u.get("found_via"):
                now = time.time()
                u["found_via"] = source
                u["found_via_detail"] = detail
                u["found_via_at"] = now
                # An answer implies the question, so `asked` can never be
                # smaller than `answered` in the admin numbers.
                u["found_via_asked_at"] = u.get("found_via_asked_at") or now
                _save(users)
            return found_via_of(u)
    return None


# ── Why they cancelled ───────────────────────────────────────────────────────
# Owner, 2026-11-18: "When users end their subscription make them take a
# survey". Cancelling happens on Stripe's billing page, so the site learns of
# it from the webhook (src/billing/cancel_survey.py reads the event) and marks
# the account DUE; the dashboard then puts the question in front of everything
# until it is answered. Like found_via: a fixed vocabulary so it can be
# counted, plus a line in their own words, and NOTHING in the product branches
# on the answer. Answers are kept as a list on the account (somebody can
# cancel twice) and go when the account is deleted.
CANCEL_REASONS = (
    "too_expensive", "not_using", "clips_quality", "missing_feature",
    "technical", "hard_to_use", "switched", "temporary", "other",
)
CANCEL_NEEDS_DETAIL = ("other",)
CANCEL_DETAIL_MAX = 500


def _cancel_answered(u: dict, token: str) -> bool:
    return any(a.get("token") == token for a in (u.get("cancel_surveys") or []))


def ask_cancel_survey(user_id: str, token: str, plan: str = "", ends_at: float = 0) -> bool:
    """Mark this account as due the question for ONE cancellation, named by
    `token` (the subscription and the moment it was cancelled). True when the
    mark was made; False when this same cancellation was already asked about
    or answered, so Stripe repeating an event never asks twice."""
    users = _load()
    for u in users:
        if u["id"] == user_id:
            due = u.get("cancel_survey_due") or {}
            if due.get("token") == token or _cancel_answered(u, token):
                return False
            u["cancel_survey_due"] = {"token": token, "asked_at": time.time(),
                                      "plan": str(plan or ""), "ends_at": float(ends_at or 0)}
            _save(users)
            return True
    return False


def unask_cancel_survey(user_id: str) -> bool:
    """They changed their mind before answering (the cancellation was undone
    on Stripe's page): nothing is ending, so there is nothing to ask."""
    users = _load()
    for u in users:
        if u["id"] == user_id:
            if not u.get("cancel_survey_due"):
                return False
            u.pop("cancel_survey_due", None)
            _save(users)
            return True
    return False


def cancel_survey_due(user: dict | None) -> dict | None:
    """What the dashboard needs to ask: {plan, ends_at}, or None."""
    due = (user or {}).get("cancel_survey_due")
    if not due:
        return None
    return {"plan": str(due.get("plan") or ""), "ends_at": float(due.get("ends_at") or 0)}


def clean_cancel_detail(text) -> str:
    s = " ".join(str(text or "").split())
    s = "".join(ch for ch in s if ch.isprintable())
    return s[:CANCEL_DETAIL_MAX].strip()


def set_cancel_survey(user_id: str, reason, detail="") -> dict | None:
    """Store the answer to the question that is due. Returns the stored
    answer, or None for an unknown account. Raises ValueError for an answer
    outside the vocabulary, "other" with nothing said, or nothing being due
    (a replayed request, or a second tab that was already answered)."""
    reason = str(reason or "").strip().lower()
    if reason not in CANCEL_REASONS:
        raise ValueError("Pick one of the answers.")
    detail = clean_cancel_detail(detail)
    if reason in CANCEL_NEEDS_DETAIL and len(detail) < 2:
        raise ValueError("Tell us what it was.")
    users = _load()
    for u in users:
        if u["id"] == user_id:
            due = u.get("cancel_survey_due")
            if not due:
                raise ValueError("There is nothing to answer.")
            a = {"reason": reason, "detail": detail, "at": time.time(),
                 "plan": str(due.get("plan") or ""), "token": str(due.get("token") or ""),
                 "source": "user"}
            u.setdefault("cancel_surveys", []).append(a)
            u.pop("cancel_survey_due", None)
            _save(users)
            return a
    return None


def record_cancel_feedback(user_id: str, token: str, reason: str, detail: str = "",
                           plan: str = "") -> bool:
    """An answer Stripe collected on its own cancellation page. Counts as the
    survey for that cancellation: stored once, and the question is not asked
    again for it. True when something changed."""
    if reason not in CANCEL_REASONS:
        reason = "other"
    users = _load()
    for u in users:
        if u["id"] == user_id:
            if _cancel_answered(u, token):
                return False
            due = u.get("cancel_survey_due") or {}
            u.setdefault("cancel_surveys", []).append(
                {"reason": reason, "detail": clean_cancel_detail(detail), "at": time.time(),
                 "plan": str(plan or due.get("plan") or ""), "token": token, "source": "stripe"})
            if due.get("token") == token:
                u.pop("cancel_survey_due", None)
            _save(users)
            return True
    return False


def cancel_surveys_of(user: dict | None) -> list[dict]:
    return [dict(a) for a in ((user or {}).get("cancel_surveys") or []) if isinstance(a, dict)]


def set_review_prompt_state(user_id: str, state: dict) -> None:
    """Persist when we last asked this user for a review, and whether they told
    us to stop. Lives on the user rather than in the reviews file because it
    exists even for people who never write one."""
    users = _load()
    for u in users:
        if u["id"] == user_id:
            u["review_prompt"] = state
            _save(users)
            return


def set_free_vod_used(user_id: str, at: float | None) -> None:
    """The one free VOD scan a Free account gets (owner, 2026-12-16: "build
    all of them including the free vod scan"). `at` is when it was used;
    None gives it back (a scan that failed or was cancelled before finding
    anything was not a scan anybody got)."""
    users = _load()
    for u in users:
        if u["id"] == user_id:
            if at is None:
                u.pop("free_vod_used_at", None)
            else:
                u["free_vod_used_at"] = float(at)
            _save(users)
            return


# VOD SCANS USED ON A MONTHLY ALLOWANCE (Basic: 5 in any thirty days, owner
# 2026-12-26; plans._VOD_MONTH). `vod_scans_at` on the record is when each was
# used, pruned to the window as it is written, so it never grows.
def vod_scan_times(user: dict | None, now: float | None = None) -> list[float]:
    """When this account used a VOD scan in the last thirty days, oldest first."""
    from src.billing.plans import VOD_SCAN_WINDOW_S
    now = time.time() if now is None else now
    out = []
    for t in (user or {}).get("vod_scans_at") or []:
        if isinstance(t, (int, float)) and not isinstance(t, bool) and now - VOD_SCAN_WINDOW_S < t <= now + 60:
            out.append(float(t))
    return sorted(out)


def add_vod_scan(user_id: str, at: float) -> None:
    """Count one scan against the account's monthly allowance."""
    users = _load()
    for u in users:
        if u["id"] == user_id:
            u["vod_scans_at"] = vod_scan_times(u, at) + [float(at)]
            _save(users)
            return


def remove_vod_scan(user_id: str, at: float) -> None:
    """Give one back: a scan that failed or was cancelled before finding
    anything was not a scan anybody got."""
    users = _load()
    for u in users:
        if u["id"] == user_id:
            kept = list(u.get("vod_scans_at") or [])
            for t in kept:
                if isinstance(t, (int, float)) and abs(float(t) - float(at)) < 0.001:
                    kept.remove(t)
                    break
            u["vod_scans_at"] = kept
            _save(users)
            return


# WHEN AN ACCOUNT STARTED PAYING (`paying_since`). Owner, 2026-11-18: "Give me
# a paying section that shows the different paying users from the different
# time increments". Nothing recorded it: the record held a status, not the day
# the status began, so "who started paying today" could not be answered.
#
# It is the moment a subscription becomes `active` from a state that was NOT
# already a paid one: never subscribed, cancelled, expired, a first payment
# confirming (`incomplete`), or a trial reaching its first charge (`trialing`).
# A card that was failing and went through (`past_due` -> `active`) is the SAME
# paying customer, not a new one, so the date they first paid is kept. Leaving
# `active` keeps the date too: it is only ever read for an account that is
# paying now. Accounts that were already paying when this was added get theirs
# from Stripe's own record, by the hourly check (api.reconcile_one_user).
_STILL_THE_SAME_CUSTOMER = ("active", "past_due")


def _note_paying(u: dict, status: str, now: float | None = None) -> None:
    """Call BEFORE writing `status` onto `u`."""
    if status == "active" and u.get("subscription_status") not in _STILL_THE_SAME_CUSTOMER:
        u["paying_since"] = time.time() if now is None else now


def set_paying_since(user_id: str, when: float) -> bool:
    """Record when this account started paying, ONLY IF nothing is recorded:
    what Stripe says about a subscriber who was paying before the date was
    kept. A date written at the moment it happened is never replaced by this.
    True if it was written."""
    try:
        when = float(when)
    except (TypeError, ValueError):
        return False
    if when <= 0:
        return False
    users = _load()
    for u in users:
        if u["id"] == user_id:
            if u.get("paying_since"):
                return False
            u["paying_since"] = when
            _save(users)
            return True
    return False


def update_subscription(user_id: str, customer_id: str | None, status: str,
                        trial_ends_at: float | None = None) -> None:
    """Called by Stripe webhook to sync subscription state by user ID.

    `trial_ends_at` is Stripe's own trial_end, passed only for a card-up-front
    trial. Stored so the countdown the dashboard shows is the date the card is
    actually charged rather than a second clock of our own.

    None means "leave whatever is there alone" — most callers know nothing
    about trials and must not blank an app-managed trial's end date on an
    unrelated status change. Passing 0 explicitly does clear it, which is what
    leaving a trial for a real subscription should do.
    """
    users = _load()
    for u in users:
        if u["id"] == user_id:
            if customer_id:
                u["stripe_customer_id"] = customer_id
            _note_paying(u, status)
            u["subscription_status"] = status
            if trial_ends_at is not None:
                u["trial_ends_at"] = trial_ends_at
            break
    _save(users)


def set_labeler(user_id: str, on: bool) -> bool:
    """Grant/revoke the trainer role: access to the blind clip-scoring studio
    (and nothing else — labelers are not admins). Returns True if user found."""
    users = _load()
    for u in users:
        if u["id"] == user_id:
            if bool(u.get("is_labeler")) != on:
                u["is_labeler"] = on
                _save(users)
            return True
    return False


def set_early_access(user_id: str, on: bool) -> bool:
    """Grant/revoke early access: this account gets the held-back features
    (Clip Editor, Scheduler, posting, Autopilot) while UPLOADS_ENABLED is
    still off for everybody else. For testers and platform app reviewers —
    it is NOT admin and grants no plan; posting still needs a plan that
    includes it. Returns True if the user was found."""
    users = _load()
    for u in users:
        if u["id"] == user_id:
            if bool(u.get("early_access")) != on:
                u["early_access"] = on
                _save(users)
            return True
    return False


def has_early_access(user: dict | None) -> bool:
    """Admins and early-access accounts see held-back features."""
    return bool(user and (user.get("is_admin") or user.get("early_access")))


def set_admin(user_id: str, on: bool) -> bool:
    """Grant/revoke full admin: the admin portal, user management, and the
    permanent billing bypass. Returns True if user found. The caller is
    responsible for never letting the last admin revoke themselves."""
    users = _load()
    for u in users:
        if u["id"] == user_id:
            if bool(u.get("is_admin")) != on:
                u["is_admin"] = on
                _save(users)
            return True
    return False


def add_affiliate_payout(user_id: str, amount: float, note: str = "") -> list | None:
    """Record a commission payout sent to this affiliate (the admin pays in
    PayPal, then records it here so it comes off what they are owed). Returns
    the account's payouts, or None if there is no such account."""
    users = _load()
    for u in users:
        if u["id"] == user_id:
            u.setdefault("affiliate_payouts", []).append(
                {"at": time.time(), "amount": round(float(amount), 2), "note": str(note or "")[:120]})
            _save(users)
            return list(u["affiliate_payouts"])
    return None


def set_affiliate_payout(user_id: str, email: str | None) -> bool:
    """Where an affiliate wants their commission sent (PayPal email). Private:
    shown only to them and to the admin. Validation lives in affiliates.py."""
    users = _load()
    for u in users:
        if u["id"] == user_id:
            if email:
                u["affiliate_payout_email"] = email
            else:
                u.pop("affiliate_payout_email", None)
            _save(users)
            return True
    return False


def set_affiliate_code(user_id: str, code: str | None) -> bool:
    """Give this account an affiliate code, or clear it with None.

    Validation and the uniqueness check live in src/auth/affiliates.py — this
    is only the write. Returns True if the account was found.
    """
    users = _load()
    for u in users:
        if u["id"] == user_id:
            if code:
                # When they became an affiliate, for the admin Affiliates tab.
                if not u.get("affiliate_code"):
                    u["affiliate_since"] = time.time()
                u["affiliate_code"] = code
            else:
                u.pop("affiliate_code", None)
                u.pop("affiliate_since", None)
            _save(users)
            return True
    return False


def set_email(user_id: str, email: str, source: str = "stripe") -> None:
    """Record an email for this account, and where it came from.

    Two sources, and the difference matters when you look at the list:

      stripe — the billing address on their Stripe customer, learned at
               activation. Only exists for people who have paid.
      twitch — the account email, returned by Helix when the token carries
               user:read:email. Exists from sign-in, so it covers the people
               who never paid — which is the entire reason for asking.

    STRIPE WINS ON CONFLICT. A billing address is one somebody typed to receive
    receipts about money; a Twitch account email may be years old and unread.
    When they differ, the one that has already been used successfully is the
    better contact, so an incoming twitch address never overwrites a stored
    stripe one. The reverse does overwrite: learning the billing address is
    strictly newer information.

    An empty email is ignored rather than stored. Twitch returns nothing at all
    for a token without the scope, and writing that through would blank an
    address we already had.
    """
    if not email:
        return
    email = email.strip().lower()
    users = _load()
    for u in users:
        if u["id"] == user_id:
            if source == "twitch" and u.get("email") \
                    and u.get("email_source") == "stripe":
                return
            if u.get("email") != email or u.get("email_source") != source:
                u["email"] = email
                u["email_source"] = source
                _save(users)
            return


def find_other_active_with_email(email: str, exclude_user_id: str) -> dict | None:
    """Another account with the same billing email AND a live paid
    subscription — the duplicate-signup case. Only 'active' counts: an
    app-managed trial on the other account isn't a payment, and past_due
    isn't a live sub."""
    if not email:
        return None
    email = email.strip().lower()
    for u in _load():
        if (u["id"] != exclude_user_id
                and (u.get("email") or "").strip().lower() == email
                and u.get("subscription_status") == "active"):
            return _public(u)
    return None


def mark_login(user_id: str) -> None:
    """Stamp the moment this account last completed Twitch OAuth.

    A DIFFERENT FACT FROM LAST SEEN, and the difference is the point. Last seen
    moves on every authenticated request, so it tells you whether somebody is
    still using the product. This moves only when they go through Twitch again
    and re-approve — which is what a session expiring, a sign-out, or a new
    permission being requested forces.

    That last case is why this exists now: user:read:email cannot reach anybody
    whose grant predates it, so "who has re-authorised since" is the question
    that says when their email will arrive, and nothing was recording it.

    Overwrites every time, unlike checkout_started_at. First-touch would answer
    "did they ever log in", which created_at already answers.
    """
    users = _load()
    for u in users:
        if u["id"] == user_id:
            u["last_login_at"] = time.time()
            _save(users)
            return


def mark_checkout_started(user_id: str) -> None:
    """Stamp the moment this account was sent to Stripe Checkout.

    THE MISSING SIGNAL. Without it, "signed up and never paid" and "went to the
    card form and backed out" are the same row in the database — no local state
    changes when somebody clicks through to Stripe, so the two most important
    drop-off points in the funnel are indistinguishable. That mattered less
    when signup itself granted a trial; now checkout IS the funnel.

    First touch wins. This answers "did they ever reach the card form", not
    "how many times did they open it", and overwriting on every click would
    turn the timestamp into a last-seen field that cannot answer either.
    """
    users = _load()
    for u in users:
        if u["id"] == user_id:
            if not u.get("checkout_started_at"):
                u["checkout_started_at"] = time.time()
                _save(users)
            return


def set_plan(user_id: str, plan: str) -> None:
    """Record the membership tier ('starter'/'pro'), set by the Stripe webhook
    from the subscription's price id. Unlike promo attribution this always
    updates — upgrades/downgrades through the billing portal must take effect."""
    users = _load()
    for u in users:
        if u["id"] == user_id:
            if u.get("plan") != plan:
                u["plan"] = plan
                _save(users)
            return


def set_billing(user_id: str, price_id: str | None, monthly: float) -> None:
    """Record what Stripe actually charges this subscriber: the price id and
    the monthly amount (stripe_billing.monthly_amount). Written by the webhook
    and the hourly sweep; read by the admin MRR, which used to price everyone
    at their tier's list price and so counted a $15-era subscriber, stored as
    Pro, at $25. Only saves when something changed."""
    users = _load()
    for u in users:
        if u["id"] == user_id:
            changed = False
            if price_id and u.get("stripe_price_id") != price_id:
                u["stripe_price_id"] = price_id
                changed = True
            if u.get("monthly_price") != monthly:
                u["monthly_price"] = monthly
                changed = True
            if changed:
                _save(users)
            return


def set_promo_code(user_id: str, code: str) -> None:
    """Attribute the promo code used at signup — first attribution wins, so a
    later re-subscribe with a different code can't rewrite who referred the
    user (payouts key off this)."""
    if not code:
        return
    users = _load()
    for u in users:
        if u["id"] == user_id:
            if not u.get("promo_code"):
                u["promo_code"] = code
                _save(users)
            return


def grant_trial(user_id: str, days: int, plan: str | None = None) -> dict | None:
    """Admin-granted timed trial: access until trial_ends_at, app-managed with
    no Stripe subscription behind it. Expiry is enforced by the auth middleware
    and the idle reaper, which flip the user to 'expired' and stop their streams
    once the clock runs out. Granting again extends/replaces the window
    (trial_ends_at is measured from now).

    `plan` picks WHICH membership the trial grants. Omitted keeps the original
    behaviour — the trial showcases the full product — so every trial granted
    before this argument existed still resolves to Pro.

    Returns the public user dict, or None if the user doesn't exist."""
    users = _load()
    for u in users:
        if u["id"] == user_id:
            u["subscription_status"] = "trialing"
            u["trial_ends_at"]       = time.time() + days * 86400
            if plan:
                u["plan"] = plan
                # NEVER touch stripe_customer_id here. That field is what tells
                # revenue apart from generosity: a granted membership has no
                # customer behind it, and pricing one would inflate MRR.
                u["plan_source"] = "granted"
            _save(users)
            return _public(u)
    return None


def grant_plan(user_id: str, plan: str) -> dict | None:
    """Comp a user a specific membership, with no end date and no Stripe.

    Separate from update_subscription() because that one is the WEBHOOK's entry
    point: it is called with a real Stripe customer and must not be taught to
    invent plans. This is the admin's entry point, and it records plan_source so
    the panel and the revenue figures can tell a comped Pro from a paying one.
    """
    users = _load()
    for u in users:
        if u["id"] == user_id:
            u["subscription_status"] = "active"
            u["plan"]                = plan
            u["plan_source"]         = "granted"
            # A comp replaces any previous trial window; leaving trial_ends_at
            # set would have the middleware expire a permanent grant.
            u.pop("trial_ends_at", None)
            _save(users)
            return _public(u)
    return None


def update_subscription_by_customer(customer_id: str, status: str,
                                    trial_ends_at: float | None = None) -> str | None:
    """Update subscription status when only the Stripe customer ID is known.
    Returns the affected user's ID, or None if not found."""
    users = _load()
    found_id = None
    for u in users:
        if u.get("stripe_customer_id") == customer_id:
            _note_paying(u, status)
            u["subscription_status"] = status
            if trial_ends_at is not None:
                u["trial_ends_at"] = trial_ends_at
            found_id = u["id"]
            break
    _save(users)
    return found_id


def delete(user_id: str) -> bool:
    """Remove a user by ID. Returns True if found and deleted."""
    users = _load()
    filtered = [u for u in users if u["id"] != user_id]
    if len(filtered) == len(users):
        return False
    _save(filtered)
    return True


# ── Kick OAuth helpers ─────────────────────────────────────────────────────────

def get_by_kick_id(kick_id: str) -> dict | None:
    return next((u for u in _load() if u.get("kick_id") == kick_id), None)


# ── Kick sign-in (2026-09-16) ─────────────────────────────────────────────────
# Identity only. The Kick OAuth flow that lived here until 2026-08-27 wrote
# kick_access / kick_refresh / kick_expires_at onto the record; this one keeps
# the id, username, slug and avatar and NOTHING else — the token is used once
# in the callback to ask Kick who signed in and is then dropped, because Kick
# monitoring needs no user token. The legal pages describe exactly this, and
# tests/test_kick_login.py pins that no kick_* token field is ever written.
# scripts/purge_kick_credentials.py still strips the old fields from records
# created under the 2026-06 flow.

def upsert_kick_user(kick_id: str, slug: str, username: str, avatar_url: str = "") -> dict:
    """Find or create a user by Kick id. Returns the public user dict."""
    users = _load()
    now = time.time()
    existing = next((u for u in users if u.get("kick_id") == kick_id), None)
    if existing:
        existing["kick_slug"] = slug
        existing["kick_username"] = username
        if not existing.get("twitch_id"):
            # A Kick-only account is named after its Kick user; a linked one
            # keeps the Twitch name it signed up with.
            existing["username"] = username or existing.get("username", "")
            existing["avatar_url"] = avatar_url or existing.get("avatar_url", "")
        _save(users)
        return _public(existing)
    user: dict = {
        "id":                   secrets.token_urlsafe(16),
        "username":             username or slug,
        "password_hash":        None,
        "salt":                 None,
        "is_admin":             False,
        "kick_id":              kick_id,
        "kick_slug":            slug,
        "kick_username":        username,
        "avatar_url":           avatar_url,
        "stripe_customer_id":   None,
        "subscription_status":  "none",
        "trial_ends_at":        0,
        "grandfathered":        False,
        "pre_card_cutover":     False,
        "created_at":           now,
    }
    users.append(user)
    _save(users)
    return _public(user)


def link_kick_identity(user_id: str, kick_id: str, slug: str, username: str,
                       avatar_url: str = "") -> dict | None:
    """Attach a Kick identity to a signed-in account. None when that Kick
    user already belongs to a different account (the caller says so)."""
    users = _load()
    other = next((u for u in users if u.get("kick_id") == kick_id and u["id"] != user_id), None)
    if other:
        return None
    user = next((u for u in users if u["id"] == user_id), None)
    if not user:
        return None
    user["kick_id"] = kick_id
    user["kick_slug"] = slug
    user["kick_username"] = username
    if not user.get("avatar_url") and avatar_url:
        user["avatar_url"] = avatar_url
    _save(users)
    return _public(user)


def link_twitch_identity(user_id: str, twitch_id: str, login: str, username: str,
                         avatar_url: str = "", access_token: str = "",
                         refresh_token: str = "", expires_in: int = 0) -> dict | None:
    """Attach a Twitch identity (and its encrypted tokens, which Twitch clip
    creation needs) to an account that signed up with Kick. None when that
    Twitch user already has an account of its own."""
    users = _load()
    other = next((u for u in users if u.get("twitch_id") == twitch_id and u["id"] != user_id), None)
    if other:
        return None
    user = next((u for u in users if u["id"] == user_id), None)
    if not user:
        return None
    user["twitch_id"] = twitch_id
    user["twitch_login"] = login
    if username:
        user["username"] = username
    if avatar_url:
        user["avatar_url"] = avatar_url
    if access_token:
        user["tw_access"] = _encrypt(access_token)
        user["tw_refresh"] = _encrypt(refresh_token)
        user["tw_expires_at"] = time.time() + max(int(expires_in) - 60, 0)
    _save(users)
    return _public(user)


def ensure_admin_exists(admin_password: str) -> None:
    """On first boot or if no admin exists, seed an admin account.

    Refuses to seed an admin while the dashboard password is still the
    insecure default — otherwise anyone could log in as admin/highlightz.
    """
    from config.settings import _DEFAULT_PASSWORD
    import logging
    if admin_password == _DEFAULT_PASSWORD:
        logging.getLogger(__name__).critical(
            "SECURITY: refusing to seed admin account because DASHBOARD_PASSWORD "
            "is the default value. Set a strong DASHBOARD_PASSWORD in .env, then "
            "restart so the admin account can be created."
        )
        return
    users = _load()
    if not users or not any(u.get("is_admin") for u in users):
        if not any(u["username"].lower() == "admin" for u in users):
            create("admin", admin_password, is_admin=True)


# ── A personal discount offer (owner, 2026-09-30) ─────────────────────────────
#
# "I want to offer a specific user a code … next time he signs in he can claim
# a discount code that brings him straight to the checkout page."
#
# One offer per account, set by an admin. The user sees it in the app until
# they subscribe or press "Not now"; "Claim" opens Stripe Checkout with the
# code already applied (see /billing/checkout?offer=1). The code itself lives
# in Stripe as a Promotion Code — nothing here decides the discount, it only
# carries the code's name and the words to show.

OFFER_CODE_MAX = 40
OFFER_HEADLINE_MAX = 60


def _clean_offer_code(code: str) -> str:
    code = str(code or "").strip().upper()
    if not code or len(code) > OFFER_CODE_MAX or not all(c.isalnum() or c in "-_" for c in code):
        return ""
    return code


def set_offer(user_id: str, code: str, plan: str, headline: str) -> dict | None:
    """Give this account an offer (replacing any earlier one, so re-sending a
    dismissed offer shows it again). None if the user does not exist or the
    code is not a valid Stripe code shape."""
    code = _clean_offer_code(code)
    if not code:
        return None
    from src.billing.plans import sellable
    offer = {"code": code, "plan": plan if plan in sellable() else "pro",
             "headline": str(headline or "").strip()[:OFFER_HEADLINE_MAX],
             "created_at": time.time(), "claimed_at": 0, "dismissed_at": 0}
    users = _load()
    for u in users:
        if u["id"] == user_id:
            u["offer"] = offer
            _save(users)
            return offer
    return None


def set_offer_for_many(user_ids, code: str, plan: str, headline: str) -> list[str]:
    """The same offer for many accounts in one write (the "everyone not
    paying" send, owner 2026-10-05). Replaces any earlier offer, like
    set_offer. Returns the ids actually given it; [] for a bad code."""
    from src.billing.plans import sellable
    code = _clean_offer_code(code)
    if not code:
        return []
    wanted = set(user_ids)
    now = time.time()
    done = []
    users = _load()
    for u in users:
        if u["id"] in wanted:
            u["offer"] = {"code": code, "plan": plan if plan in sellable() else "pro",
                          "headline": str(headline or "").strip()[:OFFER_HEADLINE_MAX],
                          "created_at": now, "claimed_at": 0, "dismissed_at": 0}
            done.append(u["id"])
    if done:
        _save(users)
    return done


def clear_offers_with_code(code: str) -> list[str]:
    """Take back every offer carrying this code. Returns the ids cleared."""
    code = _clean_offer_code(code)
    if not code:
        return []
    done = []
    users = _load()
    for u in users:
        if isinstance(u.get("offer"), dict) and u["offer"].get("code") == code:
            u.pop("offer")
            done.append(u["id"])
    if done:
        _save(users)
    return done


def clear_offer(user_id: str) -> bool:
    users = _load()
    for u in users:
        if u["id"] == user_id:
            if u.pop("offer", None) is not None:
                _save(users)
            return True
    return False


def mark_offer(user_id: str, field: str) -> bool:
    """Stamp claimed_at (Checkout opened with it) or dismissed_at ("Not now")."""
    if field not in ("claimed_at", "dismissed_at"):
        return False
    users = _load()
    for u in users:
        if u["id"] == user_id and isinstance(u.get("offer"), dict):
            u["offer"][field] = time.time()
            _save(users)
            return True
    return False


def claimable_offer(user: dict | None) -> dict | None:
    """The offer this account can still CLAIM, or None: it exists and they are
    not already paying (an offer to someone already subscribed would send
    them into a second checkout). "Not now" does not take it away — it only
    stops the popup; the notifications bell keeps it, with its Claim button,
    until it is claimed into a subscription or an admin takes it back."""
    offer = (user or {}).get("offer")
    if not isinstance(offer, dict) or not offer.get("code"):
        return None
    if (user or {}).get("is_admin") or (user or {}).get("subscription_status") in ("active", "trialing"):
        return None
    return {"code": offer["code"], "plan": offer.get("plan") or "pro",
            "headline": offer.get("headline") or ""}


def offer_for(user: dict | None) -> dict | None:
    """The offer the popup should SHOW, or None: claimable, and they have not
    said "Not now"."""
    offer = claimable_offer(user)
    if offer is None or ((user or {}).get("offer") or {}).get("dismissed_at"):
        return None
    return offer


def mark_inbox_read(user_id: str) -> None:
    """The user opened the notifications bell: everything in it as of now is
    read. One timestamp, on the user record, so the badge clears on every
    device."""
    users = _load()
    for u in users:
        if u["id"] == user_id:
            u["inbox_read_at"] = time.time()
            _save(users)
            return


# A note to ONE account in its notifications bell: something the site did to it
# that it should hear about (the admin clean-up, 2026-10-31). Kept on the user
# record, newest last, the last few only; shown by api._inbox_for as kind
# "notice" and read like everything else in the bell.
NOTICES_KEPT = 10


def add_notices(notes: dict[str, dict]) -> int:
    """Leave {user id: {"title", "body"}} in each account's bell, in ONE write.
    Returns how many accounts got one."""
    if not notes:
        return 0
    now = time.time()
    users = _load()
    done = 0
    for u in users:
        note = notes.get(u.get("id"))
        if not note:
            continue
        kept = [n for n in (u.get("notices") or []) if isinstance(n, dict)]
        kept.append({"id": f"n-{int(now * 1000)}", "title": str(note.get("title") or ""),
                     "body": str(note.get("body") or ""), "at": now})
        u["notices"] = kept[-NOTICES_KEPT:]
        done += 1
    if done:
        _save(users)
    return done
