"""Stripe subscription billing helpers."""

import asyncio
import json
import time

import stripe
import structlog
from config.settings import settings

log = structlog.get_logger(__name__)

# Statuses that mean the user has paid access
ACTIVE_STATUSES = {"active", "trialing"}


def _client() -> stripe.StripeClient:
    return stripe.StripeClient(settings.stripe_secret_key)


def has_access(subscription_status: str, is_admin: bool) -> bool:
    """Return True if this user may access the dashboard."""
    return is_admin or subscription_status in ACTIVE_STATUSES


async def create_checkout_url(user_id: str, username: str, price_id: str,
                              customer_id: str | None = None,
                              trial_days: int = 0,
                              promo_code: str | None = None) -> str:
    """Create a Stripe Checkout session for the given recurring price and
    return its URL.

    A CARD IS ALWAYS COLLECTED, trial or not. That is the whole point of the
    cutover: the free days used to be app-managed with no card on file, so a
    trial ending meant asking someone to come back and pay, and most did not.
    Now Stripe holds the card from minute one and charges it on day
    `trial_days` unless they cancel first.

    `trial_days=0` means bill immediately — a returning subscriber, or anyone
    who has already used their one trial. The caller decides that; this
    function does not know who has had what.

    payment_method_collection is pinned to 'always' rather than left to
    default. Stripe's default for a trialing subscription in Checkout is
    'if_required', which will happily create a trial with NO card when the
    amount due today is zero — silently reproducing exactly the situation this
    change exists to end, and only for trial checkouts, which is the hardest
    kind of bug to notice.

    When the user already has a Stripe customer, pass customer_id so the new
    subscription lands on the SAME customer — otherwise every checkout mints a
    fresh customer, and a re-subscribe orphans the old one (portal/cancel/sync
    all key off the single stored id).
    """
    client = _client()
    base = "https://highlightz.app"
    sub_data: dict = {"metadata": {"user_id": user_id}}
    if trial_days > 0:
        sub_data["trial_period_days"] = int(trial_days)
    params: dict = {
        "mode":                 "subscription",
        "payment_method_types": ["card"],
        "payment_method_collection": "always",
        "line_items":           [{"price": price_id, "quantity": 1}],
        "success_url":          f"{base}/billing/success?session_id={{CHECKOUT_SESSION_ID}}",
        "cancel_url":           f"{base}/billing/cancel",
        "metadata":             {"user_id": user_id, "username": username},
        "subscription_data":    sub_data,
        # Show the "Add promotion code" box on the hosted checkout page. The
        # actual discount (50% off first month) is a Coupon + Promotion Code
        # created in the Stripe dashboard (duration: once). Stripe validates the
        # code, enforces redemption limits/expiry, and applies it — no discount
        # logic lives here.
        "allow_promotion_codes": True,
    }
    if customer_id:
        params["customer"] = customer_id
    if promo_code:
        # A personal offer (users.set_offer): open Checkout with the code
        # ALREADY APPLIED. Stripe refuses `discounts` together with
        # allow_promotion_codes, so the box goes away when a code is in.
        # If Stripe has no active code by that name, fall back to the box, so
        # the person can still type it and the click is never a dead end.
        promo_id = _active_promo_id(client, promo_code)
        if promo_id:
            params.pop("allow_promotion_codes", None)
            params["discounts"] = [{"promotion_code": promo_id}]
    try:
        session = client.checkout.sessions.create(params=params)
    except stripe.InvalidRequestError as exc:
        # A code Stripe will not put on THIS plan (CLIPPER is Pro only since
        # 2026-11-24, and an offer made earlier may name Studio): open the
        # ordinary Checkout with the code box rather than an error page.
        if "discounts" not in params:
            raise
        log.warning("offer_code_refused_at_checkout", code=promo_code, error=str(exc)[:200])
        params.pop("discounts")
        params["allow_promotion_codes"] = True
        session = client.checkout.sessions.create(params=params)
    return session.url


def _get(o, k):
    """A field of a Stripe object or of a plain dict. stripe-python's objects
    stopped being dicts (see handle_webhook_event), so neither is assumed."""
    return o.get(k) if isinstance(o, dict) else getattr(o, k, None)


def create_campaign_checkout(req: dict, user: dict) -> tuple[str, str]:
    """A one-time Stripe Checkout for an approved campaign request: the prize
    pool and the fee as separate lines (a fee of $0 is left out), so the
    receipt says what was paid for. Returns (url, session id).

    The amounts come from the request's stored quote, the price the streamer
    saw, never from the browser. metadata names the request and the account on
    both the session and the PaymentIntent; the webhook and the redirect back
    both check them before anything is published.

    The receipt goes to the request's contact email: Stripe sends it whatever
    the account's email settings, which is the one email a streamer gets from
    us (our own sender reaches only the owner).
    """
    q = req["quote"]
    title = req["title"][:80]
    lines = [("Campaign prize pool: " + title, q["budget_cents"]),
             ("Highlightz campaign fee", q["flat_fee_cents"]),
             (f"Highlightz platform fee ({q['fee_pct']:g}%)", q["percent_fee_cents"])]
    meta = {"kind": "campaign_request", "request_id": req["id"], "user_id": req["user_id"]}
    base = "https://highlightz.app"
    params: dict = {
        "mode": "payment",
        "payment_method_types": ["card"],
        "line_items": [{"quantity": 1, "price_data": {
            "currency": "usd", "unit_amount": int(cents),
            "product_data": {"name": name}}} for name, cents in lines if cents > 0],
        "success_url": f"{base}/campaign-requests/{req['id']}/paid?session_id={{CHECKOUT_SESSION_ID}}",
        "cancel_url": f"{base}/?view=promote&campaign_pay=cancelled",
        "client_reference_id": req["id"],
        "metadata": meta,
        "payment_intent_data": {"metadata": meta, "description": "Highlightz campaign: " + title},
    }
    if req.get("contact_email"):
        params["payment_intent_data"]["receipt_email"] = req["contact_email"]
    if user.get("stripe_customer_id"):
        params["customer"] = user["stripe_customer_id"]
    elif req.get("contact_email"):
        params["customer_email"] = req["contact_email"]
    try:
        session = _client().v1.checkout.sessions.create(params=params)
    except stripe.InvalidRequestError as exc:
        # A customer id saved from a subscription that Stripe no longer has
        # (deleted in the dashboard, or from the other mode's keys) must not
        # stop a campaign being paid: try once more as a guest by email.
        if "customer" not in params or "customer" not in str(exc).lower():
            raise
        log.warning("campaign_checkout_customer_dropped", request=req["id"], error=str(exc)[:200])
        params.pop("customer")
        if req.get("contact_email"):
            params["customer_email"] = req["contact_email"]
        session = _client().v1.checkout.sessions.create(params=params)
    return _get(session, "url"), _get(session, "id")


def campaign_checkout_session(session_id: str) -> dict | None:
    """A campaign Checkout session as a plain dict (id, payment_status,
    amount_total, metadata), or None when it cannot be read."""
    if not (settings.stripe_secret_key and session_id):
        return None
    try:
        s = _client().v1.checkout.sessions.retrieve(session_id)
    except Exception as exc:
        log.warning("campaign_checkout_lookup_failed", session=session_id, error=str(exc))
        return None
    meta = _get(s, "metadata") or {}
    return {"id": _get(s, "id"), "payment_status": _get(s, "payment_status"),
            "amount_total": int(_get(s, "amount_total") or 0),
            "metadata": {k: _get(meta, k) for k in ("kind", "request_id", "user_id")}}


_HOURS_PRICE_TTL = 3600
_hours_price_seen: dict = {}          # price id -> (checked at, usable, why not)


def hours_price_problem(price) -> str:
    """Why this Stripe price cannot be the watching hour's, or "" when it
    can: it must be live for sale, one-off, USD, and exactly PRICE_CENTS. The
    credit check (api._hours_paid) refuses a session whose total is not hours
    x PRICE_CENTS, so a $2 price here would take money and add nothing."""
    from src.billing import watch_hours
    checks = [
        (_get(price, "active") is True, "it is archived"),
        (_get(price, "type") == "one_time", "it is not a one-off price"),
        (str(_get(price, "currency") or "").lower() == "usd", "it is not in USD"),
        (_get(price, "unit_amount") == watch_hours.PRICE_CENTS,
         f"it is {_get(price, 'unit_amount')} cents, not {watch_hours.PRICE_CENTS}"),
    ]
    return next((why for ok, why in checks if not ok), "")


def _hours_price() -> str:
    """STRIPE_PRICE_ID_HOURS when it is set AND Stripe confirms it is a $1.00
    one-off USD price (asked at most once an hour), else "". Never raises: a
    price that cannot be read is not a reason to refuse somebody's payment."""
    pid = (settings.stripe_price_id_hours or "").strip()
    if not pid:
        return ""
    now = time.time()
    seen = _hours_price_seen.get(pid)
    if seen is None or now - seen[0] > _HOURS_PRICE_TTL:
        try:
            why = hours_price_problem(_client().v1.prices.retrieve(pid))
        except Exception as exc:
            why = f"Stripe could not read it ({type(exc).__name__})"
        seen = _hours_price_seen[pid] = (now, not why, why)
        if why:
            log.warning("hours_price_unusable", price=pid[-6:], why=why)
    return pid if seen[1] else ""


def create_hours_checkout(user: dict, hours: int) -> tuple[str, str]:
    """A one-time Stripe Checkout for watching hours on Free
    (src/billing/watch_hours.py). One line, `hours` at $1 each, so the
    receipt says what was bought. Returns (url, session id).

    The amount is the server's: the browser says only how many hours, and
    that must be one of watch_hours.PACKS. metadata names the account and the
    hours on both the session and the PaymentIntent; the webhook and the
    redirect back both read them, and the hours are credited once per session.
    """
    from src.billing import watch_hours
    hours = watch_hours.valid_pack(hours)
    if not hours:
        raise ValueError("Choose one of the hour packs.")
    meta = {"kind": "watch_hours", "user_id": user["id"], "hours": str(hours)}
    base = "https://highlightz.app"
    # The owner's Stripe product when it is set up and checks out (its name,
    # description and image on the page); otherwise our own $1 line.
    price_id = _hours_price()
    line = ({"quantity": hours, "price": price_id} if price_id else
            {"quantity": hours, "price_data": {
                "currency": "usd", "unit_amount": watch_hours.PRICE_CENTS,
                "product_data": {"name": "Highlightz watching hour",
                                 "description": "One hour of live channel watching on the Free plan. "
                                                "Used after the week's free hours; does not expire."}}})
    params: dict = {
        "mode": "payment",
        "payment_method_types": ["card"],
        "line_items": [line],
        "success_url": f"{base}/billing/hours/paid?session_id={{CHECKOUT_SESSION_ID}}",
        "cancel_url": f"{base}/?hours=cancelled",
        "client_reference_id": user["id"],
        "metadata": meta,
        "payment_intent_data": {"metadata": meta,
                                "description": f"Highlightz: {hours} watching hours"},
    }
    if user.get("stripe_customer_id"):
        params["customer"] = user["stripe_customer_id"]
    elif user.get("email"):
        params["customer_email"] = user["email"]
    try:
        session = _client().v1.checkout.sessions.create(params=params)
    except stripe.InvalidRequestError as exc:
        # A customer id Stripe no longer has: buy as a guest instead.
        if "customer" not in params or "customer" not in str(exc).lower():
            raise
        log.warning("hours_checkout_customer_dropped", user_id=user["id"], error=str(exc)[:200])
        params.pop("customer")
        if user.get("email"):
            params["customer_email"] = user["email"]
        session = _client().v1.checkout.sessions.create(params=params)
    return _get(session, "url"), _get(session, "id")


def hours_checkout_session(session_id: str) -> dict | None:
    """An hours Checkout session as a plain dict (id, payment_status,
    amount_total, metadata), or None when it cannot be read."""
    if not (settings.stripe_secret_key and session_id):
        return None
    try:
        s = _client().v1.checkout.sessions.retrieve(session_id)
    except Exception as exc:
        log.warning("hours_checkout_lookup_failed", session=session_id, error=str(exc))
        return None
    meta = _get(s, "metadata") or {}
    return {"id": _get(s, "id"), "payment_status": _get(s, "payment_status"),
            "amount_total": int(_get(s, "amount_total") or 0),
            "metadata": {k: _get(meta, k) for k in ("kind", "user_id", "hours")}}


def expire_checkout(session_id: str) -> None:
    """Close an unpaid Checkout session so it can no longer be paid. Best
    effort: a session already paid, expired or unknown is left to Stripe."""
    if not (settings.stripe_secret_key and session_id):
        return
    try:
        _client().v1.checkout.sessions.expire(session_id)
    except Exception as exc:
        log.info("campaign_checkout_not_expired", session=session_id, error=str(exc))


def _active_promo_id(client, code: str) -> str | None:
    """The id of the active Stripe Promotion Code called `code`, or None."""
    try:
        res = client.promotion_codes.list(params={"code": code, "active": True, "limit": 1})
        items = res.data if hasattr(res, "data") else (res.get("data") or [])
        if items:
            first = items[0]
            return first.get("id") if isinstance(first, dict) else first.id
        log.warning("offer_code_not_in_stripe", code=code)
    except Exception as exc:
        log.warning("offer_code_lookup_failed", code=code, error=str(exc))
    return None


async def cancel_duplicate_subscriptions(customer_id: str, keep_id: str) -> int:
    """Cancel every ACTIVE subscription for this customer except `keep_id`.

    The last line of defence against double billing. Even with tier changes
    done in place, a second subscription can still be created: the checkout
    guard asks Stripe whether the customer is already subscribed and
    deliberately FAILS OPEN on error, so a Stripe hiccup lets a second checkout
    through; and two tabs can both reach checkout inside the webhook-latency
    window.

    Runs on customer.subscription.created, so a duplicate is killed seconds
    after it appears rather than at the end of the month when the customer sees
    two charges. Returns the number cancelled.
    """
    if not settings.stripe_secret_key or not customer_id or not keep_id:
        return 0
    try:
        client = _client()
        subs = client.subscriptions.list(
            params={"customer": customer_id, "status": "active", "limit": 20})
        items = subs.data if hasattr(subs, "data") else []
        killed = 0
        for sub in items:
            sub_id = sub.get("id") if isinstance(sub, dict) else sub.id
            if sub_id == keep_id:
                continue
            client.subscriptions.cancel(sub_id)
            killed += 1
            log.warning("duplicate_subscription_cancelled",
                        customer=customer_id, cancelled=sub_id, kept=keep_id)
        return killed
    except Exception as exc:
        log.error("duplicate_cancel_failed", customer=customer_id, error=str(exc))
        return 0


async def has_other_live_subscription(customer_id: str, exclude_id: str) -> bool | None:
    """Does this customer still have a LIVE subscription other than `exclude_id`?

    Guards the lapse path. A `customer.subscription.deleted` event says one
    subscription ended — NOT that the customer stopped paying. Our own duplicate
    sweep cancels the extra subscription, and Stripe then sends a deleted event
    for it; acting on that blindly locks out a customer whose real subscription
    is still running and still being charged. Same shape when a customer cancels
    one of two in the portal.

    Tri-state on purpose: True (another one is live — do not touch their access),
    False (that really was the last one), None (Stripe unreachable, we do not
    know). The caller must not read None as False — that is the whole reason
    this does not just return a bool.
    """
    if not (settings.stripe_secret_key and customer_id):
        return None
    try:
        client = _client()
        subs = client.subscriptions.list(
            params={"customer": customer_id, "status": "all", "limit": 20})
        items = subs.data if hasattr(subs, "data") else []
        for s in items:
            sid    = (s.get("id") if isinstance(s, dict) else getattr(s, "id", "")) or ""
            status = (s.get("status") if isinstance(s, dict) else getattr(s, "status", "")) or ""
            if sid and sid == exclude_id:
                continue
            # past_due counts as live: the card is being retried, the customer
            # has not cancelled, and Stripe is still trying to collect.
            if status in ("active", "trialing", "past_due"):
                return True
        return False
    except Exception as exc:
        log.warning("stripe_other_subscription_check_failed",
                    customer=customer_id, error=str(exc))
        return None


async def change_subscription_price(customer_id: str, new_price_id: str) -> str | None:
    """Move a customer's EXISTING subscription onto a different price, in place.

    This is how a tier change has to work. Opening a Checkout session in
    mode=subscription creates a SECOND subscription every time — reusing the
    customer only means both land on the same customer — so an upgrade through
    checkout leaves the old tier running and the customer paying for both. That
    is the double-charge.

    Updating the subscription item instead keeps exactly one subscription, and
    Stripe prorates: the customer is credited the unused part of the old tier
    and charged the difference, immediately.

    Returns the subscription id that was changed, or None if there was nothing
    to change or Stripe could not be reached — the caller must treat None as
    "the upgrade did NOT happen" and not report success.
    """
    if not settings.stripe_secret_key or not customer_id or not new_price_id:
        return None
    try:
        client = _client()
        subs = client.subscriptions.list(
            params={"customer": customer_id, "status": "active", "limit": 10})
        items = subs.data if hasattr(subs, "data") else []
        if not items:
            return None
        # Newest first — if duplicates already exist from the old checkout bug,
        # the most recent one is the tier the customer last chose.
        def _created(x):
            return (x.get("created") if isinstance(x, dict) else getattr(x, "created", 0)) or 0
        items.sort(key=_created, reverse=True)
        sub = items[0]
        sub_id = sub.get("id") if isinstance(sub, dict) else sub.id
        raw = sub.get("items") if isinstance(sub, dict) else sub.items
        line = (raw.get("data") if isinstance(raw, dict) else raw.data)[0]
        item_id = line.get("id") if isinstance(line, dict) else line.id

        client.subscriptions.update(sub_id, params={
            "items": [{"id": item_id, "price": new_price_id}],
            # Bill the difference now rather than silently at the next cycle —
            # the customer asked for the upgrade and expects it to take effect.
            "proration_behavior": "always_invoice",
        })
        log.info("stripe_subscription_price_changed",
                 customer=customer_id, subscription=sub_id, price=new_price_id)
        return sub_id
    except Exception as exc:
        log.error("stripe_price_change_failed",
                  customer=customer_id, price=new_price_id, error=str(exc))
        return None


async def live_subscriptions_by_user() -> list[dict] | None:
    """Every LIVE subscription Stripe holds, keyed by the account that bought it.

    The subscription's own metadata carries user_id — set by create_checkout_url
    — so Stripe can tell us who a subscription belongs to even when we have no
    customer id stored for them. That is the whole point: the customer id is
    written by the webhook, so if the webhook never fires we never learn it, and
    the next checkout mints ANOTHER customer. Reading the link back off Stripe
    breaks that loop without needing the webhook to work at all.

    Returns None if Stripe could not be reached and [] if it was asked and holds
    nothing live. Today's caller treats both the same — adopt nobody — so the
    distinction is not load-bearing here; it is kept because the two facts are
    genuinely different and the next caller may well need to tell them apart,
    the way authoritative_subscription() already does.
    """
    if not settings.stripe_secret_key:
        return None
    try:
        client = _client()
        # On a worker thread (see authoritative_subscription): the SDK call is
        # a blocking HTTPS request.
        subs = await asyncio.to_thread(
            client.subscriptions.list, params={"status": "all", "limit": 100})
        items = subs.data if hasattr(subs, "data") else []
    except Exception as exc:
        log.warning("stripe_live_subscription_scan_failed", error=str(exc))
        return None

    def _g(obj, key, default=None):
        if obj is None:
            return default
        if isinstance(obj, dict):
            return obj.get(key, default)
        return getattr(obj, key, default)

    def _id(x) -> str:
        if not x:
            return ""
        return x if isinstance(x, str) else str(_g(x, "id", "") or "")

    out = []
    for s in items:
        status = str(_g(s, "status", "") or "")
        if status not in ("active", "trialing", "past_due"):
            continue
        uid = str(_g(_g(s, "metadata"), "user_id", "") or "")
        if not uid:
            continue
        raw_items = _g(s, "items") or {}
        data = (raw_items.get("data") if isinstance(raw_items, dict)
                else _g(raw_items, "data")) or []
        price = _id(_g(data[0], "price")) if data else ""
        try:
            trial_end = int(_g(s, "trial_end") or 0)
        except (TypeError, ValueError):
            trial_end = 0
        out.append({"subscription": _id(s), "customer": _id(_g(s, "customer")),
                    "user_id": uid, "status": status, "trial_end": trial_end,
                    "plan": plan_for_price(price)})
    return out


def paying_since_of(sub, now: float | None = None) -> float | None:
    """When this subscription began to be PAID for, from Stripe's own record.

    `start_date` (or `created`) is when the subscription began; a card-up-front
    trial begins there too but is not paid for until `trial_end`, so for a
    trial that has ended the later of the two is the answer. None when Stripe
    gave no usable date. Used only to fill in accounts that were already
    paying before `paying_since` was kept (users.set_paying_since)."""
    import time as _time
    try:
        start = float(_get(sub, "start_date") or _get(sub, "created") or 0)
        trial_end = float(_get(sub, "trial_end") or 0)
    except (TypeError, ValueError):
        return None
    now = _time.time() if now is None else now
    if trial_end and trial_end <= now:
        start = max(start, trial_end)
    return start if start > 0 else None


async def authoritative_subscription(customer_id: str) -> dict | None:
    """What Stripe currently believes about this customer, for reconciliation.

    Returns {"status": <our status>, "plan": <plan or None>, "raw": <stripe
    status>, "subscription": <id>, "price_id": <id or None>, "monthly":
    <dollars a month or None>} — or None if Stripe could not be reached.
    None is NOT "no subscription": a customer with none returns a dict with
    status "inactive". The caller must be able to tell those apart or a Stripe
    outage would cancel everybody.

    Picks the most relevant subscription rather than the newest, because a
    customer can hold a cancelled duplicate that is newer than the live one —
    which is exactly what `admin_stripe_sync` (limit 1, no status filter) got
    wrong, reading a dead duplicate as the truth.
    """
    if not (settings.stripe_secret_key and customer_id):
        return None
    try:
        client = _client()
        # ON A WORKER THREAD. The Stripe SDK call is a blocking HTTPS request,
        # a quarter of a second or more, and this function is `async` in name
        # only: called on the loop it stopped EVERYTHING for that long (chat,
        # audio scoring, every request, every socket). The hourly check calls
        # it once per customer: measured on production 2026-11-18 it was 17.7%
        # of the app's one loop while it ran, in 236 ms freezes.
        #
        # The price of not freezing is that the account can change while
        # Stripe is being asked (a webhook landing). reconcile_one_user checks
        # for exactly that before it writes anything.
        subs = await asyncio.to_thread(
            client.subscriptions.list,
            params={"customer": customer_id, "status": "all", "limit": 20})
        items = subs.data if hasattr(subs, "data") else []
    except Exception as exc:
        log.warning("stripe_authoritative_lookup_failed",
                    customer=customer_id, error=str(exc))
        return None

    def _g(obj, key, default=None):
        return (obj.get(key, default) if isinstance(obj, dict)
                else getattr(obj, key, default))

    best, best_rank = None, -1
    # Live states first, most-committed first. Anything else is an ending.
    order = ("active", "trialing", "past_due", "incomplete")
    for s in items:
        raw = _g(s, "status", "") or ""
        rank = len(order) - order.index(raw) if raw in order else 0
        if rank > best_rank:
            best, best_rank = s, rank

    if best is None:
        return {"status": "inactive", "plan": None, "raw": "none",
                "trial_end": 0, "subscription": "", "price_id": None,
                "monthly": None, "paying_since": None}

    raw = _g(best, "status", "") or ""
    # Same mapping sync_subscription_event applies, and for the same reason:
    # once a card-up-front trial is a real subscription state, reporting it as
    # `active` would have the hourly sweep "correct" every trialing customer
    # into looking like they were being charged.
    if raw == "trialing":
        status = "trialing"
    elif raw in ACTIVE_STATUSES:
        status = "active"
    elif raw in ("canceled", "unpaid", "incomplete_expired"):
        status = "inactive"
    else:
        status = raw

    try:
        trial_end = int(_g(best, "trial_end") or 0)
    except (TypeError, ValueError):
        trial_end = 0

    price_id = None
    raw_items = _g(best, "items") or {}
    data = (raw_items.get("data") if isinstance(raw_items, dict)
            else getattr(raw_items, "data", None)) or []
    for line in data:
        price = _g(line, "price")
        # A string id, a dict, or — in the stripe-python production runs —
        # a Price OBJECT, which is neither. Checking only the first two is how
        # this returned plan=None for every live subscription, so the hourly
        # sweep could correct a status but never a plan (2026-10-13).
        price_id = price if isinstance(price, str) else _g(price, "id") if price else None
        if price_id:
            break

    return {"status": status, "plan": plan_for_price(price_id), "raw": raw,
            "trial_end": trial_end,
            "subscription": _g(best, "id", "") or "",
            # What they are actually charged, for MRR (monthly_amount).
            "price_id": price_id, "monthly": monthly_amount(best),
            # When it began to be paid for, for accounts whose record predates
            # `paying_since` (paying_since_of).
            "paying_since": paying_since_of(best)}


async def live_subscription_status(customer_id: str) -> str | None:
    """Best-effort LIVE check of a customer's subscription state, for the
    checkout guard: right after a payment there's a window where Stripe knows
    the subscription exists but our webhook hasn't landed yet — opening another
    checkout in that window mints a duplicate subscription. Returns the most
    relevant status ('active' > 'trialing' > 'past_due') or None when the
    customer has none / on any error (fail-open: never block checkout on a
    Stripe hiccup)."""
    if not (settings.stripe_secret_key and customer_id):
        return None
    try:
        client = _client()
        subs = client.subscriptions.list(params={"customer": customer_id,
                                                 "status": "all", "limit": 10})
        items = subs.data if hasattr(subs, "data") else []
        statuses = {(s.get("status") if isinstance(s, dict) else s.status) for s in items}
        for pref in ("active", "trialing", "past_due"):
            if pref in statuses:
                return pref
        return None
    except Exception as exc:
        log.warning("stripe_live_status_failed", customer=customer_id, error=str(exc))
        return None


def _checkout_session_owner(sess, sub, get) -> str:
    """Which of OUR accounts Stripe says this Checkout session was created for.

    create_checkout_url stamps metadata.user_id on both the session and the
    subscription, so Stripe holds the answer and we never have to take the
    caller's word for it. Returns "" when Stripe carries no user_id at all,
    which the caller must treat as "not this user" — see the docstring below.
    """
    for holder in (sess, sub):
        if holder is None or isinstance(holder, str):
            continue
        meta = get(holder, "metadata")
        if meta is None:
            continue
        uid = (meta.get("user_id") if hasattr(meta, "get")
               else getattr(meta, "user_id", None))
        if uid:
            return str(uid)
    return ""


async def subscription_from_checkout_session(session_id: str, expect_user_id: str):
    """(customer_id, status, trial_end) for `expect_user_id`'s just-completed
    Checkout session — or (None, None, 0) if the session is somebody else's.

    THE FAILURE THIS EXISTS FOR. Access used to come from the app: a new signup
    was granted a trial locally, so a webhook that never arrived cost us the
    right billing state but not the customer's access. That is no longer true.
    Access now comes from the Stripe subscription and nothing else, so a
    webhook endpoint missing `customer.subscription.created` — the single most
    likely Stripe misconfiguration there is — means somebody enters their card
    and lands back on a locked dashboard.

    Stripe redirects through /billing/success with the session id in the URL,
    which is a fact we hold and the webhook does not require. Asking Stripe
    directly at that moment closes the hole without waiting for anything.

    WHY THE CALLER MUST NAME THE USER. The session id arrives in a query
    string, so it is attacker-supplied by construction. Without this check the
    route wrote whatever customer and status Stripe reported onto whoever
    happened to be signed in — so any live `cs_...` id granted its access to a
    different account, and a link to /billing/success?session_id=<mine> handed
    a signed-in stranger MY customer id (their "Manage billing" would then open
    my Stripe portal). The binding already existed and was simply never read:
    the webhook has always keyed off metadata.user_id. This is a REQUIRED
    argument rather than an optional one so the check cannot be forgotten at a
    future call site — leaving it off is a TypeError, not a silent hole.

    FAILS CLOSED ON A SESSION WITH NO user_id. Every session we create carries
    the metadata, and Checkout sessions expire within 24h, so a session missing
    it is not one of ours. Granting on it would reopen exactly this hole.

    Returns (None, None, 0) on any error. This is a belt-and-braces path, not
    the primary one: if it cannot reach Stripe, the webhook is still coming.
    """
    if not (settings.stripe_secret_key and session_id and expect_user_id):
        return None, None, 0
    try:
        client = _client()
        sess = client.checkout.sessions.retrieve(
            session_id, params={"expand": ["subscription"]})
        get = (lambda o, k: o.get(k) if isinstance(o, dict) else getattr(o, k, None))
        sub = get(sess, "subscription")
        cust = get(sess, "customer")
        # BEFORE any return that could grant something: this is the ownership
        # gate, and every exit below it hands back real billing state.
        owner = _checkout_session_owner(sess, sub, get)
        if owner != str(expect_user_id):
            log.warning("stripe_checkout_session_owner_mismatch",
                        session=session_id, signed_in=str(expect_user_id),
                        session_belongs_to=owner or "<no metadata>")
            return None, None, 0
        if isinstance(cust, dict):
            cust = cust.get("id")
        elif cust is not None and not isinstance(cust, str):
            cust = getattr(cust, "id", None)
        if not sub:
            return cust, None, 0
        if isinstance(sub, str):
            # Not expanded (older API behaviour) — fetch it directly.
            sub = client.subscriptions.retrieve(sub)
        raw = get(sub, "status") or ""
        try:
            trial_end = int(get(sub, "trial_end") or 0)
        except (TypeError, ValueError):
            trial_end = 0
        # Same mapping the webhook applies, so both doors agree about what a
        # trialing subscription is called on our side.
        if raw == "trialing":
            status = "trialing"
        elif raw in ACTIVE_STATUSES:
            status = "active"
        elif raw in ("canceled", "unpaid", "incomplete_expired"):
            status = "inactive"
        else:
            status = raw
        return cust, status, trial_end
    except Exception as exc:
        log.warning("stripe_checkout_session_lookup_failed",
                    session=session_id, error=str(exc))
        return None, None, 0


# Portal configuration id resolved at runtime; cached so we don't re-list /
# re-create it on every "Manage billing" click.
_portal_config_id: str | None = None


def _ensure_portal_configuration(client: stripe.StripeClient) -> str:
    """Return a usable Customer Portal configuration id, creating one via the
    API if the account has none.

    Stripe refuses to open ANY portal session until a configuration exists —
    normally saved once by hand in the dashboard. If that step was never done,
    every "Manage billing" click 500s. Building the configuration here makes
    the portal work with zero dashboard setup, and gets cancel / invoices /
    card-update (plus plan switching when both tier prices are configured).
    """
    existing = client.billing_portal.configurations.list(
        params={"active": True, "limit": 10})
    for cfg in (existing.data if hasattr(existing, "data") else []):
        cfg_id = cfg.get("id") if isinstance(cfg, dict) else cfg.id
        if cfg_id:
            return cfg_id

    features: dict = {
        "customer_update":       {"enabled": True, "allowed_updates": ["email"]},
        "invoice_history":       {"enabled": True},
        "payment_method_update": {"enabled": True},
        "subscription_cancel":   {"enabled": True, "mode": "at_period_end"},
    }
    # Plan switching between the tiers on sale (Pro <-> Studio since
    # 2026-11-03; Starter is no longer one). subscription_update needs product
    # ids, which we don't store — resolve them from the configured prices.
    # Skipped (not fatal) if prices are unset or lookup fails: the portal still
    # opens. NOTE: this only builds a configuration when none exists; one made
    # before Studio still lists Starter until it is edited in the Stripe
    # dashboard (Settings -> Billing -> Customer portal).
    from src.billing.plans import sellable
    price_ids = [p for p in (price_id_for(x) for x in sellable()) if p]
    if len(price_ids) >= 2:
        try:
            products = []
            for pid in price_ids:
                price = client.prices.retrieve(pid)
                product = price.get("product") if isinstance(price, dict) else price.product
                products.append({"product": product, "prices": [pid]})
            features["subscription_update"] = {
                "enabled":                 True,
                "default_allowed_updates": ["price"],
                "products":                products,
                "proration_behavior":      "create_prorations",
            }
        except Exception as exc:
            log.warning("stripe_portal_plan_switch_unavailable", error=str(exc))

    cfg = client.billing_portal.configurations.create(params={
        "business_profile": {
            "privacy_policy_url":   "https://highlightz.app/privacy",
            "terms_of_service_url": "https://highlightz.app/tos",
        },
        "features": features,
    })
    cfg_id = cfg.get("id") if isinstance(cfg, dict) else cfg.id
    log.info("stripe_portal_configuration_created", configuration=cfg_id)
    return cfg_id


async def create_portal_url(customer_id: str) -> str:
    """Create a Stripe Customer Portal session and return its URL.

    Self-healing: if the account has no saved portal configuration (the usual
    reason this endpoint dies), build one via the API and retry once.
    """
    global _portal_config_id
    client = _client()
    base = "https://highlightz.app"
    params: dict = {"customer": customer_id, "return_url": f"{base}/"}
    if _portal_config_id:
        params["configuration"] = _portal_config_id
    try:
        session = client.billing_portal.sessions.create(params=params)
    except Exception as exc:
        if "configuration" not in str(exc).lower():
            raise
        log.warning("stripe_portal_missing_config", error=str(exc))
        _portal_config_id = _ensure_portal_configuration(client)
        params["configuration"] = _portal_config_id
        session = client.billing_portal.sessions.create(params=params)
    return session.url


async def cancel_customer_subscriptions(customer_id: str) -> int | None:
    """Cancel all active Stripe subscriptions for a customer.

    Returns the number cancelled, or None if Stripe could not be reached.

    That distinction is the point. This used to return 0 for BOTH "there was
    nothing to cancel" and "the API call blew up", which are opposite facts: one
    means the customer is not being charged, the other means they are and we do
    not know it. An admin revoking access needs to be told the difference, or
    they walk away believing billing stopped when it did not.
    """
    if not settings.stripe_secret_key or not customer_id:
        return 0
    try:
        client = _client()
        subs = client.subscriptions.list(params={"customer": customer_id, "status": "active", "limit": 10})
        items = subs.data if hasattr(subs, "data") else []
        cancelled = 0
        for sub in items:
            sub_id = sub.get("id") if isinstance(sub, dict) else sub.id
            client.subscriptions.cancel(sub_id)
            cancelled += 1
        if cancelled:
            log.info("stripe_subscriptions_cancelled", customer=customer_id, count=cancelled)
        return cancelled
    except Exception as exc:
        log.error("stripe_cancel_failed", customer=customer_id, error=str(exc))
        return None          # NOT 0 — see the docstring; this one means "unknown"


def extract_price_id(event: dict) -> str | None:
    """The recurring price id on a subscription lifecycle event — this is what
    tells us which membership tier the subscription is for."""
    if not event.get("type", "").startswith("customer.subscription"):
        return None
    sub = event["data"]["object"]
    items = ((sub.get("items") or {}).get("data")) or []
    for item in items:
        price = item.get("price") if isinstance(item, dict) else None
        if isinstance(price, dict) and price.get("id"):
            return price["id"]
        if isinstance(price, str) and price:
            return price
    # Some event shapes carry a top-level plan (legacy API versions)
    plan = sub.get("plan")
    if isinstance(plan, dict) and plan.get("id"):
        return plan["id"]
    return None


_PER_MONTH = {"month": 1.0, "year": 1 / 12, "week": 52 / 12, "day": 365 / 12}


def monthly_amount(sub, now: float | None = None) -> float | None:
    """What this subscription is billed per month, in dollars, as Stripe will
    charge it: each recurring line's unit price x quantity brought to a month,
    less a discount that is still running and is not a one-off.

    This is what MRR counts (2026-10-28). The tier a subscriber is ENTITLED to
    says nothing about what they PAY: a $15-era subscriber is stored as Pro (the
    legacy price id maps to 'pro', so the webhook writes plan='pro'), and from
    then on the admin MRR priced them at $25. Stripe knows the real figure,
    whether the $15 is the old price or a discount on the new one.

    A 'once' coupon (the 50%-off first month) is a one-off, not the run rate,
    so it is ignored. None when the object does not say enough to price it —
    the caller keeps what it had rather than recording a guess.
    """
    import time as _time
    items = _get(_get(sub, "items") or {}, "data") or []
    if not items:
        return None
    total = 0.0
    for line in items:
        price = _get(line, "price")
        if not price or isinstance(price, str):
            return None
        cents = _get(price, "unit_amount")
        if cents is None:
            dec = _get(price, "unit_amount_decimal")
            try:
                cents = float(dec) if dec is not None else None
            except (TypeError, ValueError):
                cents = None
        if cents is None:
            return None
        rec = _get(price, "recurring") or {}
        per = _PER_MONTH.get(_get(rec, "interval") or "month")
        if per is None:
            return None
        try:
            every = max(1, int(_get(rec, "interval_count") or 1))
            qty = int(_get(line, "quantity") or 1)
        except (TypeError, ValueError):
            return None
        total += float(cents) * qty * per / every
    now = _time.time() if now is None else now
    discounts = [_get(sub, "discount")] + list(_get(sub, "discounts") or [])
    seen = set()
    for d in discounts:
        if not d or isinstance(d, str):
            continue                      # an unexpanded id says nothing
        coupon = _get(d, "coupon") or {}
        cid = _get(coupon, "id") or id(coupon)
        if cid in seen:
            continue                      # `discount` and `discounts` overlap
        seen.add(cid)
        if _get(coupon, "duration") not in ("forever", "repeating"):
            continue
        end = _get(d, "end")
        if end and float(end) <= now:
            continue
        pct = _get(coupon, "percent_off")
        off = _get(coupon, "amount_off")
        if pct:
            total *= max(0.0, 1 - float(pct) / 100)
        elif off:
            total = max(0.0, total - float(off))
    return round(total / 100, 2)


def price_id_for(plan: str) -> str:
    """The configured Stripe price id for a tier, or "" when it is not set
    (or the tier has none). One place, so checkout, the in-place switch and
    the portal can never disagree about which price a tier is."""
    return {"basic": settings.stripe_price_id_basic,
            "starter": settings.stripe_price_id_starter,
            "pro": settings.stripe_price_id_pro,
            "studio": settings.stripe_price_id_studio}.get(plan, "") or ""


_PERIOD_TTL = 3600
_period_seen: dict = {}               # price id -> (checked at, why not, or "")


def period_problem(price, plan: str) -> str:
    """Why this Stripe price does not bill as often as the pages say `plan`
    is billed (plans.period), or "" when it does."""
    from src.billing.plans import period
    rec = _get(price, "recurring") or {}
    checks = [
        (_get(price, "active") is True, "it is archived"),
        (_get(rec, "interval") == period(plan), f"it bills every {_get(rec, 'interval')}, "
                                                f"the site says every {period(plan)}"),
        (int(_get(rec, "interval_count") or 1) == 1, "it bills every "
                                                     f"{_get(rec, 'interval_count')} {_get(rec, 'interval')}s"),
    ]
    return next((why for ok, why in checks if not ok), "")


def price_period_problem(plan: str, price_id: str) -> str:
    """For a plan billed yearly (Studio, 2026-11-24): why its configured price
    cannot be sold as the pages describe it, or "". Asked of Stripe at most
    once an hour per price. Monthly plans are not asked: they are what they
    always were. A price Stripe cannot read is not a reason to refuse a sale
    (the Checkout call that follows would fail on its own)."""
    from src.billing.plans import period
    if period(plan) == "month" or not price_id or not settings.stripe_secret_key:
        return ""
    now = time.time()
    seen = _period_seen.get(price_id)
    if seen is None or now - seen[0] > _PERIOD_TTL:
        try:
            why = period_problem(_client().v1.prices.retrieve(price_id), plan)
        except Exception as exc:
            log.warning("plan_price_unread", plan=plan, error=type(exc).__name__)
            why = ""
        seen = _period_seen[price_id] = (now, why)
        if why:
            log.error("plan_price_wrong_period", plan=plan, price=price_id[-6:], why=why)
    return seen[1]


def plan_for_price(price_id: str | None) -> str | None:
    """Map a Stripe price id to a membership plan. The legacy single-price id
    ($15 era) maps to 'pro' — existing subscribers are grandfathered with full
    access. Unknown/missing prices return None (caller keeps the stored plan)."""
    if not price_id:
        return None
    if price_id == settings.stripe_price_id_starter:
        return "starter"
    # Basic, $5 a month, sold in Free's place (2026-12-26).
    if price_id == settings.stripe_price_id_basic:
        return "basic"
    if price_id == settings.stripe_price_id_pro:
        return "pro"
    # Pro's $25 price after $15 replaced it (2026-12-08): anyone not yet moved
    # by scripts/pro_price_15.py is still Pro.
    if price_id == settings.stripe_price_id_pro_old:
        return "pro"
    if price_id == settings.stripe_price_id_studio:
        return "studio"
    # Studio monthly, after Studio went yearly (2026-11-24): not sold, but
    # whoever is on it keeps Studio, the way Starter's subscribers keep theirs.
    if price_id == settings.stripe_price_id_studio_monthly:
        return "studio"
    # Studio's $250 yearly price after $100 replaced it (2026-12-08).
    if price_id == settings.stripe_price_id_studio_old:
        return "studio"
    if price_id == settings.stripe_price_id:
        return "pro"   # grandfathered legacy $15 subscribers
    return None


async def customer_email(customer_id: str) -> str | None:
    """Billing email for a Stripe customer. Best-effort: None on any failure —
    the duplicate-email guard must fail OPEN (never touch a subscription on
    flaky data)."""
    if not (settings.stripe_secret_key and customer_id):
        return None
    try:
        client = _client()
        cust = client.customers.retrieve(customer_id)
        email = cust.get("email") if isinstance(cust, dict) else cust.email
        return email.strip().lower() if email else None
    except Exception as exc:
        log.warning("stripe_customer_email_failed", customer=customer_id, error=str(exc))
        return None


async def refund_and_cancel_subscription(sub: dict) -> bool:
    """Duplicate-signup remediation: refund the subscription's initial payment,
    then cancel it. REFUND FIRST — if the refund fails we abort and leave the
    subscription (and the user's access) intact for manual handling, because
    the one unacceptable outcome is a customer who paid AND lost access.
    Returns True only when both steps succeeded."""
    if not settings.stripe_secret_key:
        return False
    sub_id = sub.get("id")
    if not sub_id:
        return False
    try:
        client = _client()
        # Find the payment behind the first invoice.
        inv_id = sub.get("latest_invoice")
        if isinstance(inv_id, dict):
            invoice = inv_id
        elif inv_id:
            invoice = client.invoices.retrieve(inv_id)
        else:
            invoice = None
        pi = charge = None
        if invoice is not None:
            get = invoice.get if isinstance(invoice, dict) else lambda k, d=None: getattr(invoice, k, d)
            pi = get("payment_intent")
            charge = get("charge")
            if isinstance(pi, dict):
                pi = pi.get("id")
            if isinstance(charge, dict):
                charge = charge.get("id")
            amount_paid = get("amount_paid") or 0
        else:
            amount_paid = 0
        if amount_paid > 0:
            if pi:
                client.refunds.create(params={"payment_intent": pi})
            elif charge:
                client.refunds.create(params={"charge": charge})
            else:
                log.error("duplicate_refund_no_payment_ref", subscription=sub_id)
                return False
        client.subscriptions.cancel(sub_id)
        log.info("duplicate_subscription_refunded_and_cancelled",
                 subscription=sub_id, refunded_cents=amount_paid)
        return True
    except Exception as exc:
        log.error("duplicate_remediation_failed", subscription=sub_id, error=str(exc))
        return False


def extract_promo_id(event: dict) -> str | None:
    """Promotion-code id (promo_...) from a subscription lifecycle event, if a
    promo code was applied at checkout. Handles both the legacy single
    `discount` field and the newer `discounts` list; each may carry the
    promotion_code as an id string or an expanded object."""
    if not event.get("type", "").startswith("customer.subscription"):
        return None
    sub = event["data"]["object"]
    candidates = []
    if sub.get("discount"):
        candidates.append(sub["discount"])
    candidates.extend(d for d in (sub.get("discounts") or []) if isinstance(d, dict))
    for disc in candidates:
        promo = disc.get("promotion_code")
        if isinstance(promo, dict):
            promo = promo.get("id")
        if promo:
            return promo
    return None


# promo_id -> human code text ("NOVA50"); ids are immutable so cache forever.
_promo_code_cache: dict[str, str] = {}


async def resolve_promo_code(promo_id: str) -> str | None:
    """Human-readable code text for a promotion-code id, for per-streamer
    signup attribution. Best-effort: returns None on any error — attribution
    is bookkeeping and must never break webhook processing."""
    if promo_id in _promo_code_cache:
        return _promo_code_cache[promo_id]
    if not settings.stripe_secret_key:
        return None
    try:
        client = _client()
        obj = client.promotion_codes.retrieve(promo_id)
        code = obj.get("code") if isinstance(obj, dict) else obj.code
        if code:
            _promo_code_cache[promo_id] = code
        return code
    except Exception as exc:
        log.warning("promo_code_resolve_failed", promo=promo_id, error=str(exc))
        return None


def handle_webhook_event(payload: bytes, sig_header: str) -> dict:
    """Verify a Stripe webhook's signature, then return the event as PLAIN
    JSON. Raises on an invalid signature or a stale timestamp.

    WHY NOT construct_event's RETURN VALUE (2026-10-13). In the stripe-python
    production runs (15.2.0) a StripeObject is no longer a dict: the Event it
    returns has no .get(), and everything downstream — sync_subscription_event,
    extract_price_id, the duplicate guards — is written against dicts. Every
    delivery raised "AttributeError: get" and answered 500 (ten in one week on
    prod), so no subscription event was processed at all: new subscribers got
    no plan stored, portal plan changes never landed, and the double-billing
    and duplicate-email guards never ran.

    construct_event still does the part that matters, the signature and
    timestamp check, and raises if either fails. The body it just verified IS
    the event, so it is parsed as JSON rather than converted from the SDK's
    object — which cannot break again the next time the SDK changes its model.
    """
    stripe.Webhook.construct_event(
        payload, sig_header, settings.stripe_webhook_secret
    )
    return json.loads(payload)


def sync_subscription_event(event: dict) -> tuple[str | None, str | None, str]:
    """
    Extract (customer_id, user_id, status) from a subscription lifecycle event.
    Returns (None, None, '') if the event is not subscription-related.
    """
    etype = event.get("type", "")
    if not etype.startswith("customer.subscription"):
        return None, None, ""

    sub      = event["data"]["object"]
    cust_id  = sub.get("customer")
    raw_status = sub.get("status", "")
    user_id  = sub.get("metadata", {}).get("user_id")

    # Map Stripe statuses to our simple model.
    #
    # `trialing` is NO LONGER folded into `active`, and that distinction now
    # carries weight it did not before. Until signups required a card, no Stripe
    # subscription could ever be trialing — the 7 free days were app-managed and
    # Stripe knew nothing about them — so collapsing the two was free. Now the
    # trial IS the Stripe subscription's opening state, and the difference is
    # the difference between "we have charged this person" and "we have their
    # card and will charge them on day 7". The dashboard says so to their face,
    # so it has to be true.
    #
    # Both still mean full access: ACTIVE_STATUSES in plans.py covers each.
    if raw_status == "trialing":
        status = "trialing"
    elif raw_status in ACTIVE_STATUSES:
        status = "active"
    elif raw_status in ("canceled", "unpaid", "incomplete_expired"):
        status = "inactive"
    else:
        status = raw_status

    return cust_id, user_id, status


def extract_trial_end(event: dict) -> int:
    """When Stripe's trial on this subscription ends, as a unix timestamp.

    0 when the subscription is not trialing. The app stores this so its own
    countdown ("N days left") reflects Stripe's clock rather than a second one
    of our own that could drift away from the date the card is actually
    charged.
    """
    sub = (event.get("data", {}) or {}).get("object", {}) or {}
    try:
        return int(sub.get("trial_end") or 0)
    except (TypeError, ValueError):
        return 0
