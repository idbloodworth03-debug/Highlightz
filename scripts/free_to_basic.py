"""Close the Free plan and sell Basic, $5 a month, in its place (owner,
2026-12-21: "the free tier will be going away after christmas ... Free will
now 5$ a month and the hours things will go away"; 2026-12-26, about the
people already on Free: "give the people using it 2 weeks to keep it free
after that they have to pay").

What this does, once, on the server:
  - makes (or finds) the Stripe product "Highlightz Basic" and its $5-a-month
    USD price;
  - writes to .env, in ONE step with a backup beside it:
       STRIPE_PRICE_ID_BASIC=<that price>
       FREE_CLOSED_AT=<now, unix seconds>
       FREE_WATCH_HOURS_WEEK=0          (the weekly hour meter, off for everyone)
  - makes every saved Customer Portal configuration that lets people switch
    plans offer Basic, Pro and Studio.

What that means once the app restarts (src/billing/plans.py):
  - nobody new starts on Free: an account created from now on picks a plan;
  - every account that already exists keeps Free for 14 days from now
    (FREE_GRACE_DAYS), with no weekly hours, and is told the date on every
    screen. After that its channels are paused (kept, not deleted), its clips
    stay, and it has to pick a plan;
  - every page stops offering a free plan and shows Basic, Pro and Studio.

Run on the server, from /opt/highlightz, then restart the app:
    venv/bin/python scripts/free_to_basic.py --check   # only report
    venv/bin/python scripts/free_to_basic.py           # do it

Stops at the first thing that is not right with NOTHING WAS CHANGED.

THE DATE IS WRITTEN ONCE. A second run never moves FREE_CLOSED_AT (that would
quietly give everybody a different two weeks); it only makes sure the price
and the portal are right. To undo the close, remove the FREE_CLOSED_AT line
from .env by hand and restart: Free is open again, exactly as before.
"""
from __future__ import annotations

import argparse
import importlib.util
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

_spec = importlib.util.spec_from_file_location("prices_back_up", ROOT / "scripts" / "prices_back_up.py")
_B = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_B)
g, as_id, set_env_line, write_env, portal_changes, env_values = (
    _B.g, _B.as_id, _B.set_env_line, _B.write_env, _B.portal_changes, _B.env_values)
problem, what, _client = _B.problem, _B.what, _B._client

REFUSED = "\nNOTHING WAS CHANGED."
PRODUCT_NAME = "Highlightz Basic"
DOLLARS = 5
GRACE_DAYS = 14


def _all(lister, params: dict) -> list:
    """Every item of a Stripe list, across pages."""
    out, after = [], None
    while True:
        p = dict(params, limit=100)
        if after:
            p["starting_after"] = after
        page = lister(params=p)
        data = list(g(page, "data", []) or [])
        out += data
        if not data or not g(page, "has_more"):
            return out
        after = as_id(data[-1])


def find_basic(client) -> tuple[str, str]:
    """(product id, price id) of Basic as it already exists in Stripe; either
    may be "" when it has to be made. Refuses on anything ambiguous."""
    products = [p for p in _all(client.products.list, {"active": True})
                if str(g(p, "name", "")).strip().lower() == PRODUCT_NAME.lower()]
    if len(products) > 1:
        raise SystemExit(f'More than one active Stripe product is called "{PRODUCT_NAME}" '
                         f"({', '.join(as_id(p) for p in products)}). Archive the extra one." + REFUSED)
    if not products:
        return "", ""
    product = as_id(products[0])
    good = [as_id(p) for p in _all(client.prices.list, {"product": product, "active": True})
            if not problem(p, DOLLARS * 100, "month")]
    if len(good) > 1:
        raise SystemExit(f"More than one active ${DOLLARS}-a-month price on {PRODUCT_NAME} "
                         f"({', '.join(good)}). Archive the extra one in Stripe." + REFUSED)
    return product, (good[0] if good else "")


def _when(ts: float) -> str:
    return time.strftime("%B %d, %Y at %H:%M UTC", time.gmtime(ts)).replace(" 0", " ")


def main(argv=None, client=None, env_path: pathlib.Path | None = None, now: float | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="report only; change nothing")
    args = ap.parse_args(argv)

    env_path = env_path or (ROOT / ".env")
    if not env_path.exists():
        raise SystemExit(f"No .env at {env_path}. Run this from the app's folder on the server." + REFUSED)
    text = env_path.read_text()
    env = env_values(text)
    client = client or _client()
    now = time.time() if now is None else now

    # 1. Read everything first: the plans already sold, and Basic if it exists.
    sold = []
    for plan in ("pro", "studio"):
        pid = env.get("STRIPE_PRICE_ID_" + plan.upper(), "")
        if not pid:
            raise SystemExit(f"STRIPE_PRICE_ID_{plan.upper()} is not set in .env. Basic is sold beside "
                             "Pro and Studio, so those have to be in place first." + REFUSED)
        try:
            product = as_id(g(client.prices.retrieve(pid), "product"))
        except Exception as exc:
            raise SystemExit(f"Stripe has no price {pid} ({type(exc).__name__}). Is STRIPE_SECRET_KEY "
                             "the key of the right account?" + REFUSED)
        sold.append((product, pid))

    basic = env.get("STRIPE_PRICE_ID_BASIC", "")
    product = ""
    if basic:
        try:
            price = client.prices.retrieve(basic)
        except Exception as exc:
            raise SystemExit(f"STRIPE_PRICE_ID_BASIC ({basic}) is not a price Stripe knows "
                             f"({type(exc).__name__})." + REFUSED)
        why = problem(price, DOLLARS * 100, "month")
        if why:
            raise SystemExit(f"STRIPE_PRICE_ID_BASIC ({basic}) is not Basic's ${DOLLARS} monthly price: "
                             f"{why}." + REFUSED)
        product = as_id(g(price, "product"))
        print(f"Basic     {basic}: ${DOLLARS} a month (already in .env)")
    else:
        product, basic = find_basic(client)
        if basic:
            print(f"Basic     found {basic}: ${DOLLARS} a month, on product {product}")
    if product and product in (p for p, _ in sold):
        raise SystemExit("Basic's price is on Pro's or Studio's product, so buyers would be shown the "
                         "wrong plan's name. Make it on its own product." + REFUSED)

    try:
        closed = float(env.get("FREE_CLOSED_AT", "") or 0)
    except ValueError:
        raise SystemExit(f"FREE_CLOSED_AT in .env is not a number ({env.get('FREE_CLOSED_AT')!r}). "
                         "Remove that line and run this again." + REFUSED)
    if closed > 0:
        print(f"Free      already closed on {_when(closed)}; the date is not moved")
    else:
        print(f"Free      closes now, {_when(now)}")
    ends = (closed if closed > 0 else now) + GRACE_DAYS * 86400
    print(f"{'':<9} accounts that already exist keep Free until {_when(ends)}")

    # 2. Stripe: the product and the price, when they do not exist yet.
    if not basic:
        if args.check:
            print(f'Stripe    would make {"the product and " if not product else ""}a '
                  f"${DOLLARS}-a-month USD price for {PRODUCT_NAME}")
        else:
            if not product:
                made = client.products.create(params={
                    "name": PRODUCT_NAME,
                    "description": "One channel watched live, with the clips it catches."})
                product = as_id(made)
                if not product:
                    raise SystemExit("Stripe did not return the new product's id." + REFUSED)
                print(f"Stripe    made product {product}: {PRODUCT_NAME}")
            price = client.prices.create(params={
                "product": product, "unit_amount": DOLLARS * 100, "currency": "usd",
                "recurring": {"interval": "month", "interval_count": 1},
                "nickname": f"Basic ${DOLLARS}"})
            basic = as_id(price)
            why = problem(price, DOLLARS * 100, "month")
            if not basic or why:
                raise SystemExit(f"Stripe made a price that is not right ({why or 'no id'}). Check it in "
                                 "the dashboard; .env was not written.")
            print(f"Stripe    made {basic}: ${DOLLARS} a month")

    if args.check and not basic:
        print("\nChecked only; nothing was changed.")
        return 0

    # 3. .env, in one write. The date only if it is not there yet.
    new = text
    wanted = [("STRIPE_PRICE_ID_BASIC", basic), ("FREE_WATCH_HOURS_WEEK", "0")]
    if closed <= 0:
        wanted.insert(1, ("FREE_CLOSED_AT", str(int(now))))
    for key, value in wanted:
        new, changed = set_env_line(new, key, value)
        if changed:
            print(f".env      {'would set' if args.check else 'sets'} {key}={value}")
    if new == text:
        print(".env      already right")
    elif not args.check:
        backup = write_env(env_path, new)
        print(f".env      written (backup: {backup.name})")

    # 4. The portal offers the three plans on sale.
    cfgs = list(g(client.billing_portal.configurations.list(params={"active": True, "limit": 100}),
                  "data", []) or [])
    if not cfgs:
        print("Portal    no saved configuration; the app builds one with all three plans on first use.")
    for cid, params, say in portal_changes(cfgs, [(product, basic)] + sold):
        if params and not args.check:
            client.billing_portal.configurations.update(cid, params=params)
            say = say.replace("will offer", "now offers")
        print(f"Portal    {cid}: {say.replace('Pro and Studio', 'Basic, Pro and Studio')}")

    if args.check:
        print("\nChecked only; nothing was changed.")
        return 0
    print("\nDone. Restart the app so it takes effect: systemctl restart highlightz")
    return 0


if __name__ == "__main__":
    sys.exit(main())
