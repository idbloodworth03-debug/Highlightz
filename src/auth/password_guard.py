"""The limit on wrong passwords at the sign-in form (owner, 2026-12-31).

The form takes a password and nothing else, and Twitch and Kick are how people
really sign in: only accounts an admin made with a password use it. So a stop
here costs customers nothing, and it can be strict.

THE RULES, over the last hour (WINDOW_S)
  one address   PER_ADDRESS wrong, then that address waits.
  everybody     EVERYBODY wrong from all addresses together, then the form is
                paused for PAUSE_S. This is the one that matters: guessing
                comes from hundreds of addresses, each inside its own limit.
  staff         a browser an admin has signed in on (the signed hz_staff
                cookie) is not stopped by either: somebody guessing must not be
                able to lock the owner out. It gets PER_ADDRESS wrong of its
                own.

WHILE STOPPED NO PASSWORD IS LOOKED AT, the right one included, and the answer
is the same for both. An answer that differed would let the guessing go on.

Everything is counted BEFORE the password is checked and handed back when it
was right (Try.right) or never looked at (Try.not_checked). Counting afterwards
would let a thousand sent at once all through.

In memory, on purpose: a restart starts it at zero, which gives a guesser
EVERYBODY more tries, against a password lock_admin.py made of 20 random
characters.
"""
from __future__ import annotations

import time

WINDOW_S = 3600
PAUSE_S = 3600
PER_ADDRESS = 10
EVERYBODY = 30
TELL_EVERY_S = 6 * 3600        # the owner hears of a pause at most this often

_wrong: list[tuple[float, str]] = []            # (when, address), oldest first
_staff_wrong: list[tuple[float, str]] = []      # (when, the account the browser is known by)
_paused_until = 0.0
_told_at = 0.0


class Try:
    """One press of the button that may go ahead."""

    def __init__(self, book: list, row: tuple[float, str], everybody: bool):
        self._book, self._row, self._everybody = book, row, everybody

    def not_checked(self) -> None:
        try:
            self._book.remove(self._row)
        except ValueError:
            pass

    right = not_checked

    def wrong(self, now: float | None = None) -> bool:
        """It stays counted. True when this one paused the form."""
        global _paused_until
        now = time.time() if now is None else now
        if not self._everybody or now < _paused_until or len(_recent(_wrong, now)) < EVERYBODY:
            return False
        _paused_until = now + PAUSE_S
        return True


def _recent(book: list, now: float) -> list:
    book[:] = [row for row in book if now - row[0] < WINDOW_S]
    return book


def begin(address: str, staff: str = "", now: float | None = None) -> Try | None:
    """A Try, or None when this press must not be looked at. `staff` is the
    account a known admin's browser belongs to, '' for every other browser."""
    now = time.time() if now is None else now
    book, who, everybody = (_staff_wrong, staff, False) if staff else (_wrong, address, True)
    if everybody and now < _paused_until:
        return None
    rows = _recent(book, now)
    if sum(1 for _, w in rows if w == who) >= PER_ADDRESS or (everybody and len(rows) >= EVERYBODY):
        return None
    row = (now, who)
    book.append(row)
    return Try(book, row, everybody)


def paused_until(now: float | None = None) -> float:
    now = time.time() if now is None else now
    return _paused_until if now < _paused_until else 0.0


def pause_email(now: float | None = None) -> tuple[str, str] | None:
    """The email about a pause that just began, or None when one went out in
    the last TELL_EVERY_S. The counts are over the last hour."""
    global _told_at
    now = time.time() if now is None else now
    rows = _recent(_wrong, now)
    tries, addresses = len(rows), len({w for _, w in rows})
    if _told_at and now - _told_at < TELL_EVERY_S:
        return None
    _told_at = now
    until = time.strftime("%H:%M UTC", time.gmtime(_paused_until))
    return ("Highlightz: password sign-in is paused, too many wrong tries",
            f"Somebody is guessing at the password on highlightz.app/login: {tries} wrong tries from "
            f"{addresses} address{'' if addresses == 1 else 'es'} in the last hour.\n\n"
            f"Password sign-in is now off until {until}. All of those tries were wrong, and while it is off "
            "no password is looked at, not even the right one.\n\n"
            "There is nothing for you to do. Customers are not affected: they sign in with Twitch or Kick, and so "
            "can you. A browser an admin has already signed in on can still use the password.\n\n"
            f"If the guessing goes on, it switches off again each time. You will get this email at most once "
            f"every {TELL_EVERY_S // 3600} hours.")


def signed_in_email(username: str, address: str, browser: str, known: bool, now: float | None = None) -> tuple[str, str]:
    """An admin account was signed in to with its password."""
    now = time.time() if now is None else now
    return ("Highlightz: somebody signed in with the admin password",
            f"Account: {username}\n"
            f"When: {time.strftime('%b %d %H:%M UTC', time.gmtime(now))}\n"
            f"Address: {address}\n"
            f"Browser: {' '.join(browser.split())[:160] or 'not given'}\n"
            f"An admin has signed in on this browser before: {'yes' if known else 'no'}\n\n"
            "If this was you, there is nothing to do.\n\n"
            "If it was not, run this on the server now. It signs everybody out and gives you a new password:\n\n"
            "cd /opt/highlightz && systemctl stop highlightz && venv/bin/python scripts/lock_admin.py now; "
            "systemctl start highlightz")


def forget() -> None:
    """Start from zero (tests)."""
    global _paused_until, _told_at
    _wrong.clear()
    _staff_wrong.clear()
    _paused_until = _told_at = 0.0
