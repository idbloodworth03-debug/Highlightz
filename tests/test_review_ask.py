"""Getting reviews onto the site without taking the decision away from the
person who wrote them.

Owner, 2026-12-26: "why cant we use peoples reviews on my site I have like
great reviews I want to use and showcase to people", then "why do they have
to tick the box no one has ticked it yet".

Why a yes is needed stays as it was: somebody's words on a marketing page are
theirs to give, and the form told them it was private unless they agreed.
What was wrong was HOW it asked: a small unticked box under a note that read
like a warning, so nobody ticked it. Two changes, held here:

  * the form asks as a choice of two send buttons, "Send and show it on the
    site" and "Send privately", so every review comes with an answer;
  * the owner can ASK the author of a review already sent privately, once.
    The author sees their own stars and words and says yes or no. Yes is
    their consent (the owner still presses Publish); no is final; nobody is
    asked twice; nobody but the author can answer; and the admin page still
    cannot publish anything its author has not agreed to.
"""

import asyncio
import base64
import json as _j
import pathlib

import pytest

from src.feedback import reviews

ROOT = pathlib.Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    monkeypatch.setattr(reviews, "_INDEX", tmp_path / "reviews.json")
    reviews._reviews.clear()
    reviews._loaded = False
    yield
    reviews._reviews.clear()


def _private(uid="u1", comment="It caught the clutch before I did.", stars=5):
    return reviews.add(uid, uid + "_name", stars, comment, publish_consent=False)


# ── the rules ────────────────────────────────────────────────────────────────

def test_asking_does_not_publish_or_give_consent():
    r = _private()
    asked = reviews.ask(r.id, now=1000.0)
    assert asked.asked_at == 1000.0 and asked.publish_consent is False and asked.approved is False
    assert reviews.published() == []
    assert reviews.pending_ask("u1").id == r.id and reviews.pending_ask("someone_else") is None


def test_yes_is_their_consent_and_the_owner_still_has_to_publish():
    r = _private()
    reviews.ask(r.id)
    done = reviews.answer(r.id, "u1", True, "  Dave  ")
    assert done.publish_consent is True and done.display_name == "Dave" and done.ask_answer == "yes"
    assert reviews.published() == [], "a yes published it without the owner pressing Publish"
    reviews.set_approved(r.id, True)
    assert [p.public()["name"] for p in reviews.published()] == ["Dave"]
    assert reviews.pending_ask("u1") is None


def test_no_is_final_and_keeps_it_private():
    r = _private()
    reviews.ask(r.id)
    done = reviews.answer(r.id, "u1", False, "Dave")
    assert done.publish_consent is False and done.display_name == "" and done.ask_answer == "no"
    assert reviews.pending_ask("u1") is None
    with pytest.raises(ValueError, match="said no"):
        reviews.ask(r.id)
    with pytest.raises(ValueError):
        reviews.answer(r.id, "u1", True)          # a second answer cannot flip it


def test_nobody_is_asked_twice():
    r = _private()
    reviews.ask(r.id)
    with pytest.raises(ValueError, match="already been asked"):
        reviews.ask(r.id)


def test_only_the_author_can_answer():
    r = _private()
    reviews.ask(r.id)
    with pytest.raises(ValueError, match="not one of your reviews"):
        reviews.answer(r.id, "somebody_else", True, "Mallory")
    assert reviews._reviews[r.id].publish_consent is False
    with pytest.raises(ValueError):
        reviews.answer("no-such-review", "u1", True)


def test_what_cannot_be_asked():
    agreed = reviews.add("u2", "x", 5, "great", publish_consent=True)
    with pytest.raises(ValueError, match="already agreed"):
        reviews.ask(agreed.id)
    stars_only = _private("u3", comment="")
    with pytest.raises(ValueError, match="no comment"):
        reviews.ask(stars_only.id)
    assert reviews.ask("no-such-review") is None
    never_asked = _private("u4")
    with pytest.raises(ValueError, match="nothing to answer"):
        reviews.answer(never_asked.id, "u4", True)


def test_reviews_saved_before_this_still_load(tmp_path):
    (tmp_path / "reviews.json").write_text(_j.dumps([{
        "id": "old", "user_id": "u9", "username": "n", "stars": 5, "comment": "nice",
        "publish_consent": False, "display_name": "", "approved": False, "created_at": 1.0}]))
    reviews._reviews.clear()
    reviews._loaded = False
    (old,) = reviews.all_reviews()
    assert old.asked_at == 0 and old.ask_answer == "" and reviews.ask("old") is not None


# ── over the wire ────────────────────────────────────────────────────────────

@pytest.fixture
def client(monkeypatch):
    from fastapi.testclient import TestClient
    from src.auth import users as user_store
    from src.dashboard import api

    people = {"u1": {"id": "u1", "username": "wren", "subscription_status": "none"},
              "u2": {"id": "u2", "username": "other", "subscription_status": "none"},
              "boss": {"id": "boss", "username": "boss", "is_admin": True, "subscription_status": "active"}}
    monkeypatch.setattr(user_store, "get_by_id", lambda uid: people.get(uid))
    notes, events = [], []
    monkeypatch.setattr(user_store, "add_notices", lambda n: notes.append(dict(n)) or len(n))

    async def _bc(msg, user_id=None):
        events.append((msg.get("event"), user_id))
    monkeypatch.setattr(api, "broadcast", _bc)
    c = TestClient(api.app)

    def login(uid):
        from itsdangerous import TimestampSigner
        c.cookies.clear()
        data = base64.b64encode(_j.dumps({
            "auth": True, "user_id": uid, "username": people[uid]["username"],
            "is_admin": bool(people[uid].get("is_admin")),
            "subscription_status": people[uid]["subscription_status"]}).encode())
        c.cookies.set("session", TimestampSigner(api.settings.dashboard_secret_key).sign(data).decode())
        return c
    c.login, c.notes, c.events = login, notes, events
    return c


def test_the_owner_asks_and_only_the_author_is_told(client):
    r = _private()
    assert client.login("u1").post(f"/admin/reviews/{r.id}/ask").status_code == 403, "anybody could ask"
    out = client.login("boss").post(f"/admin/reviews/{r.id}/ask")
    assert out.status_code == 200 and out.json()["asked_at"] > 0 and out.json()["publish_consent"] is False
    assert ("review_publish_ask", "u1") in client.events and ("inbox_changed", "u1") in client.events
    assert all(uid == "u1" for _e, uid in client.events), "the question went to somebody else"
    (note,) = client.notes
    assert list(note) == ["u1"] and "nothing is shown unless you say yes" in note["u1"]["body"]
    # Asked once: the second press is refused with why.
    again = client.login("boss").post(f"/admin/reviews/{r.id}/ask")
    assert again.status_code == 400 and "already been asked" in again.json()["detail"]
    assert client.login("boss").post("/admin/reviews/nope/ask").status_code == 404


def test_the_card_is_on_me_for_the_author_and_nobody_else(client):
    r = _private()
    assert client.login("u1").get("/me").json()["review_publish_ask"] is None
    client.login("boss").post(f"/admin/reviews/{r.id}/ask")
    mine = client.login("u1").get("/me").json()["review_publish_ask"]
    assert mine == {"id": r.id, "stars": 5, "comment": "It caught the clutch before I did."}
    assert client.login("u2").get("/me").json()["review_publish_ask"] is None


def test_saying_yes_lets_the_owner_publish_it(client):
    r = _private()
    client.login("boss").post(f"/admin/reviews/{r.id}/ask")
    client.events.clear()
    assert client.login("u2").post("/reviews/consent", json={"id": r.id, "yes": True}).status_code == 400
    ok = client.login("u1").post("/reviews/consent", json={"id": r.id, "yes": True, "display_name": "Wren"})
    assert ok.status_code == 200
    assert ("review_publish_ask", "u1") in client.events, "their other tabs would keep showing the card"
    assert client.login("u1").get("/me").json()["review_publish_ask"] is None
    rows = client.login("boss").get("/admin/reviews").json()["reviews"]
    assert rows[0]["publish_consent"] is True and rows[0]["display_name"] == "Wren" and not rows[0]["approved"]
    client.login("boss").post(f"/admin/reviews/{r.id}/approve", json={"approved": True})
    assert [p.public()["name"] for p in reviews.published()] == ["Wren"]


def test_saying_no_keeps_it_off_the_site(client):
    r = _private()
    client.login("boss").post(f"/admin/reviews/{r.id}/ask")
    assert client.login("u1").post("/reviews/consent", json={"id": r.id, "yes": False}).status_code == 200
    row = client.login("boss").get("/admin/reviews").json()["reviews"][0]
    assert row["publish_consent"] is False and row["ask_answer"] == "no"
    assert client.login("u1").get("/me").json()["review_publish_ask"] is None
    assert client.login("boss").post(f"/admin/reviews/{r.id}/ask").status_code == 400


# ── the form, the card and the admin page ────────────────────────────────────

def _dash():
    from src.dashboard.aurora_html import DASHBOARD_HTML
    return DASHBOARD_HTML


def test_the_form_asks_as_a_choice_not_a_box():
    js = _dash()
    form = js[js.index("function ReviewPrompt("):js.index("function ReviewPrompt(") + 5000]
    assert 'type="checkbox"' not in form, "the tick box nobody ticked is back"
    assert "onClick={()=>submit(true)}" in form and "Send and show it on the site" in form
    assert "onClick={()=>submit(false)}" in form and "Send privately" in form
    assert "publish_consent: !!consent, display_name: consent ? name : ''" in form, \
        "a name was sent with a review that was meant to stay private"
    # Both choices sit behind the same condition: a rating, nothing about how high.
    assert form.count("disabled={busy||!stars}") == 2


def test_the_card_is_wired_end_to_end():
    js = _dash()
    assert "function ReviewPublishAsk({ ask, onDone, onClose })" in js
    assert "fetch('/reviews/consent'" in js and "Yes, show it" in js and "No, keep it private" in js
    assert "msg.event==='review_publish_ask'" in js, "the event has no handler"
    assert "me.review_publish_ask && !publishAskClosed" in js
    src = (ROOT / "src/dashboard/api.py").read_text()
    assert '"review_publish_ask":  _review_publish_ask_for(uid),' in src, "a reload would lose the card"
    assert src.count('broadcast({"event": "review_publish_ask"}, user_id=') == 2


def test_the_admin_page_can_ask_and_still_cannot_publish_without_consent():
    src = (ROOT / "src/dashboard/api.py").read_text()
    a = src.index("function rvRow(r){")
    row = src[a:src.index("async function loadReviews()", a)]
    assert "Ask to publish" in row and "rv-ask" in row
    # Publish is still offered only inside the consent branch.
    assert row.index("const act = r.publish_consent") < row.index("rv-act") < row.index("r.ask_answer === 'no'")
    assert "asked, said no" in row and "waiting" in row and "no consent" in row
    assert "'/admin/reviews/' + ask.dataset.id + '/ask'" in src
