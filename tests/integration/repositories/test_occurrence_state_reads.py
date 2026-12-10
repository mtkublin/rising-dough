"""Window reads of occurrence state (T-LU06): promoted txns, planned rows, overrides."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from datetime import date

import pytest

from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction, OverrideState
from budget_planner.domain.planned import NewPlannedTransaction
from budget_planner.domain.recurring import NewRecurringOverride, NewRecurringRule
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    planned as planned_repo,
    recurring as recurring_repo,
    transactions as txn_repo,
)

USER_ID = 1
OTHER_ID = 2
START = date(2026, 3, 1)
END = date(2026, 4, 1)

pytestmark = pytest.mark.integration


def _scaffold(conn: sqlite3.Connection, user_id: int) -> tuple[int, int, int]:
    account = accounts_repo.create(conn, user_id, NewAccount(name="A", currency="PLN")).id
    category = categories_repo.create(
        conn, user_id, NewCategory(name="C", direction=Direction.EXPENSE)
    ).id
    rule = recurring_repo.create_rule(
        conn,
        user_id,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=date(2026, 1, 1),
            category_id=category,
            account_id=account,
            default_amount=1000,
            default_description="",
        ),
    ).id
    return account, category, rule


def _promoted_txn(
    conn: sqlite3.Connection, user_id: int, ids: tuple[int, int, int], occ: date
) -> int:
    account, category, rule = ids
    return txn_repo.create(
        conn,
        user_id,
        NewTransaction(
            operation_date=occ,
            category_id=category,
            account_id=account,
            amount=1000,
            description="",
            promoted_from_recurring_rule_id=rule,
            promoted_from_recurring_date=occ,
        ),
    ).id


@pytest.fixture
def other_user(conn: sqlite3.Connection) -> int:
    conn.execute("INSERT INTO users(id, name) VALUES (?, 'other')", (OTHER_ID,))
    return OTHER_ID


def test_promoted_occurrences_window_scope_and_soft_delete(
    conn: sqlite3.Connection, other_user: int
) -> None:
    mine = _scaffold(conn, USER_ID)
    theirs = _scaffold(conn, other_user)
    t_start = _promoted_txn(conn, USER_ID, mine, START)
    t_mid = _promoted_txn(conn, USER_ID, mine, date(2026, 3, 15))
    _promoted_txn(conn, USER_ID, mine, END)
    _promoted_txn(conn, USER_ID, mine, date(2026, 2, 28))
    t_deleted = _promoted_txn(conn, USER_ID, mine, date(2026, 3, 20))
    txn_repo.soft_delete(conn, USER_ID, t_deleted)
    _promoted_txn(conn, other_user, theirs, date(2026, 3, 10))

    got = txn_repo.list_promoted_occurrences(conn, USER_ID, START, END)

    assert got == [
        txn_repo.PromotedOccurrence(rule_id=mine[2], occurrence_date=START, txn_id=t_start),
        txn_repo.PromotedOccurrence(
            rule_id=mine[2], occurrence_date=date(2026, 3, 15), txn_id=t_mid
        ),
    ]


def test_planned_in_window_includes_promoted_and_is_scoped(
    conn: sqlite3.Connection,
    other_user: int,
    make_account: Callable[..., int],
    make_category: Callable[..., int],
    make_planned: Callable[..., int],
) -> None:
    account, category = make_account(), make_category()
    p_start = make_planned(account_id=account, category_id=category, operation_date=START)
    p_promoted = make_planned(
        account_id=account, category_id=category, operation_date=date(2026, 3, 10), amount=2500
    )
    make_planned(account_id=account, category_id=category, operation_date=END)
    p_deleted = make_planned(
        account_id=account, category_id=category, operation_date=date(2026, 3, 11)
    )
    planned_repo.soft_delete(conn, USER_ID, p_deleted)
    txn_id = txn_repo.create(
        conn,
        USER_ID,
        NewTransaction(
            operation_date=date(2026, 3, 10),
            category_id=category,
            account_id=account,
            amount=2500,
            description="",
            promoted_from_planned_id=p_promoted,
        ),
    ).id
    planned_repo.stamp_promotion(conn, USER_ID, p_promoted, txn_id)
    o_acc = accounts_repo.create(conn, other_user, NewAccount(name="O", currency="PLN")).id
    o_cat = categories_repo.create(
        conn, other_user, NewCategory(name="O", direction=Direction.EXPENSE)
    ).id
    planned_repo.create(
        conn,
        other_user,
        NewPlannedTransaction(
            operation_date=date(2026, 3, 10), category_id=o_cat, account_id=o_acc, amount=1
        ),
    )

    got = planned_repo.list_in_window(conn, USER_ID, START, END)

    assert [(p.id, p.amount, p.promoted_to_txn_id) for p in got] == [
        (p_start, 1000, None),
        (p_promoted, 2500, txn_id),
    ]


def test_overrides_in_window_include_consumed_and_are_scoped(
    conn: sqlite3.Connection, other_user: int
) -> None:
    mine = _scaffold(conn, USER_ID)
    theirs = _scaffold(conn, other_user)
    rule = mine[2]
    for occ, state, amount in (
        (date(2026, 2, 28), OverrideState.SKIPPED, None),
        (START, OverrideState.SKIPPED, None),
        (date(2026, 3, 15), OverrideState.OVERRIDDEN, 777),
        (END, OverrideState.SKIPPED, None),
    ):
        recurring_repo.upsert_override(
            conn,
            USER_ID,
            NewRecurringOverride(
                rule_id=rule, occurrence_date=occ, state=state, amount_override=amount
            ),
        )
    recurring_repo.upsert_override(
        conn,
        other_user,
        NewRecurringOverride(
            rule_id=theirs[2], occurrence_date=date(2026, 3, 5), state=OverrideState.SKIPPED
        ),
    )
    txn_id = _promoted_txn(conn, USER_ID, mine, date(2026, 3, 15))
    conn.execute(
        "UPDATE recurring_rule_overrides SET promoted_to_txn_id = ? "
        "WHERE rule_id = ? AND occurrence_date = '2026-03-15'",
        (txn_id, rule),
    )

    got = recurring_repo.list_overrides_in_window(conn, USER_ID, START, END)

    assert [
        (o.rule_id, o.occurrence_date, o.state, o.amount_override, o.promoted_to_txn_id)
        for o in got
    ] == [
        (rule, START, OverrideState.SKIPPED, None, None),
        (rule, date(2026, 3, 15), OverrideState.OVERRIDDEN, 777, txn_id),
    ]
