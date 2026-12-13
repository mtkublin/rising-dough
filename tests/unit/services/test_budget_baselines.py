"""Budget baseline recording on default and year-grid writes (T-GS12, requirements S1.4)."""

from __future__ import annotations

import sqlite3
from datetime import date

import pytest

from budget_planner.domain.budgets import NewBudgetDefault, NewBudgetOneOffOverride
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.repositories import budget_baselines as baselines_repo
from budget_planner.services import budget_baselines as svc, categories

USER_ID = 1
OTHER_USER_ID = 2
TODAY = date(2026, 6, 15)


@pytest.fixture
def food(conn: sqlite3.Connection) -> int:
    return categories.create(
        conn, USER_ID, NewCategory(name="Food", direction=Direction.EXPENSE)
    ).id


def _baseline(conn: sqlite3.Connection, category_id: int, year: int, month: int) -> int | None:
    row = baselines_repo.get(conn, USER_ID, year, month, category_id)
    return None if row is None else row.amount


def _default(conn: sqlite3.Connection, category_id: int, amount: int) -> None:
    svc.set_default_recording_baseline(
        conn, USER_ID, NewBudgetDefault(category_id=category_id, amount=amount), TODAY
    )


def test_raise_mid_period_stores_previous_once(conn: sqlite3.Connection, food: int) -> None:
    _default(conn, food, 500)
    assert _baseline(conn, food, 2026, 6) == 0
    conn.execute("DELETE FROM budget_period_baselines")
    _default(conn, food, 700)
    assert _baseline(conn, food, 2026, 6) == 500
    _default(conn, food, 900)
    assert _baseline(conn, food, 2026, 6) == 500
    count = conn.execute("SELECT COUNT(*) FROM budget_period_baselines").fetchone()[0]
    assert count == 1


def test_new_budget_without_previous_stores_zero(conn: sqlite3.Connection, food: int) -> None:
    _default(conn, food, 500)
    assert _baseline(conn, food, 2026, 6) == 0


def test_future_month_stores_nothing(conn: sqlite3.Connection, food: int) -> None:
    cell = NewBudgetOneOffOverride(category_id=food, year=2026, month=9, amount=800)
    svc.set_year_cell_recording_baseline(conn, USER_ID, cell, TODAY)
    assert _baseline(conn, food, 2026, 9) is None
    count = conn.execute("SELECT COUNT(*) FROM budget_period_baselines").fetchone()[0]
    assert count == 0


def test_year_cell_current_month_stores_previous(conn: sqlite3.Connection, food: int) -> None:
    _default(conn, food, 500)
    conn.execute("DELETE FROM budget_period_baselines")
    cell = NewBudgetOneOffOverride(category_id=food, year=2026, month=6, amount=650)
    svc.set_year_cell_recording_baseline(conn, USER_ID, cell, TODAY)
    assert _baseline(conn, food, 2026, 6) == 500


def test_unchanged_value_stores_nothing(conn: sqlite3.Connection, food: int) -> None:
    _default(conn, food, 500)
    conn.execute("DELETE FROM budget_period_baselines")
    _default(conn, food, 500)
    assert _baseline(conn, food, 2026, 6) is None


def test_second_users_rows_absent(conn: sqlite3.Connection, food: int) -> None:
    _default(conn, food, 500)
    assert baselines_repo.get(conn, OTHER_USER_ID, 2026, 6, food) is None
    rows = conn.execute("SELECT user_id FROM budget_period_baselines").fetchall()
    assert [r["user_id"] for r in rows] == [USER_ID]
