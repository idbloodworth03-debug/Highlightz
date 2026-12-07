"""The lines YouTube's API Services policies require (2026-12-07, for the
YouTube API Services audit): the Terms bind users to the YouTube Terms of
Service, and the Privacy Policy says the Service uses YouTube API Services,
links Google's Privacy Policy, says what is accessed, stored, used and
shared, and how to revoke access, including Google's own security page."""
from src.dashboard import api


def test_the_terms_bind_users_to_youtubes_terms():
    t = api.TOS_HTML
    assert "uses YouTube API Services" in t
    assert 'href="https://www.youtube.com/t/terms"' in t
    assert "you agree to be bound by the" in t


def test_the_privacy_policy_has_youtubes_required_parts():
    p = api.PRIVACY_HTML
    assert 'id="youtube">6b. YouTube API Services' in p
    assert 'href="https://www.youtube.com/t/terms"' in p
    assert 'href="https://policies.google.com/privacy"' in p
    assert 'href="https://security.google.com/settings/security/permissions"' in p
    for part in ("What we access.", "What we store.", "How we use and share it.",
                 "Cookies.", "Removing our access."):
        assert part in p


def test_what_the_policy_says_matches_what_the_code_does():
    """It says disconnecting revokes and deletes at once, and that only two
    calls are made: upload, and read the connected channel."""
    import inspect
    from src.publish.providers import youtube
    from src.publish import connections
    src = inspect.getsource(youtube)
    assert '"mine": "true"' in src and "upload/youtube/v3/videos" in src
    assert "youtube.upload" in src and "youtube.readonly" in src
    assert "_conns.pop((user_id, platform), None)" in inspect.getsource(connections.remove)
    assert "await p.revoke(c)" in inspect.getsource(api.publish_disconnect)
