"""Isolation cases for income.anchor_boundaries and the upcoming_range service (T-LU10)."""

from __future__ import annotations

import datetime as dt
import sqlite3

from budget_planner.services import income, preferences, upcoming_range
from tests.unit.services._isolation_registry import covers
from tests.unit.services.conftest import INCOME_RULE_DUE, OTHER_ID, OWNER_ID, WORLD_TODAY, World

_NEXT_DUE = INCOME_RULE_DUE
_FOLLOWING = dt.date(2027, 1, 1)


@covers("income.anchor_boundaries")
def _case_anchor_boundaries(conn: sqlite3.Connection, world: World) -> None:
    owner = income.anchor_boundaries(conn, OWNER_ID, WORLD_TODAY)
    assert owner[:2] == (_NEXT_DUE, _FOLLOWING)
    preferences.set_income_anchor_category_id(conn, OTHER_ID, None)
    assert income.anchor_boundaries(conn, OTHER_ID, WORLD_TODAY) == ()
    assert income.anchor_boundaries(conn, OWNER_ID, WORLD_TODAY) == owner


@covers("upcoming_range.current")
def _case_current(conn: sqlite3.Connection, world: World) -> None:
    today = dt.date(2026, 12, 15)
    shown = upcoming_range.current(conn, OWNER_ID, today)
    assert (shown.start, shown.end) == (_NEXT_DUE, _FOLLOWING)
    preferences.set_income_anchor_category_id(conn, OTHER_ID, None)
    other = upcoming_range.current(conn, OTHER_ID, today)
    assert (other.start, other.end) == (dt.date(2026, 12, 1), _FOLLOWING)
    assert upcoming_range.current(conn, OWNER_ID, today) == shown


@covers("upcoming_range.stepped")
def _case_stepped(conn: sqlite3.Connection, world: World) -> None:
    today = dt.date(2026, 12, 15)
    shown = upcoming_range.current(conn, OWNER_ID, today)
    nxt = upcoming_range.stepped(conn, OWNER_ID, today, shown, 1)
    assert (nxt.start, nxt.end) == (_FOLLOWING, dt.date(2027, 2, 1))
    preferences.set_income_anchor_category_id(conn, OTHER_ID, None)
    other = upcoming_range.stepped(conn, OTHER_ID, today, shown, 1)
    assert (other.start, other.end) == (_FOLLOWING, dt.date(2027, 2, 1))


@covers("upcoming_range.holding")
def _case_holding(conn: sqlite3.Connection, world: World) -> None:
    today = dt.date(2026, 12, 15)
    mid_december = dt.date(2026, 12, 20)
    held = upcoming_range.holding(conn, OWNER_ID, today, mid_december)
    assert (held.start, held.end) == (_NEXT_DUE, _FOLLOWING)
    preferences.set_income_anchor_category_id(conn, OTHER_ID, None)
    other = upcoming_range.holding(conn, OTHER_ID, today, mid_december)
    assert (other.start, other.end) == (dt.date(2026, 12, 1), _FOLLOWING)
    assert upcoming_range.holding(conn, OWNER_ID, today, mid_december) == held


@covers("upcoming_range.following")
def _case_following(conn: sqlite3.Connection, world: World) -> None:
    today = dt.date(2026, 12, 15)
    day = dt.date(2026, 12, 20)
    shown = upcoming_range.stepped(
        conn, OWNER_ID, today, upcoming_range.current(conn, OWNER_ID, today), 1
    )
    held = upcoming_range.following(conn, OWNER_ID, today, shown, day)
    assert (held.start, held.end) == (_NEXT_DUE, _FOLLOWING)
    assert upcoming_range.following(conn, OWNER_ID, today, held, day) == held  # inside: kept
    preferences.set_income_anchor_category_id(conn, OTHER_ID, None)
    other = upcoming_range.following(conn, OTHER_ID, today, shown, day)
    assert (other.start, other.end) == (dt.date(2026, 12, 1), _FOLLOWING)


@covers("upcoming_range.steps_from_current")
def _case_steps_from_current(conn: sqlite3.Connection, world: World) -> None:
    today = dt.date(2026, 12, 15)
    target = upcoming_range.holding(conn, OWNER_ID, today, dt.date(2027, 1, 10))
    assert upcoming_range.steps_from_current(conn, OWNER_ID, today, target) == 1
    preferences.set_income_anchor_category_id(conn, OTHER_ID, None)
    assert upcoming_range.steps_from_current(conn, OTHER_ID, today, target) == 1
    assert upcoming_range.steps_from_current(conn, OWNER_ID, today, target) == 1
