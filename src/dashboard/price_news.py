"""The new, lower prices, advertised where the holiday sale was (owner,
2026-12-08: "stop advertising the discount code and instead advertise the new
pricing").

SHOWN ONLY WHILE IT IS TRUE. A plan is "new and lower" while it sells for
less than it did (plans.was_price: Pro $15 against $25, Studio $100 against
$250). Those numbers come from PRO_PRICE and STUDIO_PRICE, which the price
scripts write in the same .env write as the Stripe price, so this never
advertises a price nobody is charged. With no lower price there is nothing
here, and the holiday sale's placeholders go to nothing too.

IN THE HOLIDAY LOOK until HOLIDAY_SALE_LAST_DAY (owner, 2026-12-08: "keep
the christmas theme just advertise the new prices instead"): the red ribbon
with its lights, the gift tag, the wrapped present in Pricing, snow, "Happy
holidays", all from holiday_sale.py, with the prices where the code was
(`apply_holiday`). After that day the plain version below takes over.

WHERE, in the sale's own places so the page keeps its proven layout: a bar
above the nav (the nav-height script already measures `.hz-ribbon`), a pill
above the headline, a card at the top of Pricing (id="new-prices"), the first
question in the FAQ, a line in the closing frame, and a line on the plans
page. The pricing columns, the plans page and Settings already strike the old
price beside the new one (api._was_html, /me.was_prices).

Divs and asides only, never a <section>: the page is held to its eight.

THE PRICES GO BACK UP (owner, 2026-12-21). Before PRICE_RISE_DAY every one of
these pieces says so instead (`rise`): Pro and Studio go back to the price
struck beside them, the free plan ends and the smallest plan becomes
FREE_NEXT a month with no weekly hour limit, and a plan bought before that
day keeps its price for as long as it stays subscribed (the owner's promise,
2026-12-21: "Yes, they keep it"; the price scripts must not move them). The
"for good" wording of 2026-12-08 is gone everywhere, rise or not.
"""
from __future__ import annotations

from datetime import date, datetime, timezone

from config.settings import settings

# What the free plan becomes on PRICE_RISE_DAY (owner, 2026-12-21: "Free will
# now 5$ a month").
FREE_NEXT = "$5/month"
FREE_NEXT_SHORT = "$5/mo"
FREE_NEXT_WORDS = "$5 a month"


def rise_at() -> datetime | None:
    """The moment the prices go up: midnight US Pacific at the start of
    PRICE_RISE_DAY. None when the day cannot be read."""
    from src.dashboard.holiday_sale import PACIFIC
    try:
        d = date.fromisoformat(str(settings.price_rise_day or "").strip())
    except ValueError:
        return None
    return datetime(d.year, d.month, d.day, tzinfo=PACIFIC)


def rise(news: dict | None, now: datetime | None = None) -> dict | None:
    """The coming rise, or None. Only while a plan still sells for less than
    it did (`news`): with the prices already back up there is nothing to
    lock in, and the notice would be saying a thing that has happened."""
    at = rise_at()
    now = now or datetime.now(timezone.utc)
    if not news or at is None or now >= at:
        return None
    return {"at": at, "day": f"{at:%B} {at.day}", "day_short": f"{at:%b} {at.day}",
            "left_s": int((at - now).total_seconds())}


def current() -> dict | None:
    """The plans that now sell for less, in the pricing's order, or None."""
    from src.billing.plans import PLAN_LIMITS, SELLABLE_PLANS, price_text, was_price, was_text
    plans = [{"key": k, "label": PLAN_LIMITS[k]["label"],
              "now": price_text(k), "was": was_text(k),
              "now_short": price_text(k, "short"), "was_short": was_text(k, "short"),
              "now_words": price_text(k, "words"), "was_words": was_text(k, "words")}
             for k in SELLABLE_PLANS if was_price(k) is not None]
    return {"plans": plans} if plans else None


def _struck(p: dict, short: bool = False) -> str:
    was, now = (p["was_short"], p["now_short"]) if short else (p["was"], p["now"])
    return (f'{p["label"]} <s><span class="pn-sr">was </span>{was}</s>'
            f'<span class="pn-sr">, now</span> <b>{now}</b>')


def _sentence(news: dict) -> str:
    """"Pro is now $15 a month (it was $25 a month) and Studio ..."."""
    parts = [f'{p["label"]} is now {p["now_words"]} (it was {p["was_words"]})' for p in news["plans"]]
    return " and ".join(parts) if len(parts) < 3 else ", ".join(parts[:-1]) + " and " + parts[-1]


def ribbon(news: dict) -> str:
    first = news["plans"][0]
    return ('<div class="hz-ribbon pn-ribbon">'
            '<a class="hz-ribbon-in" href="#new-prices">'
            '<b class="hz-r-k">New lower prices</b>'
            '<span class="hz-r-long">'
            + ' <span class="pn-dot" aria-hidden="true">&middot;</span> '.join(
                _struck(p, short=True) for p in news["plans"])
            + '</span>'
            f'<span class="hz-r-short">{first["label"]} now <b>{first["now_short"]}</b></span>'
            '<span class="hz-r-go" aria-hidden="true">&rarr;</span></a></div>')


def pieces(news: dict | None) -> dict[str, str]:
    """Placeholder -> markup; every sale placeholder, so none is left behind."""
    keys = ("<!--SALE_HERO-->", "<!--SALE_TAG-->", "<!--SALE_PRICING-->",
            "<!--SALE_PLAN_free-->", "<!--SALE_PLAN_pro-->", "<!--SALE_PLAN_studio-->",
            "<!--SALE_FAQ-->", "<!--SALE_END_K-->", "<!--SALE_END-->", "<!--SALE_FOOT-->",
            "<!--SALE_SCRIPT-->")
    out = dict.fromkeys(keys, "")
    if not news:
        return out
    plans = news["plans"]
    first = plans[0]
    out["<!--SALE_HERO-->"] = (
        '<a class="proof-new pn-new" href="#new-prices"><b>New lower prices </b><span>'
        f'{first["label"]} is now {first["now_short"]}</span> '
        '<span aria-hidden="true">&rarr;</span></a>')
    out["<!--SALE_PRICING-->"] = (
        '<div class="pn-card" id="new-prices">'
        '<div class="pn-card-in">'
        '<p class="pn-k">New lower prices</p>'
        '<h3 class="pn-h">Same plans, lower prices.</h3>'
        '<ul class="pn-list">'
        + "".join(f'<li><span class="pn-name">{p["label"]}</span>'
                  f'<s><span class="pn-sr">was </span>{p["was"]}</s>'
                  f'<span class="pn-sr">, now</span><b>{p["now"]}</b></li>' for p in plans)
        + '</ul>'
        '<p class="pn-p">Everything each plan includes is unchanged. Cancel any time '
        'from the Settings tab.</p></div>'
        f'<a class="btn btn-go btn-lg" href="/login?next={first["key"]}">'
        f'Get {first["label"]} for {first["now_short"]}</a></div>')
    out["<!--SALE_FAQ-->"] = (
        '    <div class="faq-group pn-faq">\n'
        '      <h3 class="faq-h">New prices</h3>\n'
        '      <details class="faq-item" open>\n'
        '        <summary class="faq-q">Did the prices change?</summary>\n'
        f'        <p class="faq-a">Yes, they went down. {_sentence(news)}. Every plan includes '
        'exactly what it did before. If you already pay for one, your next bill is at the '
        'new price, with nothing to do.</p>\n'
        '      </details>\n'
        '    </div>\n')
    out["<!--SALE_END-->"] = (
        '<p class="hz-end-line pn-end"><span>New lower prices:</span> '
        + ' <span aria-hidden="true">&middot;</span> '.join(_struck(p) for p in plans) + '</p>')
    return out


def paywall_pieces(news: dict | None, holiday: bool = False,
                   up: dict | None = None) -> dict[str, str]:
    """The plans page: one line above the plans (the cards strike the old
    price themselves), in the sale's red while the holiday look lasts; the
    coming rise instead while there is one."""
    keys = ["<!--SALE_PAYWALL-->"] + [f"<!--SALE_PAYWALL_{k}-->" for k in ("pro", "studio")]
    out = dict.fromkeys(keys, "")
    if news and up:
        out["<!--SALE_PAYWALL-->"] = (
            f'<p class="sale-top pn-holiday"><b>Prices go up {up["day"]}:</b> '
            + " and ".join(f'{p["label"]} goes back to {p["was_words"]}' for p in news["plans"])
            + f'. Subscribe before then and {_keep(news)} for as long as you stay subscribed. '
            f'The free plan ends that day, and the smallest plan becomes {FREE_NEXT_WORDS}.</p>')
        return out
    if news:
        out["<!--SALE_PAYWALL-->"] = (
            ('<p class="sale-top pn-holiday"><b>Holiday price drop:</b> ' if holiday else
             '<p class="sale-top pn-top"><b>New lower prices:</b> ')
            + "; ".join(_struck(p) for p in news["plans"]) + '.</p>')
    return out


# ── the holiday look (until HOLIDAY_SALE_LAST_DAY) ───────────────────────────

def holiday_ribbon(news: dict, up: dict | None = None) -> str:
    from src.dashboard.holiday_sale import SNOWFLAKE, _days_left
    first = news["plans"][0]
    if up:
        body = (f'<b class="hz-r-k">Prices go up {up["day_short"]}</b>'
                '<span class="hz-r-long">Lock in '
                + ' <span aria-hidden="true">&middot;</span> '.join(
                    f'{p["label"]} <b>{p["now_short"]}</b>' for p in news["plans"])
                + '</span>'
                f'<span class="hz-r-short">{first["label"]} <b>{first["now_short"]}</b> '
                f'until {up["day_short"]}</span>'
                f'<span class="hz-r-more"><span data-hz-days>{_days_left(up["left_s"])}</span></span>')
    else:
        body = ('<b class="hz-r-k">Holiday price drop</b>'
                '<span class="hz-r-long">'
                + ' <span aria-hidden="true">&middot;</span> '.join(_struck(p, short=True) for p in news["plans"])
                + '</span>'
                f'<span class="hz-r-short">{first["label"]} now <b>{first["now_short"]}</b></span>')
    return ('<div class="hz-ribbon hz-only">'
            '<a class="hz-ribbon-in" href="#holiday">' + SNOWFLAKE + body
            + '<span class="hz-r-go" aria-hidden="true">&rarr;</span></a>'
            '<div class="hz-lights" aria-hidden="true">' + "<i></i>" * 96 + '</div>'
            '<span class="hz-sr" aria-live="polite" data-hz-said></span>'
            '</div>')


def _rise_sentence(news: dict, up: dict) -> str:
    """"On December 26, Pro goes back to $25 a month and Studio to $250 a
    year." """
    parts = [f'{p["label"]} {"goes back " if i == 0 else ""}to {p["was_words"]}'
             for i, p in enumerate(news["plans"])]
    said = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]
    return f'On {up["day"]}, {said}.'


def _free_ends(up: dict) -> str:
    return (f'The free plan ends that day: the smallest plan becomes {FREE_NEXT_WORDS}, '
            'and the weekly hour limit and paying by the hour end with it.')


def _keep(news: dict) -> str:
    """"you keep $15 a month or $100 a year" """
    nows = [p["now_words"] for p in news["plans"]]
    return "you keep " + (nows[0] if len(nows) == 1 else ", ".join(nows[:-1]) + " or " + nows[-1])


def rise_pieces(news: dict, up: dict) -> dict[str, str]:
    """The holiday pieces while the prices are about to go back up: each
    says the day, what changes, and that buying before it keeps the price."""
    from src.dashboard.holiday_sale import BOW, HOLLY, SNOWFLAKE, _clock
    out: dict[str, str] = {}
    plans = news["plans"]
    first = plans[0]
    day, short = up["day"], up["day_short"]
    out["<!--SALE_HERO-->"] = (
        f'<a class="proof-new hz-new hz-only" href="#holiday"><b>Prices go up {short} </b><span>'
        f'Lock in {first["label"]} at {first["now_short"]}</span> <span aria-hidden="true">&rarr;</span></a>')
    out["<!--SALE_TAG-->"] = (
        f'<aside class="hz-tag hz-only" aria-label="Prices go up {day}">'
        '<div class="hz-tag-card"><span class="hz-tag-hole" aria-hidden="true"></span>'
        f'<p class="hz-tag-k">{SNOWFLAKE}Until {short}</p>'
        f'<p class="hz-tag-big">{first["now_short"].split("/")[0]}</p>'
        f'<p class="hz-tag-sub">{first["label"]}, a {"year" if first["now"].endswith("year") else "month"}. '
        f'Back to {first["was_short"].split("/")[0]} on {short.replace(" ", "&nbsp;")}.</p>'
        + "".join(f'<div class="hz-tag-code"><span>{p["label"]}</span><b>{p["now_short"]}</b></div>'
                  for p in plans[1:])
        + '<a class="hz-copy" href="#holiday">Lock in your price</a></div></aside>')
    flakes = "".join(
        f'<span class="hz-flake" style="{pos}">{SNOWFLAKE}</span>'
        for pos in ("top:var(--s-5);right:var(--s-7)", "bottom:var(--s-6);right:30%",
                    "top:40%;right:var(--s-5)"))
    rows = "".join(
        f'<div class="hz-deal-code"><span>{p["label"]}</span><b>{p["now_short"]}</b>'
        f'<em>then {p["was_short"]}</em></div>' for p in plans)
    rows += f'<div class="hz-deal-code"><span>Free</span><b>$0</b><em>then {FREE_NEXT_SHORT}</em></div>'
    out["<!--SALE_PRICING-->"] = (
        '<div class="hz-deal hz-only" id="holiday">' + BOW + flakes
        + '<div class="hz-deal-in">'
        '<p class="hz-deal-script">' + HOLLY + 'Happy holidays</p>'
        f'<h3 class="hz-deal-h">Lock in today&rsquo;s prices before {day}.</h3>'
        f'<p class="hz-deal-p">{_rise_sentence(news, up)} {_free_ends(up)} Subscribe before then '
        f'and <b>{_keep(news)} for as long as you stay subscribed</b>.</p>'
        f'<div class="hz-deal-row hz-rise-row">{rows}</div>'
        '<div class="hz-deal-row">'
        f'<a class="btn btn-go btn-lg" href="/login?next={first["key"]}">'
        f'Lock in {first["label"]} at {first["now_short"]}</a></div>'
        f'<p class="hz-deal-fine">Today&rsquo;s prices end at midnight Pacific time going into {day}. '
        'Already paying for Pro or Studio? Your price stays where it is. '
        'Cancel from the Settings tab whenever you like.</p>'
        '</div>' + _clock(up["left_s"], "Time left before prices go up") + '</div>')
    for p in plans:
        out[f"<!--SALE_PLAN_{p['key']}-->"] = (
            '<p class="hz-plan hz-only"><span class="hz-plan-k">Holiday</span>'
            f'<span><b>{p["now_short"]}</b> until {short}, then {p["was_short"]}</span></p>')
    out["<!--SALE_PLAN_free-->"] = (
        f'<p class="hz-plan hz-only"><span class="hz-plan-k">Ends {short}</span>'
        f'<span>Then <b>{FREE_NEXT_SHORT}</b>, no hour limit</span></p>')
    out["<!--SALE_FAQ-->"] = (
        '    <div class="faq-group hz-faq hz-only">\n'
        f'      <h3 class="faq-h">Prices go up {day}</h3>\n'
        '      <details class="faq-item" open>\n'
        '        <summary class="faq-q">Are the prices changing?</summary>\n'
        f'        <p class="faq-a">Yes. {_rise_sentence(news, up)} {_free_ends(up)} '
        f'Subscribe before then and {_keep(news)} for as long as you stay subscribed. '
        'If you already pay for Pro or Studio, your price does not change.</p>\n'
        '      </details>\n'
        '    </div>\n')
    out["<!--SALE_END-->"] = (
        f'<p class="hz-end-line hz-only"><span>Prices go up {short}:</span> lock in '
        + ' <span aria-hidden="true">&middot;</span> '.join(
            f'{p["label"]} <b>{p["now_short"]}</b>' for p in plans) + '</p>')
    return out


def holiday_pieces(news: dict, end, up: dict | None = None) -> dict[str, str]:
    """The holiday sale's pieces, each saying the new prices where it said
    the code; with `up`, the coming rise instead, with a countdown to it."""
    from src.dashboard.holiday_sale import BOW, HOLLY, SCRIPT, SNOWFLAKE
    out = pieces(None)
    plans = news["plans"]
    first = plans[0]
    rest = plans[1:]
    if up:
        out.update(rise_pieces(news, up))
        out["<!--SALE_END_K-->"] = '<p class="hz-end-k hz-only">Happy holidays</p>'
        out["<!--SALE_FOOT-->"] = '<span class="hz-foot hz-only">Happy holidays from Highlightz</span>'
        # A tab left open takes the notice down at the rise, the moment the
        # server stops sending it.
        stop = min(end, up["at"]) if end is not None else up["at"]
        out["<!--SALE_SCRIPT-->"] = SCRIPT.replace("__END_MS__", str(int(stop.timestamp() * 1000)))
        return out
    out["<!--SALE_HERO-->"] = (
        '<a class="proof-new hz-new hz-only" href="#holiday"><b>Holiday price drop </b><span>'
        f'{first["label"]} is now {first["now_short"]}</span> <span aria-hidden="true">&rarr;</span></a>')
    out["<!--SALE_TAG-->"] = (
        '<aside class="hz-tag hz-only" aria-label="Holiday price drop">'
        '<div class="hz-tag-card"><span class="hz-tag-hole" aria-hidden="true"></span>'
        '<p class="hz-tag-k">' + SNOWFLAKE + 'Holiday price drop</p>'
        f'<p class="hz-tag-big">{first["now_short"].split("/")[0]}</p>'
        f'<p class="hz-tag-sub">{first["label"]}, a {"year" if first["now"].endswith("year") else "month"}. '
        f'It was {first["was_short"].split("/")[0]}.</p>'
        + "".join(f'<div class="hz-tag-code"><span>{p["label"]}</span><b>{p["now_short"]}</b></div>'
                  for p in rest)
        + '<a class="hz-copy" href="#holiday">See the new prices</a></div></aside>')
    flakes = "".join(
        f'<span class="hz-flake" style="{pos}">{SNOWFLAKE}</span>'
        for pos in ("top:var(--s-5);right:var(--s-7)", "bottom:var(--s-6);right:30%",
                    "top:40%;right:var(--s-5)"))
    out["<!--SALE_PRICING-->"] = (
        '<div class="hz-deal hz-only" id="holiday">' + BOW + flakes
        + '<div class="hz-deal-in">'
        '<p class="hz-deal-script">' + HOLLY + 'Happy holidays</p>'
        '<h3 class="hz-deal-h">New lower prices.</h3>'
        f'<p class="hz-deal-p">{_sentence(news)}. Everything each plan includes is unchanged, '
        'and you can cancel from the Settings tab whenever you like.</p>'
        '<div class="hz-deal-row">'
        + "".join(f'<div class="hz-deal-code"><span>{p["label"]}</span>'
                  f'<s><span class="pn-sr">was </span>{p["was_short"]}</s>'
                  f'<span class="pn-sr">, now</span><b>{p["now_short"]}</b></div>' for p in plans)
        + f'<a class="btn btn-go btn-lg" href="/login?next={first["key"]}">'
        f'Get {first["label"]} for {first["now_short"]}</a></div>'
        '<p class="hz-deal-fine">If you already pay for Pro or yearly Studio, your next bill '
        'is at the new price.</p>'
        '</div></div>')
    for p in plans:
        out[f"<!--SALE_PLAN_{p['key']}-->"] = (
            '<p class="hz-plan hz-only"><span class="hz-plan-k">Holiday</span>'
            '<span>New lower price</span></p>')
    out["<!--SALE_FAQ-->"] = (
        '    <div class="faq-group hz-faq hz-only">\n'
        '      <h3 class="faq-h">Holiday price drop</h3>\n'
        '      <details class="faq-item" open>\n'
        '        <summary class="faq-q">Did the prices change?</summary>\n'
        f'        <p class="faq-a">Yes, they went down. {_sentence(news)}. '
        'Every plan includes exactly what it did before. If you already pay for Pro or yearly '
        'Studio, your next bill is at the new price, with nothing to do.</p>\n'
        '      </details>\n'
        '    </div>\n')
    out["<!--SALE_END_K-->"] = '<p class="hz-end-k hz-only">Happy holidays</p>'
    out["<!--SALE_END-->"] = (
        '<p class="hz-end-line hz-only"><span>New lower prices:</span> '
        + ' <span aria-hidden="true">&middot;</span> '.join(_struck(p) for p in plans) + '</p>')
    out["<!--SALE_FOOT-->"] = '<span class="hz-foot hz-only">Happy holidays from Highlightz</span>'
    out["<!--SALE_SCRIPT-->"] = SCRIPT.replace("__END_MS__", str(int(end.timestamp() * 1000)))
    return out


def apply_holiday(html: str, news: dict, end, up: dict | None = None) -> str:
    from src.dashboard.holiday_sale import STYLE as HOLIDAY_STYLE
    for k, v in holiday_pieces(news, end, up).items():
        html = html.replace(k, v)
    return html.replace("</head>\n<body>",
                        HOLIDAY_STYLE + HOLIDAY_EXTRA + "\n</head>\n<body class=\"hz-sale\">\n"
                        + holiday_ribbon(news, up), 1)


# The prices on the holiday colours: struck in the cream, the new price white.
HOLIDAY_EXTRA = """<style>
  .pn-sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
  .hz-ribbon-in s,.hz-deal-code s,.hz-end-line s{color:rgba(255,227,163,.7);
    text-decoration-color:var(--cream);text-decoration-thickness:2px}
  .hz-ribbon-in .hz-r-long b,.hz-ribbon-in .hz-r-short b{color:#fff}
  .hz-deal-code s{font-family:var(--mono);font-size:16px}
  .hz-end-line b{color:#fff;font-weight:600}
  .hz-tag a.hz-copy{text-decoration:none}
  /* The rise: today's price, then what it goes back to. */
  .hz-rise-row{gap:var(--s-3)}
  .hz-deal-code em{font-style:normal;font-family:var(--mono);font-size:12px;letter-spacing:.06em;
    color:rgba(255,227,163,.8);white-space:nowrap}
  .hz-r-more [data-hz-days]{white-space:nowrap}
  .hz-rise-row .hz-deal-code{flex-wrap:wrap;row-gap:0;max-width:100%}
  @media(max-width:700px){
    .hz-deal-code b{font-size:18px;letter-spacing:.02em}
    .hz-deal-code span{letter-spacing:.06em}
    .hz-deal-code s{font-size:14px}
  }
</style>"""


def note(news: dict | None) -> str:
    """The plans page's small print: the new prices in one sentence, or ""."""
    return (_sentence(news) + ".") if news else ""


def apply(html: str, news: dict) -> str:
    for k, v in pieces(news).items():
        html = html.replace(k, v)
    return html.replace("</head>\n<body>",
                        STYLE + "\n</head>\n<body class=\"hz-sale pn\">\n" + ribbon(news), 1)


# On the spacing scale, whole-pixel sizes, the duration tokens: the rules
# tests/test_design_tokens.py holds the page to. The bar is the page's own
# near-black with the orange for its words (ember on #0A0A0C well over 7:1).
STYLE = """<style>
  /* ══ NEW LOWER PRICES (src/dashboard/price_news.py) ══ */
  :root{--sale-h:40px}
  .hz-sale .nav{top:var(--sale-h)}
  .hz-sale .proof-in{padding-top:calc(clamp(112px,18vh,180px) + var(--sale-h))}
  #new-prices{scroll-margin-top:calc(var(--nav-h) + 48px)}
  .pn-sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}

  .hz-ribbon{position:fixed;top:0;left:0;right:0;z-index:61;background:#0A0A0C;
    border-bottom:1px solid rgba(247,167,69,.35)}
  .hz-ribbon-in{display:flex;align-items:center;justify-content:center;flex-wrap:wrap;
    gap:var(--s-1) var(--s-3);min-height:40px;padding:var(--s-2) var(--s-4);font-family:var(--mono);
    font-size:12px;letter-spacing:.12em;text-transform:uppercase;line-height:1.4;text-align:center;
    color:#F2EAF7;text-decoration:none}
  .hz-ribbon-in .hz-r-k{color:var(--ember);font-weight:600}
  .hz-ribbon-in s{color:#9C90A6;text-decoration-color:var(--ember);text-decoration-thickness:2px}
  .hz-ribbon-in b{color:#fff;font-weight:600}
  .pn-dot{color:#9C90A6}
  .hz-r-go{display:inline-block;transition:transform var(--dur-fast) var(--ease)}
  .hz-ribbon-in:hover .hz-r-go{transform:translateX(4px)}
  .hz-ribbon-in:focus-visible{outline:2px solid var(--ember);outline-offset:-4px}
  .hz-r-short{display:none}
  @media(max-width:700px){
    .hz-ribbon-in{letter-spacing:.06em;gap:var(--s-1) var(--s-2);padding:var(--s-2) var(--s-3)}
  }
  @media(max-width:640px){
    .hz-r-long{display:none}
    .hz-r-short{display:inline}
  }

  .proof-new.pn-new b{color:var(--ember)}
  @media(max-width:520px){ .proof-new.pn-new{display:none} }

  /* The card at the top of Pricing. */
  .pn-card{display:flex;flex-wrap:wrap;align-items:flex-end;justify-content:space-between;
    gap:var(--s-6);margin:var(--s-7) 0 var(--s-8);padding:var(--s-7);border-radius:8px;
    background:#0A0A0C;color:rgba(242,234,247,.86);border-top:4px solid var(--ember)}
  .pn-card-in{min-width:0;flex:1 1 360px}
  .pn-k{margin:0;font-family:var(--mono);font-size:12px;font-weight:600;letter-spacing:.14em;
    text-transform:uppercase;color:var(--ember)}
  .light .pn-card .pn-h{margin:var(--s-2) 0 0;font-family:var(--sans);font-weight:800;
    font-size:clamp(32px,4.4vw,56px);line-height:1;letter-spacing:-.04em;color:#fff}
  .pn-list{list-style:none;margin:var(--s-5) 0 0;padding:0}
  .pn-list li{display:flex;flex-wrap:wrap;align-items:baseline;gap:var(--s-3);padding:var(--s-2) 0;
    border-top:1px solid rgba(242,234,247,.12);font-family:var(--mono);font-size:16px}
  .pn-name{min-width:72px;color:rgba(242,234,247,.86)}
  .pn-list s{color:#9C90A6;text-decoration-color:var(--ember);text-decoration-thickness:2px}
  .pn-list b{font-weight:600;font-size:24px;color:#fff}
  .pn-p{margin:var(--s-4) 0 0;max-width:var(--measure);font-size:16px;line-height:1.55;
    color:rgba(242,234,247,.8)}
  @media(max-width:700px){
    .pn-card{padding:var(--s-6) var(--s-5)}
    .pn-list li{flex-wrap:nowrap;gap:var(--s-2);font-size:14px}
    .pn-name{min-width:56px}
    .pn-list b{font-size:20px;white-space:nowrap}
    .pn-list s{white-space:nowrap}
  }

  .hz-end-line{display:flex;flex-wrap:wrap;align-items:center;gap:var(--s-2);margin:var(--s-5) 0 0;
    font-family:var(--mono);font-size:12px;letter-spacing:.08em;text-transform:uppercase;
    color:rgba(255,255,255,.8)}
  .hz-end-line s{color:rgba(255,255,255,.55);text-decoration-color:var(--ember)}
  .hz-end-line b{color:#fff;font-weight:600}
</style>"""
