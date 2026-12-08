"""Query parameters of Ledger > Upcoming: the range and the filters (T-LU14, F3.12a, F3.12f).

One parser for the export and the page. Range: ``all`` (any non-empty value) clears it,
``from`` + ``to`` give a custom range (``to`` is inclusive), ``periods`` is a count of pay
periods, ``step`` moves the range by that many steps; none of them is the current period.
Filters: ``type``, ``category_id``, ``account_id``, ``direction``, ``q``. A malformed
value raises ``ParamError`` (a visible 422).
"""

from __future__ import annotations

import datetime as dt
import sqlite3
from collections.abc import Mapping
from typing import Final, get_args

from budget_planner.domain.enums import Direction
from budget_planner.domain.periods import UpcomingRange, custom_range
from budget_planner.services import upcoming_range
from budget_planner.services.upcoming_ledger import UpcomingFilters, UpcomingType
from budget_planner.web.params import ParamError, query_choice, query_date, query_int

_TYPES: Final[tuple[UpcomingType, ...]] = get_args(UpcomingType)
_DIRECTIONS: Final = (Direction.INCOME.value, Direction.EXPENSE.value)
_MAX_PERIODS: Final = 24
_MAX_STEP: Final = 120
_ONE_DAY: Final = dt.timedelta(days=1)


def parse_upcoming_filters(params: Mapping[str, str]) -> UpcomingFilters:
    """The F3.12f filters from the query."""
    direction = query_choice("direction", params.get("direction"), _DIRECTIONS)
    return UpcomingFilters(
        type=query_choice("type", params.get("type"), _TYPES) or "all",
        category_id=query_int("category_id", params.get("category_id")),
        account_id=query_int("account_id", params.get("account_id")),
        direction=Direction(direction) if direction else None,
        search=(params.get("q") or "").strip(),
    )


def parse_upcoming_range(
    conn: sqlite3.Connection, user_id: int, params: Mapping[str, str], today: dt.date
) -> UpcomingRange:
    """The range the query asks for (see the module doc), else the current pay period."""
    if params.get("all"):
        return upcoming_range.cleared(today)
    start = query_date("from", params.get("from"))
    end = query_date("to", params.get("to"))
    if (start is None) != (end is None):
        raise ParamError({"from" if start is None else "to": "from and to go together"})
    count = query_int("periods", params.get("periods"), minimum=1, maximum=_MAX_PERIODS) or 1
    if start is not None and end is not None:
        if end < start:
            raise ParamError({"to": "to must not be before from"})
        shown = custom_range(start, end + _ONE_DAY)
    else:
        shown = upcoming_range.current(conn, user_id, today, count)
    steps = query_int("step", params.get("step"), minimum=-_MAX_STEP, maximum=_MAX_STEP) or 0
    return upcoming_range.stepped(conn, user_id, today, shown, steps) if steps else shown
