"""One dated-occurrence expander over any ``[start, end)`` window (T-LU08, F3.12c, F4.6e (7)).

Lists every planned row and every rule occurrence in the window, each with its
state (``to_come | due_today | overdue | promoted | skipped``), whole: past, current and
future. A promoted or linked row shows at its transaction's date (``effective_date``, #549)
while ``occurrence_date`` keeps the schedule or planned date. Unlike ``pending_occurrences``
it does not start rules at ``next_due``. Ended rules list as normal, paused ones (inactive,
not ended) only promoted and skipped. Pure reads:
``today`` is an argument, the window is half-open, and money stays in minor units.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import sqlite3
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Literal

from budget_planner.domain.enums import Direction, OverrideState
from budget_planner.domain.planned import PlannedFilter, PlannedTransaction
from budget_planner.domain.recurring import (
    Occurrence as RuleOccurrence,
    RecurringOverride,
    RecurringRule,
)
from budget_planner.domain.recurring_schedule import cycle_slot, generate_occurrences
from budget_planner.repositories import (
    categories as categories_repo,
    planned as planned_repo,
    recurring as recurring_repo,
    transactions as transactions_repo,
)
from budget_planner.repositories.transactions import PromotedOccurrence
from budget_planner.services.recurring_formula import DatesOnly, FormulaFx, rt_expand
from budget_planner.services.recurring_overrides import apply_overrides

OccurrenceState = Literal["to_come", "due_today", "overdue", "promoted", "skipped"]
OccurrenceSource = Literal["planned", "recurring"]


@dataclass(frozen=True, slots=True, kw_only=True)
class Occurrence:
    """One dated item of the plan with its state; ``txn_id`` is set when promoted."""

    source: OccurrenceSource
    rule_id: int | None
    planned_id: int | None
    occurrence_date: dt.date
    effective_date: dt.date
    amount: int
    direction: Direction
    account_id: int
    dest_account_id: int | None
    category_id: int
    description: str
    is_formula: bool
    is_overridden: bool
    is_transfer: bool
    state: OccurrenceState
    txn_id: int | None


def linked_occurrence_keys(
    conn: sqlite3.Connection, user_id: int
) -> frozenset[tuple[int, dt.date]]:
    """Return ``(rule_id, occurrence_date)`` for every unpromoted linked planned row.

    Window-independent (ADR-0087 amendment): a linked row represents its
    occurrence wherever it was re-dated, so consumers skip matching virtual
    occurrences. Unlinked rows never suppress anything.
    """
    rows = planned_repo.list_filtered(conn, user_id, PlannedFilter(promoted=False))
    return frozenset(
        (row.recurring_rule_id, row.occurrence_date)
        for row in rows
        if row.recurring_rule_id is not None and row.occurrence_date is not None
    )


def _day_state(day: dt.date, today: dt.date) -> OccurrenceState:
    if day < today:
        return "overdue"
    return "due_today" if day == today else "to_come"


def _planned_occurrences(
    planned_rows: Iterable[PlannedTransaction],
    *,
    today: dt.date,
    kinds: dict[int, Direction],
    promoted_keys: set[tuple[int, dt.date]],
    window: tuple[dt.date, dt.date],
    txn_dates: dict[int, dt.date],
) -> list[Occurrence]:
    """Planned rows at their planned date, a promoted one at its transaction's date
    (``occurrence_date`` keeps the planned date); the window applies to the shown date."""
    rows: list[Occurrence] = []
    for p in planned_rows:
        linked = p.recurring_rule_id is not None and p.occurrence_date is not None
        if linked and (p.recurring_rule_id, p.occurrence_date) in promoted_keys:
            continue  # the promoted rule occurrence already represents this row
        txn_id = p.promoted_to_txn_id
        shown_on = (
            txn_dates.get(txn_id, p.operation_date) if txn_id is not None else p.operation_date
        )
        if not window[0] <= shown_on < window[1]:
            continue
        rows.append(
            Occurrence(
                source="planned",
                rule_id=p.recurring_rule_id,
                planned_id=p.id,
                occurrence_date=p.operation_date,
                effective_date=shown_on,
                amount=p.amount,
                direction=kinds[p.category_id],
                account_id=p.account_id,
                dest_account_id=p.dest_account_id,
                category_id=p.category_id,
                description=p.description,
                is_formula=False,
                is_overridden=False,
                is_transfer=p.dest_account_id is not None,
                state="promoted" if txn_id is not None else _day_state(p.operation_date, today),
                txn_id=txn_id,
            )
        )
    return rows


def _rule_occurrence_row(
    rule: RecurringRule,
    shown: RuleOccurrence,
    kind: Direction,
    state: OccurrenceState,
    txn_id: int | None,
) -> Occurrence:
    return Occurrence(
        source="recurring",
        rule_id=rule.id,
        planned_id=None,
        occurrence_date=shown.occurrence_date,
        effective_date=shown.effective_date,
        amount=shown.amount,
        direction=kind,
        account_id=shown.account_id,
        dest_account_id=shown.dest_account_id,
        category_id=rule.category_id,
        description=shown.description,
        is_formula=rule.amount_formula is not None,
        is_overridden=shown.is_overridden,
        is_transfer=shown.dest_account_id is not None,
        state=state,
        txn_id=txn_id,
    )


def _rule_state(
    day: dt.date, today: dt.date, txn_id: int | None, skipped: set[dt.date]
) -> OccurrenceState:
    if txn_id is not None:
        return "promoted"
    return "skipped" if day in skipped else _day_state(day, today)


def _is_paused(rule: RecurringRule, today: dt.date) -> bool:
    """Inactive and not past its end date (an ended rule lists as normal)."""
    return not rule.active and (rule.end_date is None or rule.end_date >= today)


def _is_hidden(state: OccurrenceState, *, linked: bool, paused: bool) -> bool:
    """An unpromoted linked planned row stands for the occurrence; a paused rule keeps
    only its promoted and skipped ones."""
    if state == "promoted":
        return False
    return linked or (paused and state != "skipped")


def _rule_rows(
    conn: sqlite3.Connection,
    user_id: int,
    rule: RecurringRule,
    overrides: list[RecurringOverride],
    *,
    fx: FormulaFx | DatesOnly,
    window: tuple[dt.date, dt.date],
    today: dt.date,
    kind: Direction,
    promoted: dict[int, tuple[int, dt.date, bool]],
    linked: frozenset[tuple[int, dt.date]],
) -> list[Occurrence]:
    start, end = window
    base = rt_expand(
        conn,
        user_id,
        rule=dataclasses.replace(rule, active=True),  # the schedule of an ended or paused rule
        overrides=(),
        range_start=start,
        range_end=end - dt.timedelta(days=1),
        fx=fx,
    )
    skipped = {o.occurrence_date for o in overrides if o.state is OverrideState.SKIPPED}
    kept = [o for o in overrides if o.state is not OverrideState.SKIPPED]
    applied = {o.occurrence_date: o for o in apply_overrides(base, kept)}
    paused = _is_paused(rule, today)
    rows: list[Occurrence] = []
    for occ in base:
        key = (rule.id, occ.occurrence_date)
        if cycle_slot(rule, occ.occurrence_date) in promoted:
            continue  # a promoted slot shows once, at its transaction's date
        state = _rule_state(occ.occurrence_date, today, None, skipped)
        if _is_hidden(state, linked=key in linked, paused=paused):
            continue
        shown = applied.get(occ.occurrence_date, occ)
        rows.append(_rule_occurrence_row(rule, shown, kind, state, None))
    rows += _stale_slot_rows(
        conn, user_id, rule, promoted, base=base, applied=applied, window=window, kind=kind, fx=fx
    )
    return rows


def _stale_slot_rows(
    conn: sqlite3.Connection,
    user_id: int,
    rule: RecurringRule,
    promoted: dict[int, tuple[int, dt.date, bool]],
    *,
    base: Sequence[RuleOccurrence],
    applied: dict[dt.date, RuleOccurrence],
    window: tuple[dt.date, dt.date],
    kind: Direction,
    fx: FormulaFx | DatesOnly,
) -> list[Occurrence]:
    """One promoted row per promoted slot, dated at its transaction and in its window.

    ``occurrence_date`` keeps the schedule date (keys and ids stay stable); a stale-stamped
    slot (its day was edited) has no schedule date, so it carries the transaction's date."""
    rows: list[Occurrence] = []
    for slot, (txn_id, txn_date, stale) in promoted.items():
        if not window[0] <= txn_date < window[1]:
            continue
        slot_occ = _slot_occurrence(conn, user_id, rule, slot, base, txn_date=txn_date, fx=fx)
        if slot_occ is not None:
            shown = applied.get(slot_occ.occurrence_date, slot_occ)
            row = _rule_occurrence_row(rule, shown, kind, "promoted", txn_id)
            rows.append(
                dataclasses.replace(
                    row,
                    occurrence_date=txn_date if stale else shown.occurrence_date,
                    effective_date=txn_date,
                )
            )
    return rows


def _slot_occurrence(
    conn: sqlite3.Connection,
    user_id: int,
    rule: RecurringRule,
    slot: int,
    base: Sequence[RuleOccurrence],
    *,
    txn_date: dt.date,
    fx: FormulaFx | DatesOnly,
) -> RuleOccurrence | None:
    """The schedule occurrence of ``slot``: from the window's expansion, else one slot around
    the transaction's date (a slot is at most a year long)."""
    reach = dt.timedelta(days=366)
    found = [o for o in base if cycle_slot(rule, o.occurrence_date) == slot]
    if not found:
        found = [
            o
            for o in rt_expand(
                conn,
                user_id,
                rule=dataclasses.replace(rule, active=True),
                overrides=(),
                range_start=txn_date - reach,
                range_end=txn_date + reach,
                fx=fx,
            )
            if cycle_slot(rule, o.occurrence_date) == slot
        ]
    return found[0] if found else None


def _overrides_by_rule(
    conn: sqlite3.Connection, user_id: int, start: dt.date, end: dt.date
) -> dict[int, list[RecurringOverride]]:
    by_rule: dict[int, list[RecurringOverride]] = {}
    for o in recurring_repo.list_overrides_in_window(conn, user_id, start, end):
        by_rule.setdefault(o.rule_id, []).append(o)
    return by_rule


def _sort_key(r: Occurrence) -> tuple[dt.date, dt.date, str, int, int]:
    return (r.effective_date, r.occurrence_date, r.source, r.rule_id or 0, r.planned_id or 0)


def list_occurrences(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    fx: FormulaFx | DatesOnly,
    start: dt.date,
    end: dt.date,
    today: dt.date,
) -> tuple[Occurrence, ...]:
    """Every planned row and active-rule occurrence dated in ``[start, end)`` with its state.

    A rule occurrence is promoted when a transaction carries its promotion stamp (also a
    future manual link) and skipped when a kept skipped override exists; formula amounts
    use the occurrence's own month (``rt_expand``). A linked planned row stands for its
    occurrence (as ``linked_occurrence_keys``), so the virtual occurrence is dropped.
    Sorted by effective date. ``DATES_ONLY`` for callers that need no formula amounts.
    """
    window = (start, end)
    pad = dt.timedelta(days=366)  # a stamp sits at most one cycle slot from its occurrence
    promoted = transactions_repo.list_promoted_occurrences(
        conn, user_id, start - pad, end + pad, dated=window
    )
    planned_rows = {
        p.id: p
        for p in (
            *planned_repo.list_in_window(conn, user_id, start, end),
            *planned_repo.list_promoted_dated_in_window(conn, user_id, start, end),
        )
    }
    return _assemble(
        conn,
        user_id,
        fx=fx,
        window=window,
        today=today,
        rules=recurring_repo.list_rules(conn, user_id),
        planned_rows=sorted(planned_rows.values(), key=lambda p: p.id),
        promoted=promoted,
    )


def expand_unpromoted(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    fx: FormulaFx | DatesOnly,
    start: dt.date,
    end: dt.date,
    today: dt.date,
    rules: Sequence[RecurringRule],
    planned_rows: Iterable[PlannedTransaction],
) -> tuple[Occurrence, ...]:
    """``list_occurrences`` over rules and planned rows the caller already loaded.

    For callers that want pending items only (``pending_occurrences``): no promoted read, so
    a promoted occurrence still lists as pending; ``planned_rows`` outside the window drop.
    Saves the rules, planned and promoted queries (query budgets, T-LU13).
    """
    in_window = [p for p in planned_rows if start <= p.operation_date < end]
    return _assemble(
        conn,
        user_id,
        fx=fx,
        window=(start, end),
        today=today,
        rules=rules,
        planned_rows=in_window,
        promoted=[],
    )


def _promoted_slots(
    rules: Sequence[RecurringRule],
    promoted: Sequence[PromotedOccurrence],
    dates: dict[int, dt.date],
) -> dict[int, dict[int, tuple[int, dt.date, bool]]]:
    """``{rule_id: {cycle slot: (txn_id, txn date, stale)}}``: a promotion belongs to its slot,
    not its day (F3.2). ``stale``: its stamp is no longer a date of the schedule (the day was
    edited), so the slot shows at the transaction's own date instead of a schedule date."""
    by_id = {r.id: r for r in rules}
    out: dict[int, dict[int, tuple[int, dt.date, bool]]] = {}
    for p in promoted:
        rule = by_id.get(p.rule_id)
        if rule is not None and p.txn_id in dates:
            slot = cycle_slot(rule, p.occurrence_date)
            on_schedule = dataclasses.replace(rule, active=True)  # a paused rule keeps its schedule
            stale = not generate_occurrences(on_schedule, p.occurrence_date, p.occurrence_date)
            out.setdefault(rule.id, {}).setdefault(slot, (p.txn_id, dates[p.txn_id], stale))
    return out


def _txn_dates(
    conn: sqlite3.Connection,
    user_id: int,
    promoted: Sequence[PromotedOccurrence],
    planned_rows: Sequence[PlannedTransaction],
) -> dict[int, dt.date]:
    """Operation dates of every transaction a rule promotion or a planned row points at."""
    ids = [p.txn_id for p in promoted]
    ids += [p.promoted_to_txn_id for p in planned_rows if p.promoted_to_txn_id is not None]
    return transactions_repo.operation_dates(conn, user_id, ids)


def _assemble(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    fx: FormulaFx | DatesOnly,
    window: tuple[dt.date, dt.date],
    today: dt.date,
    rules: Iterable[RecurringRule],
    planned_rows: Iterable[PlannedTransaction],
    promoted: Sequence[PromotedOccurrence],
) -> tuple[Occurrence, ...]:
    rules = list(rules)
    planned_rows = list(planned_rows)
    dates = _txn_dates(conn, user_id, promoted, planned_rows)
    in_window = {  # the promoted rows shown here are the ones whose transaction is in the window
        (p.rule_id, p.occurrence_date)
        for p in promoted
        if p.txn_id in dates and window[0] <= dates[p.txn_id] < window[1]
    }
    slots = _promoted_slots(rules, promoted, dates)
    kinds = {
        c.id: c.direction for c in categories_repo.list_all(conn, user_id, include_deleted=True)
    }
    linked = linked_occurrence_keys(conn, user_id)
    by_rule = _overrides_by_rule(conn, user_id, *window)
    rows = _planned_occurrences(
        planned_rows,
        today=today,
        kinds=kinds,
        promoted_keys=in_window,
        window=window,
        txn_dates=dates,
    )
    for rule in rules:
        rows += _rule_rows(
            conn,
            user_id,
            rule,
            by_rule.get(rule.id, []),
            fx=fx,
            window=window,
            today=today,
            kind=kinds[rule.category_id],
            promoted=slots.get(rule.id, {}),
            linked=linked,
        )
    rows.sort(key=_sort_key)
    return tuple(rows)


__all__ = [
    "Occurrence",
    "OccurrenceSource",
    "OccurrenceState",
    "expand_unpromoted",
    "linked_occurrence_keys",
    "list_occurrences",
]
