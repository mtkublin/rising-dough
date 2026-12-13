"""First period within budget runs on closed fiscal (pay) periods (T-GS14, S1.4, ADR-0176)."""

from __future__ import annotations

import sqlite3
from datetime import UTC, date, datetime, timedelta

from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.budgets import NewBudgetDefault
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.domain.starter_types import Milestone
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    budgets as budgets_repo,
    categories as categories_repo,
    starter as starter_repo,
    transactions as transactions_repo,
)
from budget_planner.services import (
    pay_periods,
    preferences as preferences_svc,
    starter as starter_svc,
)
from tests.unit.services.conftest import OTHER_ID, OWNER_ID, World

_CFG = {"base_currency": "PLN", "display_timezone": "Europe/Warsaw"}
_MILESTONE = Milestone.FIRST_PERIOD_WITHIN_BUDGET
_PAYDAYS = (date(2026, 8, 25), date(2026, 9, 25), date(2026, 10, 25))


def _now(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, 9, 0, tzinfo=UTC)


def _seed(conn: sqlite3.Connection, user_id: int, *, first: int, second: int) -> None:
    """Payday on the 25th; budget 100 000; ``first`` spent on Sep 20, ``second`` on Sep 28.

    Fiscal period Aug 25 - Sep 24 (labelled September) holds only ``first``; calendar September
    would hold both. Check-ins cover every day of Aug 25 - Sep 24.
    """
    account = accounts_repo.create(conn, user_id, NewAccount(name="main", currency="PLN"))
    salary = categories_repo.create(
        conn, user_id, NewCategory(name="Salary", direction=Direction.INCOME)
    )
    food = categories_repo.create(
        conn, user_id, NewCategory(name="Food", direction=Direction.EXPENSE)
    )
    preferences_svc.set_income_anchor_category_id(conn, user_id, salary.id)
    budgets_repo.set_default(conn, user_id, NewBudgetDefault(category_id=food.id, amount=100_000))
    for payday in _PAYDAYS:
        transactions_repo.create(
            conn,
            user_id,
            NewTransaction(
                operation_date=payday,
                category_id=salary.id,
                account_id=account.id,
                amount=500_000,
            ),
        )
    for day, amount in ((date(2026, 9, 20), first), (date(2026, 9, 28), second)):
        if amount == 0:
            continue
        transactions_repo.create(
            conn,
            user_id,
            NewTransaction(
                operation_date=day, category_id=food.id, account_id=account.id, amount=amount
            ),
        )
    for offset in range(31):
        starter_repo.insert_checkin(conn, user_id, date(2026, 8, 25) + timedelta(days=offset))
    conn.execute(
        "UPDATE budget_defaults SET created_at = '2026-08-25T08:00:00.000Z' WHERE user_id = ?",
        (user_id,),
    )


def _unlocked(conn: sqlite3.Connection, user_id: int) -> datetime | None:
    rows = {m.milestone: m.unlocked_at for m in starter_repo.list_milestones(conn, user_id)}
    return rows.get(_MILESTONE)


def test_closed_pay_periods_exclude_the_open_period(conn: sqlite3.Connection) -> None:
    _seed(conn, OWNER_ID, first=1, second=1)
    closed = pay_periods.closed_pay_periods(
        conn, OWNER_ID, date(2026, 10, 30), date(2026, 8, 25), limit=36
    )
    assert [(w.start, w.end) for w in closed] == [
        (date(2026, 8, 25), date(2026, 9, 25)),
        (date(2026, 9, 25), date(2026, 10, 25)),
    ]


def test_fiscal_period_within_budget_where_calendar_month_is_over(
    conn: sqlite3.Connection,
) -> None:
    # 90 000 in Aug 25 - Sep 24, 90 000 in Sep 25 - Oct 24: calendar September holds 180 000.
    _seed(conn, OWNER_ID, first=90_000, second=90_000)
    starter_svc.sync_milestones(conn, OWNER_ID, _now(date(2026, 12, 12)), **_CFG)
    assert _unlocked(conn, OWNER_ID) == datetime(2026, 9, 24, tzinfo=UTC)


def test_fiscal_period_over_budget_where_calendar_month_is_under(
    conn: sqlite3.Connection,
) -> None:
    # 120 000 on Sep 20 breaks the Aug 25 - Sep 24 period; later periods lack check-ins.
    _seed(conn, OWNER_ID, first=120_000, second=0)
    starter_svc.sync_milestones(conn, OWNER_ID, _now(date(2026, 12, 12)), **_CFG)
    assert _unlocked(conn, OWNER_ID) is None


def test_open_period_is_not_counted_until_its_last_day_is_past(conn: sqlite3.Connection) -> None:
    _seed(conn, OWNER_ID, first=90_000, second=0)
    starter_svc.sync_milestones(conn, OWNER_ID, _now(date(2026, 9, 24)), **_CFG)
    assert _unlocked(conn, OWNER_ID) is None  # last day of the period is today: still open
    starter_svc.sync_milestones(conn, OWNER_ID, _now(date(2026, 9, 25)), **_CFG)
    assert _unlocked(conn, OWNER_ID) == _now(date(2026, 9, 25))  # closed, not a retro launch


def test_second_users_periods_never_count(
    conn: sqlite3.Connection, world_with_two_users: World
) -> None:
    _seed(conn, OWNER_ID, first=120_000, second=0)
    _seed(conn, OTHER_ID, first=50_000, second=0)
    starter_svc.sync_milestones(conn, OWNER_ID, _now(date(2026, 12, 12)), **_CFG)
    starter_svc.sync_milestones(conn, OTHER_ID, _now(date(2026, 12, 12)), **_CFG)
    assert _unlocked(conn, OWNER_ID) is None
    assert _unlocked(conn, OTHER_ID) == datetime(2026, 9, 24, tzinfo=UTC)
