"""Make Pro $15 a month for good, and move everyone paying $25 onto it (owner,
2026-12-08: "make the permanant price for pro 15$ and lets also put a slash
through the old 25$ price next to it and grandfather our other users into it").

Run on the server, from /opt/highlightz, then restart the app:
    venv/bin/python scripts/pro_price_15.py --check   # only report
    venv/bin/python scripts/pro_price_15.py           # do it

In this order, stopping at the first thing that is not right, with NOTHING
WAS CHANGED:
  1. STRIPE_PRICE_ID_PRO in .env must be Pro's $25 monthly price in Stripe
     (or, from an earlier run, the $15 one, with STRIPE_PRICE_ID_PRO_OLD the
     $25 one);
  2. the Pro product's active $15-a-month USD price is found, or made: a
     Stripe price cannot be edited, so $15 is a new price on the same product;
  3. .env is written in one step, with a backup beside it:
       STRIPE_PRICE_ID_PRO=<the $15 price>
       STRIPE_PRICE_ID_PRO_OLD=<the $25 price>   (anyone still on it is Pro)
       PRO_PRICE=15                              (every page then says $15,
                                                  with $25 struck through)
  4. every saved Customer Portal configuration that lets people switch plans
     offers Pro at $15 and Studio;
  5. every subscription still on the $25 price is moved to $15. Nothing is
     charged or refunded today and the renewal date stays: the next bill is
     $15 (proration_behavior "none"). A discount on the subscription stays.

Only live subscriptions are moved (active, trialing, past_due, unpaid). Safe
to run twice: a second run finds nobody left on $25 and changes nothing.
"""
from __future__ import annotations

import argparse
import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

_spec = importlib.util.spec_from_file_location("setup_studio_yearly",
                                               ROOT / "scripts" / "setup_studio_yearly.py")
_Y = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_Y)
g, as_id, set_env_line, write_env, portal_changes = _Y.g, _Y.as_id, _Y.set_env_line, _Y.write_env, _Y.portal_changes
price_problem, env_values = _Y.price_problem, _Y.env_values

REFUSED = "\nNOTHING WAS CHANGED."
NEW_DOLLARS = 15
OLD_DOLLARS = 25
MOVE_STATUSES = ("active", "trialing", "past_due", "unpaid")


def _client():
    from config.settings import settings
    if not settings.stripe_secret_key:
        raise SystemExit("STRIPE_SECRET_KEY is not set in .env, so Stripe cannot be asked." + REFUSED)
    import stripe
    raw = stripe.StripeClient(settings.stripe_secret_key)
    return getattr(raw, "v1", raw)


def amount_problem(price, cents: int) -> str:
    """Why this is not a ${cents/100}-a-month USD subscription price, or "".
    Archived or not: people stay on an archived price, so for the $25 one
    only the amount matters."""
    rec = g(price, "recurring")
    checks = [
        (g(price, "type") == "recurring" and rec is not None, "it is not a subscription price"),
        (g(rec, "interval") == "month" and int(g(rec, "interval_count", 1) or 1) == 1,
         "it is not billed every month"),
        (str(g(price, "currency", "")).lower() == "usd", "it is not in USD"),
        (g(price, "unit_amount") == cents, f"it is {g(price, 'unit_amount')} cents, not {cents}"),
    ]
    return next((why for ok, why in checks if not ok), "")


def subscriptions_on(client, price: str) -> list:
    """Every live subscription on `price`, across pages."""
    out, after = [], None
    while True:
        params = {"price": price, "status": "all", "limit": 100}
        if after:
            params["starting_after"] = after
        page = client.subscriptions.list(params=params)
        data = list(g(page, "data", []) or [])
        out += [s for s in data if g(s, "status") in MOVE_STATUSES]
        if not data or not g(page, "has_more"):
            return out
        after = as_id(data[-1])


def items_on(sub, price: str) -> list[str]:
    """The ids of this subscription's items that are on `price`."""
    items = g(g(sub, "items"), "data", []) or []
    return [as_id(i) for i in items if as_id(g(i, "price")) == price]


def main(argv=None, client=None, env_path: pathlib.Path | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="report only; change nothing")
    args = ap.parse_args(argv)

    new_cents, old_cents = NEW_DOLLARS * 100, OLD_DOLLARS * 100
    env_path = env_path or (ROOT / ".env")
    if not env_path.exists():
        raise SystemExit(f"No .env at {env_path}. Run this from the app's folder on the server." + REFUSED)
    text = env_path.read_text()
    env = env_values(text)
    current = env.get("STRIPE_PRICE_ID_PRO", "")
    studio = env.get("STRIPE_PRICE_ID_STUDIO", "")
    if not current:
        raise SystemExit("STRIPE_PRICE_ID_PRO is not set in .env, so there is no Pro price to "
                         "start from." + REFUSED)
    client = client or _client()

    # 1. What Pro is now.
    try:
        now_price = client.prices.retrieve(current)
    except Exception as exc:
        raise SystemExit(f"Stripe has no price {current} ({type(exc).__name__}). Is STRIPE_SECRET_KEY "
                         "the key of the account Pro is in?" + REFUSED)
    product = as_id(g(now_price, "product"))
    if not product:
        raise SystemExit(f"Stripe did not say which product {current} belongs to." + REFUSED)
    if not price_problem(now_price, new_cents, "month"):
        cheap, old = current, env.get("STRIPE_PRICE_ID_PRO_OLD", "")
        print(f"Pro       {current} is already ${NEW_DOLLARS} a month.")
        if not old:
            raise SystemExit("Pro is already $15 but STRIPE_PRICE_ID_PRO_OLD is not set, so the "
                             "$25 price to move people off is unknown." + REFUSED)
        try:
            why = amount_problem(client.prices.retrieve(old), old_cents)
        except Exception as exc:
            why = f"Stripe has no such price ({type(exc).__name__})"
        if why:
            raise SystemExit(f"STRIPE_PRICE_ID_PRO_OLD ({old}) is not Pro's $25 price: {why}." + REFUSED)
    else:
        why = price_problem(now_price, old_cents, "month")
        if why:
            raise SystemExit(f"STRIPE_PRICE_ID_PRO ({current}) is not Pro's ${OLD_DOLLARS} monthly "
                             f"price: {why}." + REFUSED)
        old, cheap = current, ""
        print(f"Pro       now {current}: ${OLD_DOLLARS} a month, on product {product}")
    if studio and studio in (current, old):
        raise SystemExit("STRIPE_PRICE_ID_STUDIO is a Pro price." + REFUSED)

    # 2. The $15 price: found on the product, or made.
    if not cheap:
        prices = list(g(client.prices.list(params={"product": product, "active": True, "limit": 100}),
                        "data", []) or [])
        good = [as_id(p) for p in prices if not price_problem(p, new_cents, "month")]
        if len(good) > 1:
            raise SystemExit(f"More than one ${NEW_DOLLARS}-a-month price on {product} "
                             f"({', '.join(good)}). Archive the extra one in Stripe." + REFUSED)
        if good:
            cheap = good[0]
            print(f"$15       found {cheap}: ${NEW_DOLLARS} a month")

    # Who is still on $25. Asked before anything is made or written, so a
    # failure here really has changed nothing.
    try:
        movers = subscriptions_on(client, old)
    except Exception as exc:
        raise SystemExit(f"Could not list the subscriptions on {old} ({type(exc).__name__})." + REFUSED)
    n = len(movers)
    print(f"On $25    {n} live subscription{'s' if n != 1 else ''}"
          + (" to move to $15" if n else ""))

    if not cheap:
        if args.check:
            print(f"$15       would make a ${NEW_DOLLARS}-a-month USD price on {product}")
        else:
            made = client.prices.create(params={
                "product": product, "unit_amount": new_cents, "currency": "usd",
                "recurring": {"interval": "month", "interval_count": 1},
                "nickname": f"Pro ${NEW_DOLLARS}"})
            cheap = as_id(made)
            why = price_problem(made, new_cents, "month")
            if not cheap or why:
                raise SystemExit(f"Stripe made a price that is not right ({why or 'no id'}). "
                                 "Check it in the dashboard." + REFUSED)
            print(f"$15       made {cheap}: ${NEW_DOLLARS} a month")

    if args.check and not cheap:
        print("\nChecked only; nothing was changed.")
        return 0

    # 3. .env, in one write.
    new = text
    for key, value in (("STRIPE_PRICE_ID_PRO", cheap), ("STRIPE_PRICE_ID_PRO_OLD", old),
                       ("PRO_PRICE", str(NEW_DOLLARS))):
        new, changed = set_env_line(new, key, value)
        if changed:
            print(f".env      {'would set' if args.check else 'sets'} {key}={value}")
    if new == text:
        print(".env      already right")
    elif not args.check:
        backup = write_env(env_path, new)
        print(f".env      written (backup: {backup.name})")

    # 4. The portal offers Pro at $15 and Studio.
    if not studio:
        print("Portal    STRIPE_PRICE_ID_STUDIO is not set, so plan switching was not touched.")
    else:
        studio_product = as_id(g(client.prices.retrieve(studio), "product"))
        cfgs = list(g(client.billing_portal.configurations.list(params={"active": True, "limit": 100}),
                      "data", []) or [])
        if not cfgs:
            print("Portal    no saved configuration; the app builds one with Pro and Studio on first use.")
        for cid, params, say in portal_changes(cfgs, [(product, cheap), (studio_product, studio)]):
            if params and not args.check:
                client.billing_portal.configurations.update(cid, params=params)
                say = say.replace("will offer", "now offers")
            print(f"Portal    {cid}: {say}")

    # 5. Everyone on $25 to $15, from their next bill.
    moved, failed = 0, []
    for sub in movers:
        sid = as_id(sub)
        items = items_on(sub, old)
        if not items:
            continue
        if args.check:
            moved += 1
            continue
        try:
            client.subscriptions.update(sid, params={
                "items": [{"id": i, "price": cheap} for i in items],
                "proration_behavior": "none"})
            moved += 1
        except Exception as exc:
            failed.append(f"{sid} ({type(exc).__name__}: {str(exc)[:120]})")
    if n:
        print(f"{'Would move' if args.check else 'Moved':<10}{moved} of {n} to $15 from their "
              "next bill (nothing charged or refunded today)")
    for f in failed:
        print(f"FAILED    {f}")

    if args.check:
        print("\nChecked only; nothing was changed.")
        return 0
    if failed:
        print(f"\n{len(failed)} could not be moved. Run this again to retry them.")
        return 1
    print("\nDone. Restart the app so every page says $15: systemctl restart highlightz")
    return 0


if __name__ == "__main__":
    sys.exit(main())
