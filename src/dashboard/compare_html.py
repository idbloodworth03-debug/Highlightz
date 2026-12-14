"""Renders /compare from src/dashboard/compare_content.py.

Same split as the tutorial: claims live in the data file, this module only
knows how to lay them out. That matters more here than anywhere else on the
site, because these claims are about other companies and will need editing the
moment one of them changes a price.

The design system is imported from tutorial_html rather than copied, so this
reads as another room in the same building and there is one place to change a
token. Since the v4 pass that is the landing page's system: the bar fixed
over the top, a black hero in the display voice, the paper ground for the
reading with hairline rows and the mono for numbers, a black band for the
one argument that is made in numbers, a black close, the one-row footer.

TWO RULES, same as the tutorial and for the same reasons:
  * No f-strings around CSS or JS — both are full of braces.
  * No backslashes in embedded JS — Python parses this file before the browser
    sees it, so an escape here is not the one that reaches the page.
"""

from __future__ import annotations

from html import escape

from src.dashboard import compare_content as C
from src.dashboard.tutorial_html import BASE_CSS

_TITLE = "Highlightz vs Opus Clip vs Eklipse — price and feature comparison"
_DESC = ("Honest comparison of Highlightz, Opus Clip and Eklipse for stream "
         "clipping: pricing model, live capture, multi-channel monitoring, and "
         "what each tool is actually built for.")


_CSS = BASE_CSS + """
  /* ── comparison-specific ─────────────────────────────────────────────── */
  /* Hero: black, under the bar, the title in the display voice. */
  .cmp-hero{background:#000;color:var(--white);padding:calc(var(--nav-h) + var(--s-8)) 0 var(--s-9)}
  .cmp-hero .k{color:var(--ember)}
  .cmp-hero h1{font-size:clamp(40px,5.6vw,84px);max-width:14ch;margin-top:var(--s-4);color:var(--white)}
  .cmp-hero .lead{margin:var(--s-5) 0 0;font-size:clamp(16px,1.4vw,19px);line-height:1.5;
    color:rgba(255,255,255,.72);max-width:var(--measure)}

  /* The three products as the pricing page's columns: a rule on top, the
     name in the display voice, each tier a hairline row with the price in
     the mono. Ours is told apart by the orange rule, nothing else. */
  .cmp-cards{padding:var(--s-9) 0 var(--s-8)}
  .cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:clamp(24px,3vw,48px);align-items:start}
  .card{display:flex;flex-direction:column;min-width:0;border-top:2px solid var(--paper-ink);padding-top:var(--s-5)}
  /* Read by screen readers, not shown: the level a heading outline needs (site audit, 2026-12-14). */
  .sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap;border:0}
  .card.ours{border-top-color:var(--ember);position:relative}
  /* OURS, CIRCLED (owner, 2026-12-08: "circle highlightz as the best option
     on the top where it compares all 3"). A marker ring drawn OUTSIDE the
     card's box, so the three columns keep sharing their rows, slightly
     askew the way a pen would draw it, and a badge sitting on the ring. */
  .card.ours::before{content:'';position:absolute;inset:-26px -20px -20px;border:3px solid var(--ember);
    border-radius:34px;transform:rotate(-.8deg);pointer-events:none;
    box-shadow:0 22px 48px -30px rgba(247,167,69,.7)}
  .card.ours .best{position:absolute;top:-44px;right:-4px;z-index:1;transform:rotate(2deg);
    font-family:var(--mono);font-weight:600;font-size:12px;letter-spacing:.1em;text-transform:uppercase;
    background:var(--ember);color:#000;padding:4px 12px;border-radius:999px;white-space:nowrap;
    box-shadow:0 6px 16px -8px rgba(0,0,0,.45)}
  .card h3{font-family:var(--sans);font-weight:800;font-size:clamp(28px,3vw,40px);letter-spacing:-.035em;
    line-height:1;color:var(--paper-ink);margin:0}
  .card .tag{margin-top:var(--s-3);color:var(--paper-ink-2);font-size:15px;line-height:1.5;min-height:48px}
  .card .plan{display:flex;justify-content:space-between;align-items:baseline;gap:var(--s-4);
    padding:var(--s-3) 0 var(--s-1);border-top:1px solid var(--paper-hair);margin-top:var(--s-3)}
  .card .plan:first-of-type{margin-top:var(--s-5)}
  .card .pn{font-size:15px;color:var(--paper-ink)}
  .card .pp{font-family:var(--mono);font-weight:600;font-size:15px;color:var(--paper-ink);white-space:nowrap;
    font-variant-numeric:tabular-nums}
  .card .pnote{font-size:14px;color:var(--paper-ink-2);line-height:1.5;padding-bottom:var(--s-3)}
  .card .pnote:last-of-type{border-bottom:1px solid var(--paper-hair)}
  /* margin-top:auto — the three columns stretch to the tallest, and a source
     note floating mid-column reads as unfinished. Pinned to the bottom. */
  .card .src{margin-top:auto;padding-top:var(--s-4);font-family:var(--mono);font-size:12px;letter-spacing:.02em;
    color:var(--paper-ink-3);line-height:1.5}
  .card .src a{color:var(--paper-ink);border-bottom:1px solid var(--paper-hair)}
  /* Side by side, the three cards share one set of rows (subgrid), so each
     tier, its note and the source line sit on the same lines across all three
     products: a two-line note in one card pushes the row down in all of them.
     Without subgrid the cards fall back to the stack above. */
  @supports (grid-template-rows:subgrid){
    .cards{row-gap:0}
    .card{display:grid;grid-template-rows:subgrid;grid-row:span var(--rows,9);align-self:stretch}
    .card .tag{min-height:0}
    .card .src{grid-row:-2;margin-top:0}
  }

  .caveat{margin:var(--s-5) 0 0;padding:var(--s-3) var(--s-4);border-left:2px solid var(--ember);
    font-size:14px;line-height:1.5;color:var(--paper-ink-2);max-width:var(--measure)}
  .caveat b{color:var(--paper-ink)}

  /* The one argument made in numbers: a black band, full bleed. */
  .math{background:#000;color:var(--white);padding:var(--s-9) 0}
  .math .k{color:var(--ember)}
  .math h2{font-size:clamp(28px,3.6vw,52px);max-width:18ch;margin-top:var(--s-4);color:var(--white)}
  .math p{margin-top:var(--s-4);color:rgba(255,255,255,.72);font-size:clamp(16px,1.3vw,18px);line-height:1.55;max-width:var(--measure)}
  .math p:first-of-type{margin-top:var(--s-6)}

  .cmp-sec{padding:var(--s-9) 0 0}
  .cmp-sec .k{color:var(--paper-ink-3)}
  .cmp-sec h2{font-size:clamp(28px,3.4vw,44px);max-width:16ch;margin-top:var(--s-4);color:var(--paper-ink)}

  /* The matrix: hairline rows, the mono for the answers, ours first. */
  .mwrap{overflow-x:auto;-webkit-overflow-scrolling:touch;margin-top:var(--s-6)}
  .matrix{width:100%;border-collapse:collapse;font-size:15px}
  .matrix th,.matrix td{padding:var(--s-4) var(--s-3);border-bottom:1px solid var(--paper-hair);text-align:left;
    vertical-align:top}
  .matrix th:first-child,.matrix td:first-child{padding-left:0}
  .matrix thead th{font-family:var(--sans);font-weight:800;font-size:18px;letter-spacing:-.02em;
    color:var(--paper-ink);border-bottom:2px solid var(--paper-ink)}
  .matrix thead th.us{color:var(--paper-ink)}
  .matrix thead th.c{text-align:center}
  /* Every answer, a tick or a phrase, one size and one line-height with the
     feature it answers, so they share its first baseline. */
  .matrix td.c{text-align:center;width:128px;white-space:nowrap;font-family:var(--mono);font-weight:600;
    font-variant-numeric:tabular-nums;line-height:1.4}
  .matrix .feat{color:var(--paper-ink);line-height:1.4;font-weight:700}
  .matrix .why{display:block;margin-top:var(--s-1);color:var(--paper-ink-2);font-size:14px;line-height:1.5;max-width:52ch}
  .yes{color:var(--paper-ink)}
  .no{color:var(--paper-ink-3)}
  .part{color:var(--paper-ink-2)}

  /* After the subscription: the credits, three columns of prose on the
     same hairline rows. Ours first, and it says the same thing on every
     row, which is the point. */
  .cmp-credits .lead{margin:var(--s-4) 0 0;font-size:17px;line-height:1.55;color:var(--paper-ink-2);max-width:var(--measure)}
  .cred{width:100%;border-collapse:collapse;margin-top:var(--s-6);font-size:15px}
  .cred th,.cred td{padding:var(--s-4) var(--s-4) var(--s-4) 0;border-bottom:1px solid var(--paper-hair);
    text-align:left;vertical-align:top;line-height:1.5}
  .cred thead th{font-family:var(--sans);font-weight:800;font-size:18px;letter-spacing:-.02em;
    color:var(--paper-ink);border-bottom:2px solid var(--paper-ink)}
  .cred tbody th{font-weight:700;color:var(--paper-ink);width:18%}
  .cred td{color:var(--paper-ink-2);width:27%}
  .cred td.us{color:var(--paper-ink);font-weight:500}
  .cred-src{margin-top:var(--s-5);font-family:var(--mono);font-size:12px;letter-spacing:.02em;
    color:var(--paper-ink-3);line-height:1.6;max-width:var(--measure)}
  .cred-src a{color:var(--paper-ink);border-bottom:1px solid var(--paper-hair)}
  @media (max-width:900px){
    /* Stacked, like the matrix: the row's claim, then each product's
       answer with the product named above it. */
    .cred thead{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}
    .cred,.cred tbody,.cred tr,.cred th,.cred td{display:block;width:100%}
    .cred tr{padding:var(--s-4) 0;border-bottom:1px solid var(--paper-hair)}
    .cred tbody th{width:100%;padding:0 0 var(--s-2);border:0;font-size:17px}
    .cred td{width:100%}
    .cred td{border:0;padding:var(--s-2) 0 0}
    .cred td::before{content:attr(data-l);display:block;font-family:var(--mono);font-size:12px;
      letter-spacing:.06em;text-transform:uppercase;color:var(--paper-ink-3);margin-bottom:var(--s-1)}
  }

  /* Where they beat us: honest, so it gets the same hairline rows. */
  .fair .pt{padding:var(--s-4) 0;border-top:1px solid var(--paper-hair);max-width:var(--measure)}
  .fair .pt:first-of-type{margin-top:var(--s-6)}
  .fair .pt:last-of-type{border-bottom:1px solid var(--paper-hair)}
  .fair .pt b{display:block;font-size:17px;color:var(--paper-ink);margin-bottom:var(--s-1)}
  .fair .pt span{color:var(--paper-ink-2);font-size:15px;line-height:1.55}

  .cmp-faq{padding-bottom:var(--s-9)}

  /* Why Highlightz: right under the cards, numbered reasons on hairlines,
     two to a row, the number in the ember. */
  .why-us .lead{margin:var(--s-4) 0 0;font-size:17px;line-height:1.55;color:var(--paper-ink-2);max-width:var(--measure)}
  .wgrid{margin-top:var(--s-6);display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:clamp(24px,4vw,64px)}
  .wpt{display:grid;grid-template-columns:40px minmax(0,1fr);gap:var(--s-3);padding:var(--s-5) 0;
    border-top:1px solid var(--paper-hair)}
  /* Darker amber on paper: the bright ember was 1.8:1 there (site audit,
     2026-12-14); 4.5:1 is the minimum for text this size. */
  .wpt .n{font-family:var(--mono);font-weight:600;font-size:14px;color:#9A5600;padding-top:4px}
  .wpt b{display:block;font-size:18px;line-height:1.3;color:var(--paper-ink);margin-bottom:var(--s-2)}
  .wpt span{color:var(--paper-ink-2);font-size:15px;line-height:1.55}

  /* The close: black, one line, one button. */
  .closer{background:#000;color:var(--white);padding:var(--s-9) 0}
  .closer h2{font-size:clamp(32px,4.6vw,64px);max-width:14ch;color:var(--white)}
  .closer p{margin:var(--s-5) 0 0;color:rgba(255,255,255,.72);font-size:clamp(16px,1.4vw,19px);line-height:1.5;max-width:var(--measure)}
  .closer .act{margin-top:var(--s-6);display:flex;gap:var(--s-4);flex-wrap:wrap;align-items:center}
  .closer .note{margin-top:var(--s-4);font-family:var(--mono);font-size:12px;letter-spacing:.08em;
    text-transform:uppercase;color:rgba(255,255,255,.62)}

  @media (max-width:900px){
    .cmp-hero h1{font-size:clamp(36px,9vw,56px)}
    .cards{grid-template-columns:minmax(0,1fr);gap:var(--s-7)}
    .card.ours::before{inset:-22px -12px -14px;border-radius:26px}
    .card.ours .best{right:-2px}
    .wgrid{grid-template-columns:minmax(0,1fr)}
    .card{display:flex;grid-row:auto}
    .card .tag{min-height:0}
    .card .src{grid-row:auto;margin-top:auto}
    /* Stacked, not scrolled. Horizontally scrolling a comparison table means
       reading one product at a time, which is the one thing the page exists to
       avoid. Each row becomes a card: the claim, then all three answers in
       three fixed columns, each product named above its answer, so the
       answers line up row after row however long any one of them is. */
    .mwrap{overflow-x:visible}
    .matrix{font-size:15px;min-width:0}
    .matrix thead{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}
    .matrix,.matrix tbody,.matrix td{display:block;width:100%}
    .matrix tr{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));column-gap:var(--s-3);
      padding:var(--s-4) 0;border-bottom:1px solid var(--paper-hair)}
    .matrix td{border:0;padding:0}
    .matrix td:first-child{grid-column:1 / -1}
    .matrix td.c{display:flex;flex-direction:column;align-items:flex-start;gap:var(--s-1);width:auto;
      margin:var(--s-3) 0 0;text-align:left;white-space:normal}
    .matrix td.c::before{content:attr(data-l);font-family:var(--mono);font-weight:400;font-size:12px;
      letter-spacing:.06em;text-transform:uppercase;color:var(--paper-ink-3)}
  }
"""


def _cell(value, label: str) -> str:
    """A matrix cell. True/False render as marks; a string renders verbatim.

    The string case is the honest one — several rows are not a yes or a no
    ("3–10 channels", "VOD only", "7 days"), and forcing them into a tick would
    overstate on our side, which is exactly how these pages lose credibility.
    """
    td = '<td class="c" data-l="' + escape(label) + '">'
    if value is True:
        return td + '<span class="yes" aria-label="yes">Yes</span></td>'
    if value is False:
        return td + '<span class="no" aria-label="no">&mdash;</span></td>'
    return td + '<span class="part">' + escape(str(value)) + "</span></td>"


def _plan_rows(p: "C.Product") -> str:
    out = []
    for plan in p.plans:
        out.append('<div class="plan"><span class="pn">' + escape(plan.name)
                   + '</span><span class="pp">' + escape(plan.price) + "</span></div>")
        out.append('<div class="pnote">' + escape(plan.note) + "</div>")
    return "".join(out)


def _card_rows() -> int:
    """Rows each card spans in the shared grid: name, tagline, a tier and its
    note per plan of the longest card, and the source line."""
    return 2 + 2 * max(len(p.plans) for p in C.PRODUCTS) + 1


def _card(p: "C.Product") -> str:
    if p.is_us:
        src = ('<div class="src">Our own pricing &mdash; '
               '<a href="/#pricing">see the plans</a>.</div>')
    else:
        src = ('<div class="src">As published on '
               '<a href="' + escape(p.source_url) + '" target="_blank" rel="nofollow noopener">'
               + escape(p.name) + "&rsquo;s pricing page</a>, checked "
               + escape(p.checked_on) + ".</div>")
    best = ('<span class="best">' + escape(C.WHY_US["badge"]) + "</span>") if p.is_us else ""
    return ('<div class="card' + (" ours" if p.is_us else "") + '">' + best
            + "<h3>" + escape(p.name) + "</h3>"
            '<div class="tag">' + escape(p.tagline) + "</div>"
            + _plan_rows(p) + src + "</div>")


def _why() -> str:
    return "".join(
        '<div class="wpt"><span class="n">' + format(i + 1, "02d") + "</span><div><b>"
        + escape(t) + "</b><span>" + escape(d) + "</span></div></div>"
        for i, (t, d) in enumerate(C.WHY_US["points"]))


def _matrix() -> str:
    head = ('<thead><tr><th>Feature</th><th class="c us">Highlightz</th>'
            '<th class="c">Opus Clip</th><th class="c">Eklipse</th></tr></thead>')
    rows = []
    for feat, ours, opus, ekl, why in C.FEATURES:
        rows.append("<tr><td>"
                    '<span class="feat">' + escape(feat) + "</span>"
                    '<span class="why">' + escape(why) + "</span></td>"
                    + _cell(ours, "Highlightz") + _cell(opus, "Opus Clip")
                    + _cell(ekl, "Eklipse") + "</tr>")
    return ('<div class="mwrap"><table class="matrix">' + head
            + "<tbody>" + "".join(rows) + "</tbody></table></div>")


def _credits() -> str:
    """The credit rules, three columns of prose on hairline rows, with the
    help-centre sources and the date they were read shown underneath."""
    head = ('<thead><tr><td></td><th>Highlightz</th><th>Opus Clip</th>'
            '<th>Eklipse</th></tr></thead>')
    rows = []
    for label, ours, opus, ekl in C.CREDITS["rows"]:
        rows.append('<tr><th scope="row">' + escape(label) + "</th>"
                    '<td class="us" data-l="Highlightz">' + escape(ours) + "</td>"
                    '<td data-l="Opus Clip">' + escape(opus) + "</td>"
                    '<td data-l="Eklipse">' + escape(ekl) + "</td></tr>")
    src = ", ".join('<a href="' + escape(u) + '" target="_blank" rel="nofollow noopener">'
                    + escape(t) + "</a>" for t, u in C.CREDITS["sources"])
    return ('<table class="cred">' + head + "<tbody>" + "".join(rows) + "</tbody></table>"
            '<p class="cred-src">Read on ' + escape(C.CREDITS_CHECKED_ON)
            + " from each company&rsquo;s own help centre: " + src
            + ". Credit rules change without notice; follow the links before "
            "deciding anything on the strength of a number here.</p>")


def _paras(body: str) -> str:
    return "".join("<p>" + escape(part) + "</p>" for part in body.split("\n\n"))


def _faq() -> str:
    """The landing page's FAQ rows: a native <details> per question."""
    items = []
    for q, a in C.FAQ:
        items.append('<details class="faq-item"><summary class="faq-q">' + escape(q)
                     + '</summary><div class="faq-a">' + escape(a) + "</div></details>")
    return '<div class="faq-list">' + "".join(items) + "</div>"


def _comparison_schema() -> str:
    """ItemList of the three products, generated from compare_content.

    THE HONEST TYPE FOR THIS PAGE. There is no "comparison" schema, and dressing
    the page up as a Review or an AggregateRating would be asserting a rating
    nobody gave. An ItemList of SoftwareApplication says exactly what the page
    is: three named products with their prices, in a stated order.

    OUR OWN OFFERS ARE DERIVED from PLAN_LIMITS via compare_content; the
    competitor prices are the hand-checked figures shown on the page with their
    CHECKED_ON date, so the markup can never claim to be fresher than the page.
    """
    import json
    items = []
    for i, prod in enumerate(C.PRODUCTS, start=1):
        offers = [{
            "@type": "Offer",
            "name": pl.name,
            "price": "".join(ch for ch in pl.price if ch.isdigit() or ch == ".") or "0",
            "priceCurrency": "USD",
            "description": pl.note,
        } for pl in prod.plans]
        app = {
            "@type": "SoftwareApplication",
            "name": prod.name,
            "applicationCategory": "MultimediaApplication",
            "operatingSystem": "Web",
            "description": prod.tagline,
            "offers": offers,
        }
        if prod.is_us:
            # The page's reasons, as what the product does: the words an AI
            # answer to "which clipping tool should I use" can quote.
            app["url"] = "https://highlightz.app/"
            app["featureList"] = [t + ". " + d for t, d in C._why_points()]
        items.append({"@type": "ListItem", "position": i, "item": app})
    data = {"@context": "https://schema.org", "@type": "ItemList",
            "name": "Highlightz compared with Opus Clip and Eklipse",
            "itemListOrder": "https://schema.org/ItemListUnordered",
            "numberOfItems": len(items), "itemListElement": items}
    # The FAQ the page shows, as FAQPage: Google only shows FAQ rich results
    # for a few kinds of site now, but AI search reads the questions and
    # answers directly, and they are the page's own text.
    import re as _re
    faq = {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q,
                           "acceptedAnswer": {"@type": "Answer",
                                              "text": _re.sub(r"<[^>]+>", "", a)}}
                          for q, a in C.FAQ]}
    return ('<script type="application/ld+json">'
            + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + "</script>"
            + '<script type="application/ld+json">'
            + json.dumps(faq, ensure_ascii=False).replace("</", "<\\/") + "</script>")


# The bar's real height, written back as --nav-h. Same block as the landing
# page and the tutorial; no backslashes.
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


def render() -> str:
    caveat = ""
    if not C.PRICES_CONFIRMED:
        # Visible, not a code comment: while this is False the page is quoting
        # figures nobody has checked against the source, and the reader is
        # entitled to know that before acting on them.
        caveat = ('<div class="caveat"><b>Pricing not yet re-verified.</b> '
                  "The competitor figures above were gathered from secondary "
                  "sources and have not been confirmed against each company's "
                  "own pricing page. Follow the links before relying on them."
                  "</div>")

    return (
"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>""" + escape(_TITLE) + """</title>
<meta name="description" content=\"""" + escape(_DESC) + """\">
<link rel="icon" type="image/png" href="/static/icon.png">
<link rel="canonical" href="https://highlightz.app/compare">
<meta name="robots" content="max-image-preview:large">
<link rel="preload" href="/static/fonts/sora-var.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/static/fonts/plexmono-600.woff2" as="font" type="font/woff2" crossorigin>
<meta property="og:type" content="article">
<meta property="og:site_name" content="Highlightz">
<meta property="og:url" content="https://highlightz.app/compare">
<meta property="og:title" content=\"""" + escape(_TITLE) + """\">
<meta property="og:description" content=\"""" + escape(_DESC) + """\">
<meta property="og:image" content="https://highlightz.app/static/og-card-v6.png">
<meta property="og:image:type" content="image/png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content=\"""" + escape(_TITLE) + """\">
<meta name="twitter:description" content=\"""" + escape(_DESC) + """\">
<meta name="twitter:image" content="https://highlightz.app/static/og-card-v6.png">
<link rel="alternate" type="text/markdown" href="https://highlightz.app/llms.txt" title="Highlightz for language models">
""" + _comparison_schema() + """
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
    <a href="/compare" class="nav-link on" aria-current="page">Compare</a>
    <a href="/blog" class="nav-link">Blog</a><!--NAV_CAMPAIGNS-->
  </div>
  <div class="nav-right">
    <a href="/login" class="nav-link">Sign in</a>
    <a href="/login" class="btn btn-go">Get started</a>
  </div>
</nav>

<main id="main">
<header class="cmp-hero">
  <div class="wrap">
    <div class="k">Comparison</div>
    <h1 class="disp">""" + escape(C.HERO_TITLE) + """</h1>
    <p class="lead">""" + escape(C.HERO_LEAD) + """</p>
  </div>
</header>

<section class="cmp-cards" aria-labelledby="cards-h">
  <div class="wrap">
    <h2 class="sr" id="cards-h">The three, side by side</h2>
    <div class="cards" style="--rows:""" + str(_card_rows()) + """">""" + "".join(_card(p) for p in C.PRODUCTS) + """</div>
    """ + caveat + """
  </div>
</section>

<section class="cmp-sec why-us" id="why">
  <div class="wrap">
    <div class="k">""" + escape(C.WHY_US["kicker"]) + """</div>
    <h2 class="disp">""" + escape(C.WHY_US["title"]) + """</h2>
    <p class="lead">""" + escape(C.WHY_US["lead"]) + """</p>
    <div class="wgrid">""" + _why() + """</div>
  </div>
</section>

<section class="math">
  <div class="wrap">
    <div class="k">""" + escape(C.THE_MATH["kicker"]) + """</div>
    <h2 class="disp">""" + escape(C.THE_MATH["title"]) + """</h2>
    """ + _paras(C.THE_MATH["body"]) + """
  </div>
</section>

<section class="cmp-sec cmp-credits" id="credits">
  <div class="wrap">
    <div class="k">""" + escape(C.CREDITS["kicker"]) + """</div>
    <h2 class="disp">""" + escape(C.CREDITS["title"]) + """</h2>
    <p class="lead">""" + escape(C.CREDITS["lead"]) + """</p>
    """ + _credits() + """
  </div>
</section>

<section class="cmp-sec" id="features">
  <div class="wrap">
    <div class="k">Feature by feature</div>
    <h2 class="disp">What each one is actually built for</h2>
    """ + _matrix() + """
  </div>
</section>

<section class="cmp-sec fair">
  <div class="wrap">
    <div class="k">""" + escape(C.THEY_DO_BETTER["kicker"]) + """</div>
    <h2 class="disp">""" + escape(C.THEY_DO_BETTER["title"]) + """</h2>
    """ + "".join('<div class="pt"><b>' + escape(t) + "</b><span>" + escape(d)
                  + "</span></div>" for t, d in C.THEY_DO_BETTER["points"]) + """
  </div>
</section>

<section class="cmp-sec cmp-faq" id="faq">
  <div class="wrap">
    <div class="k">Questions</div>
    <h2 class="disp">Before you decide</h2>
    """ + _faq() + """
  </div>
</section>

<section class="closer">
  <div class="wrap">
    <h2 class="disp">""" + escape(C.CLOSER["title"]) + """</h2>
    <p>""" + escape(C.CLOSER["body"]) + """</p>
    <div class="act">
      <a href="/login" class="btn btn-go btn-lg">""" + escape(C.CLOSER["cta"]) + """</a>
      <a href="/tutorial" class="btn btn-ghost btn-lg">Read the walkthrough</a>
    </div>
    <div class="note">""" + escape(C.CLOSER["cta_note"]) + """</div>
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
