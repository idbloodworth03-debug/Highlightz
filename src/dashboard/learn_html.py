"""Renders the Clipping School: /learn and /learn/<slug>, from learn_content.

Same split and the same design system as the blog: the content module holds
every word, this file only lays it out, and the CSS, the head, the blocks and
the close are the blog's own (blog_html), so the course reads as part of the
same site. What is particular to the course:

  * Lessons, in order, each "Lesson N of 15", with the previous and the next
    one at the end, so the course reads front to back.
  * Every lesson ends with "Remember" (the lesson in three lines) and "Do it
    in Highlightz" (the one step that puts it to work, signing in on the way
    when needed: /login?next=<screen> lands on that screen).
  * "Mark as done", kept in the reader's own browser (localStorage), and the
    course page counting them. Nothing is sent anywhere, there is nothing to
    sign up for, and a browser that refuses storage simply shows no marks.

TWO RULES, the blog's: no f-strings around CSS or JS, and no backslashes in
the embedded JS.
"""

from __future__ import annotations

from html import escape

from src.dashboard import blog_content as B
from src.dashboard import blog_html as BH
from src.dashboard import learn_content as L

_SITE = "https://highlightz.app"


_CSS = """
  /* ── the course ──────────────────────────────────────────────────────── */
  .learn-hero h1{max-width:18ch}
  .learn-hero .brand{margin-top:var(--s-5);font-size:clamp(17px,1.5vw,20px);line-height:1.45;color:var(--white);
    max-width:var(--measure);font-weight:600}
  .learn-hero .act{margin-top:var(--s-6);display:flex;flex-wrap:wrap;gap:var(--s-3);align-items:center}
  .prog{font-family:var(--mono);font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:rgba(255,255,255,.72)}
  .prog[hidden]{display:none}
  .prog b{color:var(--ember);font-weight:600}

  /* The lessons: the blog's index rows, with a mark for the ones done. */
  .post .done-mk{display:none;margin-left:var(--s-2);font-family:var(--mono);font-size:12px;letter-spacing:.1em;
    text-transform:uppercase;color:#1F6B3A;border:1px solid currentColor;border-radius:3px;padding:2px 6px}
  .post.done .done-mk{display:inline-block}
  .post.cur{background:rgba(255,154,31,.08)}
  .post.cur .n{color:var(--paper-ink)}

  /* Why this course: three plain rows. */
  .why{margin-top:var(--s-6);display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:var(--s-5);max-width:1040px}
  .gloss{margin:var(--s-6) 0 0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:var(--s-4) var(--s-6);max-width:1040px}
  .gloss div{padding-top:var(--s-3);border-top:1px solid var(--paper-line,rgba(0,0,0,.12))}
  .gloss dt{font-weight:700}
  .gloss dd{margin:var(--s-1) 0 0;font-size:15px;line-height:1.55;color:var(--paper-ink-2)}
  .gloss dd a{white-space:nowrap;font-weight:600;color:var(--paper-ink);text-decoration:underline;text-underline-offset:3px}
  .why > div{border-top:2px solid var(--paper-ink);padding-top:var(--s-4)}
  .why > div:first-child{border-top-color:var(--ember)}
  .why b{display:block;font-size:18px;font-weight:800;letter-spacing:-.02em;color:var(--paper-ink)}
  .why span{display:block;margin-top:var(--s-2);font-size:15px;line-height:1.55;color:var(--paper-ink-2)}

  /* Remember, and the step in Highlightz. */
  .rem{margin-top:var(--s-8);max-width:var(--measure);border-top:2px solid var(--paper-ink);padding-top:var(--s-4)}
  .rem h2,.do h2{font-family:var(--mono);font-weight:600;font-size:12px;letter-spacing:.12em;text-transform:uppercase;
    color:var(--paper-ink-3);margin:0}
  .rem ol{margin-top:var(--s-3);list-style:none;counter-reset:r}
  .rem li{counter-increment:r;position:relative;padding:var(--s-3) 0 var(--s-3) var(--s-6);
    border-bottom:1px solid var(--paper-hair);font-size:17px;line-height:1.5;color:var(--paper-ink);font-weight:600}
  .rem li::before{content:counter(r);position:absolute;left:0;top:var(--s-3);font-family:var(--mono);font-size:14px;
    color:#9A5600}
  .do{margin-top:var(--s-6);max-width:var(--measure);background:#000;color:var(--white);border-radius:12px;
    padding:var(--s-6);display:flex;flex-direction:column;gap:var(--s-3);align-items:flex-start}
  .do h2{color:var(--ember)}
  .do p{font-size:17px;line-height:1.5;color:rgba(255,255,255,.86);margin:0}
  .art-body .do a.btn{border-bottom:0}

  .done-row{margin-top:var(--s-6);display:flex;align-items:center;gap:var(--s-4);flex-wrap:wrap}
  .done-btn{font:inherit;font-family:var(--mono);font-weight:600;font-size:12px;letter-spacing:.12em;text-transform:uppercase;
    background:transparent;color:var(--paper-ink);border:1px solid var(--paper-ink);border-radius:999px;
    padding:10px 18px;cursor:pointer}
  .done-btn:hover{background:var(--paper-ink);color:var(--white)}
  .done-btn[aria-pressed="true"]{background:#1F6B3A;border-color:#1F6B3A;color:var(--white)}
  .done-row .hint{font-size:14px;color:var(--paper-ink-3)}

  /* Previous and next. */
  .pn{margin-top:var(--s-7);display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:var(--s-4);max-width:880px}
  .art-body .pn a{display:flex;flex-direction:column;gap:var(--s-1);padding:var(--s-4);border:1px solid var(--paper-hair);
    border-radius:10px;color:var(--paper-ink)}
  .art-body .pn a:hover{border-color:var(--paper-ink)}
  .pn .pk{font-family:var(--mono);font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:var(--paper-ink-3)}
  .pn b{font-size:17px;font-weight:800;letter-spacing:-.02em;line-height:1.25}
  .pn .nx{grid-column:2;text-align:right;align-items:flex-end}

  @media(max-width:820px){
    .why{grid-template-columns:minmax(0,1fr)}
    .gloss{grid-template-columns:minmax(0,1fr)}
    .pn{grid-template-columns:minmax(0,1fr)}
    .pn .nx{grid-column:1;text-align:left;align-items:flex-start}
    .do{padding:var(--s-5)}
  }
"""


# Done marks, kept in this browser only. No backslashes in here.
_JS = """
(function(){
  var KEY = 'hz_learn_done';
  function read(){
    try { var v = JSON.parse(localStorage.getItem(KEY) || '[]'); return Array.isArray(v) ? v : []; }
    catch (e) { return []; }
  }
  function write(list){
    try { localStorage.setItem(KEY, JSON.stringify(list)); return true; } catch (e) { return false; }
  }
  function paint(){
    var done = read();
    var rows = document.querySelectorAll('[data-lesson]');
    for (var i = 0; i < rows.length; i++){
      rows[i].classList.toggle('done', done.indexOf(rows[i].getAttribute('data-lesson')) >= 0);
    }
    var prog = document.querySelector('.prog');
    if (prog){
      var total = Number(prog.getAttribute('data-total')) || 0;
      var n = 0;
      for (var j = 0; j < rows.length; j++) if (rows[j].classList.contains('done')) n++;
      var b = prog.querySelector('b');
      if (b) b.textContent = n + ' of ' + total;
      prog.hidden = n === 0;
    }
    var btn = document.querySelector('.done-btn');
    if (btn){
      var on = done.indexOf(btn.getAttribute('data-slug')) >= 0;
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
      btn.textContent = on ? 'Done' : 'Mark this lesson done';
    }
  }
  var btn = document.querySelector('.done-btn');
  if (btn){
    btn.hidden = false;
    btn.addEventListener('click', function(){
      var slug = btn.getAttribute('data-slug'), list = read(), at = list.indexOf(slug);
      if (at >= 0) list.splice(at, 1); else list.push(slug);
      write(list);
      paint();
    });
  }
  window.addEventListener('storage', paint);
  paint();
})();
"""


# ── pieces ───────────────────────────────────────────────────────────────────

def _words(lesson: "L.Lesson") -> int:
    n = len(lesson.lead.split()) + sum(len(x.split()) for x in lesson.remember)
    for b in L.blocks(lesson):
        if b[0] in ("p", "h", "note"):
            n += len(b[1].split())
        elif b[0] == "list":
            n += sum(len(x.split()) for x in b[1])
        elif b[0] == "req":
            n += sum(len(k.split()) + len(v.split()) for k, v in b[1])
        elif b[0] == "chart":
            n += 60
    return n


def read_minutes(lesson: "L.Lesson") -> int:
    return max(1, round(_words(lesson) / 230))


def course_minutes() -> int:
    return sum(read_minutes(x) for x in L.lessons())


def _number(lesson: "L.Lesson") -> int:
    return L.lessons().index(lesson) + 1


def _rows(current: str = "") -> str:
    out = []
    for i, x in enumerate(L.lessons(), start=1):
        cur = x.slug == current
        out.append('<li><a class="post' + (" cur" if cur else "") + '" data-lesson="' + escape(x.slug)
                   + '" href="/learn/' + escape(x.slug) + '"' + (' aria-current="page"' if cur else "") + ">"
                   '<span class="n">' + format(i, "02d") + "</span><span>"
                   '<span class="pk">Lesson ' + str(i) + " &middot; " + str(read_minutes(x)) + " min"
                   '<span class="done-mk">Done</span></span>'
                   "<h3>" + escape(x.title) + "</h3><p>" + escape(x.description) + "</p></span>"
                   '<span class="go">' + ("Reading" if cur else "Read &rarr;") + "</span></a></li>")
    return '<ul class="posts">' + "".join(out) + "</ul>"


def _nav() -> str:
    """The blog's bar, nobody marked current: the Learn tab arrives through
    site_nav, marked current there."""
    return BH._nav(False).replace(' class="nav-link on">Blog', ' class="nav-link">Blog')


def _org() -> dict:
    return BH._org()


def _course_ref() -> dict:
    return {"@type": "Course", "name": L.COURSE_NAME, "url": _SITE + "/learn",
            "description": L.COURSE_DESC, "provider": _org()}


def _lesson_schema(x: "L.Lesson") -> dict:
    return {"@type": ["Article", "LearningResource"], "headline": x.title, "name": x.title,
            "description": x.description, "url": _SITE + "/learn/" + x.slug,
            "datePublished": L.PUBLISHED, "dateModified": x.updated or L.PUBLISHED,
            "author": _org(), "publisher": _org(), "inLanguage": "en",
            "isAccessibleForFree": True, "educationalLevel": "Beginner",
            "learningResourceType": "Lesson", "position": _number(x),
            "keywords": L.KEYWORDS.get(x.slug, ""),
            "image": [_SITE + "/static/og-card-v6.png"],
            "isPartOf": _course_ref()}


def _shell(html: str) -> str:
    """The blog's page with the course's styles and script added."""
    return (html.replace("</style>", _CSS + "</style>", 1)
                .replace("</body>", "<script>" + _JS + "</script>\n</body>", 1))


# ── pages ────────────────────────────────────────────────────────────────────

def render_index() -> str:
    lessons = L.lessons()
    course = dict(_course_ref())
    course.update({"@context": "https://schema.org", "inLanguage": "en", "isAccessibleForFree": True,
                   "educationalLevel": "Beginner",
                   "offers": {"@type": "Offer", "price": 0, "priceCurrency": "USD", "category": "Free"},
                   "hasCourseInstance": {"@type": "CourseInstance", "courseMode": "Online",
                                         "courseWorkload": "PT" + str(course_minutes()) + "M"},
                   "hasPart": [_lesson_schema(x) for x in lessons]})
    first = lessons[0]
    return _shell(
        BH._head(L.COURSE_SEO_TITLE, L.COURSE_DESC, "/learn", "website", BH._schema(course))
        + _nav()
        + """
<main id="main">
<header class="blog-hero learn-hero">
  <div class="wrap">
    <div class="k">""" + escape(L.COURSE_NAME) + """ &middot; Free</div>
    <h1 class="disp">Learn to make money clipping</h1>
    <p class="lead">""" + escape(L.COURSE_LEAD) + """</p>
    <p class="brand">""" + escape(L.BRAND_LINE) + """</p>
    <div class="act">
      <a href="/learn/""" + escape(first.slug) + """" class="btn btn-go btn-lg">Start lesson 1</a>
      <p class="prog" data-total=\"""" + str(len(lessons)) + """\" hidden><b>0 of """ + str(len(lessons)) + """</b> lessons done</p>
    </div>
    <div class="meta">""" + str(len(lessons)) + """ lessons &middot; about """ + str(course_minutes()) + """ minutes &middot; nothing to sign up for</div>
  </div>
</header>

<section class="blog-sec" id="lessons">
  <div class="wrap">
    <div class="k">The lessons</div>
    <h2 class="disp">From your first campaign to your own clip channel</h2>
    """ + _rows() + """
  </div>
</section>

<section class="blog-sec" id="words" aria-labelledby="words-h">
  <div class="wrap">
    <div class="k">Glossary</div>
    <h2 class="disp" id="words-h">The words, explained</h2>
    <dl class="gloss">""" + "".join(
        '<div><dt>' + escape(t) + '</dt><dd>' + escape(d)
        + ' <a href="/learn/' + escape(slug) + '">More</a></dd></div>' for t, d, slug in L.GLOSSARY) + """</dl>
  </div>
</section>

<section class="blog-sec end" id="why">
  <div class="wrap">
    <div class="k">Why this course</div>
    <h2 class="disp">Honest about the money</h2>
    <div class="why">
      <div><b>Every figure is sourced</b><span>Rates, rules and studies are dated and linked, so you can check each one yourself.</span></div>
      <div><b>Nothing to buy</b><span>The course is free to read, with nothing to sign up for. It never promises an income, because nobody can.</span></div>
      <div><b>Each lesson ends on a step</b><span>Every lesson ends with the one thing to do next, in Highlightz or anywhere else.</span></div>
    </div>
  </div>
</section>
</main>
""" + BH._tail())


def render_lesson(slug: str) -> str | None:
    x = L.lesson(slug)
    if x is None:
        return None
    lessons = L.lessons()
    i = _number(x)
    prev = lessons[i - 2] if i > 1 else None
    nxt = lessons[i] if i < len(lessons) else None
    path = "/learn/" + x.slug
    schema = _lesson_schema(x)
    schema["@context"] = "https://schema.org"
    schema["mainEntityOfPage"] = _SITE + path
    schema["citation"] = [s.url for s in x.sources]
    text, label, href = L.do_step(x)
    pn = ('<nav class="pn" aria-label="Lessons">'
          + ('<a class="pv" href="/learn/' + escape(prev.slug) + '"><span class="pk">&larr; Lesson ' + str(i - 1)
             + "</span><b>" + escape(prev.title) + "</b></a>" if prev else "")
          + ('<a class="nx" href="/learn/' + escape(nxt.slug) + '"><span class="pk">Lesson ' + str(i + 1)
             + " &rarr;</span><b>" + escape(nxt.title) + "</b></a>" if nxt else
             '<a class="nx" href="/learn"><span class="pk">The end &rarr;</span><b>Back to the course</b></a>')
          + "</nav>")
    return _shell(
        BH._head((x.seo_title or x.title) + " | " + L.COURSE_NAME, x.description, path, "article",
                 BH._schema(schema))
        + _nav()
        + """
<header class="blog-hero">
  <div class="wrap">
    <a class="back" href="/learn"><span class="ar" aria-hidden="true">&larr;</span>""" + escape(L.COURSE_NAME) + """</a>
    <div class="k">Lesson """ + str(i) + " of " + str(len(lessons)) + """</div>
    <h1 class="disp">""" + escape(x.title) + """</h1>
    <p class="lead">""" + escape(x.lead) + """</p>
    <div class="meta">Free &middot; """ + str(read_minutes(x)) + " min read &middot; " + str(len(x.sources))
        + """ sources &middot; <a href="#sources">see them</a></div>
  </div>
</header>

<main class="art">
  <div class="wrap">
    <div class="art-body">
      """ + "".join(BH._block(b) for b in L.blocks(x)) + """
      <section class="rem" aria-labelledby="rem-h"><h2 id="rem-h">Remember</h2><ol>"""
        + "".join("<li>" + escape(r) + "</li>" for r in x.remember) + """</ol></section>
      <section class="do" aria-labelledby="do-h"><h2 id="do-h">Do it in Highlightz</h2>
        <p>""" + escape(text) + """</p>
        <a class="btn btn-go" href=\"""" + escape(href) + """\">""" + escape(label) + """</a>
      </section>
      <div class="done-row"><button type="button" class="done-btn" data-slug=\"""" + escape(x.slug)
        + """\" aria-pressed="false" hidden>Mark this lesson done</button>
        <span class="hint">Kept in this browser only.</span></div>
      """ + pn + """
    </div>
  </div>
</main>

<section class="blog-sec" id="sources" aria-label="Sources">
  <div class="wrap">
    <div class="k">Sources</div>
    <h2 class="disp">Where these figures come from</h2>
    <ol class="srcs">""" + "".join(
            "<li>" + BH._a(s.url, escape(s.label)) + '<span class="host">' + escape(BH._host(s.url))
            + "</span></li>" for s in x.sources) + """</ol>
  </div>
</section>

<section class="blog-sec end" id="more" aria-label="All lessons">
  <div class="wrap">
    <div class="k">""" + escape(L.COURSE_NAME) + """</div>
    <h2 class="disp">All """ + str(len(lessons)) + """ lessons</h2>
    """ + _rows(x.slug) + """
  </div>
</section>
""" + BH._tail())


# ── the course as markdown, for /llms-full.txt ───────────────────────────────

def course_markdown() -> str:
    out = ["## " + L.COURSE_TITLE + " (from /learn)", "",
           L.COURSE_LEAD + " " + L.BRAND_LINE + " " + _SITE + "/learn", ""]
    for i, x in enumerate(L.lessons(), start=1):
        out += ["### Lesson " + str(i) + ": " + x.title + " (" + _SITE + "/learn/" + x.slug + ")", "",
                x.lead, ""]
        for b in L.blocks(x):
            out += [line.replace("### ", "#### ", 1) if line.startswith("### ") else line
                    for line in BH._md_block(b)]
        out += ["Remember:"] + ["- " + r for r in x.remember] + [""]
        text, label, href = L.do_step(x)
        out += ["Do it in Highlightz: " + text + " (" + (_SITE + href if href.startswith("/") else href) + ")", ""]
        out += ["Sources: " + "; ".join(s.label + " (" + s.url + ")" for s in x.sources), ""]
    out += ["### The words, explained", ""]
    out += ["- " + t + ": " + d + " (" + _SITE + "/learn/" + slug + ")" for t, d, slug in L.GLOSSARY]
    out.append("")
    return "\n".join(out)
