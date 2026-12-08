"""Make Studio $100 a year for good, and move everyone paying $250 a year onto
it (owner, 2026-12-08: "I also updated the yearly one to 100$ now do the same
thing and cross out the 250").

Run on the server, from /opt/highlightz, then restart the app:
    venv/bin/python scripts/studio_price_100.py --check   # only report
    venv/bin/python scripts/studio_price_100.py           # do it

The same steps as scripts/pro_price_15.py, stopping at the first thing that is
not right, with NOTHING WAS CHANGED:
  1. STRIPE_PRICE_ID_STUDIO in .env must be one of Studio's prices: $250 a
     year (the usual case), $250 a month (Studio never went yearly), or $100
     a year (an earlier run, or a price made by hand in the dashboard);
  2. the Studio product's active $100-a-year USD price is found, or made;
  3. the subscriptions to move are listed BEFORE anything is made or written:
     every live one (active, trialing, past_due, unpaid) on the $250-a-year
     price, found from STRIPE_PRICE_ID_STUDIO_OLD or on the product itself;
  4. .env in one write, with a backup beside it:
       STRIPE_PRICE_ID_STUDIO=<the $100 price>
       STRIPE_PRICE_ID_STUDIO_OLD=<the $250-a-year price>  (still Studio)
       STUDIO_PRICE=100
       STUDIO_INTERVAL=year
       STRIPE_PRICE_ID_STUDIO_MONTHLY=<a $250-a-month price, if that was it>
  5. every Customer Portal configuration that switches plans offers Pro and
     Studio at $100 a year;
  6. each $250-a-year subscription moves to $100 a year: nothing charged or
     refunded today, same renewal date, the next renewal is $100.

Studio MONTHLY subscribers are counted and left alone: moving a monthly
subscription to a yearly price restarts its billing and charges it today.
Safe to run twice.
"""
from __future__ import annotations

import argparse
import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

_spec = importlib.util.spec_from_file_location("pro_price_15", ROOT / "scripts" / "pro_price_15.py")
_P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_P)
g, as_id, set_env_line, write_env, portal_changes, price_problem, env_values = (
    _P.g, _P.as_id, _P.set_env_line, _P.write_env, _P.portal_changes, _P.price_problem, _P.env_values)
subscriptions_on, items_on, _client = _P.subscriptions_on, _P.items_on, _P._client

REFUSED = "\nNOTHING WAS CHANGED."
NEW_DOLLARS = 100
OLD_DOLLARS = 250


def amount_problem(price, cents: int, interval: str) -> str:
    """Why this is not a `cents` USD subscription price billed every
    `interval`, or "". Archived or not: people stay on an archived price."""
    rec = g(price, "recurring")
    checks = [
        (g(price, "type") == "recurring" and rec is not None, "it is not a subscription price"),
        (g(rec, "interval") == interval and int(g(rec, "interval_count", 1) or 1) == 1,
         f"it is not billed every {interval}"),
        (str(g(price, "currency", "")).lower() == "usd", "it is not in USD"),
        (g(price, "unit_amount") == cents, f"it is {g(price, 'unit_amount')} cents, not {cents}"),
    ]
    return next((why for ok, why in checks if not ok), "")


def _on_product(client, product: str, active_only: bool) -> list:
    params = {"product": product, "limit": 100}
    if active_only:
        params["active"] = True
    return list(g(client.prices.list(params=params), "data", []) or [])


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
    current = env.get("STRIPE_PRICE_ID_STUDIO", "")
    pro = env.get("STRIPE_PRICE_ID_PRO", "")
    if not current:
        raise SystemExit("STRIPE_PRICE_ID_STUDIO is not set in .env, so there is no Studio price "
                         "to start from." + REFUSED)
    client = client or _client()

    # 1. What Studio is now.
    try:
        now_price = client.prices.retrieve(current)
    except Exception as exc:
        raise SystemExit(f"Stripe has no price {current} ({type(exc).__name__}). Is STRIPE_SECRET_KEY "
                         "the key of the account Studio is in?" + REFUSED)
    product = as_id(g(now_price, "product"))
    if not product:
        raise SystemExit(f"Stripe did not say which product {current} belongs to." + REFUSED)
    if pro and current == pro:
        raise SystemExit("STRIPE_PRICE_ID_STUDIO is the Pro price." + REFUSED)
    cheap = old = monthly = ""
    if not price_problem(now_price, new_cents, "year"):
        cheap = current
        print(f"Studio    {current} is already ${NEW_DOLLARS} a year.")
    elif not price_problem(now_price, old_cents, "year"):
        old = current
        print(f"Studio    now {current}: ${OLD_DOLLARS} a year, on product {product}")
    elif not price_problem(now_price, old_cents, "month"):
        monthly = current
        print(f"Studio    now {current}: ${OLD_DOLLARS} a MONTH, on product {product}")
    else:
        raise SystemExit(f"STRIPE_PRICE_ID_STUDIO ({current}) is not one of Studio's prices "
                         f"(${OLD_DOLLARS} a year, ${OLD_DOLLARS} a month or ${NEW_DOLLARS} a year)."
                         + REFUSED)

    # The $250-a-year price people are on, when .env does not already say.
    if not old:
        named = env.get("STRIPE_PRICE_ID_STUDIO_OLD", "")
        if named:
            try:
                why = amount_problem(client.prices.retrieve(named), old_cents, "year")
            except Exception as exc:
                why = f"Stripe has no such price ({type(exc).__name__})"
            if why:
                raise SystemExit(f"STRIPE_PRICE_ID_STUDIO_OLD ({named}) is not Studio's $250-a-year "
                                 f"price: {why}." + REFUSED)
            old = named
        else:
            found = [as_id(p) for p in _on_product(client, product, active_only=False)
                     if not amount_problem(p, old_cents, "year")]
            if len(found) > 1:
                raise SystemExit(f"More than one ${OLD_DOLLARS}-a-year price on {product} "
                                 f"({', '.join(found)}); set STRIPE_PRICE_ID_STUDIO_OLD to the one "
                                 "people are on." + REFUSED)
            old = found[0] if found else ""
        print(f"$250/yr   {old or 'none on the product, so nobody to move'}")

    # 2. The $100-a-year price: found on the product, or made below.
    if not cheap:
        good = [as_id(p) for p in _on_product(client, product, active_only=True)
                if not price_problem(p, new_cents, "year")]
        if len(good) > 1:
            raise SystemExit(f"More than one ${NEW_DOLLARS}-a-year price on {product} "
                             f"({', '.join(good)}). Archive the extra one in Stripe." + REFUSED)
        if good:
            cheap = good[0]
            print(f"$100/yr   found {cheap}: ${NEW_DOLLARS} a year")

    # 3. Who moves, asked before anything is made or written.
    try:
        movers = subscriptions_on(client, old) if old else []
        monthly_price = monthly or env.get("STRIPE_PRICE_ID_STUDIO_MONTHLY", "")
        stay = subscriptions_on(client, monthly_price) if monthly_price else []
    except Exception as exc:
        raise SystemExit(f"Could not list Studio's subscriptions ({type(exc).__name__})." + REFUSED)
    n = len(movers)
    print(f"On $250/yr {n} live subscription{'s' if n != 1 else ''}"
          + (" to move to $100 a year" if n else ""))
    if stay:
        print(f"Monthly   {len(stay)} on Studio monthly keep it (a monthly plan cannot move to a "
              "yearly price without being charged today)")

    if not cheap:
        if args.check:
            print(f"$100/yr   would make a ${NEW_DOLLARS}-a-year USD price on {product}")
            print("\nChecked only; nothing was changed.")
            return 0
        made = client.prices.create(params={
            "product": product, "unit_amount": new_cents, "currency": "usd",
            "recurring": {"interval": "year", "interval_count": 1},
            "nickname": f"Studio ${NEW_DOLLARS} yearly"})
        cheap = as_id(made)
        why = price_problem(made, new_cents, "year")
        if not cheap or why:
            raise SystemExit(f"Stripe made a price that is not right ({why or 'no id'}). "
                             "Check it in the dashboard." + REFUSED)
        print(f"$100/yr   made {cheap}: ${NEW_DOLLARS} a year")

    # 4. .env, in one write.
    new = text
    for key, value in (("STRIPE_PRICE_ID_STUDIO", cheap), ("STRIPE_PRICE_ID_STUDIO_OLD", old),
                       ("STUDIO_PRICE", str(NEW_DOLLARS)), ("STUDIO_INTERVAL", "year"),
                       ("STRIPE_PRICE_ID_STUDIO_MONTHLY", monthly)):
        if not value:
            continue
        new, changed = set_env_line(new, key, value)
        if changed:
            print(f".env      {'would set' if args.check else 'sets'} {key}={value}")
    if new == text:
        print(".env      already right")
    elif not args.check:
        backup = write_env(env_path, new)
        print(f".env      written (backup: {backup.name})")

    # 5. The portal offers Pro and Studio at $100 a year.
    if not pro:
        print("Portal    STRIPE_PRICE_ID_PRO is not set, so plan switching was not touched.")
    else:
        pro_product = as_id(g(client.prices.retrieve(pro), "product"))
        cfgs = list(g(client.billing_portal.configurations.list(params={"active": True, "limit": 100}),
                      "data", []) or [])
        if not cfgs:
            print("Portal    no saved configuration; the app builds one with Pro and Studio on first use.")
        for cid, params, say in portal_changes(cfgs, [(pro_product, pro), (product, cheap)]):
            if params and not args.check:
                client.billing_portal.configurations.update(cid, params=params)
                say = say.replace("will offer", "now offers")
            print(f"Portal    {cid}: {say}")

    # 6. Everyone on $250 a year to $100 a year, from their next renewal.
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
        print(f"{'Would move' if args.check else 'Moved':<10}{moved} of {n} to $100 a year from their "
              "next renewal (nothing charged or refunded today)")
    for f in failed:
        print(f"FAILED    {f}")

    if args.check:
        print("\nChecked only; nothing was changed.")
        return 0
    if failed:
        print(f"\n{len(failed)} could not be moved. Run this again to retry them.")
        return 1
    print("\nDone. Restart the app so every page says $100 a year: systemctl restart highlightz")
    return 0


if __name__ == "__main__":
    sys.exit(main())
