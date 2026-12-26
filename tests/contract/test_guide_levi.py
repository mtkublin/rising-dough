"""Levi in the guide card (#349, ADR-0192, docs/design/guide): fed line, held-back toast, badge.

The card reads the starter's state and never sets it; the guide writes no starter feed rows.
"""

from __future__ import annotations

import json
import sqlite3

import pytest
from bs4 import Tag
from fastapi.testclient import TestClient

from budget_planner import clock
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.domain.goals import GoalKind, NewGoal
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    goals as goals_repo,
)
from budget_planner.services import guide as guide_svc, preferences as preferences_svc
from tests.contract.conftest import covers
from tests.ui_map import _html, starter as ui
from tests.ui_map.locator import by_id, by_testid

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db

HX = {"HX-Request": "true", "HX-Current-URL": "https://testserver/accounts"}
CARD = by_id("guide-card")
FED = by_testid("guide-fed")


def _guide_on(db: sqlite3.Connection, step: str, user_id: int = 1) -> None:
    db.execute(
        "INSERT INTO guide_state (user_id, status, current_step, scope, version)"
        " VALUES (?, 'in_progress', ?, 'all', 1)"
        " ON CONFLICT (user_id) DO UPDATE SET"
        " status = 'in_progress', current_step = excluded.current_step",
        (user_id, step),
    )
    db.commit()


def _account(db: sqlite3.Connection, user_id: int = 1) -> None:
    accounts_repo.create(db, user_id, NewAccount(name="Cash", currency="PLN", opening_balance=0))
    db.commit()


def _feed_step(db: sqlite3.Connection) -> None:
    """The user adds an account; the guide marks the `account` step done."""
    _account(db)
    guide_svc.refresh(db, 1, clock.utc_now())
    db.commit()


def _badge_span(html: str) -> Tag:
    found = _html.resolve_one(html, ui.badge).find("span")
    assert isinstance(found, Tag)
    return found


def _starter_rows(db: sqlite3.Connection) -> dict[str, int]:
    names = [
        r[0]
        for r in db.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name LIKE 'starter%'"
        )
    ]
    assert names
    return {
        n: int(db.execute(f"SELECT COUNT(*) FROM {n}").fetchone()[0])  # noqa: S608  # names come from sqlite_master
        for n in names
    }


def _jar(html: str) -> Tag:
    jar = _html.resolve_one(html, FED).find("span", class_="rd-starter")
    assert isinstance(jar, Tag)
    return jar


@covers("GET /guide/card", "GET /starter/badge")
def test_fed_line_shows_the_real_state_badge_is_fed_and_toast_is_held(
    client: TestClient, db: sqlite3.Connection
) -> None:
    client.get("/starter/badge", headers=HX)  # launch: nothing satisfied yet
    _guide_on(db, "account")
    _feed_step(db)

    badge = client.get("/starter/badge", headers=HX)  # the badge refetch syncs; the card reads
    card = client.get("/guide/card", headers=HX)
    assert card.status_code == 200
    fed = _html.resolve_one(card.text, FED)
    assert fed.get_text(" ", strip=True) == "Jar on the counter · Levi is fed"
    assert fed.has_attr("data-starter-only")
    assert _jar(card.text)["data-state"] == "bubbly"  # the starter's own state: 26 points
    assert _jar(card.text).has_attr("data-fed")

    assert _badge_span(badge.text).has_attr("data-fed")  # the header jar plays its reaction
    assert _badge_span(badge.text)["data-state"] == _jar(card.text)["data-state"]
    assert "HX-Trigger" not in badge.headers  # no toast for first_account
    stamped = db.execute(
        "SELECT announced_at FROM starter_milestones WHERE user_id = 1"
        " AND milestone = 'first_account'"
    ).fetchone()
    assert stamped is not None
    assert stamped["announced_at"] is not None


@covers("GET /guide/card", "GET /starter/badge")
def test_only_the_milestone_the_card_shows_is_held_back(
    client: TestClient, db: sqlite3.Connection
) -> None:
    client.get("/starter/badge", headers=HX)  # launch
    _guide_on(db, "account")
    _account(db)
    categories_repo.create(db, 1, NewCategory(name="Gym", direction=Direction.EXPENSE))
    guide_svc.refresh(db, 1, clock.utc_now())
    db.commit()

    badge = client.get("/starter/badge", headers=HX)

    toast = json.loads(badge.headers["HX-Trigger"])["toast"]
    assert toast["message"] == "Own flavour. First own category, Levi's fed."  # not the account's


@covers("GET /starter/badge")
def test_toast_still_shows_without_a_guide_card(client: TestClient, db: sqlite3.Connection) -> None:
    client.get("/starter/badge", headers=HX)
    _account(db)  # no guide run: the starter toasts as before
    badge = client.get("/starter/badge", headers=HX)
    toast = json.loads(badge.headers["HX-Trigger"])["toast"]
    assert toast["message"] == "Jar on the counter. First account, Levi's fed."


@covers("GET /guide/card")
def test_hidden_starter_card_has_no_levi_and_no_fed(
    client: TestClient, db: sqlite3.Connection
) -> None:
    preferences_svc.set_starter_preferences(db, 1, show=False, name="Levi")
    db.commit()
    _guide_on(db, "account")
    _feed_step(db)
    card = client.get("/guide/card", headers=HX)
    assert card.status_code == 200
    assert _html.count(card.text, FED) == 0
    assert "data-starter-only" not in card.text
    text = _html.all_text(card.text, CARD)
    assert "Levi" not in text
    assert "fed" not in text


@covers("GET /guide/card", "GET /starter/badge")
@pytest.mark.parametrize(("reached", "state"), [(False, "bubbly"), (True, "rising")])
def test_jar_state_is_read_from_the_starter(
    client: TestClient, db: sqlite3.Connection, reached: bool, state: str
) -> None:
    client.get("/starter/badge", headers=HX)
    _guide_on(db, "account")
    _feed_step(db)
    if reached:
        goal = goals_repo.insert_goal(
            db,
            1,
            NewGoal(kind=GoalKind.ENVELOPE, name="Laptop", target_amount=1000, currency="PLN"),
        )
        goals_repo.stamp_first_reached(db, 1, goal.id)
        db.commit()
    badge = client.get("/starter/badge", headers=HX)
    card = client.get("/guide/card", headers=HX)
    assert _jar(card.text)["data-state"] == state
    assert _badge_span(badge.text)["data-state"] == state


@covers("GET /guide/card", "POST /guide/next", "POST /guide/pause", "POST /guide/resume")
def test_guide_routes_write_no_starter_rows_and_spare_other_users(
    client: TestClient, db: sqlite3.Connection
) -> None:
    client.get("/starter/badge", headers=HX)
    _guide_on(db, "account")
    _feed_step(db)
    client.get("/starter/badge", headers=HX)  # the starter settles its own rows first
    client.get("/guide/card", headers=HX)  # and its badge snapshot (a cache, not a feed)
    db.execute(
        "INSERT INTO users (id, name, email, password_hash) VALUES (2, 'o', 'o@example.test', 'x')"
    )
    db.commit()
    before = _starter_rows(db)
    client.get("/guide/card", headers=HX)
    client.post("/guide/next", headers=HX)
    client.post("/guide/pause", headers=HX)
    client.post("/guide/resume", headers=HX)
    assert _starter_rows(db) == before
    assert db.execute("SELECT COUNT(*) FROM guide_state WHERE user_id = 2").fetchone()[0] == 0


@covers("GET /guide/card", "GET /starter/badge")
def test_early_steps_run_on_a_sleepy_badge_without_a_fed_line(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _guide_on(db, "account")  # v2 step 1, no account yet: the starter has only its welcome feed
    card = client.get("/guide/card", headers=HX)
    assert card.status_code == 200
    assert _html.count(card.text, FED) == 0  # nothing was fed yet
    assert _badge_span(client.get("/starter/badge", headers=HX).text)["data-state"] == "sleepy"


@covers("GET /guide/card", "GET /starter/badge")
def test_open_step_holds_its_milestone_toast_and_done_card_names_it_once(
    client: TestClient, db: sqlite3.Connection
) -> None:
    client.get("/starter/badge", headers=HX)  # launch
    _guide_on(db, "categories")
    categories_repo.create(db, 1, NewCategory(name="Gym", direction=Direction.EXPENSE))
    guide_svc.refresh(db, 1, clock.utc_now())
    db.commit()

    badge = client.get("/starter/badge", headers=HX)  # the step is still open (no income yet)

    assert "HX-Trigger" not in badge.headers  # the card's fed line announces it, once
    categories_repo.create(db, 1, NewCategory(name="Gig", direction=Direction.INCOME))
    guide_svc.refresh(db, 1, clock.utc_now())
    db.commit()
    card = client.get("/guide/card", headers=HX)
    fed = _html.resolve_one(card.text, FED)
    assert fed.get_text(" ", strip=True).count("Own flavour") == 1
