"""No public page promises TikTok posting with nobody involved (2026-09-30).

TikTok's Direct Post rules put the choices (who can view, interactions,
disclosure, the music-usage agreement) on the person for each post. Since
2026-12-31 they can make them when they SCHEDULE a clip, so the pages may say
the Scheduler posts to TikTok at a time; Autopilot, which has nobody to ask,
still never does, and no page may say so. Checked with posting held back AND
released, because the pages render different copy for each.
"""

import re
import subprocess
import sys

import pytest

_RENDER = """
import re, html
from fastapi.testclient import TestClient
from src.dashboard import api
c = TestClient(api.app, base_url="https://testserver")
out = []
for p in ("/", "/compare", "/tutorial", "/blog/clipping-platforms"):
    t = c.get(p).text
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S)
    out.append(re.sub(r"\\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t))))
print("\\n".join(out))
"""

AUTO_TIKTOK = re.compile(r"Auto-posts to TikTok|switch on Autopilot to post it for you|"
                         r"posted to [^.]*TikTok[^.]* (by itself|with nobody in the loop)|"
                         r"Autopilot (posts|cuts and posts)[^.]*TikTok")


@pytest.mark.parametrize("flag", ["false", "true"])
def test_no_page_claims_tiktok_is_posted_for_you(flag):
    import os
    env = {**os.environ, "UPLOADS_ENABLED": flag, "PYTHONPATH": "."}
    text = subprocess.run([sys.executable, "-c", _RENDER], env=env, capture_output=True,
                          text=True, timeout=120).stdout
    assert len(text) > 5000, "the pages did not render"
    hits = [text[max(0, m.start() - 80):m.end() + 40] for m in AUTO_TIKTOK.finditer(text)]
    assert not hits, f"UPLOADS_ENABLED={flag}: {hits}"


def test_the_in_app_scheduler_card_does_not_either():
    from src.dashboard.aurora_html import DASHBOARD_HTML as page
    assert "Connect YouTube, TikTok and Instagram and have every clip" not in page


def test_the_privacy_policy_says_how_tiktok_posting_works():
    """2026-09-30: the policy said the tokens "upload clips you schedule", which
    for TikTok was untrue then. Scheduled posts exist since 2026-12-31, and the
    policy says when one goes out and whose settings it carries."""
    from src.dashboard import api
    p = api.PRIVACY_HTML
    assert "upload clips you schedule" not in p
    assert ("a TikTok post is made only when you press Post or at the time you scheduled that clip for, "
            "with the visibility and other settings you choose for it each time") in p
    assert "for YouTube and Instagram, when you switch on Autopilot" in p
    assert "the picture is not stored" in p
    # Re-dated with the Terms and the Cookie Policy when campaigns were added
    # (2026-10-23), and again when the Cookie Policy stopped a visitor's
    # cookie (2026-11-24), again for YouTube's required lines (2026-12-07),
    # again for Kick Highlights (2026-12-08), and again for clips cut from a
    # scanned past broadcast (2026-12-18), and again for the scheduled TikTok
    # posts above (2026-12-31).
    assert "Effective date: December 31, 2026" in p
