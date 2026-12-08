"""T-LU11: link and unlink an occurrence to an existing transaction (F3.12k, D7)."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterator
from datetime import UTC, date, datetime

import pytest

from budget_planner import clock
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.recurring import NewRecurringRule
from budget_planner.domain.transactions import NewTransaction, Transaction, TransactionFilter
from budget_planner.repositories import (
    accounts as accounts_repo,
    audit as audit_repo,
    categories as categories_repo,
    planned as planned_repo,
    recurring as recurring_repo,
    transactions as txn_repo,
)
from budget_planner.services import recurring as rec_svc
from budget_planner.services._promotion import ValidationError
from budget_planner.services.occurrence_link import (
    PlannedOccurrence,
    RuleOccurrence,
    TransactionNotFoundError,
    candidates,
    link,
    unlink,
)
from tests.formula_fx_support import formula_fx_of

USER_ID = 1
OTHER_USER_ID = 2
JAN, FEB = date(2027, 1, 7), date(2027, 2, 7)


@pytest.fixture(autouse=True)
def _pinned_today() -> Iterator[None]:
    with clock.frozen(datetime(2026, 11, 21, 12, tzinfo=UTC)):
        yield


@pytest.fixture
def account_id(make_account: Callable[..., int]) -> int:
    return make_account()


@pytest.fixture
def category_id(make_category: Callable[..., int]) -> int:
    return make_category()


@pytest.fixture
def rule_id(conn: sqlite3.Connection, account_id: int, category_id: int) -> int:
    rule = recurring_repo.create_rule(
        conn,
        USER_ID,
        NewRecurringRule(
            start_date=JAN,
            category_id=category_id,
            account_id=account_id,
            default_amount=100,
            cadence=Cadence.MONTHLY,
        ),
    )
    assert rule.next_due == JAN
    return rule.id


def _next_due(conn: sqlite3.Connection, rid: int) -> date:
    rule = recurring_repo.find_rule(conn, USER_ID, rid)
    assert rule is not None
    return rule.next_due


def _ops(conn: sqlite3.Connection, entity: str, entity_id: int) -> list[str]:
    return [e.operation for e in audit_repo.list_entries(conn, USER_ID, entity, entity_id)]


def _txn(conn: sqlite3.Connection, txn_id: int) -> Transaction:
    found = txn_repo.find_by_id(conn, USER_ID, txn_id)
    assert found is not None
    return found


def test_link_overdue_recurring_advances_next_due(
    conn: sqlite3.Connection,
    rule_id: int,
    account_id: int,
    category_id: int,
    make_transaction: Callable[..., int],
) -> None:
    txn_id = make_transaction(
        account_id=account_id, category_id=category_id, amount=120, operation_date=date(2027, 1, 9)
    )
    rule_ops = _ops(conn, "recurring_rule", rule_id)
    linked = link(conn, USER_ID, RuleOccurrence(rule_id, JAN), txn_id)
    assert (linked.promoted_from_recurring_rule_id, linked.promoted_from_recurring_date) == (
        rule_id,
        JAN,
    )
    assert _txn(conn, txn_id).amount == 120
    assert _next_due(conn, rule_id) == FEB
    assert _ops(conn, "transaction", txn_id) == ["create", "update"]
    assert _ops(conn, "recurring_rule", rule_id) == [*rule_ops, "update"]
    assert txn_repo.count_filtered(conn, USER_ID, TransactionFilter()) == 1
    # The occurrence is handled: a second link is refused.
    other = make_transaction(
        account_id=account_id, category_id=category_id, operation_date=date(2027, 1, 8)
    )
    with pytest.raises(ValidationError):
        link(conn, USER_ID, RuleOccurrence(rule_id, JAN), other)
    assert _txn(conn, other).promoted_from_recurring_rule_id is None


def test_unlink_recurring_rewinds_next_due(
    conn: sqlite3.Connection,
    rule_id: int,
    account_id: int,
    category_id: int,
    make_transaction: Callable[..., int],
) -> None:
    txn_id = make_transaction(
        account_id=account_id, category_id=category_id, amount=120, operation_date=JAN
    )
    link(conn, USER_ID, RuleOccurrence(rule_id, JAN), txn_id)
    unlinked = unlink(conn, USER_ID, RuleOccurrence(rule_id, JAN))
    assert (unlinked.promoted_from_recurring_rule_id, unlinked.promoted_from_recurring_date) == (
        None,
        None,
    )
    assert _next_due(conn, rule_id) == JAN
    assert _txn(conn, txn_id).amount == 120
    assert _ops(conn, "transaction", txn_id) == ["create", "update", "update"]
    with pytest.raises(ValidationError):
        unlink(conn, USER_ID, RuleOccurrence(rule_id, JAN))


def test_candidates_window_order_search_and_exclusions(
    conn: sqlite3.Connection,
    *,
    rule_id: int,
    account_id: int,
    category_id: int,
    make_account: Callable[..., int],
    make_category: Callable[..., int],
    make_planned: Callable[..., int],
    make_transaction: Callable[..., int],
) -> None:
    savings = make_account(name="Savings")
    pay = make_category(name="Pay", direction=Direction.INCOME)

    def add(
        amount: int, day: date, desc: str, *, account: int | None = None, cat: int | None = None
    ) -> int:
        return make_transaction(
            account_id=account or account_id,
            category_id=cat or category_id,
            amount=amount,
            operation_date=day,
            description=desc,
        )

    far_amount = add(500, date(2027, 1, 7), "far amount")
    exact_late = add(100, date(2027, 1, 12), "exact late")
    exact_early = add(100, date(2027, 1, 8), "exact early")
    edge_in = add(100, date(2027, 1, 22), "edge in")
    add(100, date(2027, 1, 23), "outside")
    add(100, date(2026, 12, 22), "outside before")
    add(100, date(2027, 1, 8), "other account", account=savings)
    add(100, date(2027, 1, 8), "income", cat=pay)
    linked_planned = make_planned(
        account_id=account_id, category_id=category_id, operation_date=JAN
    )
    taken = add(100, date(2027, 1, 8), "taken by planned")
    link(conn, USER_ID, PlannedOccurrence(linked_planned), taken)

    occ = RuleOccurrence(rule_id, JAN)
    assert [t.id for t in candidates(conn, USER_ID, occ)] == [
        exact_early,
        exact_late,
        edge_in,
        far_amount,
    ]
    assert [t.id for t in candidates(conn, USER_ID, occ, search="late")] == [exact_late]


def test_link_and_unlink_planned(
    conn: sqlite3.Connection,
    account_id: int,
    category_id: int,
    make_planned: Callable[..., int],
    make_transaction: Callable[..., int],
) -> None:
    planned_id = make_planned(
        account_id=account_id, category_id=category_id, amount=300, operation_date=JAN
    )
    txn_id = make_transaction(
        account_id=account_id, category_id=category_id, amount=310, operation_date=date(2027, 1, 5)
    )
    linked = link(conn, USER_ID, PlannedOccurrence(planned_id), txn_id)
    assert linked.promoted_from_planned_id == planned_id
    assert linked.amount == 310
    row = planned_repo.find_by_id(conn, USER_ID, planned_id)
    assert row is not None
    assert row.promoted_to_txn_id == txn_id
    assert _ops(conn, "planned_transaction", planned_id) == ["create", "update"]
    assert _ops(conn, "transaction", txn_id) == ["create", "update"]
    with pytest.raises(ValidationError):
        link(conn, USER_ID, PlannedOccurrence(planned_id), txn_id)

    unlink(conn, USER_ID, PlannedOccurrence(planned_id))
    row = planned_repo.find_by_id(conn, USER_ID, planned_id)
    assert row is not None
    assert row.promoted_to_txn_id is None
    assert _txn(conn, txn_id).promoted_from_planned_id is None
    assert _ops(conn, "planned_transaction", planned_id) == ["create", "update", "update"]
    assert _ops(conn, "transaction", txn_id) == ["create", "update", "update"]


def test_link_outside_window_or_wrong_account_refused(
    conn: sqlite3.Connection,
    *,
    rule_id: int,
    account_id: int,
    category_id: int,
    make_account: Callable[..., int],
    make_transaction: Callable[..., int],
) -> None:
    late = make_transaction(
        account_id=account_id, category_id=category_id, operation_date=date(2027, 1, 23)
    )
    elsewhere = make_transaction(
        account_id=make_account(name="Savings"), category_id=category_id, operation_date=JAN
    )
    for txn_id in (late, elsewhere):
        with pytest.raises(ValidationError):
            link(conn, USER_ID, RuleOccurrence(rule_id, JAN), txn_id)
        assert _txn(conn, txn_id).promoted_from_recurring_rule_id is None
    assert _next_due(conn, rule_id) == JAN


def test_other_users_transaction_is_not_found(conn: sqlite3.Connection, rule_id: int) -> None:
    conn.execute("INSERT INTO users(id, name) VALUES (?, 'other')", (OTHER_USER_ID,))
    acct = accounts_repo.create(conn, OTHER_USER_ID, NewAccount(name="Theirs", currency="PLN"))
    cat = categories_repo.create(
        conn, OTHER_USER_ID, NewCategory(name="Theirs", direction=Direction.EXPENSE)
    )
    theirs = txn_repo.create(
        conn,
        OTHER_USER_ID,
        NewTransaction(operation_date=JAN, category_id=cat.id, account_id=acct.id, amount=100),
    )
    with pytest.raises(TransactionNotFoundError):
        link(conn, USER_ID, RuleOccurrence(rule_id, JAN), theirs.id)
    with pytest.raises(rec_svc.RecurringNotFoundError):
        link(conn, OTHER_USER_ID, RuleOccurrence(rule_id, JAN), theirs.id)
    assert txn_repo.find_by_id(conn, OTHER_USER_ID, theirs.id) == theirs
    assert _next_due(conn, rule_id) == JAN


def test_unlink_of_promote_created_transaction_is_refused(
    conn: sqlite3.Connection, rule_id: int
) -> None:
    txn = rec_svc.promote_recurring(
        conn,
        USER_ID,
        rule_id,
        rec_svc.PromotionEdits(),
        fx=formula_fx_of(conn, USER_ID),
        expected_due=JAN,
    )
    assert _next_due(conn, rule_id) == FEB
    with pytest.raises(ValidationError):
        unlink(conn, USER_ID, RuleOccurrence(rule_id, JAN))
    assert _txn(conn, txn.id).promoted_from_recurring_date == JAN
    assert _next_due(conn, rule_id) == FEB
    assert _ops(conn, "transaction", txn.id) == ["create"]


def test_unlink_fails_closed_without_create_audit_row(
    conn: sqlite3.Connection,
    rule_id: int,
    account_id: int,
    category_id: int,
    make_transaction: Callable[..., int],
) -> None:
    txn_id = make_transaction(account_id=account_id, category_id=category_id, operation_date=JAN)
    link(conn, USER_ID, RuleOccurrence(rule_id, JAN), txn_id)
    conn.execute(
        "DELETE FROM audit_log WHERE entity_type = 'transaction' AND entity_id = ? "
        "AND operation = 'create'",
        (txn_id,),
    )
    assert _ops(conn, "transaction", txn_id) == ["update"]
    with pytest.raises(ValidationError):
        unlink(conn, USER_ID, RuleOccurrence(rule_id, JAN))
    kept = _txn(conn, txn_id)
    assert (kept.promoted_from_recurring_rule_id, kept.promoted_from_recurring_date) == (
        rule_id,
        JAN,
    )
    assert _next_due(conn, rule_id) == FEB
