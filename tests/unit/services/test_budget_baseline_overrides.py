"""Budget baseline recording on recurring, one-off and clear writes (T-GS12b, requirements S1.4)."""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta

import pytest

from budget_planner.domain.budgets import (
    NewBudgetDefault,
    NewBudgetOneOffOverride,
    NewBudgetRecurringOverride,
)
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.domain.starter_events import CategoryCap, within_budget_event
from budget_planner.repositories import budget_baselines as baselines_repo
from budget_planner.services import budget_baselines as svc, budget_rules, categories

USER_ID = 1
OTHER_USER_ID = 2
TODAY = date(2026, 6, 15)


@pytest.fixture
def food(conn: sqlite3.Connection) -> int:
    return categories.create(
        conn, USER_ID, NewCategory(name="Food", direction=Direction.EXPENSE)
    ).id


def _baseline(conn: sqlite3.Connection, category_id: int, month: int) -> int | None:
    row = baselines_repo.get(conn, USER_ID, 2026, month, category_id)
    return None if row is None else row.amount


def _rows(conn: sqlite3.Connection) -> int:
    return int(conn.execute("SELECT COUNT(*) FROM budget_period_baselines").fetchone()[0])


def _audit_rows(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT user_id, new_json FROM audit_log WHERE entity_type = 'budget_period_baseline'"
    ).fetchall()


def _seed_default(conn: sqlite3.Connection, category_id: int, amount: int) -> None:
    svc.set_default_recording_baseline(
        conn, USER_ID, NewBudgetDefault(category_id=category_id, amount=amount), TODAY
    )
    conn.execute("DELETE FROM budget_period_baselines")
    conn.execute("DELETE FROM audit_log WHERE entity_type = 'budget_period_baseline'")


def _recurring(category_id: int, month: int, amount: int) -> NewBudgetRecurringOverride:
    return NewBudgetRecurringOverride(category_id=category_id, month=month, amount=amount)


def test_recurring_set_current_month_stores_previous_with_audit(
    conn: sqlite3.Connection, food: int
) -> None:
    _seed_default(conn, food, 500)
    svc.set_recurring_recording_baseline(conn, USER_ID, _recurring(food, 6, 800), TODAY)
    assert _baseline(conn, food, 6) == 500
    audit = _audit_rows(conn)
    assert len(audit) == 1 and audit[0]["user_id"] == USER_ID
    assert '"amount": 500' in audit[0]["new_json"]


def test_recurring_set_future_month_stores_nothing(conn: sqlite3.Connection, food: int) -> None:
    _seed_default(conn, food, 500)
    svc.set_recurring_recording_baseline(conn, USER_ID, _recurring(food, 9, 800), TODAY)
    assert _rows(conn) == 0
    assert _audit_rows(conn) == []


def test_recurring_set_does_not_overwrite_existing_baseline(
    conn: sqlite3.Connection, food: int
) -> None:
    _seed_default(conn, food, 500)
    svc.set_recurring_recording_baseline(conn, USER_ID, _recurring(food, 6, 800), TODAY)
    svc.set_recurring_recording_baseline(conn, USER_ID, _recurring(food, 6, 900), TODAY)
    assert _baseline(conn, food, 6) == 500
    assert _rows(conn) == 1
    assert len(_audit_rows(conn)) == 1


def test_recurring_set_without_previous_budget_stores_zero(
    conn: sqlite3.Connection, food: int
) -> None:
    svc.set_recurring_recording_baseline(conn, USER_ID, _recurring(food, 6, 800), TODAY)
    assert _baseline(conn, food, 6) == 0


def test_one_off_set_stores_previous_resolved_value(conn: sqlite3.Connection, food: int) -> None:
    _seed_default(conn, food, 500)
    budget_rules.apply_override(conn, USER_ID, _recurring(food, 6, 700), TODAY)
    conn.execute("DELETE FROM budget_period_baselines")
    cell = NewBudgetOneOffOverride(category_id=food, year=2026, month=6, amount=300)
    budget_rules.apply_override(conn, USER_ID, cell, TODAY)
    assert _baseline(conn, food, 6) == 700


def test_clear_recurring_records_value_before_the_clear(
    conn: sqlite3.Connection, food: int
) -> None:
    _seed_default(conn, food, 500)
    svc.set_recurring_recording_baseline(conn, USER_ID, _recurring(food, 6, 800), TODAY)
    conn.execute("DELETE FROM budget_period_baselines")
    svc.clear_recurring_recording_baseline(conn, USER_ID, food, 6, today=TODAY)
    assert _baseline(conn, food, 6) == 800


def test_clear_one_off_records_value_before_the_clear(conn: sqlite3.Connection, food: int) -> None:
    _seed_default(conn, food, 500)
    cell = NewBudgetOneOffOverride(category_id=food, year=2026, month=6, amount=650)
    svc.set_year_cell_recording_baseline(conn, USER_ID, cell, TODAY)
    conn.execute("DELETE FROM budget_period_baselines")
    budget_rules.remove_override(conn, USER_ID, food, month=6, year=2026, today=TODAY)
    assert _baseline(conn, food, 6) == 650


def test_clear_future_month_or_unchanged_value_stores_nothing(
    conn: sqlite3.Connection, food: int
) -> None:
    _seed_default(conn, food, 500)
    svc.set_year_cell_recording_baseline(
        conn,
        USER_ID,
        NewBudgetOneOffOverride(category_id=food, year=2026, month=9, amount=1),
        TODAY,
    )
    svc.clear_one_off_recording_baseline(conn, USER_ID, food, 2026, 9, today=TODAY)
    svc.clear_recurring_recording_baseline(conn, USER_ID, food, 6, today=TODAY)
    assert _rows(conn) == 0


def test_second_users_rows_absent(conn: sqlite3.Connection, food: int) -> None:
    _seed_default(conn, food, 500)
    svc.set_recurring_recording_baseline(conn, USER_ID, _recurring(food, 6, 800), TODAY)
    assert baselines_repo.get(conn, OTHER_USER_ID, 2026, 6, food) is None
    owners = conn.execute("SELECT user_id FROM budget_period_baselines").fetchall()
    assert [r["user_id"] for r in owners] == [USER_ID]


def test_made_up_category_budget_cannot_cover_overspending_elsewhere() -> None:
    """Caps (S1.4) live in domain.starter_events: a budget added after the fact adds no room."""
    start = date(2026, 6, 1)
    end = date(2026, 6, 30)
    days = [start + timedelta(days=i) for i in range(30)]
    caps = (
        CategoryCap(final_minor=1000, baseline_minor=1000, spent_minor=1500),
        CategoryCap(final_minor=5000, baseline_minor=0, spent_minor=200),
    )
    # spent 1700 total; caps = 1000 + min(5000, 200) = 1200: the new 5000 does not cover it
    assert within_budget_event(caps, 1700, days, start, end) is None
    assert within_budget_event(caps, 1200, days, start, end) is not None
