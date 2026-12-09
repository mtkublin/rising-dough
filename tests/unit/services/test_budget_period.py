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
from budget_planner.services import budget as bs, pay_periods, recurring as recurring_svc
from budget_planner.services.recurring_promotion import PromotionEdits
from tests.formula_fx_support import formula_fx_of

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


@pytest.mark.parametrize(
    ("payday", "end", "days"),
    [
        (date(2027, 1, 31), date(2027, 2, 28), 18),
        (date(2028, 1, 31), date(2028, 2, 29), 19),
    ],
)
def test_anchor_without_future_occurrence_clamps_to_month_end(
    conn: sqlite3.Connection,
    ids: dict[str, int],
    payday: date,
    end: date,
    days: int,
) -> None:
    """T-MT22: last payday on the 31st: the period end clamps to the next month's last day."""
    today = date(payday.year, 2, 10)
    _land(conn, ids, op=payday)
    assert pay_periods.current_period(conn, USER_ID, today) == PeriodWindow(start=payday, end=end)
    s = _summary(conn, today)
    assert s.next_income_date == end
    assert s.days_until_next_income == days


def test_anchor_without_future_occurrence_ignores_other_users(
    conn: sqlite3.Connection, ids: dict[str, int]
) -> None:
    assert pay_periods.current_period(conn, 2, date(2026, 11, 20)) == PeriodWindow(
        start=date(2026, 11, 1), end=date(2026, 12, 1)
    )


# ---------------------------------------------------------------------------
# T-MT20 (ADR-0176 section 1, F4.6a): a promoted occurrence with an overridden date is a
# boundary at min(overridden planned date, landed date), not at the canonical date.
# ---------------------------------------------------------------------------
MOVED = date(2026, 12, 12)  # the Dec 7 payday moved to the 12th by an override


def _promote_overridden(
    conn: sqlite3.Connection,
    rule_id: int,
    *,
    user_id: int = USER_ID,
    moved_to: date = MOVED,
    landed: date | None = None,
) -> None:
    recurring.upsert_override(
        conn,
        user_id,
        NewRecurringOverride(
            rule_id=rule_id,
            occurrence_date=D,
            state=OverrideState.OVERRIDDEN,
            date_override=moved_to,
        ),
    )
    recurring_svc.promote_recurring(
        conn,
        user_id,
        rule_id,
        PromotionEdits(operation_date=landed),
        fx=formula_fx_of(conn, user_id),
        expected_due=D,
    )


@pytest.mark.parametrize(
    ("moved_to", "landed", "start"),
    [
        (MOVED, None, MOVED),  # lands on the moved date: not the canonical Dec 7
        (MOVED, date(2026, 12, 15), MOVED),  # lands later than the moved date: the moved date
        (MOVED, date(2026, 12, 10), date(2026, 12, 10)),  # lands before it: the landing day
        (date(2026, 12, 3), date(2026, 12, 5), date(2026, 12, 3)),  # moved earlier than canonical
    ],
)
def test_overridden_promoted_salary_boundary(
    conn: sqlite3.Connection,
    ids: dict[str, int],
    moved_to: date,
    landed: date | None,
    start: date,
) -> None:
    rule_id = _rule(conn, ids, date(2026, 1, 7), D)
    _promote_overridden(conn, rule_id, moved_to=moved_to, landed=landed)
    today = date(2026, 12, 20)
    assert pay_periods.current_period(conn, USER_ID, today) == PeriodWindow(start=start, end=JAN)
    assert pay_periods.fiscal_month_for(conn, USER_ID, today) == (2026, 12)


def test_overridden_promoted_salary_is_no_boundary_on_the_canonical_date(
    conn: sqlite3.Connection, ids: dict[str, int]
) -> None:
    rule_id = _rule(conn, ids, date(2026, 1, 7), D)
    _promote_overridden(conn, rule_id)
    # Dec 7..11 still belong to the previous period; before the fix it reset on the 7th.
    assert pay_periods.current_period(conn, USER_ID, date(2026, 12, 10)) == PeriodWindow(
        start=date(2026, 12, 1), end=MOVED
    )


def test_overridden_promoted_salary_pay_period_windows(
    conn: sqlite3.Connection, ids: dict[str, int]
) -> None:
    rule_id = _rule(conn, ids, date(2026, 1, 7), D)
    _promote_overridden(conn, rule_id)
    windows = pay_periods.pay_period_windows(conn, USER_ID, date(2026, 12, 20), 3)
    assert windows[0] == PeriodWindow(start=MOVED, end=JAN)
    assert windows[1] == PeriodWindow(start=JAN, end=date(2027, 2, 7))


def test_overridden_promoted_salary_days_to_next_income(
    conn: sqlite3.Connection, ids: dict[str, int]
) -> None:
    rule_id = _rule(conn, ids, date(2026, 1, 7), D)
    _promote_overridden(conn, rule_id)
    after = _summary(conn, date(2026, 12, 20))
    assert after.period_start == MOVED
    assert after.next_income_date == JAN
    assert after.days_until_next_income == 18
    before = _summary(conn, date(2026, 12, 10))
    assert before.next_income_date == MOVED
    assert before.days_until_next_income == 2


def test_overridden_promoted_salary_ignores_a_second_user(
    conn: sqlite3.Connection, ids: dict[str, int]
) -> None:
    conn.execute("INSERT INTO users(id, name) VALUES (2, 'other')")
    acc2 = accounts.create(conn, 2, NewAccount(name="Checking", currency="PLN")).id
    sal2 = categories.create(conn, 2, NewCategory(name="Salary", direction=Direction.INCOME)).id
    preferences_repo.upsert(conn, 2, PREF_INCOME_ANCHOR_CATEGORY_ID, str(sal2))
    rule2 = recurring.create_rule(
        conn,
        2,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=date(2026, 1, 7),
            category_id=sal2,
            account_id=acc2,
            default_amount=900_000,
            default_description="payroll",
        ),
    )
    recurring.update_rule(conn, 2, rule2.id, PatchRecurringRule(next_due=D))
    _promote_overridden(conn, rule2.id, user_id=2, moved_to=date(2026, 12, 18))
    _promote_overridden(conn, _rule(conn, ids, date(2026, 1, 7), D))
    today = date(2026, 12, 20)
    assert pay_periods.current_period(conn, USER_ID, today) == PeriodWindow(start=MOVED, end=JAN)
    assert pay_periods.current_period(conn, 2, today) == PeriodWindow(
        start=date(2026, 12, 18), end=JAN
    )
