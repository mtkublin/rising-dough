"""`?tour=1` on a full-page load opens the page's tour card (#714, what's new `show me`).

The card is the one ⋮ `tour this page` opens (not a first visit, marked seen on load), whatever the
first-visit rule and the Settings switch say. A running guide's step card still owns its page; an
admin-only tour opens nothing for a member. State is read from the DB; bodies through locators.
"""

from __future__ import annotations

import sqlite3

import pytest
from fastapi.testclient import TestClient

from budget_planner import clock
from budget_planner.services import guide as guide_svc
from tests.contract.conftest import covers
from tests.ui_map import _html
from tests.ui_map.locator import by_id

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, admin_client, db

CARD = by_id("guide-card")


@pytest.fixture(autouse=True)
def _tours_off_by_the_switch(db: sqlite3.Connection) -> None:
    """The Settings switch is off: only `tour=1` may open a tour."""
    db.execute("UPDATE user_preferences SET value = 'false' WHERE key = 'guide_tours_auto'")
    db.commit()


def _card_text(body: str) -> str:
    return _html.all_text(body, CARD) if _html.exists(body, CARD) else ""


def _seen_rows(db: sqlite3.Connection) -> list[str]:
    rows = db.execute("SELECT tour_id FROM guide_tours_seen WHERE user_id = 1 ORDER BY id")
    return [r[0] for r in rows.fetchall()]


@covers("GET /accounts")
def test_tour_param_opens_the_page_tour_once_asked_for(
    client: TestClient, db: sqlite3.Connection
) -> None:
    plain = client.get("/accounts")
    assert "tour · accounts" not in _card_text(plain.text)
    body = client.get("/accounts?tour=1").text
    text = _card_text(body)
    assert "tour · accounts" in text
    assert "first visit" not in text
    card = _html.resolve_one(body, CARD)
    post = card.get("hx-post")
    assert post, "the card marks the tour seen on load"
    assert client.post(str(post), headers={"HX-Request": "true"}).status_code == 204
    assert _seen_rows(db) == ["/accounts"]


@covers("GET /plan")
def test_tour_param_keeps_the_tab_of_the_tour_id(client: TestClient) -> None:
    body = client.get("/plan?tab=year&tour=1").text
    assert "tour · plan" in _card_text(body)


@covers("GET /accounts")
def test_a_running_guide_step_card_wins_over_tour_param(
    client: TestClient, db: sqlite3.Connection
) -> None:
    guide_svc.start(db, 1, clock.utc_now(), scope=None, done_steps=("account",))
    text = _card_text(client.get("/accounts?tour=1").text)
    assert text
    assert "tour · accounts" not in text


@covers("GET /settings/users")
def test_admin_only_tour_opens_for_an_admin_and_nothing_for_a_member(
    client: TestClient, db: sqlite3.Connection
) -> None:
    member = client.get("/settings/users?tour=1")
    assert _card_text(member.text) == ""  # a member gets the 404 page, no card
    db.execute("UPDATE users SET is_admin = 1 WHERE id = 1")
    db.commit()
    assert "tour \u00b7 settings" in _card_text(client.get("/settings/users?tour=1").text)


@covers("GET /ledger")
def test_a_page_without_a_tour_ignores_the_param(client: TestClient) -> None:
    assert _card_text(client.get("/ledger?view=nonsense&tour=1").text) == ""
