"""Our Product Hunt page (owner, 2026-12-21): linked from every public
footer, and named as one of our profiles in the structured data, so a search
engine can find the listing and tie it to the brand."""

from __future__ import annotations

import json
import re

from fastapi.testclient import TestClient

from src.dashboard import api, site_nav

client = TestClient(api.app)

PAGES = ["/", "/tutorial", "/compare", "/blog", "/blog/clipping-platforms", "/affiliates",
         "/tos", "/privacy", "/twitch-clipping-bot", "/kick-clipping-bot", "/learn",
         "/learn/how-clippers-get-paid"]


def test_the_address_is_the_product_page_not_one_launch():
    assert site_nav.PRODUCT_HUNT_URL == "https://www.producthunt.com/products/highlightz"


def test_every_public_footer_links_it():
    for p in PAGES:
        page = client.get(p).text
        assert site_nav.PH_LINK in page, f"{p}: no Product Hunt link in the footer"
        foot = re.search(r"<footer.*?</footer>", page, re.S)
        assert foot and site_nav.PRODUCT_HUNT_URL in foot.group(0), f"{p}: not in the footer"


def test_the_brand_tags_name_it():
    assert site_nav.PRODUCT_HUNT_URL in api.ORG_PROFILES
    page = client.get("/").text
    orgs = []
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S):
        data = json.loads(block)
        nodes = data.get("@graph", [data]) if isinstance(data, dict) else data
        orgs += [n for n in nodes if isinstance(n, dict) and n.get("@type") == "Organization"
                 and "sameAs" in n]
    assert orgs and site_nav.PRODUCT_HUNT_URL in orgs[0]["sameAs"]
