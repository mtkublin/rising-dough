"""Bakery shelf service: one loaf per goal that has been reached (requirements G1.13).

A loaf stays when its goal is archived or drops below the target; a soft-deleted goal has
no loaf (the repository does not list it). ``now`` and the display timezone come in as
arguments (ADR-0140).
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from budget_planner.domain.shelf import loaf_shape
from budget_planner.repositories import goals as goals_repo

NEW_LOAF_WINDOW = timedelta(seconds=10)
"""A loaf reached this recently is still just out of the oven (``.is-new`` plays once)."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Loaf:
    """One loaf: the goal it belongs to, its drawing, colour preset and reached date."""

    goal_id: int
    name: str
    color: str
    shape: str
    reached_on: date
    is_new: bool


def shelf(conn: sqlite3.Connection, user_id: int, *, now: datetime, tz: str) -> tuple[Loaf, ...]:
    """The caller's loaves, newest reach first; archived goals count, deleted ones do not."""
    zone = ZoneInfo(tz)
    loaves: list[tuple[datetime, Loaf]] = []
    for goal in goals_repo.list_goals(conn, user_id, include_archived=True):
        at = goal.first_reached_at
        if at is None:
            continue
        loaf = Loaf(
            goal_id=goal.id,
            name=goal.name,
            color=goal.color or "",
            shape=loaf_shape(goal.id),
            reached_on=at.astimezone(zone).date(),
            is_new=now - at < NEW_LOAF_WINDOW,
        )
        loaves.append((at, loaf))
    loaves.sort(key=lambda pair: (pair[0], pair[1].goal_id), reverse=True)
    return tuple(loaf for _, loaf in loaves)
