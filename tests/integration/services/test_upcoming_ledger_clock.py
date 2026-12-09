"""#507: the Upcoming list under the suite clock, unpinned, so the shifted-clock matrix covers it.

Every date derives from ``clock.today_local``: month end, leap day and the Warsaw-vs-UTC day
boundary move with ``BUDGET_TEST_NOW``. The pinned sibling file ``test_upcoming_ledger.py``
asserts the same rules on fixed dates.
"""

from __future__ import annotations

import calendar
import sqlite3
from datetime import date, timedelta

import pytest

from budget_planner import clock
from budget_planner.config import get_settings
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.periods import UpcomingRange
from budget_planner.domain.planned import NewPlannedTransaction
from budget_planner.domain.recurring import NewRecurringRule
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    planned as planned_repo,
    recurring as recurring_repo,
)
from budget_planner.services.upcoming_ledger import (
    StateCounts,
    UpcomingFilters,
    build_upcoming,
)
from tests.formula_fx_support import formula_fx_of

pytestmark = pytest.mark.integration

USER_ID = 1


def test_overdue_today_and_month_end_follow_the_clock(conn: sqlite3.Connection) -> None:
    today = clock.today_local(get_settings())
    yesterday = today - timedelta(days=1)
    first = today.replace(day=1)
    last = today.replace(day=calendar.monthrange(today.year, today.month)[1])
    window = UpcomingRange(kind="period", start=first, end=last + timedelta(days=1))
    assert window.end == (first + timedelta(days=32)).replace(day=1)

    main = accounts_repo.create(conn, USER_ID, NewAccount(name="Main", currency="PLN")).id
    bills = categories_repo.create(
        conn, USER_ID, NewCategory(name="Bills", direction=Direction.EXPENSE)
    ).id
    planned_repo.create(
        conn,
        USER_ID,
        NewPlannedTransaction(
            operation_date=yesterday,
            category_id=bills,
            account_id=main,
            dest_account_id=None,
            amount=900,
            description="Missed",
        ),
    )
    for start, amount, name in ((today, 5_000, "Due today"), (last, 7_000, "Month end")):
        recurring_repo.create_rule(
            conn,
            USER_ID,
            NewRecurringRule(
                cadence=Cadence.MONTHLY,
                start_date=start,
                category_id=bills,
                account_id=main,
                default_amount=amount,
                default_description=name,
            ),
        )

    view = build_upcoming(
        conn,
        USER_ID,
        fx=formula_fx_of(conn, USER_ID),
        range=window,
        filters=UpcomingFilters(),
        today=today,
    )

    assert [r.occurrence.description for r in view.overdue] == ["Missed"]
    assert view.overdue[0].occurrence.effective_date == yesterday
    expected_net: dict[date, int] = {today: -5_000}
    expected_net[last] = expected_net.get(last, 0) - 7_000
    assert {d.day: d.net_base for d in view.days} == expected_net
    assert [d.day for d in view.days] == sorted(expected_net)
    assert [d.is_today for d in view.days] == [d.day == today for d in view.days]
    assert view.hero.out_base == 900 + 5_000 + 7_000
    assert view.hero.counts == StateCounts(
        to_come=1 if last != today else 0,
        due_today=1 + (1 if last == today else 0),
        overdue=1,
    )
