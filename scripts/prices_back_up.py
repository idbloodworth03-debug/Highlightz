"""Put Pro back to $25 a month and Studio back to $250 a year for NEW
subscribers (owner, 2026-12-21: "the price will be going back to the old 25$
and the old studio price"; the site named December 26).

NOBODY'S SUBSCRIPTION IS TOUCHED. The page promised that a plan bought before
the rise keeps its price for as long as it stays subscribed (owner,
2026-12-21: "Yes, they keep it"), so everyone on $15 a month or $100 a year
stays exactly where they are. This only changes what a new checkout sells.

Run on the server, from /opt/highlightz, then restart the app:
    venv/bin/python scripts/prices_back_up.py --check   # only report
    venv/bin/python scripts/prices_back_up.py           # do it

For Pro and for Studio, in this order, stopping at the first thing that is
not right, with NOTHING WAS CHANGED:
  1. the price now sold (STRIPE_PRICE_ID_PRO / _STUDIO in .env) must be the
     lowered one ($15 a month; $100 a year), or already the old one from an
     earlier run;
  2. the old price ($25 a month; $250 billed as often as Studio is now) is
     found: STRIPE_PRICE_ID_PRO_OLD / _STUDIO_OLD if that is it, else the
     product's one active price of that amount, else it is made. An archived
     one is switched back on, because Checkout cannot sell an archived price;
  3. the live subscriptions on the lowered price are counted, to say how many
     keep it. They are not changed;
  4. .env is written in one step, with a backup beside it:
       STRIPE_PRICE_ID_PRO=<the $25 price>       STRIPE_PRICE_ID_STUDIO=<the $250 price>
       STRIPE_PRICE_ID_PRO_OLD=<the $15 price>   STRIPE_PRICE_ID_STUDIO_OLD=<the $100 price>
       PRO_PRICE=25                              STUDIO_PRICE=250
     (the _OLD price is "a price no longer sold whose subscribers keep their
     plan": plan_for_price maps it whatever its amount);
  5. every saved Customer Portal configuration that lets people switch plans
     offers Pro at $25 and Studio at $250.

Safe to run twice: a second run finds both already back up and changes
nothing.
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
g, as_id, set_env_line, write_env, portal_changes, env_values = (
    _P.g, _P.as_id, _P.set_env_line, _P.write_env, _P.portal_changes, _P.env_values)
subscriptions_on, _client = _P.subscriptions_on, _P._client

REFUSED = "\nNOTHING WAS CHANGED."
# plan -> (label, lowered dollars, old dollars, the interval when .env does not say)
PLANS = (("pro", "Pro", 15, 25), ("studio", "Studio", 100, 250))


def what(price) -> str:
    """A price in words: "$15.00 a month"."""
    rec = g(price, "recurring")
    cents = g(price, "unit_amount")
    amount = f"${cents / 100:,.2f}" if isinstance(cents, int) else "no fixed amount"
    return f"{amount} a {g(rec, 'interval')}" if rec is not None else f"{amount}, one-off"


def problem(price, cents: int, interval: str, must_be_active: bool = True) -> str:
    """Why this is not a `cents` USD subscription price billed every
    `interval`, or ""."""
    rec = g(price, "recurring")
    checks = [
        (not must_be_active or g(price, "active") is True, "it is archived"),
        (g(price, "type") == "recurring" and rec is not None, "it is not a subscription price"),
        (g(rec, "interval") == interval and int(g(rec, "interval_count", 1) or 1) == 1,
         f"it is not billed every {interval}"),
        (str(g(price, "currency", "")).lower() == "usd", "it is not in USD"),
        (g(price, "unit_amount") == cents, f"it is {what(price)}"),
    ]
    return next((why for ok, why in checks if not ok), "")


def plan_work(client, env: dict, plan: str, label: str, low: int, old: int) -> dict:
    """What has to happen for one plan. Reads only. Returns
    {sell, keep, product, interval, make, reactivate, kept_subs, done, lines}
    or raises SystemExit with the reason."""
    key = "STRIPE_PRICE_ID_" + plan.upper()
    current, other = env.get(key, ""), env.get(key + "_OLD", "")
    if not current:
        raise SystemExit(f"{key} is not set in .env, so there is no {label} price to start from." + REFUSED)
    try:
        now_price = client.prices.retrieve(current)
    except Exception as exc:
        raise SystemExit(f"Stripe has no price {current} ({type(exc).__name__}). Is STRIPE_SECRET_KEY "
                         f"the key of the account {label} is in?" + REFUSED)
    product = as_id(g(now_price, "product"))
    interval = g(g(now_price, "recurring"), "interval") or ""
    if not product or interval not in ("month", "year"):
        raise SystemExit(f"{key} ({current}) is {what(now_price)}: not a monthly or yearly "
                         "subscription price on a product." + REFUSED)
    if plan == "pro" and interval != "month":
        raise SystemExit(f"{key} ({current}) is billed every {interval}; Pro is monthly." + REFUSED)
    per = "month" if interval == "month" else "year"
    out = {"plan": plan, "label": label, "key": key, "product": product, "interval": interval,
           "old": old, "low": low, "make": False, "reactivate": False, "lines": []}
    say = out["lines"].append

    # Already back up: the price sold is the old one.
    if not problem(now_price, old * 100, interval):
        out.update(sell=current, keep=other, done=True)
        say(f"{label:<9} already ${old} a {per} ({current})")
        out["kept_subs"] = _count(client, other) if other else 0
        return out
    why = problem(now_price, low * 100, interval)
    if why:
        raise SystemExit(f"{key} ({current}) is neither {label}'s ${low} nor its ${old} price billed "
                         f"every {interval}: {why}." + REFUSED)
    say(f"{label:<9} sold now at ${low} a {per} ({current}), on product {product}")

    # The old price: the one .env remembers, else the product's, else made.
    sell = ""
    if other:
        try:
            cand = client.prices.retrieve(other)
        except Exception:
            cand = None
        if cand is not None and not problem(cand, old * 100, interval, must_be_active=False) \
                and as_id(g(cand, "product")) == product:
            sell = other
            if g(cand, "active") is not True:
                out["reactivate"] = True
    if not sell:
        prices = list(g(client.prices.list(params={"product": product, "active": True, "limit": 100}),
                        "data", []) or [])
        good = [as_id(p) for p in prices if not problem(p, old * 100, interval)]
        if len(good) > 1:
            raise SystemExit(f"More than one active ${old}-a-{per} price on {label}'s product "
                             f"({', '.join(good)}). Archive the extra one in Stripe." + REFUSED)
        sell = good[0] if good else ""
    if sell:
        say(f"{'':<9} back to ${old} a {per}: {sell}"
            + (" (archived in Stripe; it is switched back on)" if out["reactivate"] else ""))
    else:
        out["make"] = True
        say(f"{'':<9} back to ${old} a {per}: no such price on the product, so one is made")
    out.update(sell=sell, keep=current, done=False)
    out["kept_subs"] = _count(client, current)
    return out


def _count(client, price: str) -> int:
    try:
        return len(subscriptions_on(client, price))
    except Exception as exc:
        raise SystemExit(f"Could not list the subscriptions on {price} ({type(exc).__name__})." + REFUSED)


def main(argv=None, client=None, env_path: pathlib.Path | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="report only; change nothing")
    args = ap.parse_args(argv)

    env_path = env_path or (ROOT / ".env")
    if not env_path.exists():
        raise SystemExit(f"No .env at {env_path}. Run this from the app's folder on the server." + REFUSED)
    text = env_path.read_text()
    env = env_values(text)
    client = client or _client()

    # Everything is read and checked for BOTH plans before anything is made or
    # written, so a refusal on Studio has not already changed Pro.
    work = [plan_work(client, env, *p) for p in PLANS]
    if work[0]["product"] == work[1]["product"]:
        raise SystemExit("STRIPE_PRICE_ID_PRO and STRIPE_PRICE_ID_STUDIO are prices of the same "
                         "product, so one of them is the wrong price." + REFUSED)
    for w in work:
        for line in w["lines"]:
            print(line)
        per = "month" if w["interval"] == "month" else "year"
        n = w["kept_subs"]
        print(f"{'':<9} {n} live subscription{'s' if n != 1 else ''} on ${w['low']} a {per}: "
              + ("kept at that price, not touched" if n else "nobody to keep"))

    if all(w["done"] for w in work):
        new = text
    else:
        # Stripe first (a price made or switched back on), then .env.
        for w in work:
            if w["done"]:
                continue
            per = "month" if w["interval"] == "month" else "year"
            if w["make"]:
                if args.check:
                    print(f"Stripe    would make {w['label']}'s ${w['old']}-a-{per} USD price")
                    continue
                made = client.prices.create(params={
                    "product": w["product"], "unit_amount": w["old"] * 100, "currency": "usd",
                    "recurring": {"interval": w["interval"], "interval_count": 1},
                    "nickname": f"{w['label']} ${w['old']}"})
                w["sell"] = as_id(made)
                why = problem(made, w["old"] * 100, w["interval"])
                if not w["sell"] or why:
                    raise SystemExit(f"Stripe made a {w['label']} price that is not right "
                                     f"({why or 'no id'}). Check it in the dashboard; .env was not "
                                     "written." + REFUSED.replace("NOTHING", "NOTHING ELSE"))
                print(f"Stripe    made {w['sell']}: ${w['old']} a {per}")
            elif w["reactivate"]:
                if args.check:
                    print(f"Stripe    would switch {w['sell']} back on")
                    continue
                client.prices.update(w["sell"], params={"active": True})
                print(f"Stripe    {w['sell']} switched back on")
        new = text
        for w in work:
            if w["done"] or not w["sell"]:
                continue
            for key, value in ((w["key"], w["sell"]), (w["key"] + "_OLD", w["keep"]),
                               (w["plan"].upper() + "_PRICE", str(w["old"]))):
                new, changed = set_env_line(new, key, value)
                if changed:
                    print(f".env      {'would set' if args.check else 'sets'} {key}={value}")
    # A run that found both already back up still makes sure the words agree.
    for w in work:
        if w["done"]:
            new, changed = set_env_line(new, w["plan"].upper() + "_PRICE", str(w["old"]))
            if changed:
                print(f".env      {'would set' if args.check else 'sets'} {w['plan'].upper()}_PRICE={w['old']}")
    if new == text:
        print(".env      already right")
    elif not args.check:
        backup = write_env(env_path, new)
        print(f".env      written (backup: {backup.name})")

    # The portal offers what is sold.
    if all(w["sell"] for w in work):
        cfgs = list(g(client.billing_portal.configurations.list(params={"active": True, "limit": 100}),
                      "data", []) or [])
        if not cfgs:
            print("Portal    no saved configuration; the app builds one with Pro and Studio on first use.")
        for cid, params, say in portal_changes(cfgs, [(w["product"], w["sell"]) for w in work]):
            if params and not args.check:
                client.billing_portal.configurations.update(cid, params=params)
                say = say.replace("will offer", "now offers")
            print(f"Portal    {cid}: {say}")
    else:
        print("Portal    left as it is until the prices exist.")

    if args.check:
        print("\nChecked only; nothing was changed.")
        return 0
    print("\nDone. New subscribers pay $25 a month for Pro and $250 for Studio; everyone already "
          "subscribed keeps their price.\nRestart the app so every page says so: systemctl restart highlightz")
    return 0


if __name__ == "__main__":
    sys.exit(main())
