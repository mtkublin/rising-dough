"""Upcoming range service: anchor-driven current period, stepping, cleared range (F3.12a)."""

from __future__ import annotations

import datetime as dt
import sqlite3

from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.domain.planned import NewPlannedTransaction
from budget_planner.repositories import accounts, categories, planned
from budget_planner.services import preferences as preferences_svc, upcoming_range as svc

USER_ID = 1
D = dt.date


def _salary(conn: sqlite3.Connection, dates: list[dt.date], *, anchor: bool) -> None:
    account = accounts.create(conn, USER_ID, NewAccount(name="Main", currency="PLN")).id
    cat = categories.create(
        conn, USER_ID, NewCategory(name="Salary", direction=Direction.INCOME)
    ).id
    for day in dates:
        planned.create(
            conn,
            USER_ID,
            NewPlannedTransaction(
                operation_date=day, category_id=cat, account_id=account, amount=500_000
            ),
        )
    if anchor:
        preferences_svc.set_income_anchor_category_id(conn, USER_ID, cat)


def test_current_period_from_income_anchor(conn: sqlite3.Connection) -> None:
    _salary(conn, [D(2026, 10, 7), D(2026, 11, 7), D(2026, 12, 7)], anchor=True)
    rng = svc.current(conn, USER_ID, D(2026, 10, 20))
    assert (rng.kind, rng.start, rng.end) == ("period", D(2026, 10, 7), D(2026, 11, 7))
    assert rng.label == "oct \u00b7 07 oct \u2013 06 nov"
    nxt = svc.stepped(conn, USER_ID, D(2026, 10, 20), rng, 1)
    assert (nxt.start, nxt.end) == (D(2026, 11, 7), D(2026, 12, 7))


def test_no_anchor_is_calendar_month(conn: sqlite3.Connection) -> None:
    _salary(conn, [D(2026, 10, 7)], anchor=False)
    rng = svc.current(conn, USER_ID, D(2026, 10, 20))
    assert (rng.start, rng.end) == (D(2026, 10, 1), D(2026, 11, 1))


def test_three_periods_from_anchor(conn: sqlite3.Connection) -> None:
    _salary(
        conn,
        [D(2026, 10, 7), D(2026, 11, 7), D(2026, 12, 7), D(2027, 1, 7)],
        anchor=True,
    )
    rng = svc.current(conn, USER_ID, D(2026, 10, 20), count=3)
    assert (rng.kind, rng.start, rng.end) == ("periods", D(2026, 10, 7), D(2027, 1, 7))


def test_cleared_range_is_today_to_forecast_horizon() -> None:
    assert svc.forecast_horizon_months() == 12
    rng = svc.cleared(D(2026, 12, 8))
    assert (rng.kind, rng.start, rng.end) == ("all", D(2026, 12, 8), D(2027, 12, 8))
