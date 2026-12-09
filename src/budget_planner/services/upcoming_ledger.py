"""Ledger > Upcoming list service (T-LU12, F3.12a-g): the one call the router makes.

Builds from ``occurrences.list_occurrences`` (every planned row and rule occurrence with
its state) over an ``UpcomingRange``: an overdue group pinned first while the range
includes today, then day groups by date ascending. Within a day: income, transfers, then
outflows, largest base amount first. The day net excludes transfers and uses the Actual
view's sign rule (``ledger_totals.signed_effect``) in base currency (ADR-0006, ADR-0008).
Pure reads: ``today`` is an argument and nothing is written.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import logging
import sqlite3
from dataclasses import dataclass
from typing import Literal

from budget_planner.domain.enums import Direction
from budget_planner.domain.periods import UpcomingRange
from budget_planner.repositories import planned as planned_repo, recurring as recurring_repo
from budget_planner.services import occurrence_link, upcoming_range
from budget_planner.services.fx import FxUnavailableError, currency_by_account
from budget_planner.services.ledger_totals import signed_effect
from budget_planner.services.occurrences import Occurrence, list_occurrences
from budget_planner.services.recurring_formula import FormulaFx

logger = logging.getLogger(__name__)

UpcomingType = Literal["all", "planned", "recurring", "recurring_overridden"]


@dataclass(frozen=True, slots=True, kw_only=True)
class UpcomingFilters:
    """F3.12f filters; ``None`` / empty means no restriction. ``search`` matches the description."""

    type: UpcomingType = "all"
    category_id: int | None = None
    account_id: int | None = None  # matches the source or the destination account
    direction: Direction | None = None
    search: str = ""


@dataclass(frozen=True, slots=True, kw_only=True)
class UpcomingRow:
    """One occurrence with its base-currency amount (``None`` when the FX rate is missing)."""

    occurrence: Occurrence
    base_amount: int | None
    planned_amount: int | None = (
        None  # the plan's amount when a linked payment's amount replaces it
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class UpcomingDay:
    """One day group; ``net_base`` excludes transfers (``None`` when a rate is missing)."""

    day: dt.date
    rows: tuple[UpcomingRow, ...]
    net_base: int | None
    is_today: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class StateCounts:
    """Number of listed rows per occurrence state."""

    to_come: int = 0
    due_today: int = 0
    overdue: int = 0
    promoted: int = 0
    skipped: int = 0


@dataclass(frozen=True, slots=True, kw_only=True)
class UpcomingHero:
    """Range totals in base currency, transfers and skipped rows excluded (F3.12g).

    ``in_base``/``out_base`` are magnitudes, ``net_base = in_base - out_base``.
    ``still_to_come_base`` is the signed net of rows in state ``to_come`` + ``due_today``.
    ``fx_incomplete`` is set when a row had no rate and was left out of the totals.
    """

    net_base: int
    in_base: int
    out_base: int
    still_to_come_base: int
    counts: StateCounts
    fx_incomplete: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class UpcomingView:
    """Everything the Upcoming list renders for one range and filter set."""

    range: UpcomingRange
    overdue: tuple[UpcomingRow, ...]
    days: tuple[UpcomingDay, ...]
    hero: UpcomingHero
    next_match_date: dt.date | None


def _type_matches(o: Occurrence, kind: UpcomingType) -> bool:
    if kind == "all":
        return True
    if kind == "planned":
        return o.source == "planned"
    return o.source == "recurring" and (kind == "recurring" or o.is_overridden)


def _matches(o: Occurrence, f: UpcomingFilters) -> bool:
    needle = f.search.strip().casefold()
    return (
        _type_matches(o, f.type)
        and (f.category_id is None or o.category_id == f.category_id)
        and (f.account_id is None or f.account_id in (o.account_id, o.dest_account_id))
        and (f.direction is None or o.direction is f.direction)
        and (not needle or needle in o.description.casefold())
    )


def _base(o: Occurrence, fx: FormulaFx) -> int | None:
    try:
        return fx.converter.to_base(
            o.amount, fx.currency_by_account[o.account_id], o.effective_date
        )
    except FxUnavailableError:
        logger.warning("no FX rate for %s on %s", o.account_id, o.effective_date)
        return None


def _signed_base(row: UpcomingRow) -> int | None:
    o = row.occurrence
    if o.is_transfer:
        return 0
    return None if row.base_amount is None else signed_effect(row.base_amount, o.direction)


def _group_rank(o: Occurrence) -> int:
    if o.is_transfer:
        return 1
    return 0 if o.direction is Direction.INCOME else 2


def _order(row: UpcomingRow) -> tuple[int, int, int, int]:
    o = row.occurrence
    size = row.base_amount if row.base_amount is not None else o.amount
    return (_group_rank(o), -size, o.rule_id or 0, o.planned_id or 0)


def _day_net(rows: list[UpcomingRow]) -> int | None:
    nets = [_signed_base(r) for r in rows]
    return None if None in nets else sum(n for n in nets if n is not None)


def _on_live_accounts(o: Occurrence, live: set[int]) -> bool:
    """Source and destination accounts are not soft-deleted (ADR-0136)."""
    return o.account_id in live and (o.dest_account_id is None or o.dest_account_id in live)


def _hero(rows: list[UpcomingRow]) -> UpcomingHero:
    in_base = out_base = still = 0
    incomplete = False
    for r in rows:
        state = r.occurrence.state
        if state == "skipped":
            continue
        signed = _signed_base(r)
        if signed is None:
            incomplete = True
            continue
        if signed > 0:
            in_base += signed
        else:
            out_base -= signed
        if state in ("to_come", "due_today"):
            still += signed
    states = [r.occurrence.state for r in rows]
    counts = StateCounts(
        to_come=states.count("to_come"),
        due_today=states.count("due_today"),
        overdue=states.count("overdue"),
        promoted=states.count("promoted"),
        skipped=states.count("skipped"),
    )
    return UpcomingHero(
        net_base=in_base - out_base,
        in_base=in_base,
        out_base=out_base,
        still_to_come_base=still,
        counts=counts,
        fx_incomplete=incomplete,
    )


def _next_match(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    fx: FormulaFx,
    after: dt.date,
    filters: UpcomingFilters,
    today: dt.date,
) -> dt.date | None:
    """First matching date from ``after`` (a range end) up to the forecast horizon."""
    horizon_end = upcoming_range.cleared(today).end
    if after >= horizon_end:
        return None
    found = [
        o.effective_date
        for o in list_occurrences(conn, user_id, fx=fx, start=after, end=horizon_end, today=today)
        if _matches(o, filters)
    ]
    return min(found, default=None)


def _day_groups(rows: list[UpcomingRow], today: dt.date) -> tuple[UpcomingDay, ...]:
    by_day: dict[dt.date, list[UpcomingRow]] = {}
    for r in rows:
        by_day.setdefault(r.occurrence.effective_date, []).append(r)
    return tuple(
        UpcomingDay(
            day=day,
            rows=tuple(sorted(items, key=_order)),
            net_base=_day_net(items),
            is_today=day == today,
        )
        for day, items in sorted(by_day.items())
    )


def _earliest_unresolved(conn: sqlite3.Connection, user_id: int, today: dt.date) -> dt.date:
    """Earliest date an overdue item can have: the oldest live planned row or rule ``next_due``.

    Rule occurrences before ``next_due`` are legacy-resolved (the old model advanced it
    past them), as ``recurring_skip.recompute_next_due`` floors it.
    """
    planned = [
        p.operation_date for p in planned_repo.list_in_window(conn, user_id, dt.date.min, today)
    ]
    rules = [r.next_due for r in recurring_repo.list_rules(conn, user_id)]
    return min([*planned, *rules, today])


def _latest_planned(conn: sqlite3.Connection, user_id: int, after: dt.date) -> dt.date:
    """End (exclusive) of a window holding every live planned row dated from ``after``."""
    rows = planned_repo.list_in_window(conn, user_id, after, dt.date.max)
    return max((p.operation_date for p in rows), default=after) + dt.timedelta(days=1)


def _legacy_resolved(o: Occurrence, floors: dict[int, dt.date]) -> bool:
    """An overdue rule occurrence dated before its rule's ``next_due`` is not owed."""
    return (
        o.source == "recurring"
        and o.state == "overdue"
        and o.rule_id in floors
        and o.occurrence_date < floors[o.rule_id]
    )


def _in_view(o: Occurrence, floors: dict[int, dt.date], start: dt.date, *, pinned: bool) -> bool:
    """In the range, or an owed overdue item pinned above it."""
    if _legacy_resolved(o, floors):
        return False
    return o.effective_date >= start or (pinned and o.state == "overdue")


def _rows(
    conn: sqlite3.Connection, user_id: int, found: list[Occurrence], fx: FormulaFx
) -> list[UpcomingRow]:
    """Rows for ``found``; a row paid by a link carries the payment's amount (F3.12k, D7).

    The totals then count what was paid, as the linked transaction stands for the occurrence;
    ``planned_amount`` keeps the plan's figure for the row's sub line.
    """
    ids = [o.txn_id for o in found if o.txn_id is not None]
    paid = occurrence_link.linked_transactions(conn, user_id, ids) if ids else {}
    rows: list[UpcomingRow] = []
    for o in found:
        txn = paid.get(o.txn_id) if o.txn_id is not None else None
        shown = o if txn is None else dataclasses.replace(o, amount=txn.amount)
        rows.append(
            UpcomingRow(
                occurrence=shown,
                base_amount=_base(shown, fx),
                planned_amount=None if txn is None else o.amount,
            )
        )
    return rows


def _collect_rows(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    fx: FormulaFx,
    range: UpcomingRange,
    filters: UpcomingFilters,
    today: dt.date,
) -> list[UpcomingRow]:
    """Matching rows in the range, plus every overdue one while the range includes today.

    Overdue items stay owed until promoted, skipped or linked (F3.6, F4.6e (6)), so the
    window reaches back to the oldest unresolved date. A cleared range also lists planned
    rows dated past the horizon (F3.12a); recurring stays bounded by it.
    """
    pinned = range.start <= today < range.end
    start = min(range.start, _earliest_unresolved(conn, user_id, today)) if pinned else range.start
    floors = {r.id: r.next_due for r in recurring_repo.list_rules(conn, user_id)}
    found = list_occurrences(conn, user_id, fx=fx, start=start, end=range.end, today=today)
    rows = _rows(
        conn,
        user_id,
        [
            o
            for o in found
            if _matches(o, filters) and _in_view(o, floors, range.start, pinned=pinned)
        ],
        fx,
    )
    if range.kind == "all":
        far_end = _latest_planned(conn, user_id, range.end)
        far = list_occurrences(conn, user_id, fx=fx, start=range.end, end=far_end, today=today)
        rows += _rows(
            conn, user_id, [o for o in far if o.source == "planned" and _matches(o, filters)], fx
        )
    return rows


def build_upcoming(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    fx: FormulaFx,
    range: UpcomingRange,
    filters: UpcomingFilters,
    today: dt.date,
) -> UpcomingView:
    """Return the Upcoming view data for ``range`` and ``filters`` (F3.12a-g).

    The overdue group (state ``overdue``, F3.12c) is listed first only while the range
    includes today, and then also holds overdue items dated before the range start (a
    cleared range starts today). Other rows are grouped by effective date inside the
    range. "Still to come" is ``to_come`` + ``due_today``. With a search and no match in
    the range, ``next_match_date`` is the first matching date from the range end to the
    forecast horizon (``upcoming_range.cleared``), else ``None``.
    """
    pinned = range.start <= today < range.end
    rows = _collect_rows(conn, user_id, fx=fx, range=range, filters=filters, today=today)
    pinned_rows = [r for r in rows if pinned and r.occurrence.state == "overdue"]
    overdue = tuple(sorted(pinned_rows, key=lambda r: (r.occurrence.effective_date, *_order(r))))
    days = _day_groups([r for r in rows if r not in pinned_rows], today)
    next_match = None
    if filters.search.strip() and not rows:
        next_match = _next_match(
            conn, user_id, fx=fx, after=range.end, filters=filters, today=today
        )
    # ADR-0136: the list keeps rows on a soft-deleted account (as the retired strip did);
    # the hero totals and counts leave them out.
    live = set(currency_by_account(conn, user_id))
    hero = _hero([r for r in rows if _on_live_accounts(r.occurrence, live)])
    return UpcomingView(
        range=range, overdue=overdue, days=days, hero=hero, next_match_date=next_match
    )


__all__ = [
    "StateCounts",
    "UpcomingDay",
    "UpcomingFilters",
    "UpcomingHero",
    "UpcomingRow",
    "UpcomingType",
    "UpcomingView",
    "build_upcoming",
]
