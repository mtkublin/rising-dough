"""The one payday period resolver ``current_period`` (T-MT11, ADR-0176, F4.6a)."""

from __future__ import annotations

import sqlite3
from datetime import date

import pytest

from budget_planner.clock import DEFAULT_DISPLAY_TIMEZONE
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.budgets import NewBudgetDefault
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction, OverrideState
from budget_planner.domain.periods import PeriodWindow
from budget_planner.domain.preferences import PREF_INCOME_ANCHOR_CATEGORY_ID
from budget_planner.domain.recurring import (
    NewRecurringOverride,
    NewRecurringRule,
    PatchRecurringRule,
)
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts,
    budgets,
    categories,
    preferences as preferences_repo,
    recurring,
    transactions,
)
from budget_planner.services import budget as bs, pay_periods

USER_ID = 1
D = date(2026, 12, 7)  # payday of the monthly day-7 salary
NOV = date(2026, 11, 7)
JAN = date(2027, 1, 7)


@pytest.fixture
def ids(conn: sqlite3.Connection) -> dict[str, int]:
    checking = accounts.create(conn, USER_ID, NewAccount(name="Checking", currency="PLN")).id
    food = categories.create(
        conn, USER_ID, NewCategory(name="Food", direction=Direction.EXPENSE)
    ).id
    salary = categories.create(
        conn, USER_ID, NewCategory(name="Salary", direction=Direction.INCOME)
    ).id
    budgets.set_default(conn, USER_ID, NewBudgetDefault(category_id=food, amount=310_000))
    preferences_repo.upsert(conn, USER_ID, PREF_INCOME_ANCHOR_CATEGORY_ID, str(salary))
    return {"checking": checking, "food": food, "salary": salary}


def _rule(conn: sqlite3.Connection, ids: dict[str, int], start: date, next_due: date) -> int:
    rule = recurring.create_rule(
        conn,
        USER_ID,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=start,
            category_id=ids["salary"],
            account_id=ids["checking"],
            default_amount=500_000,
            default_description="payroll",
        ),
    )
    recurring.update_rule(conn, USER_ID, rule.id, PatchRecurringRule(next_due=next_due))
    return rule.id


def _land(
    conn: sqlite3.Connection,
    ids: dict[str, int],
    *,
    op: date,
    rule_id: int | None = None,
    planned: date | None = None,
) -> None:
    transactions.create(
        conn,
        USER_ID,
        NewTransaction(
            operation_date=op,
            category_id=ids["salary"],
            account_id=ids["checking"],
            amount=500_000,
            promoted_from_recurring_rule_id=rule_id,
            promoted_from_recurring_date=planned,
        ),
    )


def _summary(conn: sqlite3.Connection, today: date) -> bs.MonthSummary:
    return bs.month_summary(
        conn,
        USER_ID,
        today.year,
        today.month,
        today=today,
        base_currency="PLN",
        display_timezone=DEFAULT_DISPLAY_TIMEZONE,
    )


def _unpromoted_payday(conn: sqlite3.Connection, ids: dict[str, int]) -> int:
    """Nov salary landed on its planned day, Dec salary pending (rule next_due == D)."""
    rule_id = _rule(conn, ids, date(2026, 1, 7), D)
    _land(conn, ids, op=NOV, rule_id=rule_id, planned=NOV)
    return rule_id


def _promoted_payday(conn: sqlite3.Connection, ids: dict[str, int]) -> None:
    rule_id = _rule(conn, ids, date(2026, 1, 7), JAN)
    _land(conn, ids, op=NOV, rule_id=rule_id, planned=NOV)
    _land(conn, ids, op=D, rule_id=rule_id, planned=D)


def test_no_anchor_rule_is_calendar_month(conn: sqlite3.Connection, ids: dict[str, int]) -> None:
    assert pay_periods.current_period(conn, USER_ID, date(2026, 12, 20)) == PeriodWindow(
        start=date(2026, 12, 1), end=date(2027, 1, 1)
    )


def test_pending_payday_opens_the_new_period(conn: sqlite3.Connection, ids: dict[str, int]) -> None:
    _unpromoted_payday(conn, ids)
    assert pay_periods.current_period(conn, USER_ID, D) == PeriodWindow(start=D, end=JAN)
    assert pay_periods.fiscal_month_for(conn, USER_ID, D) == (2026, 12)


def test_late_salary_keeps_the_planned_start(conn: sqlite3.Connection, ids: dict[str, int]) -> None:
    rule_id = _unpromoted_payday(conn, ids)
    late = date(2026, 12, 10)
    assert pay_periods.current_period(conn, USER_ID, late).start == D
    # Lands three days late: the boundary stays the planned date.
    recurring.update_rule(conn, USER_ID, rule_id, PatchRecurringRule(next_due=JAN))
    _land(conn, ids, op=late, rule_id=rule_id, planned=D)
    assert pay_periods.current_period(conn, USER_ID, late) == PeriodWindow(start=D, end=JAN)


def test_early_salary_starts_the_day_it_lands(
    conn: sqlite3.Connection, ids: dict[str, int]
) -> None:
    rule_id = _rule(conn, ids, date(2026, 1, 7), JAN)
    _land(conn, ids, op=NOV, rule_id=rule_id, planned=NOV)
    _land(conn, ids, op=date(2026, 12, 6), rule_id=rule_id, planned=D)
    assert pay_periods.current_period(conn, USER_ID, date(2026, 12, 5)).start == NOV
    assert pay_periods.current_period(conn, USER_ID, date(2026, 12, 6)) == PeriodWindow(
        start=date(2026, 12, 6), end=JAN
    )


def test_landed_one_off_anchor_income_is_a_boundary(
    conn: sqlite3.Connection, ids: dict[str, int]
) -> None:
    _unpromoted_payday(conn, ids)
    _land(conn, ids, op=date(2026, 12, 15))
    assert pay_periods.current_period(conn, USER_ID, date(2026, 12, 16)).start == date(2026, 12, 15)


def test_skipped_payday_is_no_boundary(conn: sqlite3.Connection, ids: dict[str, int]) -> None:
    rule_id = _unpromoted_payday(conn, ids)
    recurring.upsert_override(
        conn,
        USER_ID,
        NewRecurringOverride(rule_id=rule_id, occurrence_date=D, state=OverrideState.SKIPPED),
    )
    assert pay_periods.current_period(conn, USER_ID, D) == PeriodWindow(start=NOV, end=JAN)


@pytest.mark.parametrize("promoted", [False, True])
@pytest.mark.parametrize(("today", "days"), [(date(2026, 12, 7), 31), (date(2026, 12, 8), 30)])
def test_payday_and_after_identical_promoted_or_not(
    conn: sqlite3.Connection, ids: dict[str, int], promoted: bool, today: date, days: int
) -> None:
    _rule(conn, ids, date(2027, 3, 7), date(2027, 3, 7))  # far-future second anchor rule
    if promoted:
        _promoted_payday(conn, ids)
    else:
        _unpromoted_payday(conn, ids)
    s = _summary(conn, today)
    assert s.period_start == D
    assert s.next_income_date == JAN
    assert s.days_until_next_income == days
    assert pay_periods.fiscal_month_for(conn, USER_ID, today) == (2026, 12)


def test_day_before_payday_is_the_old_period(conn: sqlite3.Connection, ids: dict[str, int]) -> None:
    _rule(conn, ids, date(2027, 3, 7), date(2027, 3, 7))
    _unpromoted_payday(conn, ids)
    s = _summary(conn, date(2026, 12, 6))
    assert s.period_start == NOV
    assert s.next_income_date == D
    assert s.days_until_next_income == 1
    assert pay_periods.fiscal_month_for(conn, USER_ID, date(2026, 12, 6)) == (2026, 11)


def test_anchor_without_future_occurrence_ends_one_month_after_last_payday(
    conn: sqlite3.Connection, ids: dict[str, int]
) -> None:
    """T-MT22: a landed 7 Nov salary and nothing scheduled: the period is [7 Nov, 7 Dec).

    The forecast first row and the Today "days to next income" use the same end.
    """
    _land(conn, ids, op=NOV)
    today = date(2026, 11, 20)
    expected = PeriodWindow(start=NOV, end=D)
    assert pay_periods.current_period(conn, USER_ID, today) == expected
    assert pay_periods.pay_period_windows(conn, USER_ID, today, 2) == (
        expected,
        PeriodWindow(start=D, end=JAN),
    )
    s = _summary(conn, today)
    assert s.anchor_category_name is None  # nothing scheduled: no income to name
    assert s.period_start == NOV
    assert s.next_income_date == D
    assert s.days_until_next_income == 17


def test_anchor_without_future_occurrence_ignores_other_users(
    conn: sqlite3.Connection, ids: dict[str, int]
) -> None:
    assert pay_periods.current_period(conn, 2, date(2026, 11, 20)) == PeriodWindow(
        start=date(2026, 11, 1), end=date(2026, 12, 1)
    )
