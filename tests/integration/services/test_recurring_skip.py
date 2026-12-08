"""T-LU07: kept skipped overrides, skip and undo on any occurrence, shared next_due (F3.6, D6)."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterator
from datetime import UTC, date, datetime

import pytest

from budget_planner import clock
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction, OverrideState
from budget_planner.domain.recurring import NewRecurringOverride, NewRecurringRule
from budget_planner.repositories import (
    accounts as accounts_repo,
    audit as audit_repo,
    categories as categories_repo,
    recurring as recurring_repo,
    transactions as txn_repo,
)
from budget_planner.repositories._unaudited import set_next_due
from budget_planner.services import recurring as rec_svc
from budget_planner.services._promotion import ValidationError
from budget_planner.services.recurring import skip_occurrence, undo_skip
from tests.formula_fx_support import formula_fx_of

USER_ID = 1
OTHER_USER_ID = 2
JAN, FEB, MAR, APR = date(2027, 1, 7), date(2027, 2, 7), date(2027, 3, 7), date(2027, 4, 7)


@pytest.fixture(autouse=True)
def _pinned_today() -> Iterator[None]:
    """next_due starts at the first occurrence on or after today: pin it before Jan 2027."""
    with clock.frozen(datetime(2026, 11, 21, 12, tzinfo=UTC)):
        yield


@pytest.fixture
def rule_id(
    conn: sqlite3.Connection, make_account: Callable[..., int], make_category: Callable[..., int]
) -> int:
    rule = recurring_repo.create_rule(
        conn,
        USER_ID,
        NewRecurringRule(
            start_date=JAN,
            category_id=make_category(),
            account_id=make_account(),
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


def _overrides(conn: sqlite3.Connection, rid: int) -> list[tuple[date, OverrideState]]:
    return [
        (o.occurrence_date, o.state) for o in recurring_repo.list_overrides_all(conn, USER_ID, rid)
    ]


def _audit_ops(conn: sqlite3.Connection, entity_type: str, entity_id: int) -> list[str]:
    return [e.operation for e in audit_repo.list_entries(conn, USER_ID, entity_type, entity_id)]


def _override_id(conn: sqlite3.Connection, rid: int, d: date) -> int:
    return next(
        o.id
        for o in recurring_repo.list_overrides_all(conn, USER_ID, rid)
        if o.occurrence_date == d
    )


def test_skip_future_month_keeps_next_due(conn: sqlite3.Connection, rule_id: int) -> None:
    rule_audits = _audit_ops(conn, "recurring_rule", rule_id)
    assert skip_occurrence(conn, USER_ID, rule_id, MAR) == JAN
    assert _next_due(conn, rule_id) == JAN
    assert _overrides(conn, rule_id) == [(MAR, OverrideState.SKIPPED)]
    assert _audit_ops(conn, "recurring_override", _override_id(conn, rule_id, MAR)) == ["create"]
    assert _audit_ops(conn, "recurring_rule", rule_id) == rule_audits


def test_skip_next_due_advances_past_later_skips(conn: sqlite3.Connection, rule_id: int) -> None:
    skip_occurrence(conn, USER_ID, rule_id, FEB)
    skip_occurrence(conn, USER_ID, rule_id, MAR)
    before = _audit_ops(conn, "recurring_rule", rule_id)
    assert skip_occurrence(conn, USER_ID, rule_id, JAN) == APR
    assert _next_due(conn, rule_id) == APR
    assert _overrides(conn, rule_id) == [
        (JAN, OverrideState.SKIPPED),
        (FEB, OverrideState.SKIPPED),
        (MAR, OverrideState.SKIPPED),
    ]
    assert _audit_ops(conn, "recurring_rule", rule_id) == [*before, "update"]
    rule = recurring_repo.find_rule(conn, USER_ID, rule_id)
    assert rule is not None
    assert rule.last_promoted_date is None


def test_undo_earlier_skip_rewinds_next_due(conn: sqlite3.Connection, rule_id: int) -> None:
    skip_occurrence(conn, USER_ID, rule_id, JAN)
    skip_occurrence(conn, USER_ID, rule_id, FEB)
    assert _next_due(conn, rule_id) == MAR
    override_id = _override_id(conn, rule_id, FEB)
    assert undo_skip(conn, USER_ID, rule_id, FEB) == FEB
    assert _next_due(conn, rule_id) == FEB
    assert _overrides(conn, rule_id) == [(JAN, OverrideState.SKIPPED)]
    assert _audit_ops(conn, "recurring_override", override_id) == ["create", "delete"]
    # Undoing a skip later than next_due leaves next_due alone.
    skip_occurrence(conn, USER_ID, rule_id, APR)
    assert undo_skip(conn, USER_ID, rule_id, APR) == FEB


def test_promote_after_skipped_month(conn: sqlite3.Connection, rule_id: int) -> None:
    skip_occurrence(conn, USER_ID, rule_id, JAN)
    skip_occurrence(conn, USER_ID, rule_id, MAR)
    assert _next_due(conn, rule_id) == FEB
    txn = rec_svc.promote_recurring(
        conn,
        USER_ID,
        rule_id,
        rec_svc.PromotionEdits(),
        fx=formula_fx_of(conn, USER_ID),
        expected_due=FEB,
    )
    assert (txn.promoted_from_recurring_rule_id, txn.promoted_from_recurring_date) == (rule_id, FEB)
    assert _next_due(conn, rule_id) == APR
    assert _overrides(conn, rule_id) == [(JAN, OverrideState.SKIPPED), (MAR, OverrideState.SKIPPED)]
    # A promoted occurrence cannot be skipped.
    with pytest.raises(ValidationError):
        skip_occurrence(conn, USER_ID, rule_id, FEB)
    assert txn_repo.find_by_id(conn, USER_ID, txn.id) is not None


def test_non_occurrence_and_missing_skip_are_422(conn: sqlite3.Connection, rule_id: int) -> None:
    with pytest.raises(ValidationError):
        skip_occurrence(conn, USER_ID, rule_id, date(2027, 2, 8))
    with pytest.raises(ValidationError):
        undo_skip(conn, USER_ID, rule_id, FEB)
    assert _overrides(conn, rule_id) == []
    assert _next_due(conn, rule_id) == JAN


def test_second_user_rule_untouched(conn: sqlite3.Connection, rule_id: int) -> None:
    conn.execute("INSERT INTO users(id, name) VALUES (?, 'other')", (OTHER_USER_ID,))
    acct = accounts_repo.create(conn, OTHER_USER_ID, NewAccount(name="Theirs", currency="PLN"))
    cat = categories_repo.create(
        conn, OTHER_USER_ID, NewCategory(name="Theirs cat", direction=Direction.EXPENSE)
    )
    theirs = recurring_repo.create_rule(
        conn,
        OTHER_USER_ID,
        NewRecurringRule(
            start_date=JAN,
            category_id=cat.id,
            account_id=acct.id,
            default_amount=5,
            cadence=Cadence.MONTHLY,
        ),
    )
    skip_occurrence(conn, USER_ID, rule_id, JAN)
    with pytest.raises(rec_svc.RecurringNotFoundError):
        skip_occurrence(conn, OTHER_USER_ID, rule_id, FEB)
    with pytest.raises(rec_svc.RecurringNotFoundError):
        undo_skip(conn, OTHER_USER_ID, rule_id, JAN)
    assert recurring_repo.list_overrides_all(conn, OTHER_USER_ID, theirs.id) == []
    assert recurring_repo.find_rule(conn, OTHER_USER_ID, theirs.id) == theirs
    assert _overrides(conn, rule_id) == [(JAN, OverrideState.SKIPPED)]


def test_skip_off_cadence_next_due_keeps_override_and_advances(
    conn: sqlite3.Connection, rule_id: int
) -> None:
    off = date(2027, 1, 20)
    set_next_due(conn, USER_ID, rule_id, next_due=off, last_promoted_date=None)

    new_due = skip_occurrence(conn, USER_ID, rule_id, off, expected_due=off)

    assert new_due == FEB
    assert _next_due(conn, rule_id) == FEB
    assert _overrides(conn, rule_id) == [(off, OverrideState.SKIPPED)]


def _ended_rule(conn: sqlite3.Connection, user_id: int, account_id: int, category_id: int) -> int:
    rule = recurring_repo.create_rule(
        conn,
        user_id,
        NewRecurringRule(
            start_date=JAN,
            end_date=FEB,
            category_id=category_id,
            account_id=account_id,
            default_amount=100,
            cadence=Cadence.MONTHLY,
        ),
    )
    return rule.id


def test_undo_of_deactivating_skip_reactivates_rule(
    conn: sqlite3.Connection, make_account: Callable[..., int], make_category: Callable[..., int]
) -> None:
    rid = _ended_rule(conn, USER_ID, make_account(), make_category())
    skip_occurrence(conn, USER_ID, rid, JAN)
    assert skip_occurrence(conn, USER_ID, rid, FEB) is None
    ended = recurring_repo.find_rule(conn, USER_ID, rid)
    assert ended is not None
    assert ended.active is False
    audits = _audit_ops(conn, "recurring_rule", rid)

    assert undo_skip(conn, USER_ID, rid, FEB) == FEB

    rule = recurring_repo.find_rule(conn, USER_ID, rid)
    assert rule is not None
    assert (rule.active, rule.next_due) == (True, FEB)
    assert _overrides(conn, rid) == [(JAN, OverrideState.SKIPPED)]
    assert _audit_ops(conn, "recurring_rule", rid) == [*audits, "update"]


def test_undo_on_manually_deactivated_rule_still_raises(
    conn: sqlite3.Connection, rule_id: int
) -> None:
    skip_occurrence(conn, USER_ID, rule_id, JAN)
    recurring_repo.deactivate_rule(conn, USER_ID, rule_id)
    with pytest.raises(rec_svc.InactiveRecurringError):
        undo_skip(conn, USER_ID, rule_id, JAN)
    assert _overrides(conn, rule_id) == [(JAN, OverrideState.SKIPPED)]


def test_skip_keeps_overridden_amount_and_undo_restores_it(
    conn: sqlite3.Connection, rule_id: int
) -> None:
    recurring_repo.upsert_override(
        conn,
        USER_ID,
        NewRecurringOverride(
            rule_id=rule_id,
            occurrence_date=FEB,
            state=OverrideState.OVERRIDDEN,
            amount_override=250,
        ),
    )
    oid = _override_id(conn, rule_id, FEB)

    skip_occurrence(conn, USER_ID, rule_id, FEB)
    (skipped,) = recurring_repo.list_overrides_all(conn, USER_ID, rule_id)
    assert (skipped.state, skipped.amount_override) == (OverrideState.SKIPPED, 250)

    undo_skip(conn, USER_ID, rule_id, FEB)
    (restored,) = recurring_repo.list_overrides_all(conn, USER_ID, rule_id)
    assert (restored.id, restored.state, restored.amount_override) == (
        oid,
        OverrideState.OVERRIDDEN,
        250,
    )
    assert _audit_ops(conn, "recurring_override", oid) == ["create", "update", "update"]
    assert _next_due(conn, rule_id) == JAN


def test_second_user_untouched_by_undo_reactivation(
    conn: sqlite3.Connection, make_account: Callable[..., int], make_category: Callable[..., int]
) -> None:
    rid = _ended_rule(conn, USER_ID, make_account(), make_category())
    conn.execute("INSERT INTO users(id, name) VALUES (?, 'other')", (OTHER_USER_ID,))
    acct = accounts_repo.create(conn, OTHER_USER_ID, NewAccount(name="Theirs", currency="PLN"))
    cat = categories_repo.create(
        conn, OTHER_USER_ID, NewCategory(name="Theirs cat", direction=Direction.EXPENSE)
    )
    theirs = _ended_rule(conn, OTHER_USER_ID, acct.id, cat.id)
    skip_occurrence(conn, USER_ID, rid, JAN)
    skip_occurrence(conn, USER_ID, rid, FEB)
    undo_skip(conn, USER_ID, rid, FEB)
    other = recurring_repo.find_rule(conn, OTHER_USER_ID, theirs)
    assert other is not None
    assert (other.active, other.next_due) == (True, JAN)
    assert recurring_repo.list_overrides_all(conn, OTHER_USER_ID, theirs) == []
