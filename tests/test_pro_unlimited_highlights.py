"""Pro gets unlimited Highlight clips (owner, 2026-12-08: "let pro get
unlimited highlight clips from now on"), and Studio with it, since Studio is
everything in Pro and more. The budget is the unlimited sentinel, so it is
printed as "Unlimited" everywhere and never as the number; Free keeps its 5.
"""

from __future__ import annotations

from src.billing import plans


def test_pro_and_studio_are_unlimited_and_free_is_not():
    assert plans.PLAN_LIMITS["pro"]["max_suggested"] >= plans.UNLIMITED_PENDING
    assert plans.PLAN_LIMITS["studio"]["max_suggested"] >= plans.UNLIMITED_PENDING
    assert plans.PLAN_LIMITS["free"]["max_suggested"] < 100
    assert plans.highlights_text(plans.PLAN_LIMITS["pro"]) == "Unlimited"
    assert plans.highlights_text(plans.PLAN_LIMITS["free"]) == str(plans.PLAN_LIMITS["free"]["max_suggested"])


def test_no_page_prints_the_sentinel():
    from fastapi.testclient import TestClient
    from src.dashboard import api
    c = TestClient(api.app)
    for path in ("/", "/llms.txt", "/llms-full.txt", "/tutorial", "/compare", "/billing/paywall"):
        assert "1000000000" not in c.get(path).text, path


def test_a_pro_highlight_always_has_room(monkeypatch):
    from src.dashboard import api
    from src.auth import users as user_store
    monkeypatch.setattr(user_store, "get_by_id",
                        lambda uid: {"id": uid, "plan": "pro", "subscription_status": "active"})
    monkeypatch.setattr(api, "_clips", {f"s{i}": {"id": f"s{i}", "user_id": "u", "status": "pending",
                                                  "suggested": True} for i in range(500)})
    used, room = api.suggestion_room("u")
    assert used == 500 and room >= plans.UNLIMITED_PENDING
