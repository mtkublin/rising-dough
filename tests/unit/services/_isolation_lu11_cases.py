"""Isolation cases for the occurrence_link service (T-LU11)."""

from __future__ import annotations

import datetime as dt
import sqlite3

import pytest

from budget_planner.repositories import recurring as recurring_repo, transactions as txn_repo
from budget_planner.services import occurrence_link, recurring
from budget_planner.services.recurring import RecurringNotFoundError
from tests.unit.services._isolation_registry import covers
from tests.unit.services.conftest import EXPENSE_RULE_DUE, OTHER_ID, OWNER_ID, World


def _occ(world: World) -> occurrence_link.RuleOccurrence:
    return occurrence_link.RuleOccurrence(world.owner.rule_id, EXPENSE_RULE_DUE)


@covers("occurrence_link.candidates")
def _case_candidates(conn: sqlite3.Connection, world: World) -> None:
    found = occurrence_link.candidates(conn, OWNER_ID, _occ(world))
    assert [t.id for t in found] == [world.owner.transaction_id]
    with pytest.raises(RecurringNotFoundError):
        occurrence_link.candidates(conn, OTHER_ID, _occ(world))


@covers("occurrence_link.link")
def _case_link(conn: sqlite3.Connection, world: World) -> None:
    with pytest.raises(occurrence_link.TransactionNotFoundError):
        occurrence_link.link(conn, OWNER_ID, _occ(world), world.other.transaction_id)
    with pytest.raises(RecurringNotFoundError):
        occurrence_link.link(conn, OTHER_ID, _occ(world), world.other.transaction_id)
    linked = occurrence_link.link(conn, OWNER_ID, _occ(world), world.owner.transaction_id)
    assert linked.promoted_from_recurring_rule_id == world.owner.rule_id
    other_txn = txn_repo.find_by_id(conn, OTHER_ID, world.other.transaction_id)
    assert other_txn is not None
    assert other_txn.promoted_from_recurring_rule_id is None
    rule = recurring_repo.find_rule(conn, OTHER_ID, world.other.rule_id)
    assert rule is not None
    assert rule.next_due == EXPENSE_RULE_DUE


@covers("occurrence_link.linked_transactions")
def _case_linked_transactions(conn: sqlite3.Connection, world: World) -> None:
    mine, theirs = world.owner.transaction_id, world.other.transaction_id
    occurrence_link.link(conn, OWNER_ID, _occ(world), mine)
    found = occurrence_link.linked_transactions(conn, OWNER_ID, [mine, theirs])
    assert set(found) == {mine}
    assert occurrence_link.linked_transactions(conn, OTHER_ID, [mine]) == {}


@covers("occurrence_link.unlink")
def _case_unlink(conn: sqlite3.Connection, world: World) -> None:
    occurrence_link.link(conn, OWNER_ID, _occ(world), world.owner.transaction_id)
    with pytest.raises(RecurringNotFoundError):
        occurrence_link.unlink(conn, OTHER_ID, _occ(world))
    kept = txn_repo.find_by_id(conn, OWNER_ID, world.owner.transaction_id)
    assert kept is not None
    assert kept.promoted_from_recurring_rule_id == world.owner.rule_id
    cleared = occurrence_link.unlink(conn, OWNER_ID, _occ(world))
    assert cleared.promoted_from_recurring_rule_id is None


@covers("recurring.refresh_next_due")
def _case_refresh_next_due(conn: sqlite3.Connection, world: World) -> None:
    mine = recurring_repo.find_rule(conn, OWNER_ID, world.owner.rule_id)
    assert mine is not None
    # Another user's linked occurrence on the same date does not move the owner's next_due.
    txn_repo.set_occurrence_link(
        conn, OTHER_ID, world.other.transaction_id, rule_id=mine.id, rule_date=EXPENSE_RULE_DUE
    )
    assert recurring.refresh_next_due(conn, OWNER_ID, mine, floor=EXPENSE_RULE_DUE) == (
        EXPENSE_RULE_DUE
    )
    txn_repo.set_occurrence_link(
        conn, OWNER_ID, world.owner.transaction_id, rule_id=mine.id, rule_date=EXPENSE_RULE_DUE
    )
    assert recurring.refresh_next_due(conn, OWNER_ID, mine, floor=EXPENSE_RULE_DUE) == dt.date(
        2026, 12, 15
    )
    theirs = recurring_repo.find_rule(conn, OTHER_ID, world.other.rule_id)
    assert theirs is not None
    assert theirs.next_due == EXPENSE_RULE_DUE
