"""``pending_occurrences`` and Today's Upcoming read the range expander (T-LU13, F4.6e (7), D8)."""

from __future__ import annotations

import datetime as dt
import sqlite3

import pytest

from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction, OverrideState
from budget_planner.domain.planned import NewPlannedTransaction
from budget_planner.domain.recurring import (
    AmountFormula,
    FormulaTerm,
    NewRecurringOverride,
    NewRecurringRule,
    PatchRecurringRule,
)
from budget_planner.repositories import accounts, categories, planned, recurring
from budget_planner.services import recurring as recurring_svc, upcoming as upcoming_svc
from tests.formula_fx_support import formula_fx_of

USER_ID = 1
OTHER_USER_ID = 2
TODAY = dt.date(2026, 5, 10)
D = dt.date


def _rule(
    conn: sqlite3.Connection,
    *,
    start: dt.date,
    next_due: dt.date,
    category_id: int,
    account_id: int,
    amount: int,
    description: str,
    formula: AmountFormula | None = None,
) -> int:
    rule = recurring.create_rule(
        conn,
        USER_ID,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=start,
            category_id=category_id,
            account_id=account_id,
            default_amount=amount,
            default_description=description,
            amount_formula=formula,
        ),
    )
    recurring.update_rule(conn, USER_ID, rule.id, PatchRecurringRule(next_due=next_due))
    return rule.id


@pytest.fixture
def world(conn: sqlite3.Connection) -> dict[str, int]:
    acct = accounts.create(conn, USER_ID, NewAccount(name="Checking", currency="PLN")).id
    rent = categories.create(
        conn, USER_ID, NewCategory(name="Rent", direction=Direction.EXPENSE)
    ).id
    salary = categories.create(
        conn, USER_ID, NewCategory(name="Salary", direction=Direction.INCOME)
    ).id
    food = categories.create(
        conn, USER_ID, NewCategory(name="Food", direction=Direction.EXPENSE)
    ).id
    ids = {"acct": acct}
    # next_due 2026-05-05 is before TODAY: overdue
    ids["rent_rule"] = _rule(
        conn,
        start=D(2026, 4, 5),
        next_due=D(2026, 5, 5),
        category_id=rent,
        account_id=acct,
        amount=200_000,
        description="rent",
    )
    ids["salary_rule"] = _rule(
        conn,
        start=D(2026, 4, 25),
        next_due=D(2026, 5, 25),
        category_id=salary,
        account_id=acct,
        amount=500_000,
        description="salary",
    )
    # a future skipped occurrence of the salary rule
    recurring.upsert_override(
        conn,
        USER_ID,
        NewRecurringOverride(
            rule_id=ids["salary_rule"],
            occurrence_date=D(2026, 6, 25),
            state=OverrideState.SKIPPED,
        ),
    )
    # 23 % of the salary flow of the occurrence's own month
    ids["formula_rule"] = _rule(
        conn,
        start=D(2026, 4, 12),
        next_due=D(2026, 5, 12),
        category_id=food,
        account_id=acct,
        amount=1,
        description="formula",
        formula=AmountFormula(
            terms=(FormulaTerm(sign="+", coefficient_bps=2300, source_category_ids=(salary,)),)
        ),
    )
    planned.create(
        conn,
        USER_ID,
        NewPlannedTransaction(
            operation_date=D(2026, 5, 15),
            category_id=food,
            account_id=acct,
            amount=5_000,
            description="groceries",
        ),
    )
    return ids


def _window(conn: sqlite3.Connection) -> list[tuple[str, int | None, dt.date, int]]:
    items = recurring_svc.pending_occurrences(
        conn,
        USER_ID,
        fx=formula_fx_of(conn, USER_ID),
        start=D(2026, 5, 1),
        end=D(2026, 8, 1),
        today=TODAY,
        include_overdue=True,
    )
    return sorted(
        ((i.kind, i.rule_id, i.due_date, i.amount) for i in items),
        key=lambda t: (t[0] != "planned", t[1] or 0, t[2]),
    )


def test_pending_window_exact(conn: sqlite3.Connection, world: dict[str, int]) -> None:
    rent, salary, formula = world["rent_rule"], world["salary_rule"], world["formula_rule"]
    assert _window(conn) == [
        ("planned", None, D(2026, 5, 15), 5_000),
        ("recurring", rent, D(2026, 5, 5), 200_000),  # overdue, kept
        ("recurring", rent, D(2026, 6, 5), 200_000),
        ("recurring", rent, D(2026, 7, 5), 200_000),
        ("recurring", salary, D(2026, 5, 25), 500_000),
        # 2026-06-25 is skipped: absent
        ("recurring", salary, D(2026, 7, 25), 500_000),
        ("recurring", formula, D(2026, 5, 12), 115_000),
        ("recurring", formula, D(2026, 6, 12), 0),  # the June salary is skipped
        ("recurring", formula, D(2026, 7, 12), 115_000),
    ]


def test_overdue_flag_and_next_only(conn: sqlite3.Connection, world: dict[str, int]) -> None:
    items = recurring_svc.pending_occurrences(
        conn,
        USER_ID,
        fx=formula_fx_of(conn, USER_ID),
        start=None,
        end=None,
        today=TODAY,
        include_overdue=True,
        next_only=True,
    )
    flags = {(i.rule_id, i.due_date): i.is_overdue for i in items}
    assert flags == {
        (None, D(2026, 5, 15)): False,
        (world["rent_rule"], D(2026, 5, 5)): True,
        (world["salary_rule"], D(2026, 5, 25)): False,
        (world["formula_rule"], D(2026, 5, 12)): False,
    }


def test_today_list_drops_skipped_salary(conn: sqlite3.Connection, world: dict[str, int]) -> None:
    recurring_svc.skip_occurrence(conn, USER_ID, world["salary_rule"], D(2026, 5, 25))
    items = upcoming_svc.list_upcoming(
        conn, USER_ID, today=TODAY, window_days=None, fx=formula_fx_of(conn, USER_ID)
    )
    shown = [(i.rule_id, i.effective_date, i.amount_minor) for i in items]
    # 5/25 and 6/25 are skipped (neither shows); the May formula has no salary to take 23 % of
    assert shown == [
        (world["rent_rule"], D(2026, 5, 5), 200_000),
        (world["formula_rule"], D(2026, 5, 12), 0),
        (None, D(2026, 5, 15), 5_000),
        (world["salary_rule"], D(2026, 7, 25), 500_000),
    ]


def test_off_cadence_next_due_is_not_listed_as_before(
    conn: sqlite3.Connection, world: dict[str, int]
) -> None:
    """A next_due off the canonical schedule is not listed (expansion is canonical only)."""
    cat = categories.create(conn, USER_ID, NewCategory(name="Gym", direction=Direction.EXPENSE)).id
    rule = _rule(
        conn,
        start=D(2026, 10, 1),
        next_due=D(2026, 10, 20),
        category_id=cat,
        account_id=world["acct"],
        amount=1_000,
        description="gym",
    )
    fx = formula_fx_of(conn, USER_ID)
    items = recurring_svc.pending_occurrences(
        conn,
        USER_ID,
        fx=fx,
        today=D(2026, 10, 29),
        include_overdue=True,
        start=D(2026, 10, 1),
        end=D(2026, 12, 1),
    )
    assert [(i.due_date, i.amount) for i in items if i.rule_id == rule] == [(D(2026, 11, 1), 1_000)]
    only = recurring_svc.pending_occurrences(
        conn,
        USER_ID,
        fx=fx,
        today=D(2026, 10, 29),
        include_overdue=True,
        start=None,
        end=None,
        next_only=True,
    )
    assert [i for i in only if i.rule_id == rule] == []


def test_second_user_rows_absent(conn: sqlite3.Connection, world: dict[str, int]) -> None:
    assert (
        recurring_svc.pending_occurrences(
            conn,
            OTHER_USER_ID,
            fx=formula_fx_of(conn, OTHER_USER_ID),
            start=D(2026, 5, 1),
            end=D(2026, 8, 1),
            today=TODAY,
            include_overdue=True,
        )
        == ()
    )
