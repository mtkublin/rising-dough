"""Isolation cases for the budget baseline service (T-GS12)."""

from __future__ import annotations

import sqlite3
from datetime import date

from budget_planner.domain.budgets import NewBudgetDefault, NewBudgetOneOffOverride
from budget_planner.repositories import budget_baselines as baselines_repo
from budget_planner.services import budget_baselines
from budget_planner.services.pay_periods import fiscal_month_for
from tests.unit.services._isolation_registry import covers
from tests.unit.services.conftest import OTHER_ID, OWNER_ID, World

_TODAY = date(2026, 6, 15)


@covers("budget_baselines.set_default_recording_baseline")
def _case_set_default(conn: sqlite3.Connection, world: World) -> None:
    cat = world.owner.category_id
    year, month = fiscal_month_for(conn, OWNER_ID, _TODAY)
    budget_baselines.set_default_recording_baseline(
        conn, OWNER_ID, NewBudgetDefault(category_id=cat, amount=1), _TODAY
    )
    assert baselines_repo.get(conn, OWNER_ID, year, month, cat) is not None
    assert baselines_repo.get(conn, OTHER_ID, year, month, cat) is None


@covers("budget_baselines.set_year_cell_recording_baseline")
def _case_set_year_cell(conn: sqlite3.Connection, world: World) -> None:
    cat = world.owner.category_id
    cell = NewBudgetOneOffOverride(category_id=cat, year=2026, month=6, amount=1)
    budget_baselines.set_year_cell_recording_baseline(conn, OWNER_ID, cell, _TODAY)
    assert baselines_repo.get(conn, OWNER_ID, 2026, 6, cat) is not None
    assert baselines_repo.get(conn, OTHER_ID, 2026, 6, cat) is None


@covers("budget_baselines.record_baseline_if_needed")
def _case_record(conn: sqlite3.Connection, world: World) -> None:
    cat = world.owner.category_id
    budget_baselines.record_baseline_if_needed(
        conn, OWNER_ID, cat, year=2026, month=6, before_minor=5, today=_TODAY
    )
    assert baselines_repo.get(conn, OWNER_ID, 2026, 6, cat) is not None
    assert baselines_repo.get(conn, OTHER_ID, 2026, 6, cat) is None
