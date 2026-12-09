"""Isolation cases for the slot-aware recurring functions (T-MT46)."""

from __future__ import annotations

import sqlite3

import pytest

from budget_planner.domain.recurring import PatchRecurringRule
from budget_planner.repositories import recurring as recurring_repo
from budget_planner.services import recurring as recurring_svc, recurring_rules, recurring_skip
from tests.formula_fx_support import formula_fx_of
from tests.unit.services._isolation_registry import covers
from tests.unit.services.conftest import OTHER_ID, OWNER_ID, World


@covers("recurring_rules.update_rule")
def _case_update_rule(conn: sqlite3.Connection, world: World) -> None:
    rule_id = world.owner.rule_id
    before = recurring_repo.find_rule(conn, OWNER_ID, rule_id)
    with pytest.raises(LookupError):
        recurring_rules.update_rule(conn, OTHER_ID, rule_id, PatchRecurringRule(day_of_month=20))
    mine = recurring_repo.find_rule(conn, OWNER_ID, rule_id)
    assert mine == before


@covers("recurring_skip.promoted_slot_txns")
def _case_promoted_slot_txns(conn: sqlite3.Connection, world: World) -> None:
    rule = recurring_repo.find_rule(conn, OWNER_ID, world.owner.rule_id)
    assert rule is not None
    txn = recurring_svc.promote_recurring(
        conn,
        OWNER_ID,
        rule.id,
        recurring_svc.PromotionEdits(),
        fx=formula_fx_of(conn, OWNER_ID),
        expected_due=rule.next_due,
    )
    span = (rule.next_due, rule.next_due)
    assert list(recurring_skip.promoted_slot_txns(conn, OWNER_ID, rule, *span).values()) == [txn.id]
    assert recurring_skip.promoted_slot_txns(conn, OTHER_ID, rule, *span) == {}
