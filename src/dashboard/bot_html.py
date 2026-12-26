"""Renders the "clipping bot" search pages from src/dashboard/bot_content.py:
/twitch-clipping-bot, /kick-clipping-bot and /auto-clipper.

Another room in the same building as /compare: its stylesheet (which is the
landing page's system), its bar, its black hero and close, its footer. The
claims live in bot_content; this module only lays them out.

TWO RULES, same as the tutorial and /compare and for the same reasons:
  * No f-strings around CSS or JS — both are full of braces.
  * No backslashes in embedded JS — Python parses this file before the browser
    sees it, so an escape here is not the one that reaches the page.
"""

from __future__ import annotations

import json
import re
from html import escape

from src.dashboard import bot_content as B
from src.dashboard.compare_html import _CSS as COMPARE_CSS, _JS

_CSS = COMPARE_CSS + """
  /* ── the clipping-bot pages ──────────────────────────────────────────── */
  .bot-hero .lead{max-width:var(--measure)}
  .bot-hero .act{margin-top:var(--s-6);display:flex;gap:var(--s-4);flex-wrap:wrap;align-items:center}
  .bot-hero .note{margin-top:var(--s-4);font-family:var(--mono);font-size:12px;letter-spacing:.08em;
    text-transform:uppercase;color:rgba(255,255,255,.62)}
  .bot-shots{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:var(--s-6);margin-top:var(--s-6)}
  .bot-shots .tm{margin:0;max-width:none}
  .bot-rel{margin-top:var(--s-6);max-width:var(--measure)}
  .bot-rel a{display:flex;justify-content:space-between;gap:var(--s-4);padding:var(--s-4) 0;
    border-top:1px solid var(--paper-hair);color:var(--paper-ink);font-size:17px;font-weight:600}
  .bot-rel a:last-child{border-bottom:1px solid var(--paper-hair)}
  .bot-rel a span{color:var(--ember)}
  .bot-faq .faq-a a{color:var(--paper-ink);border-bottom:1px solid var(--paper-hair)}
  @media (max-width:900px){
    .bot-shots{grid-template-columns:minmax(0,1fr)}
  }
"""

# Answers may carry the <a> links bot_content writes, and nothing else.
_LINK = re.compile(r'<a href="(/[a-z0-9/#-]*)">([^<]+)</a>')


def _answer(text: str) -> str:
    """Escape an answer, then let its own internal links back through."""
    out = escape(text)
    return re.sub(r'&lt;a href=&quot;(/[a-z0-9/#-]*)&quot;&gt;([^&<]+)&lt;/a&gt;',
                  lambda m: '<a href="' + m.group(1) + '">' + m.group(2) + "</a>", out)


def _plain(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text)


def _steps(slug: str) -> str:
    return "".join(
        '<div class="wpt"><span class="n">' + format(i + 1, "02d") + "</span><div><b>"
        + escape(t) + "</b><span>" + escape(d) + "</span></div></div>"
        for i, (t, d) in enumerate(B.steps(slug)))


def _versus(slug: str) -> str:
    kicker, title, points = B.versus(slug)
    return ('<div class="k">' + escape(kicker) + '</div><h2 class="disp">' + escape(title) + "</h2>"
            + "".join('<div class="pt"><b>' + escape(t) + "</b><span>" + escape(d) + "</span></div>"
                      for t, d in points))


def _shots() -> str:
    return '<div class="bot-shots">' + "".join(
        '<figure class="tm"><div class="tm-box" style="--tm-w:' + str(w) + ";--tm-h:" + str(h) + '">'
        '<img class="tm-i" src="/static/' + escape(p) + '" width="' + str(w) + '" height="' + str(h)
        + '" loading="lazy" decoding="async" alt="' + escape(alt) + '"></div>'
        '<figcaption class="tm-cap">' + escape(alt) + ".</figcaption></figure>"
        for p, alt, w, h in B.SHOTS) + "</div>"


def _faq(slug: str) -> str:
    return '<div class="faq-list">' + "".join(
        '<details class="faq-item"><summary class="faq-q">' + escape(q)
        + '</summary><div class="faq-a">' + _answer(a) + "</div></details>"
        for q, a in B.faq(slug)) + "</div>"


def _related(slug: str) -> str:
    return '<nav class="bot-rel" aria-label="Related">' + "".join(
        '<a href="' + escape(h) + '">' + escape(t) + ' <span aria-hidden="true">&rarr;</span></a>'
        for h, t in B.related(slug)) + "</nav>"


def _schema(slug: str) -> str:
    """The product as SoftwareApplication, and the page's FAQ as FAQPage:
    the page's own words, nothing it does not show."""
    p = B.page(slug)
    app = {
        "@context": "https://schema.org", "@type": "SoftwareApplication",
        "name": "Highlightz", "url": B.SITE + "/",
        "applicationCategory": "MultimediaApplication", "operatingSystem": "Web",
        "description": p.desc, "keywords": p.keywords,
        "featureList": [t + ". " + d for t, d in B.steps(slug)],
        "offers": {"@type": "Offer", "name": B.entry_label(),
                   "price": (B.entry_price("slash").lstrip("$").split("/")[0] if B.closed() else "0"),
                   "priceCurrency": "USD",
                   "description": B.closer_note()},
    }
    faq = {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q,
                           "acceptedAnswer": {"@type": "Answer", "text": _plain(a)}}
                          for q, a in B.faq(slug)]}
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList",
              "itemListElement": [
                  {"@type": "ListItem", "position": 1, "name": "Highlightz", "item": B.SITE + "/"},
                  {"@type": "ListItem", "position": 2, "name": p.kicker, "item": B.SITE + "/" + slug}]}
    return "".join('<script type="application/ld+json">'
                   + json.dumps(d, ensure_ascii=False).replace("</", "<\\/") + "</script>"
                   for d in (app, faq, crumbs))


def render(slug: str) -> str | None:
    p = B.page(slug)
    if p is None:
        return None
    url = B.SITE + "/" + slug
    return (
"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>""" + escape(p.title) + """</title>
<meta name="description" content=\"""" + escape(p.desc) + """\">
<link rel="icon" type="image/png" href="/static/icon.png">
<link rel="canonical" href=\"""" + url + """\">
<meta name="robots" content="max-image-preview:large">
<link rel="preload" href="/static/fonts/sora-var.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/static/fonts/plexmono-600.woff2" as="font" type="font/woff2" crossorigin>
<meta property="og:type" content="website">
<meta property="og:site_name" content="Highlightz">
<meta property="og:url" content=\"""" + url + """\">
<meta property="og:title" content=\"""" + escape(p.title) + """\">
<meta property="og:description" content=\"""" + escape(p.desc) + """\">
<meta property="og:image" content="https://highlightz.app/static/og-card-v6.png">
<meta property="og:image:type" content="image/png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content=\"""" + escape(p.title) + """\">
<meta name="twitter:description" content=\"""" + escape(p.desc) + """\">
<meta name="twitter:image" content="https://highlightz.app/static/og-card-v6.png">
<link rel="alternate" type="text/markdown" href="https://highlightz.app/llms.txt" title="Highlightz for language models">
""" + _schema(slug) + """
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
<header class="cmp-hero bot-hero">
  <div class="wrap">
    <div class="k">""" + escape(p.kicker) + """</div>
    <h1 class="disp">""" + escape(p.h1) + """</h1>
    <p class="lead">""" + escape(p.lead) + """</p>
    <div class="act">
      <a href="/login" class="btn btn-go btn-lg">""" + escape(B.closer_cta()) + """</a>
      <a href="/tutorial" class="btn btn-ghost btn-lg">See how it works</a>
    </div>
    <div class="note">""" + escape(B.closer_note()) + """</div>
  </div>
</header>

<section class="cmp-sec why-us" id="how">
  <div class="wrap">
    <div class="k">How it works</div>
    <h2 class="disp">From a live stream to a clip, without you watching</h2>
    <div class="wgrid">""" + _steps(slug) + """</div>
    """ + _shots() + """
  </div>
</section>

<section class="cmp-sec fair" id="different">
  <div class="wrap">
    """ + _versus(slug) + """
  </div>
</section>

<section class="cmp-sec cmp-faq bot-faq" id="faq">
  <div class="wrap">
    <div class="k">Questions</div>
    <h2 class="disp">Before you start</h2>
    """ + _faq(slug) + """
    """ + _related(slug) + """
  </div>
</section>

<section class="closer">
  <div class="wrap">
    <h2 class="disp">""" + escape(B.CLOSER["title"]) + """</h2>
    <p>""" + escape(B.plans_sentence()) + """</p>
    <div class="act">
      <a href="/login" class="btn btn-go btn-lg">""" + escape(B.closer_cta()) + """</a>
      <a href="/compare" class="btn btn-ghost btn-lg">Compare the options</a>
    </div>
    <div class="note">""" + escape(B.closer_note()) + """</div>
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
