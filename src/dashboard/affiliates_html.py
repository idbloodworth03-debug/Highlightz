"""Renders /affiliates, the affiliate programme's public page (owner,
2026-12-16: "Build affiliate page", after "a public affiliate page with a
recurring commission").

The terms come from src/auth/affiliates.py (COMMISSION_PCT, COMMISSION_MONTHS,
PAYOUT_MIN, PAYOUT_METHOD) and the Pro price from src/billing/plans.py, so the
page, the portal and the admin estimate can never disagree. Same building as
/compare: tutorial_html's design system, the bar fixed over the top, a black
hero, paper for the reading, a black close, the one-row footer.

TWO RULES, as on the other public pages: no f-strings around CSS or JS, and no
backslashes in embedded JS.
"""

from __future__ import annotations


def _free_closed() -> bool:
    """Free has closed (2026-12-26, plans.free_closed)."""
    from src.billing.plans import free_closed
    return free_closed()


def _entry_price() -> str:
    from src.billing.plans import ENTRY_PLAN, price_text
    return price_text(ENTRY_PLAN, "words")

from html import escape

from src.auth import affiliates as A
from src.dashboard.tutorial_html import BASE_CSS

def _title() -> str:
    return "Highlightz affiliates: earn %d%% for %d months" % (A.COMMISSION_PCT, A.COMMISSION_MONTHS)


def _desc() -> str:
    return ("Share your Highlightz link and earn %d%% of every subscription you bring in, "
            "every month for each account's first %d months. Free to join, your link in "
            "under a minute, paid monthly." % (A.COMMISSION_PCT, A.COMMISSION_MONTHS))


def _pro_price() -> int:
    from src.billing.plans import PLAN_LIMITS
    return int(PLAN_LIMITS["pro"]["price"])


_CSS = BASE_CSS + """
  /* ── affiliate-specific ──────────────────────────────────────────────── */
  .af-hero{background:#000;color:var(--white);padding:calc(var(--nav-h) + var(--s-8)) 0 var(--s-9)}
  .af-hero .k{color:var(--ember)}
  .af-hero h1{font-size:clamp(40px,5.6vw,84px);max-width:15ch;margin-top:var(--s-4);color:var(--white)}
  .af-hero .lead{margin:var(--s-5) 0 0;font-size:clamp(16px,1.4vw,19px);line-height:1.5;
    color:rgba(255,255,255,.72);max-width:var(--measure)}
  .af-hero .act{margin-top:var(--s-6);display:flex;gap:var(--s-4);flex-wrap:wrap;align-items:center}
  .af-figs{margin-top:var(--s-8);display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:var(--s-6);max-width:880px}
  .af-fig b{display:block;font-family:var(--mono);font-weight:600;font-size:clamp(36px,4.6vw,64px);
    line-height:1;letter-spacing:-.04em;color:var(--ember)}
  .af-fig span{display:block;margin-top:var(--s-3);font-family:var(--mono);font-size:12px;
    letter-spacing:.14em;text-transform:uppercase;color:rgba(255,255,255,.62)}
  .af-sec{padding:var(--s-9) 0 0}
  .af-sec .k{color:var(--paper-ink-3)}
  .af-sec h2{font-size:clamp(28px,3.4vw,44px);max-width:18ch;margin-top:var(--s-4);color:var(--paper-ink)}
  .af-sec .lead{margin:var(--s-4) 0 0;font-size:17px;line-height:1.55;color:var(--paper-ink-2);max-width:var(--measure)}
  .af-grid{margin-top:var(--s-6);display:grid;grid-template-columns:repeat(3,minmax(0,1fr));column-gap:clamp(24px,4vw,56px)}
  .af-grid.two{grid-template-columns:repeat(2,minmax(0,1fr))}
  .af-pt{display:grid;grid-template-columns:40px minmax(0,1fr);gap:var(--s-3);padding:var(--s-5) 0;
    border-top:1px solid var(--paper-hair)}
  .af-pt .n{font-family:var(--mono);font-weight:600;font-size:14px;color:#9A5600;padding-top:4px}
  .af-pt b{display:block;font-size:18px;line-height:1.3;color:var(--paper-ink);margin-bottom:var(--s-2)}
  .af-pt span{color:var(--paper-ink-2);font-size:15px;line-height:1.55}
  .af-math{margin-top:var(--s-9);background:#000;color:var(--white);padding:var(--s-9) 0}
  .af-math .k{color:var(--ember)}
  .af-math h2{font-size:clamp(28px,3.6vw,52px);max-width:20ch;margin-top:var(--s-4);color:var(--white)}
  .af-math p{margin-top:var(--s-4);color:rgba(255,255,255,.72);font-size:clamp(16px,1.3vw,18px);line-height:1.55;max-width:var(--measure)}
  .af-math p:first-of-type{margin-top:var(--s-6)}
  .af-math .big{font-family:var(--mono);color:var(--ember);font-weight:600}
  .af-rules{margin-top:var(--s-5);max-width:var(--measure)}
  .af-rules li{padding:var(--s-3) 0;border-top:1px solid var(--paper-hair);color:var(--paper-ink-2);font-size:15px;line-height:1.55;list-style:none}
  .af-rules{padding:0}
  .af-faq{padding-bottom:var(--s-9)}
  .af-faq .faqs{margin-top:var(--s-6);max-width:var(--measure)}
  .closer{background:#000;color:var(--white);padding:var(--s-9) 0}
  .closer h2{font-size:clamp(32px,4.6vw,64px);max-width:14ch;color:var(--white)}
  .closer p{margin:var(--s-5) 0 0;color:rgba(255,255,255,.72);font-size:clamp(16px,1.4vw,19px);line-height:1.5;max-width:var(--measure)}
  .closer .act{margin-top:var(--s-6);display:flex;gap:var(--s-4);flex-wrap:wrap;align-items:center}
  .closer .note{margin-top:var(--s-4);font-family:var(--mono);font-size:12px;letter-spacing:.08em;
    text-transform:uppercase;color:rgba(255,255,255,.62)}
  @media(max-width:860px){
    .af-grid,.af-grid.two{grid-template-columns:minmax(0,1fr)}
    .af-figs{grid-template-columns:minmax(0,1fr);gap:var(--s-5)}
  }
"""

_JS = """
(function(){
  var nav = document.querySelector('.nav'), root = document.documentElement, last = 0;
  function measure(){
    if (!nav) return;
    var h = Math.round(nav.getBoundingClientRect().height);
    if (h && h !== last){ last = h; root.style.setProperty('--nav-h', h + 'px'); }
  }
  measure();
  window.addEventListener('resize', measure, { passive: true });
  if (nav && 'ResizeObserver' in window) new ResizeObserver(measure).observe(nav);
})();
"""


def _points(rows, cls="af-grid") -> str:
    return ('<div class="' + cls + '">' + "".join(
        '<div class="af-pt"><span class="n">' + escape(n) + "</span><div><b>" + escape(t)
        + "</b><span>" + escape(d) + "</span></div></div>" for n, t, d in rows) + "</div>")


def _faq(rows) -> str:
    return '<div class="faqs">' + "".join(
        '<details class="faq-item"><summary class="faq-q">' + escape(q)
        + '</summary><div class="faq-a">' + escape(a) + "</div></details>" for q, a in rows) + "</div>"


def render(signed_in: bool = False) -> str:
    pct, months, pmin, method = A.COMMISSION_PCT, A.COMMISSION_MONTHS, A.PAYOUT_MIN, A.PAYOUT_METHOD
    pro = _pro_price()
    per_month = 10 * pro * pct / 100
    per_year = per_month * months
    money = lambda v: ("$%d" % v) if float(v).is_integer() else ("$%.2f" % v)
    cta = "/portal" if signed_in else "/login?next=affiliate"
    cta_txt = "Get your link" if signed_in else "Get your link, free"

    steps = [
        ("01", "Get your link", "Sign in with Twitch or Kick and pick your code. Your link is highlightz.app/r/yourcode, ready in under a minute."),
        ("02", "Share it", "In your video descriptions, your Discord, your bio, your clipping guides. Anyone who signs up through it is yours for good: first link wins."),
        ("03", "Get paid every month", "%d%% of every payment from the accounts you bring in, for their first %d months. Sent by %s once you are owed %s or more." % (pct, months, method, money(pmin))),
    ]
    who = [
        ("01", "Clipping creators", "You make videos about clipping, editing or making money from clips. Your audience is already looking for a tool like this."),
        ("02", "Discord and community owners", "You run a server for clippers or streamers. One pinned link, and every member who upgrades pays you."),
        ("03", "Streamers", "Your clippers need something that catches your moments live. Point them here and earn on every one who upgrades."),
    ]
    pitch = [
        ("01", "It watches live", "Twitch and Kick channels, live, scored by a transparent formula: chat, audio and viewers against each channel's own normal."),
        ("02", "One tap to post", "The moment lands in a review queue. Approve it, and it posts to YouTube Shorts by itself."),
        (("03", "Easy to say yes to", "Plans start at " + _entry_price() + ", and the first VOD scan is free, so your audience can see it work before paying. Pro is " + money(pro) + " a month when they want more.")
         if _free_closed() else
         ("03", "Free to start", "A free plan with no card, so saying yes costs your audience nothing. Pro is " + money(pro) + " a month when they want more.")),
        ("04", "Your live numbers", "A dashboard that shows your signups, who is paying and what you have earned, the moment it happens."),
    ]
    rules = [
        "Commission is %d%% of each subscription payment (Pro and Studio) from an account that signed up through your link or typed your code, for that account's first %d months of paying." % (pct, months),
        "First touch wins: an account that arrived through your link stays yours, even if it later clicks someone else's.",
        "Your earnings show as an estimate in your dashboard. Before each payout they are checked against real payments; discounts, refunds and chargebacks come off.",
        "Payouts go out monthly by %s once you are owed %s or more. Add your %s email in your dashboard." % (method, money(pmin), method),
        "No self-referrals, fake accounts, spam or misleading claims, and no paid search ads on the Highlightz name. Commission from any of these is void.",
        "We may change these terms; changes apply to new payments from the date they are posted here.",
    ]
    faq = [
        ("Who can join?", "Anyone with a Highlightz account, " + ("with or without a plan" if _free_closed() else "including the free plan") + ". Sign in, pick a code, and your link works straight away."),
        ("How much can I earn?", "%d%% of what each person you bring in pays, every month for their first %d months. Ten people on Pro is %s a month, %s over their first year." % (pct, months, money(per_month), money(per_year))),
        ("When and how do I get paid?", "Monthly, by %s, once you are owed %s or more. Add your %s email in your affiliate dashboard." % (method, money(pmin), method)),
        ("How is a referral counted?", "When someone opens your link (or types your code) before they sign up. The first link they used is the one that counts, permanently."),
        ("Do I need to be a paying customer?", ("No. An account with no plan can be an affiliate. " if _free_closed() else "No. Free accounts can be affiliates. ") + "It helps to have used the product, so you can show it honestly."),
        ("Where do I see my numbers?", "In your affiliate dashboard: signups, how many connected a channel, how many are paying, and your estimated earnings."),
    ]
    return (
"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>""" + escape(_title()) + """</title>
<meta name="description" content=\"""" + escape(_desc()) + """\">
<link rel="icon" type="image/png" href="/static/icon.png">
<link rel="canonical" href="https://highlightz.app/affiliates">
<meta name="robots" content="max-image-preview:large">
<link rel="preload" href="/static/fonts/sora-var.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/static/fonts/plexmono-600.woff2" as="font" type="font/woff2" crossorigin>
<meta property="og:type" content="website">
<meta property="og:site_name" content="Highlightz">
<meta property="og:url" content="https://highlightz.app/affiliates">
<meta property="og:title" content=\"""" + escape(_title()) + """\">
<meta property="og:description" content=\"""" + escape(_desc()) + """\">
<meta property="og:image" content="https://highlightz.app/static/og-card-v6.png">
<meta property="og:image:type" content="image/png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content=\"""" + escape(_title()) + """\">
<meta name="twitter:description" content=\"""" + escape(_desc()) + """\">
<meta name="twitter:image" content="https://highlightz.app/static/og-card-v6.png">
<link rel="alternate" type="text/markdown" href="https://highlightz.app/llms.txt" title="Highlightz for language models">
<style>""" + _CSS + """</style>
</head>
<body>

<nav class="nav">
  <a href="/" class="nav-logo"><img src="/static/logo-mark.png" alt=""><span>Highlightz</span></a>
  <div class="nav-links">
    <a href="/#catches" class="nav-link">What it catches</a>
    <a href="/#score" class="nav-link">How it scores</a>
    <a href="/#watch" class="nav-link">Channels</a>
    <a href="/#pricing" class="nav-link">Pricing</a>
    <a href="/#faq" class="nav-link">FAQ</a>
    <a href="/tutorial" class="nav-link">Tutorial</a>
    <a href="/compare" class="nav-link">Compare</a>
    <a href="/blog" class="nav-link">Blog</a><!--NAV_CAMPAIGNS-->
  </div>
  <div class="nav-right">
    <a href="/login" class="nav-link">Sign in</a>
    <a href="/login" class="btn btn-go">Get started</a>
  </div>
</nav>

<main id="main">
<header class="af-hero">
  <div class="wrap">
    <div class="k">Affiliate program</div>
    <h1 class="disp">Earn """ + str(pct) + """% of every subscription you bring in.</h1>
    <p class="lead">Share your link. Every account that signs up through it and pays earns you """ + str(pct) + """% of what they pay, every month for their first """ + str(months) + """ months. Free to join, and your link is ready in under a minute.</p>
    <div class="act">
      <a href=\"""" + cta + """\" class="btn btn-go btn-lg">""" + escape(cta_txt) + """</a>
      <a href="#how" class="btn btn-ghost btn-lg">How it works</a>
    </div>
    <div class="af-figs">
      <div class="af-fig"><b>""" + str(pct) + """%</b><span>of every payment</span></div>
      <div class="af-fig"><b>""" + str(months) + """ mo</b><span>per account you bring</span></div>
      <div class="af-fig"><b>""" + escape(money(pmin)) + """</b><span>payout minimum, monthly</span></div>
    </div>
  </div>
</header>

<section class="af-sec" id="how" aria-labelledby="how-h">
  <div class="wrap">
    <div class="k">How it works</div>
    <h2 class="disp" id="how-h">Three steps, no application.</h2>
    """ + _points(steps) + """
  </div>
</section>

<section class="af-math" aria-labelledby="math-h">
  <div class="wrap">
    <div class="k">The math</div>
    <h2 class="disp" id="math-h">Ten people on Pro pays you <span class="big">""" + escape(money(per_month)) + """</span> a month.</h2>
    <p>Pro is """ + escape(money(pro)) + """ a month. """ + str(pct) + """% of that is """ + escape(money(pro * pct / 100)) + """ for every person, every month, for their first """ + str(months) + """ months.</p>
    <p>Bring in ten and that is """ + escape(money(per_month)) + """ a month, <span class="big">""" + escape(money(per_year)) + """</span> over their first year. A hundred is ten times that. There is no cap.</p>
  </div>
</section>

<section class="af-sec" aria-labelledby="who-h">
  <div class="wrap">
    <div class="k">Who it is for</div>
    <h2 class="disp" id="who-h">You already talk to clippers.</h2>
    """ + _points(who) + """
  </div>
</section>

<section class="af-sec" aria-labelledby="what-h">
  <div class="wrap">
    <div class="k">What you are recommending</div>
    <h2 class="disp" id="what-h">An easy yes for your audience.</h2>
    <p class="lead">Highlightz catches the moments on live streams so clippers do not have to scrub for hours.</p>
    """ + _points(pitch, "af-grid two") + """
  </div>
</section>

<section class="af-sec" aria-labelledby="rules-h">
  <div class="wrap">
    <div class="k">The terms</div>
    <h2 class="disp" id="rules-h">The short version of the fine print.</h2>
    <ul class="af-rules">""" + "".join("<li>" + escape(r) + "</li>" for r in rules) + """</ul>
  </div>
</section>

<section class="af-sec af-faq" aria-labelledby="faq-h">
  <div class="wrap">
    <div class="k">Questions</div>
    <h2 class="disp" id="faq-h">Before you share it</h2>
    """ + _faq(faq) + """
  </div>
</section>

<section class="closer">
  <div class="wrap">
    <h2 class="disp">Your link is one minute away.</h2>
    <p>Sign in, pick your code, and start sharing. Your dashboard shows every signup and every payment as it happens.</p>
    <div class="act">
      <a href=\"""" + cta + """\" class="btn btn-go btn-lg">""" + escape(cta_txt) + """</a>
      <a href="/" class="btn btn-ghost btn-lg">See the product</a>
    </div>
    <div class="note">""" + str(pct) + """% for """ + str(months) + """ months &middot; paid monthly by """ + escape(method) + """</div>
  </div>
</section>

</main>

<footer class="footer">
  <img src="/static/logo-mark.png" alt="Highlightz" width="374" height="501">
  <nav aria-label="Site"><a href="/tutorial">Tutorial</a><a href="/compare">Compare</a><a href="/blog">Blog</a><!--FOOT_CAMPAIGNS--><a href="/twitch-clipping-bot">Clipping bot</a><a href="/tos">Terms of Service</a><a href="/privacy">Privacy Policy</a><a href="/cookies">Cookie Policy</a><a href="/opt-out">Streamer Opt-Out</a></nav>
  <span class="fl">&copy; 2026 ANTI Technology LLC</span>
</footer>

<script>""" + _JS + """</script>
</body>
</html>""")
