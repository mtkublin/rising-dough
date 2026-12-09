"""Isolation case for upcoming_formula.formula_derivation (T-LU18)."""

from __future__ import annotations

import sqlite3

from budget_planner.services import upcoming_formula
from tests.formula_fx_support import formula_fx_of
from tests.unit.services._isolation_registry import covers
from tests.unit.services.conftest import (
    OTHER_ID,
    OWNER_ID,
    WORLD_TODAY,
    World,
    expense_rule_amount,
    seed_formula_rule,
)


@covers("upcoming_formula.formula_derivation")
def _case_formula_derivation(conn: sqlite3.Connection, world: World) -> None:
    rule = seed_formula_rule(conn, OWNER_ID, world.owner, due=WORLD_TODAY)

    def derive(user_id: int) -> upcoming_formula.FormulaDerivation | None:
        return upcoming_formula.formula_derivation(
            conn, user_id, rule.id, WORLD_TODAY, fx=formula_fx_of(conn, user_id)
        )

    mine = derive(OWNER_ID)
    assert mine is not None
    assert mine.breakdown is not None
    assert mine.breakdown.total_minor == expense_rule_amount(OWNER_ID) // 10
    assert derive(OTHER_ID) is None
