"""F1.6a: an archived category is rejected for new picks, kept where a row already has it."""

from __future__ import annotations

import sqlite3
from datetime import date

import pytest

from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.planned import NewPlannedTransaction, PatchPlannedTransaction
from budget_planner.domain.recurring import NewRecurringRule, PatchRecurringRule
from budget_planner.domain.transactions import NewTransaction, PatchTransaction
from budget_planner.repositories import categories as categories_repo
from budget_planner.services import (
    planned as planned_svc,
    recurring as recurring_svc,
    recurring_rules as rules_svc,
    transactions as txn_svc,
    upcoming as upcoming_svc,
)
from tests.formula_fx_support import formula_fx_of
from tests.recurring_support import due_of
from tests.unit.services.conftest import (
    EXPENSE_RULE_DUE,
    OWNER_ID,
    WORLD_TODAY,
    World,
    expense_rule_amount,
)

pytestmark = pytest.mark.unit

DAY = date(2026, 11, 10)


def _archived(conn: sqlite3.Connection, user_id: int, name: str = "old") -> int:
    cat = categories_repo.create(conn, user_id, NewCategory(name=name, direction=Direction.EXPENSE))
    categories_repo.soft_delete(conn, user_id, cat.id)
    return cat.id


def _count(conn: sqlite3.Connection, table: str) -> int:
    return int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])  # noqa: S608  # fixed table names from this module


def _audits(conn: sqlite3.Connection) -> int:
    return _count(conn, "audit_log")


def test_create_transaction_rejects_archived_category(
    conn: sqlite3.Connection, world_with_two_users: World
) -> None:
    archived = _archived(conn, OWNER_ID)
    rows, audits = _count(conn, "transactions"), _audits(conn)
    with pytest.raises(txn_svc.ValidationError, match="category_id: category is archived"):
        txn_svc.create(
            conn,
            OWNER_ID,
            NewTransaction(
                operation_date=DAY,
                category_id=archived,
                account_id=world_with_two_users.owner.account_id,
                amount=500,
            ),
        )
    assert (_count(conn, "transactions"), _audits(conn)) == (rows, audits)


def test_create_transaction_with_active_category_is_stored(
    conn: sqlite3.Connection, world_with_two_users: World
) -> None:
    owner = world_with_two_users.owner
    created = txn_svc.create(
        conn,
        OWNER_ID,
        NewTransaction(
            operation_date=DAY,
            category_id=owner.category_id,
            account_id=owner.account_id,
            amount=500,
        ),
    )
    assert (created.category_id, created.amount) == (owner.category_id, 500)


def test_update_transaction_to_archived_rejected_but_keeping_it_works(
    conn: sqlite3.Connection, world_with_two_users: World
) -> None:
    owner = world_with_two_users.owner
    archived = _archived(conn, OWNER_ID)
    with pytest.raises(txn_svc.ValidationError, match="category is archived"):
        txn_svc.update(conn, OWNER_ID, owner.transaction_id, PatchTransaction(category_id=archived))
    stored_txn = txn_svc.find_by_id(conn, OWNER_ID, owner.transaction_id)
    assert stored_txn is not None and stored_txn.category_id == owner.category_id
    # a row that already carries an archived category keeps saving other edits
    conn.execute(
        "UPDATE transactions SET category_id = ? WHERE id = ?", (archived, owner.transaction_id)
    )
    done = txn_svc.update(
        conn, OWNER_ID, owner.transaction_id, PatchTransaction(description="kept")
    )
    assert (done.category_id, done.description) == (archived, "kept")


def test_planned_create_and_update_reject_archived_category(
    conn: sqlite3.Connection, world_with_two_users: World
) -> None:
    owner = world_with_two_users.owner
    archived = _archived(conn, OWNER_ID)
    rows = _count(conn, "planned_transactions")
    with pytest.raises(planned_svc.ValidationError, match="category is archived"):
        planned_svc.create(
            conn,
            OWNER_ID,
            NewPlannedTransaction(
                operation_date=DAY, category_id=archived, account_id=owner.account_id, amount=700
            ),
        )
    assert _count(conn, "planned_transactions") == rows
    with pytest.raises(planned_svc.ValidationError, match="category is archived"):
        planned_svc.update(
            conn, OWNER_ID, owner.planned_id, PatchPlannedTransaction(category_id=archived)
        )


def test_create_rule_rejects_archived_category(
    conn: sqlite3.Connection, world_with_two_users: World
) -> None:
    archived = _archived(conn, OWNER_ID)
    rows, audits = _count(conn, "recurring_rules"), _audits(conn)
    with pytest.raises(txn_svc.ValidationError, match="category_id: category is archived"):
        rules_svc.create_rule(
            conn,
            OWNER_ID,
            NewRecurringRule(
                cadence=Cadence.MONTHLY,
                start_date=DAY,
                category_id=archived,
                account_id=world_with_two_users.owner.account_id,
                default_amount=900,
            ),
        )
    assert (_count(conn, "recurring_rules"), _audits(conn)) == (rows, audits)


def test_update_rule_category_rules_and_rule_still_fires(
    conn: sqlite3.Connection, world_with_two_users: World
) -> None:
    owner = world_with_two_users.owner
    archived = _archived(conn, OWNER_ID)
    with pytest.raises(txn_svc.ValidationError, match="category is archived"):
        rules_svc.update_rule(
            conn, OWNER_ID, owner.rule_id, PatchRecurringRule(category_id=archived)
        )
    stored = rules_svc.find_rule(conn, OWNER_ID, owner.rule_id)
    assert stored is not None and stored.category_id == owner.category_id
    # archive the rule's own category: other edits still work and the rule fires
    categories_repo.soft_delete(conn, OWNER_ID, owner.category_id)
    edited = rules_svc.update_rule(
        conn, OWNER_ID, owner.rule_id, PatchRecurringRule(default_description="same cat")
    )
    assert (edited.category_id, edited.default_description) == (owner.category_id, "same cat")
    items = upcoming_svc.list_upcoming(
        conn,
        OWNER_ID,
        today=WORLD_TODAY,
        window_days=60,
        fx=formula_fx_of(conn, OWNER_ID),
    )
    firing = [i for i in items if i.rule_id == owner.rule_id]
    assert [(i.effective_date, i.amount_minor) for i in firing] == [
        (EXPENSE_RULE_DUE, expense_rule_amount(OWNER_ID))
    ]


def test_promoting_a_rule_with_an_archived_category_stores_the_entry(
    conn: sqlite3.Connection, world_with_two_users: World
) -> None:
    owner, other = world_with_two_users.owner, world_with_two_users.other
    categories_repo.soft_delete(conn, OWNER_ID, owner.category_id)
    other_rows = conn.execute(
        "SELECT id, category_id, amount FROM transactions WHERE user_id = 2 ORDER BY id"
    ).fetchall()
    txn = recurring_svc.promote_recurring(
        conn,
        OWNER_ID,
        owner.rule_id,
        recurring_svc.PromotionEdits(),
        fx=formula_fx_of(conn, OWNER_ID),
        expected_due=due_of(conn, OWNER_ID, owner.rule_id),
    )
    assert (txn.category_id, txn.amount, txn.user_id) == (
        owner.category_id,
        expense_rule_amount(OWNER_ID),
        OWNER_ID,
    )
    stored = conn.execute(
        "SELECT category_id, amount FROM transactions WHERE id = ?", (txn.id,)
    ).fetchone()
    assert tuple(stored) == (owner.category_id, expense_rule_amount(OWNER_ID))
    assert (
        conn.execute(
            "SELECT id, category_id, amount FROM transactions WHERE user_id = 2 ORDER BY id"
        ).fetchall()
        == other_rows
    )
    assert other.user_id == 2


def test_other_users_archived_category_stays_unknown(
    conn: sqlite3.Connection, world_with_two_users: World
) -> None:
    foreign = _archived(conn, 2, "theirs")
    rows = _count(conn, "recurring_rules")
    with pytest.raises(Exception) as exc:  # ownership error type is the repository's
        rules_svc.create_rule(
            conn,
            OWNER_ID,
            NewRecurringRule(
                cadence=Cadence.MONTHLY,
                start_date=DAY,
                category_id=foreign,
                account_id=world_with_two_users.owner.account_id,
                default_amount=900,
            ),
        )
    assert "archived" not in str(exc.value)
    assert _count(conn, "recurring_rules") == rows
