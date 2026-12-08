"""Isolation case for occurrences.list_occurrences (T-LU08)."""

from __future__ import annotations

import datetime as dt
import sqlite3

from budget_planner.services import occurrences
from budget_planner.services.recurring_formula import DATES_ONLY
from tests.unit.services._isolation_registry import covers
from tests.unit.services.conftest import (
    EXPENSE_RULE_DUE,
    OTHER_ID,
    OWNER_ID,
    World,
    expense_rule_amount,
)


def _rule_amounts(conn: sqlite3.Connection, user_id: int) -> set[tuple[int, dt.date]]:
    rows = occurrences.list_occurrences(
        conn,
        user_id,
        fx=DATES_ONLY,
        start=dt.date(2026, 11, 1),
        end=dt.date(2026, 11, 30),
        today=dt.date(2026, 11, 12),
    )
    return {(r.amount, r.occurrence_date) for r in rows if r.source == "recurring"}


@covers("occurrences.list_occurrences")
def _case_list_occurrences(conn: sqlite3.Connection, world: World) -> None:
    assert _rule_amounts(conn, OWNER_ID) == {(expense_rule_amount(OWNER_ID), EXPENSE_RULE_DUE)}
    assert _rule_amounts(conn, OTHER_ID) == {(expense_rule_amount(OTHER_ID), EXPENSE_RULE_DUE)}
