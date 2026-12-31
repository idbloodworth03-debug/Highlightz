"""Once Free has closed, no public page may still offer a free plan.

Owner, 2026-12-21: "the free tier will be going away after christmas ... Free
will now 5$ a month and the hours things will go away". The switch is
FREE_CLOSED_AT in .env (scripts/free_to_basic.py), read when the app starts,
and most public pages are assembled at import. So this renders them the way
production will: a fresh interpreter with the switch set, every page in the
sitemap plus the sign-in page, the plans page and the two files written for
language models.

Two halves. No page may make any of the claims that were true of Free (free
to start, no card, "on Free", cancelling returns you to Free). And the pages
say what replaced it: Basic at $5 a month beside Pro and Studio, in the plan
columns, the structured data and the Terms, with both dates of the two weeks.

The one place "no card" stays is /promote, where it is still true: asking
for a campaign needs an account and nothing else.
"""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CLOSED = 1_798_300_000            # 2026-12-26 13:46 UTC

RENDER = r'''
import json, re, sys
from fastapi.testclient import TestClient
from src.dashboard import api
c = TestClient(api.app)
paths = sorted(set(re.findall(r"<loc>https://highlightz\.app(/[^<]*)</loc>", c.get("/sitemap.xml").text)))
paths += [p for p in ("/login", "/billing/paywall", "/llms.txt", "/llms-full.txt") if p not in paths]
out = {}
for path in paths:
    r = c.get(path, follow_redirects=True)
    body = re.sub(r"<script(?![^>]*ld\+json).*?</script>|<style.*?</style>", " ", r.text, flags=re.S)
    out[path] = {"status": r.status_code,
                 "text": re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body)).replace("&middot;", "·")}
out["_pricing"] = {"status": 200, "text": api._pricing()}
out["_cards"] = {"status": 200, "text": api._paywall_plans()}
sys.stdout.write("PAGES::" + json.dumps(out))
'''


@pytest.fixture(scope="module")
def pages(tmp_path_factory):
    env = dict(os.environ, FREE_CLOSED_AT=str(CLOSED), STRIPE_PRICE_ID_BASIC="price_basic",
               FREE_WATCH_HOURS_WEEK="0", PRO_PRICE="25", STUDIO_PRICE="250", STUDIO_INTERVAL="year",
               LOCAL_STORAGE_PATH=str(tmp_path_factory.mktemp("store")), PYTHONPATH=str(ROOT))
    done = subprocess.run([sys.executable, "-c", RENDER], cwd=ROOT, env=env, capture_output=True,
                          text=True, timeout=240)
    assert "PAGES::" in done.stdout, done.stderr[-2000:]
    return json.loads(done.stdout.split("PAGES::", 1)[1])


# What was true of Free and is true of nothing now.
GONE = ("Start clipping free", "Start free", "Free to start", "free to start", "stay free",
        "Free plan ·", "free plan with no card", "Free plan with no card", "$0, no card",
        " on Free,", " on Free ", " on Free.", "On Free", "the free plan one", "Free is free",
        "back on Free", "back on the free plan", "account to Free", "starts on the free plan",
        "free account gets", "Free accounts can", "including the free plan", "Free plan included",
        "Free watches", "The Free plan watches", "Ahead of Free", '"lowPrice": "0.00"',
        "the free one included", "Free included")
NO_CARD_STILL_TRUE = ("/promote",)
# Somebody else's free plan, on the pages that compare us with them.
THEIRS = ("60 credits a month on Free, 150 on Starter, 300 on Pro",)


def test_every_page_rendered(pages):
    assert len(pages) > 25, "the sitemap gave too few pages to mean anything"
    bad = {p: v["status"] for p, v in pages.items() if v["status"] != 200}
    assert not bad, bad


def test_no_page_still_offers_a_free_plan(pages):
    found = []
    for path, page in pages.items():
        for theirs in THEIRS:
            page["text"] = page["text"].replace(theirs, "")
        for phrase in GONE:
            if phrase in page["text"]:
                i = page["text"].index(phrase)
                found.append(f"{path}: ...{page['text'][max(0, i - 60):i + len(phrase) + 60]}...")
        if path not in NO_CARD_STILL_TRUE:
            for phrase in ("no card", "No card"):
                if phrase in page["text"]:
                    i = page["text"].index(phrase)
                    found.append(f"{path}: ...{page['text'][max(0, i - 60):i + 70]}...")
    assert not found, "\n".join(found[:25])


def test_the_landing_page_sells_basic_pro_and_studio(pages):
    home = pages["/"]["text"]
    assert "Start clipping" in home and "From $5 a month · Twitch and Kick · cancel any time" in home
    assert "Pro ten and Basic one, with no time limit on any of them." in home
    assert '"lowPrice": "5.00"' in home and '"highPrice": "250.00"' in home
    assert "Basic $5/month, Pro $25/month or Studio $250/year." in home
    assert "1 on Basic, 10 on Pro, 30 on Studio" in home
    assert "Basic is $5 a month, Pro is $25 a month and Studio is $250 a year" in home
    assert "On every plan it keeps watching, with the tab open or closed" in home
    # No plan, no scan (owner, 2026-12-27: "dont let them get a free scan").
    assert "Your first scan is free." not in home
    assert "On every plan: 5 a month on Basic, no limit on Pro and Studio." in home
    pricing = pages["_pricing"]["text"]
    assert pricing.index(">Basic<") < pricing.index(">Pro<") < pricing.index(">Studio<")
    assert "Plans start at $5 a month." in pricing and ">Free<" not in pricing


def test_the_plans_page_and_sign_in(pages):
    cards = pages["_cards"]["text"]
    assert cards.index("plan=basic") < cards.index("plan=pro") < cards.index("plan=studio")
    assert "Pick a plan to start clipping" in pages["/billing/paywall"]["text"]
    login = pages["/login"]["text"]
    assert "Sign in free — plans from $5/month" in login.replace("&mdash;", "—")
    assert ("Watching a channel or scanning a past stream needs a plan: they start at $5/month"
            in login)
    assert "scan is free" not in login


def test_the_terms_say_what_happens_and_when(pages):
    tos = pages["/tos"]["text"]
    # The pages were changed after the close (2026-12-31, scheduled TikTok posts):
    # they carry the later date.
    assert "Effective date: December 31, 2026" in tos
    assert "The Service is offered on three paid plans. Basic is $5/month" in tos
    assert "The free plan closed to new accounts on December 26, 2026." in tos
    assert "keeps the free plan, with no weekly limit on live monitoring, until January 9, 2027" in tos
    assert "its channels are kept, not removed, and its clips remain in its library" in tos
    assert "does not expire" not in tos
    privacy = pages["/privacy"]["text"]
    assert "Effective date: December 31, 2026" in privacy
    assert "until December 26, 2026 the free plan counted how long your channels were live" in privacy


def test_the_other_pages_name_basic(pages):
    assert "Basic — $5/month, no time limit." in pages["/llms.txt"]["text"]
    assert "| | Basic | Pro (most popular) | Studio |" in pages["/llms-full.txt"]["text"]
    assert "Cancelling keeps the plan until the end of the paid period" in pages["/llms-full.txt"]["text"]
    assert "Basic is $5 a month with no time limit" in pages["/tutorial"]["text"]
    assert "At the bottom, yes: Basic is $5 a month" in pages["/compare"]["text"]
    assert "Basic · 1 channel · $5/month · no time limit" in pages["/twitch-clipping-bot"]["text"]
    assert "From $5 a month." in pages["/kick-clipping-bot"]["text"]
    assert "Plans from $5 a month." in pages["/blog"]["text"]
    assert "Anyone with a Highlightz account, with or without a plan." in pages["/affiliates"]["text"]


def test_with_free_open_the_same_pages_are_as_they_were():
    """The other direction: none of the closed wording leaks while Free is
    open. (The rest of the suite holds what those pages say.)"""
    from src.dashboard import api
    assert not api._free_closed()
    assert "Start clipping free" in api.LANDING_HTML and "Free plan &middot; one channel" in api.LANDING_HTML
    assert '"lowPrice": "0.00"' in api.LANDING_HTML
    assert "Free to start &mdash; no card needed" in api.LOGIN_HTML
    assert "The Service offers a free plan and two paid plans." in api.TOS_HTML
    assert "Effective date: December 31, 2026" in api.TOS_HTML


def test_the_swaps_still_match_the_pages_they_rewrite():
    """A swap whose text has drifted from the page silently stops applying,
    and the page would go on offering a free plan after the close."""
    from src.dashboard import api
    for was, _now in api._free_closed_swaps():
        assert was in api._LANDING_PRE_FREE, f"this line of the landing page moved: {was[:50]}"
    tos, privacy = _legal(api)
    for was, _now in tos:
        assert was in api.TOS_HTML, f"Terms line moved: {was[:50]}"
    for was, _now in privacy:
        assert was in api.PRIVACY_HTML, f"Privacy line moved: {was[:50]}"


def _legal(api):
    from config.settings import settings
    before = settings.free_closed_at
    settings.free_closed_at = float(CLOSED)
    try:
        return api._legal_free_closed_swaps()
    finally:
        settings.free_closed_at = before
