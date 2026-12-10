"""T-LU08: the range occurrence expander with per-occurrence state (F3.12c, F4.6e (7))."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from datetime import date

import pytest

from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction, OverrideState
from budget_planner.domain.recurring import (
    AmountFormula,
    FormulaTerm,
    NewRecurringOverride,
    NewRecurringRule,
    PatchRecurringRule,
)
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    planned as planned_repo,
    recurring as recurring_repo,
    transactions as txn_repo,
)
from budget_planner.services.occurrences import Occurrence, list_occurrences
from tests.formula_fx_support import formula_fx_of

pytestmark = pytest.mark.integration

USER_ID = 1
OTHER_USER_ID = 2
TODAY = date(2027, 3, 20)
START, END = date(2027, 1, 1), date(2027, 5, 1)


def _list(
    conn: sqlite3.Connection,
    user_id: int = USER_ID,
    *,
    start: date = START,
    end: date = END,
    today: date = TODAY,
) -> tuple[Occurrence, ...]:
    return list_occurrences(
        conn, user_id, fx=formula_fx_of(conn, user_id), start=start, end=end, today=today
    )


def _brief(rows: tuple[Occurrence, ...]) -> list[tuple[date, int, str, int | None]]:
    return [(r.occurrence_date, r.amount, r.state, r.txn_id) for r in rows]


def test_monthly_rule_states_over_four_months(
    conn: sqlite3.Connection,
    make_account: Callable[..., int],
    make_category: Callable[..., int],
    make_rule: Callable[..., int],
    make_planned: Callable[..., int],
) -> None:
    acct, cat = make_account(), make_category()
    rule = make_rule(account_id=acct, category_id=cat, amount=1_000, start_date=date(2027, 1, 7))
    txn = txn_repo.create(
        conn,
        USER_ID,
        NewTransaction(
            operation_date=date(2027, 1, 8),
            category_id=cat,
            account_id=acct,
            amount=1_000,
            promoted_from_recurring_rule_id=rule,
            promoted_from_recurring_date=date(2027, 1, 7),
        ),
    )
    recurring_repo.upsert_override(
        conn,
        USER_ID,
        NewRecurringOverride(
            rule_id=rule, occurrence_date=date(2027, 2, 7), state=OverrideState.SKIPPED
        ),
    )
    planned = make_planned(account_id=acct, category_id=cat, amount=250, operation_date=TODAY)

    rows = _list(conn)

    assert _brief(rows) == [
        (date(2027, 1, 7), 1_000, "promoted", txn.id),
        (date(2027, 2, 7), 1_000, "skipped", None),
        (date(2027, 3, 7), 1_000, "overdue", None),
        (TODAY, 250, "due_today", None),
        (date(2027, 4, 7), 1_000, "to_come", None),
    ]
    # the promoted row sits at its transaction's date, its occurrence date is the schedule's (#549)
    assert (rows[0].occurrence_date, rows[0].effective_date) == (date(2027, 1, 7), date(2027, 1, 8))
    assert [(r.source, r.rule_id, r.planned_id) for r in rows] == [
        ("recurring", rule, None),
        ("recurring", rule, None),
        ("recurring", rule, None),
        ("planned", None, planned),
        ("recurring", rule, None),
    ]
    assert {r.direction for r in rows} == {Direction.EXPENSE}
    assert not any(r.is_formula or r.is_overridden or r.is_transfer for r in rows)


def test_window_is_half_open_and_honours_rule_start(
    conn: sqlite3.Connection,
    make_account: Callable[..., int],
    make_category: Callable[..., int],
    make_rule: Callable[..., int],
) -> None:
    make_rule(
        account_id=make_account(),
        category_id=make_category(),
        amount=10,
        start_date=date(2027, 2, 1),
    )
    got = _list(conn, start=date(2027, 1, 1), end=date(2027, 4, 1))
    assert [r.occurrence_date for r in got] == [date(2027, 2, 1), date(2027, 3, 1)]


def test_overridden_month_and_formula_by_month(
    conn: sqlite3.Connection,
    make_account: Callable[..., int],
    make_category: Callable[..., int],
    make_rule: Callable[..., int],
) -> None:
    acct = make_account()
    income = make_category(name="Salary", direction=Direction.INCOME)
    tax = make_category(name="Tax")
    salary = make_rule(
        account_id=acct, category_id=income, amount=10_000, start_date=date(2027, 1, 5)
    )
    recurring_repo.upsert_override(
        conn,
        USER_ID,
        NewRecurringOverride(
            rule_id=salary,
            occurrence_date=date(2027, 2, 5),
            state=OverrideState.OVERRIDDEN,
            amount_override=20_000,
            date_override=date(2027, 2, 9),
        ),
    )
    taxes = make_rule(
        account_id=acct,
        category_id=tax,
        amount=1,
        start_date=date(2027, 1, 20),
        amount_formula=AmountFormula(
            terms=(FormulaTerm(sign="+", coefficient_bps=1_000, source_category_ids=(income,)),)
        ),
    )

    rows = _list(conn, start=date(2027, 1, 1), end=date(2027, 3, 1), today=date(2026, 12, 1))

    by_key = {(r.rule_id, r.occurrence_date): r for r in rows}
    feb = by_key[(salary, date(2027, 2, 5))]
    assert (feb.amount, feb.effective_date, feb.is_overridden) == (20_000, date(2027, 2, 9), True)
    assert feb.direction is Direction.INCOME
    assert by_key[(salary, date(2027, 1, 5))].amount == 10_000
    jan_tax = by_key[(taxes, date(2027, 1, 20))]
    feb_tax = by_key[(taxes, date(2027, 2, 20))]
    assert (jan_tax.amount, jan_tax.is_formula) == (1_000, True)
    assert (feb_tax.amount, feb_tax.is_formula) == (2_000, True)
    assert {r.state for r in rows} == {"to_come"}


def test_quarterly_rule_spans_window(
    conn: sqlite3.Connection,
    make_account: Callable[..., int],
    make_category: Callable[..., int],
) -> None:
    rule = recurring_repo.create_rule(
        conn,
        USER_ID,
        NewRecurringRule(
            cadence=Cadence.QUARTERLY,
            start_date=date(2026, 10, 15),
            category_id=make_category(),
            account_id=make_account(),
            default_amount=300,
            end_date=date(2027, 9, 30),
        ),
    )
    rows = _list(conn, start=date(2026, 11, 1), end=date(2028, 1, 1))
    assert [(r.rule_id, r.occurrence_date, r.amount, r.state) for r in rows] == [
        (rule.id, date(2027, 1, 15), 300, "overdue"),
        (rule.id, date(2027, 4, 15), 300, "to_come"),
        (rule.id, date(2027, 7, 15), 300, "to_come"),
    ]


def test_linked_planned_row_replaces_virtual_occurrence(
    conn: sqlite3.Connection,
    make_account: Callable[..., int],
    make_category: Callable[..., int],
    make_rule: Callable[..., int],
    make_planned: Callable[..., int],
) -> None:
    acct, cat = make_account(), make_category()
    rule = make_rule(account_id=acct, category_id=cat, amount=100, start_date=date(2027, 4, 7))
    planned = make_planned(
        account_id=acct,
        category_id=cat,
        amount=120,
        operation_date=date(2027, 4, 10),
        recurring_rule_id=rule,
        occurrence_date=date(2027, 4, 7),
    )
    rows = _list(conn)
    assert [(r.source, r.planned_id, r.occurrence_date, r.amount) for r in rows] == [
        ("planned", planned, date(2027, 4, 10), 120)
    ]


def test_second_user_rows_absent(
    conn: sqlite3.Connection,
    make_account: Callable[..., int],
    make_category: Callable[..., int],
    make_rule: Callable[..., int],
) -> None:
    make_rule(
        account_id=make_account(),
        category_id=make_category(),
        amount=1_000,
        start_date=date(2027, 4, 7),
    )
    conn.execute("INSERT INTO users(id, name) VALUES (?, 'other')", (OTHER_USER_ID,))
    acct = accounts_repo.create(conn, OTHER_USER_ID, NewAccount(name="Theirs", currency="PLN"))
    cat = categories_repo.create(
        conn, OTHER_USER_ID, NewCategory(name="Theirs", direction=Direction.EXPENSE)
    )
    recurring_repo.create_rule(
        conn,
        OTHER_USER_ID,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=date(2027, 4, 9),
            category_id=cat.id,
            account_id=acct.id,
            default_amount=777,
        ),
    )
    assert _brief(_list(conn)) == [(date(2027, 4, 7), 1_000, "to_come", None)]
    assert _brief(_list(conn, OTHER_USER_ID)) == [(date(2027, 4, 9), 777, "to_come", None)]


def _promote_jan_skip_feb(conn: sqlite3.Connection, rule: int, acct: int, cat: int) -> int:
    txn = txn_repo.create(
        conn,
        USER_ID,
        NewTransaction(
            operation_date=date(2027, 1, 7),
            category_id=cat,
            account_id=acct,
            amount=100,
            promoted_from_recurring_rule_id=rule,
            promoted_from_recurring_date=date(2027, 1, 7),
        ),
    )
    recurring_repo.upsert_override(
        conn,
        USER_ID,
        NewRecurringOverride(
            rule_id=rule, occurrence_date=date(2027, 2, 7), state=OverrideState.SKIPPED
        ),
    )
    return txn.id


def test_ended_rule_lists_occurrences_up_to_end_date(
    conn: sqlite3.Connection,
    make_account: Callable[..., int],
    make_category: Callable[..., int],
    make_rule: Callable[..., int],
) -> None:
    acct, cat = make_account(), make_category()
    rule = make_rule(account_id=acct, category_id=cat, amount=100, start_date=date(2027, 1, 7))
    txn_id = _promote_jan_skip_feb(conn, rule, acct, cat)
    recurring_repo.update_rule(
        conn,
        USER_ID,
        rule,
        PatchRecurringRule(end_date=date(2027, 3, 15)),
    )
    recurring_repo.deactivate_rule(conn, USER_ID, rule)
    assert _brief(_list(conn)) == [
        (date(2027, 1, 7), 100, "promoted", txn_id),
        (date(2027, 2, 7), 100, "skipped", None),
        (date(2027, 3, 7), 100, "overdue", None),
    ]


def test_paused_rule_lists_only_promoted_and_skipped(
    conn: sqlite3.Connection,
    make_account: Callable[..., int],
    make_category: Callable[..., int],
    make_rule: Callable[..., int],
) -> None:
    acct, cat = make_account(), make_category()
    rule = make_rule(account_id=acct, category_id=cat, amount=100, start_date=date(2027, 1, 7))
    txn_id = _promote_jan_skip_feb(conn, rule, acct, cat)
    recurring_repo.deactivate_rule(conn, USER_ID, rule)
    assert _brief(_list(conn)) == [
        (date(2027, 1, 7), 100, "promoted", txn_id),
        (date(2027, 2, 7), 100, "skipped", None),
    ]


def test_soft_deleted_rule_lists_nothing(
    conn: sqlite3.Connection,
    make_account: Callable[..., int],
    make_category: Callable[..., int],
    make_rule: Callable[..., int],
) -> None:
    rule = make_rule(
        account_id=make_account(),
        category_id=make_category(),
        amount=100,
        start_date=date(2027, 1, 7),
    )
    recurring_repo.soft_delete_rule(conn, USER_ID, rule)
    assert _list(conn) == ()


def _promoted_rule(
    conn: sqlite3.Connection,
    make_account: Callable[..., int],
    make_category: Callable[..., int],
    make_rule: Callable[..., int],
    *,
    paid_on: date,
    user_id: int = USER_ID,
) -> tuple[int, int]:
    acct, cat = make_account(), make_category()
    rule = make_rule(account_id=acct, category_id=cat, amount=1_000, start_date=date(2027, 1, 30))
    txn = txn_repo.create(
        conn,
        USER_ID,
        NewTransaction(
            operation_date=paid_on,
            category_id=cat,
            account_id=acct,
            amount=1_000,
            promoted_from_recurring_rule_id=rule,
            promoted_from_recurring_date=date(2027, 1, 30),
        ),
    )
    return rule, txn.id


def test_a_rule_promoted_with_an_edited_date_sits_at_the_transactions_date(
    conn: sqlite3.Connection,
    make_account: Callable[..., int],
    make_category: Callable[..., int],
    make_rule: Callable[..., int],
) -> None:
    rule, txn = _promoted_rule(
        conn, make_account, make_category, make_rule, paid_on=date(2027, 1, 24)
    )
    rows = [r for r in _list(conn, end=date(2027, 2, 1)) if r.rule_id == rule]
    assert [(r.occurrence_date, r.effective_date, r.amount, r.state, r.txn_id) for r in rows] == [
        (date(2027, 1, 30), date(2027, 1, 24), 1_000, "promoted", txn)
    ]
    assert _list(conn, OTHER_USER_ID, end=date(2027, 2, 1)) == ()


def test_a_promoted_rule_row_shows_only_in_its_transactions_window(
    conn: sqlite3.Connection,
    make_account: Callable[..., int],
    make_category: Callable[..., int],
    make_rule: Callable[..., int],
) -> None:
    rule, txn = _promoted_rule(
        conn, make_account, make_category, make_rule, paid_on=date(2027, 2, 3)
    )

    def mine(start: date, end: date) -> list[tuple[date, date, str]]:
        return [
            (r.occurrence_date, r.effective_date, r.state)
            for r in _list(conn, start=start, end=end)
            if r.rule_id == rule and r.state == "promoted"
        ]

    # the stamp (30 Jan) is outside the window that holds the transaction, and vice versa
    assert mine(date(2027, 2, 1), date(2027, 2, 10)) == [
        (date(2027, 1, 30), date(2027, 2, 3), "promoted")
    ]
    assert mine(date(2027, 1, 25), date(2027, 2, 1)) == []
    assert txn > 0


def test_a_planned_row_promoted_with_a_changed_date_sits_at_the_transactions_date(
    conn: sqlite3.Connection,
    make_account: Callable[..., int],
    make_category: Callable[..., int],
    make_planned: Callable[..., int],
) -> None:
    acct, cat = make_account(), make_category()
    planned = make_planned(
        account_id=acct, category_id=cat, amount=250, operation_date=date(2027, 3, 25)
    )
    txn = txn_repo.create(
        conn,
        USER_ID,
        NewTransaction(
            operation_date=date(2027, 3, 22), category_id=cat, account_id=acct, amount=250
        ),
    )
    planned_repo.stamp_promotion(conn, USER_ID, planned, txn.id)

    def mine(start: date, end: date, user_id: int = USER_ID) -> list[tuple[date, date, str]]:
        return [
            (r.occurrence_date, r.effective_date, r.state)
            for r in _list(conn, user_id, start=start, end=end)
            if r.planned_id == planned
        ]

    day = (date(2027, 3, 25), date(2027, 3, 22), "promoted")
    assert mine(date(2027, 3, 1), date(2027, 3, 24)) == [day]  # window holds the txn, not the plan
    assert mine(date(2027, 3, 23), date(2027, 4, 1)) == []  # window holds the plan, not the txn
    assert mine(date(2027, 3, 1), date(2027, 4, 1)) == [day]
    assert mine(date(2027, 3, 1), date(2027, 4, 1), OTHER_USER_ID) == []


def test_a_rule_linked_planned_row_and_its_promoted_rule_row_show_once(
    conn: sqlite3.Connection,
    make_account: Callable[..., int],
    make_category: Callable[..., int],
    make_rule: Callable[..., int],
    make_planned: Callable[..., int],
) -> None:
    rule, txn = _promoted_rule(
        conn, make_account, make_category, make_rule, paid_on=date(2027, 2, 3)
    )
    acct, cat = conn.execute(
        "SELECT account_id, category_id FROM transactions WHERE id = ?", (txn,)
    ).fetchone()
    planned = make_planned(
        account_id=acct,
        category_id=cat,
        amount=1_000,
        operation_date=date(2027, 1, 30),
        recurring_rule_id=rule,
        occurrence_date=date(2027, 1, 30),
    )
    planned_repo.stamp_promotion(conn, USER_ID, planned, txn)
    # the window holds only the transaction's date (3 Feb), not the stamp or the planned date
    rows = [
        r
        for r in _list(conn, start=date(2027, 2, 1), end=date(2027, 2, 10))
        if r.rule_id == rule and r.state == "promoted"
    ]
    assert [(r.occurrence_date, r.effective_date, r.amount, r.txn_id) for r in rows] == [
        (date(2027, 1, 30), date(2027, 2, 3), 1_000, txn)
    ]
