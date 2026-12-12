"""Today afford: the goals line when an amount is above the free balance (T-GS08b, G1.10).

Bodies are read through ``tests.ui_map``; X is the service value (``today.afford``), asserted
exactly. The handoff copy is ``today--afford-goals``.
"""

from __future__ import annotations

import sqlite3
from datetime import date

from fastapi.testclient import TestClient

from budget_planner.clock import DEFAULT_DISPLAY_TIMEZONE
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.goals import GoalKind, NewGoalAllocation
from budget_planner.domain.money import format_figure
from budget_planner.repositories import accounts, goal_allocations
from budget_planner.services import goals, today as today_svc
from tests.ui_map import _html
from tests.ui_map.locator import by_id

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, db, settings

USER = 1
OTHER = 2
DAY = date(2026, 11, 21)  # the suite clock (tests/conftest.py DEFAULT_TEST_NOW)
WARN = by_id("afford-warn")
RESULT = by_id("afford-result")


def _allocate(conn: sqlite3.Connection, user_id: int, balance: int, amount: int) -> None:
    main = accounts.create(
        conn, user_id, NewAccount(name="Main", currency="PLN", opening_balance=balance)
    )
    goal = goals.create_goal(
        conn,
        user_id,
        kind=GoalKind.ENVELOPE,
        name="Trip",
        target_amount=1_000_000,
        currency="PLN",
        deadline=None,
        color=None,
        note=None,
        today=DAY,
    )
    goal_allocations.insert(
        conn,
        user_id,
        NewGoalAllocation(goal_id=goal.id, account_id=main.id, op_date=DAY, amount=amount),
    )


def _seed(conn: sqlite3.Connection) -> None:
    """15,000.00 on one account, 2,799.81 of it set aside: free 12,200.19."""
    _allocate(conn, USER, 1_500_000, 279_981)


def _warning(client: TestClient, amount: str) -> str | None:
    body = client.get("/today/afford", params={"amount": amount}).text
    if not _html.exists(body, WARN):
        return None
    return " ".join(_html.text_of(body, WARN).split())


def test_above_free_names_the_goal_share(client: TestClient, db: sqlite3.Connection) -> None:
    _seed(db)
    result = today_svc.afford(
        db, USER, DAY, 1_258_366, base_currency="PLN", display_timezone=DEFAULT_DISPLAY_TIMEZONE
    )
    assert result.from_goals_minor == 38_347
    over = format_figure(result.over_minor, "PLN")
    assert _warning(client, "12583.66") == (
        f"▲ Over the budget by {over}, and it would dip into 383.47 set aside for goals."
    )


def test_within_free_has_no_line_and_the_projection_is_unchanged(
    client: TestClient, db: sqlite3.Connection
) -> None:
    before = client.get("/today/afford", params={"amount": "100.00"}).text
    _seed(db)
    after = client.get("/today/afford", params={"amount": "100.00"}).text
    assert _warning(client, "100.00") is None
    assert _warning(client, "12200.19") is None  # exactly the free balance
    result = today_svc.afford(
        db, USER, DAY, 10_000, base_currency="PLN", display_timezone=DEFAULT_DISPLAY_TIMEZONE
    )
    assert (result.exceeds_free_balance, result.from_goals_minor) == (False, 0)
    assert _html.text_of(after, RESULT) == _html.text_of(before, RESULT)


def test_invalid_input_keeps_the_error_and_shows_no_goals_line(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(db)
    for typed in ("abc", "", "0"):
        response = client.get("/today/afford", params={"amount": typed})
        assert response.status_code == 422
        assert _html.text_of(response.text, by_id("afford-error")).strip() == (
            "▲ " + today_svc.AFFORD_INVALID_MESSAGE
        )
        assert not _html.exists(response.text, WARN)


def test_another_users_allocations_do_not_change_the_line(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(db)
    db.execute("INSERT INTO users(id, name) VALUES (?, 'other')", (OTHER,))
    _allocate(db, OTHER, 9_000_000, 8_000_000)
    line = _warning(client, "12583.66")
    assert line is not None
    assert line.endswith("it would dip into 383.47 set aside for goals.")
