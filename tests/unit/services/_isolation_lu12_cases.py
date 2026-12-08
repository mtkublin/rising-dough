"""Isolation case for upcoming_ledger.build_upcoming (T-LU12)."""

from __future__ import annotations

import sqlite3

from budget_planner.domain.periods import UpcomingRange
from budget_planner.services import upcoming_ledger
from tests.formula_fx_support import formula_fx_of
from tests.unit.services._isolation_registry import covers
from tests.unit.services.conftest import (
    EXPENSE_RULE_DUE,
    OTHER_ID,
    OWNER_ID,
    WORLD_TODAY,
    World,
    expense_rule_amount,
)


def _rule_rows(conn: sqlite3.Connection, user_id: int) -> set[tuple[int, object]]:
    view = upcoming_ledger.build_upcoming(
        conn,
        user_id,
        fx=formula_fx_of(conn, user_id),
        range=UpcomingRange(
            kind="custom", start=WORLD_TODAY.replace(day=1), end=WORLD_TODAY.replace(day=28)
        ),
        filters=upcoming_ledger.UpcomingFilters(type="recurring"),
        today=WORLD_TODAY,
    )
    rows = [*view.overdue, *(r for d in view.days for r in d.rows)]
    return {(r.occurrence.amount, r.occurrence.occurrence_date) for r in rows}


@covers("upcoming_ledger.build_upcoming")
def _case_build_upcoming(conn: sqlite3.Connection, world: World) -> None:
    assert _rule_rows(conn, OWNER_ID) == {(expense_rule_amount(OWNER_ID), EXPENSE_RULE_DUE)}
    assert _rule_rows(conn, OTHER_ID) == {(expense_rule_amount(OTHER_ID), EXPENSE_RULE_DUE)}
