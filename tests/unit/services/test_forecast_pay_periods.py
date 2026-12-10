"""Forecast rows are pay-period windows (T-MT11b, ADR-0176, F5.5, decision D3 of #405)."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import UTC, date, datetime

import pytest

from budget_planner import clock
from budget_planner.clock import DEFAULT_DISPLAY_TIMEZONE
from budget_planner.config import Settings
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.budgets import NewBudgetDefault
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.planned import NewPlannedTransaction
from budget_planner.domain.preferences import PREF_INCOME_ANCHOR_CATEGORY_ID
from budget_planner.domain.recurring import NewRecurringRule, PatchRecurringRule
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts,
    budgets,
    categories,
    planned,
    preferences as preferences_repo,
    recurring,
    transactions,
)
from budget_planner.services import forecast as forecast_svc, fx as fx_svc

USER_ID = 1
D = date(2026, 12, 7)  # payday of the monthly day-7 salary
NOV = date(2026, 11, 7)
JAN = date(2027, 1, 7)
SALARY = 500_000
OPENING = 1_000_000
FOOD_BUDGET = 300_000


def _rows(conn: sqlite3.Connection, today: date, count: int) -> list[forecast_svc.MonthlyPoint]:
    fx = fx_svc.converter_for(conn, Settings(_env_file=None), today)
    series = forecast_svc.forecast_monthly(
        conn, USER_ID, fx, today, count, display_timezone=DEFAULT_DISPLAY_TIMEZONE
    )
    return list(series.months)


def _rule(conn: sqlite3.Connection, ids: dict[str, int], start: date, next_due: date) -> int:
    rule = recurring.create_rule(
        conn,
        USER_ID,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=start,
            category_id=ids["salary"],
            account_id=ids["checking"],
            default_amount=SALARY,
            default_description="payroll",
        ),
    )
    recurring.update_rule(conn, USER_ID, rule.id, PatchRecurringRule(next_due=next_due))
    return rule.id


def _land(conn: sqlite3.Connection, ids: dict[str, int], op: date, rule_id: int) -> None:
    transactions.create(
        conn,
        USER_ID,
        NewTransaction(
            operation_date=op,
            category_id=ids["salary"],
            account_id=ids["checking"],
            amount=SALARY,
            promoted_from_recurring_rule_id=rule_id,
            promoted_from_recurring_date=op,
        ),
    )


def _plan(conn: sqlite3.Connection, ids: dict[str, int], cat: str, on: date, amount: int) -> None:
    planned.create(
        conn,
        USER_ID,
        NewPlannedTransaction(
            operation_date=on,
            category_id=ids[cat],
            account_id=ids["checking"],
            amount=amount,
            description=cat,
        ),
    )


@pytest.fixture
def pinned_today() -> Iterator[None]:
    """Pin "today": budget defaults and rule next_due start from the suite clock, so the
    Dec 2026 expectations must not follow the shifted CI clock."""
    with clock.frozen(datetime(2026, 12, 7, 12, tzinfo=UTC)):
        yield


@pytest.fixture
def ids(conn: sqlite3.Connection, pinned_today: None) -> dict[str, int]:
    checking = accounts.create(
        conn, USER_ID, NewAccount(name="Checking", currency="PLN", opening_balance=OPENING)
    ).id
    food = categories.create(
        conn, USER_ID, NewCategory(name="Food", direction=Direction.EXPENSE)
    ).id
    other = categories.create(
        conn, USER_ID, NewCategory(name="Other", direction=Direction.EXPENSE)
    ).id
    salary = categories.create(
        conn, USER_ID, NewCategory(name="Salary", direction=Direction.INCOME)
    ).id
    budgets.set_default(conn, USER_ID, NewBudgetDefault(category_id=food, amount=FOOD_BUDGET))
    preferences_repo.upsert(conn, USER_ID, PREF_INCOME_ANCHOR_CATEGORY_ID, str(salary))
    return {"checking": checking, "food": food, "other": other, "salary": salary}


def _plans(conn: sqlite3.Connection, ids: dict[str, int]) -> None:
    """Items per pay period: Dec 15 + Jan 3 (period Dec), Jan 20 (Jan), Feb 10 (Feb)."""
    _plan(conn, ids, "other", date(2026, 12, 15), 20_000)
    _plan(conn, ids, "other", date(2027, 1, 3), 50_000)
    _plan(conn, ids, "food", date(2027, 1, 20), 30_000)
    _plan(conn, ids, "other", date(2027, 2, 10), 40_000)


def _salary_state(
    conn: sqlite3.Connection, ids: dict[str, int], *, promoted: bool, second_rule: bool
) -> None:
    if second_rule:
        _rule(conn, ids, date(2027, 3, 7), date(2027, 3, 7))
    if promoted:
        rule_id = _rule(conn, ids, date(2026, 1, 7), JAN)
        _land(conn, ids, NOV, rule_id)
        _land(conn, ids, D, rule_id)
    else:
        rule_id = _rule(conn, ids, date(2026, 1, 7), D)
        _land(conn, ids, NOV, rule_id)


@pytest.mark.parametrize("second_rule", [False, True])
@pytest.mark.parametrize("promoted", [False, True])
@pytest.mark.parametrize("today", [D, date(2026, 12, 8)])
def test_payday_first_row_is_the_new_period(
    conn: sqlite3.Connection,
    ids: dict[str, int],
    today: date,
    promoted: bool,
    second_rule: bool,
) -> None:
    _salary_state(conn, ids, promoted=promoted, second_rule=second_rule)
    _plans(conn, ids)
    rows = _rows(conn, today, 3)
    # Dec 7 - Jan 6, Jan 7 - Feb 6, Feb 7 - Mar 6: no November row.
    assert [r.month for r in rows] == [date(2026, 12, 1), date(2027, 1, 1), date(2027, 2, 1)]
    # EXPENSES: Dec 15 + Jan 3 (50k) once in Dec; Jan 20 food in Jan; Feb 10 in Feb.
    assert [r.expense_base_minor for r in rows] == [70_000, 30_000, 40_000]
    # PLANNED BUDGET: food 300k; the Jan 20 food item commits 30k of the Jan period.
    assert [r.planned_budget_base_minor for r in rows] == [300_000, 270_000, 300_000]
    # Every item once: sum of row EXPENSES == sum of the planned occurrences.
    assert sum(r.expense_base_minor for r in rows) == 20_000 + 50_000 + 30_000 + 40_000


@pytest.mark.parametrize("promoted", [False, True])
def test_payday_balance_counts_each_item_once(
    conn: sqlite3.Connection, ids: dict[str, int], promoted: bool
) -> None:
    _salary_state(conn, ids, promoted=promoted, second_rule=True)
    _plans(conn, ids)
    rows = _rows(conn, D, 3)
    # Opening: 1,000,000 + Nov salary (+ Dec salary when promoted); a pending Dec salary
    # lands in the first row's income instead.
    opening = OPENING + SALARY + (SALARY if promoted else 0)
    assert [r.income_base_minor for r in rows] == [0 if promoted else SALARY, SALARY, SALARY]
    balance = opening
    for row, spent, budget in zip(
        rows, [70_000, 30_000, 40_000], [300_000, 270_000, 300_000], strict=True
    ):
        balance += row.income_base_minor - spent - budget
        assert row.net_base_minor == row.income_base_minor - spent - budget
        assert row.end_balance_base_minor == balance


def test_day_before_payday_is_still_the_old_period(
    conn: sqlite3.Connection, ids: dict[str, int]
) -> None:
    _salary_state(conn, ids, promoted=False, second_rule=True)
    _plans(conn, ids)
    rows = _rows(conn, date(2026, 12, 6), 3)
    assert [r.month for r in rows] == [date(2026, 11, 1), date(2026, 12, 1), date(2027, 1, 1)]
    # Nov 7 - Dec 6 holds none of the items (Dec 15 is in the Dec period).
    assert [r.expense_base_minor for r in rows] == [0, 70_000, 30_000]
    assert [r.planned_budget_base_minor for r in rows] == [300_000, 300_000, 270_000]


def test_no_anchor_rule_rows_are_calendar_months(
    conn: sqlite3.Connection, ids: dict[str, int]
) -> None:
    preferences_repo.delete(conn, USER_ID, PREF_INCOME_ANCHOR_CATEGORY_ID)
    _plans(conn, ids)
    rows = _rows(conn, D, 3)
    assert [r.month for r in rows] == [date(2026, 12, 1), date(2027, 1, 1), date(2027, 2, 1)]
    # Calendar: Dec 15 in Dec; Jan 3 + Jan 20 in Jan; Feb 10 in Feb.
    assert [r.expense_base_minor for r in rows] == [20_000, 80_000, 40_000]
    assert [r.planned_budget_base_minor for r in rows] == [300_000, 270_000, 300_000]


def test_day_before_payday_promoted_early_salary_is_the_new_period(
    conn: sqlite3.Connection, ids: dict[str, int]
) -> None:
    """Salary for D landed early on D-1 (promoted): the period starts D-1 (ADR-0176)."""
    rule_id = _rule(conn, ids, date(2026, 1, 7), JAN)
    _land(conn, ids, NOV, rule_id)
    _land(conn, ids, date(2026, 12, 6), rule_id)
    _plans(conn, ids)
    rows = _rows(conn, date(2026, 12, 6), 2)
    assert [r.month for r in rows] == [date(2026, 12, 1), date(2027, 1, 1)]
    assert [r.expense_base_minor for r in rows] == [70_000, 30_000]


RENT_BUDGET = 200_000
GROCERIES_BUDGET = 100_000


def _netted_setup(conn: sqlite3.Connection, ids: dict[str, int]) -> int:
    """Food = groceries (budget 100k), a new rent category (budget 200k); returns rent's id."""
    budgets.set_default(
        conn, USER_ID, NewBudgetDefault(category_id=ids["food"], amount=GROCERIES_BUDGET)
    )
    rent = categories.create(
        conn, USER_ID, NewCategory(name="Rent", direction=Direction.EXPENSE)
    ).id
    budgets.set_default(conn, USER_ID, NewBudgetDefault(category_id=rent, amount=RENT_BUDGET))
    return rent


def _rent_rule(conn: sqlite3.Connection, ids: dict[str, int], rent: int, amount: int) -> None:
    recurring.create_rule(
        conn,
        USER_ID,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=date(2026, 12, 15),
            category_id=rent,
            account_id=ids["checking"],
            default_amount=amount,
            default_description="rent",
        ),
    )


@pytest.mark.parametrize("anchored", [True, False])
def test_over_committed_category_nets_to_zero_on_every_row(
    conn: sqlite3.Connection, ids: dict[str, int], anchored: bool
) -> None:
    rent = _netted_setup(conn, ids)
    if anchored:
        _salary_state(conn, ids, promoted=False, second_rule=True)
    else:
        preferences_repo.delete(conn, USER_ID, PREF_INCOME_ANCHOR_CATEGORY_ID)
    _rent_rule(conn, ids, rent, 300_000)
    rows = _rows(conn, D, 3)
    # Each row: rent 200k budget - 300k committed (the 15th) = -100k, groceries +100k
    # unspent -> netted 0. The old per-category floor gave 100k on later rows.
    assert [r.planned_budget_base_minor for r in rows] == [0, 0, 0]
    assert [r.expense_base_minor for r in rows] == [300_000, 300_000, 300_000]


def test_overspent_category_reduces_the_netted_budget_on_every_row(
    conn: sqlite3.Connection, ids: dict[str, int]
) -> None:
    _netted_setup(conn, ids)
    _salary_state(conn, ids, promoted=False, second_rule=True)
    today = date(2026, 12, 10)
    transactions.create(
        conn,
        USER_ID,
        NewTransaction(
            operation_date=date(2026, 12, 8),
            category_id=ids["food"],
            account_id=ids["checking"],
            amount=150_000,
        ),
    )
    _plan(conn, ids, "food", date(2027, 1, 20), 150_000)
    rows = _rows(conn, today, 2)
    # Dec row: groceries 100k - 150k spent = -50k, rent 200k unspent -> 150k.
    # Jan row: groceries 100k - 150k committed (Jan 20) = -50k, rent 200k -> 150k.
    assert [r.planned_budget_base_minor for r in rows] == [150_000, 150_000]


def _bonus_split_rows(
    conn: sqlite3.Connection, ids: dict[str, int]
) -> list[forecast_svc.MonthlyPoint]:
    """A bonus planned on 20 Dec (anchor category) adds a boundary: Dec 7-19 and Dec 20-Jan 6
    both hold most of their days in December (T-MT21)."""
    _salary_state(conn, ids, promoted=False, second_rule=True)
    _plan(conn, ids, "salary", date(2026, 12, 20), 100_000)
    _plans(conn, ids)
    return _rows(conn, D, 4)


def test_periods_sharing_a_label_month_merge_into_one_row(
    conn: sqlite3.Connection, ids: dict[str, int]
) -> None:
    rows = _bonus_split_rows(conn, ids)
    # Dec 7-19, Dec 20-Jan 6 -> one December row; then January; then February.
    assert [r.month for r in rows] == [date(2026, 12, 1), date(2027, 1, 1), date(2027, 2, 1)]
    assert len({r.month for r in rows}) == len(rows)


def test_merged_row_sums_both_periods_and_chains_the_balance(
    conn: sqlite3.Connection, ids: dict[str, int]
) -> None:
    rows = _bonus_split_rows(conn, ids)
    dec = rows[0]
    # Salary 500k (Dec 7) + bonus 100k (Dec 20); expenses 20k + 50k.
    assert dec.income_base_minor == SALARY + 100_000
    assert dec.expense_base_minor == 70_000
    assert dec.net_base_minor == dec.income_base_minor - dec.expense_base_minor - (
        dec.planned_budget_base_minor
    )
    opening = OPENING + SALARY  # Nov salary landed
    assert dec.end_balance_base_minor == opening + dec.net_base_minor
    assert rows[1].end_balance_base_minor == dec.end_balance_base_minor + rows[1].net_base_minor
    assert rows[1].expense_base_minor == 30_000
    assert rows[2].expense_base_minor == 40_000
    # Totals over all rows equal the totals before merging: every item counted once.
    assert sum(r.income_base_minor for r in rows) == 3 * SALARY + 100_000
    assert sum(r.expense_base_minor for r in rows) == 20_000 + 50_000 + 30_000 + 40_000
