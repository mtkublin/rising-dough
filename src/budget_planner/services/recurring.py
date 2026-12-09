"""Recurring occurrence generator + promotion orchestrator (T-022 / T-118).

The pure-function surface (``generate_occurrences`` / ``apply_overrides`` /
``expand``) is unchanged from T-022 — it still touches no DB; callers resolve
the rule and its overrides and pass them in. Downstream consumers (planned
log, forecast, recurring router) call :func:`expand` as a one-liner.

T-118 adds the promotion lifecycle (ADR-0038); ``promote_recurring``,
``skip_occurrence`` and ``undo_skip`` are single-DB-transaction mutations.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import sqlite3
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from typing import Literal

from budget_planner.domain.enums import Direction, OverrideState
from budget_planner.domain.planned import PlannedFilter
from budget_planner.domain.recurring import (
    NewRecurringOverride,
    NewRecurringRule,
    Occurrence,
    RecurringOverride,
    RecurringRule,
)
from budget_planner.domain.recurring_schedule import (
    advance_next_due,
    first_due_on_or_after,
    generate_occurrences,
    occurrence_in_month,
)
from budget_planner.domain.transactions import NewTransaction, Transaction
from budget_planner.repositories import (
    audit as audit_repo,
    categories as categories_repo,
    planned as planned_repo,
    recurring as recurring_repo,
)
from budget_planner.repositories._shared import transaction as db_transaction
from budget_planner.repositories._unaudited import (
    clear_override_promoted,
    mark_override_promoted,
    restore_rule_progress,
    set_inactive,
    set_next_due,
)
from budget_planner.services import audit as audit_svc
from budget_planner.services._promotion import (
    ValidationError,
    create_promoted_transaction,
    validate_promotion,
)
from budget_planner.services.occurrences import (
    Occurrence as ExpandedOccurrence,
    expand_unpromoted,
)
from budget_planner.services.recurring_formula import (
    DatesOnly,
    FormulaCycleError,
    FormulaFx,
    resolve_rule_amount,
    rt_expand,
)
from budget_planner.services.recurring_overrides import apply_overrides
from budget_planner.services.recurring_promotion import (
    CannotPromoteSkippedError,
    PromotionEdits,
    apply_override,
)
from budget_planner.services.recurring_rules import (
    create_rule,
    deactivate_rule,
    delete_override,
    find_rule,
    list_overrides,
    list_rules,
    update_rule,
    upsert_override,
)
from budget_planner.services.recurring_skip import (
    InactiveRecurringError,
    RecurringNotFoundError,
    StaleOccurrenceError,
    ensure_skippable,
    has_kept_edit,
    load_active_rule,
    override_on,
    recompute_next_due,
    require_due,
    with_state,
)

# ---------------------------------------------------------------------------
# Promotion edit DTO + error classes
# ---------------------------------------------------------------------------


def expand(
    rule: RecurringRule,
    overrides: Iterable[RecurringOverride],
    range_start: dt.date,
    range_end: dt.date,
) -> tuple[Occurrence, ...]:
    """``generate_occurrences(...)`` then ``apply_overrides(...)``."""
    return apply_overrides(generate_occurrences(rule, range_start, range_end), overrides)


# T-118 / T-Q211: pure next-due helpers (ADR-0038 amendment 2026-11-21)
# ---------------------------------------------------------------------------
def default_day_of_month(start_date: dt.date, day_of_month: int | None) -> int:
    """Return the persisted schedule anchor: explicit day, else the start day."""
    return day_of_month if day_of_month is not None else start_date.day


def with_anchor_day(data: NewRecurringRule) -> NewRecurringRule:
    """Return ``data`` with ``day_of_month`` defaulted to ``start_date.day`` (Q-006)."""
    return dataclasses.replace(
        data, day_of_month=default_day_of_month(data.start_date, data.day_of_month)
    )


# ---------------------------------------------------------------------------
# T-118: promotion orchestrator
# ---------------------------------------------------------------------------
def _resolve_override_for_next_due(
    overrides: Iterable[RecurringOverride],
    due_date: dt.date,
) -> RecurringOverride | None:
    """Return the override whose canonical ``occurrence_date == due_date``."""
    for override in overrides:
        if override.occurrence_date == due_date:
            return override
    return None


def promote_recurring(
    conn: sqlite3.Connection,
    user_id: int,
    rule_id: int,
    edits: PromotionEdits,
    *,
    fx: FormulaFx,
    expected_due: dt.date,
) -> Transaction:
    """Promote the next-due occurrence of a recurring rule to an actual txn.

    Behaviour per ADR-0038 §Promotion flow:

    1. Load rule (active + non-deleted guards).
    2. ``due_date = rule.next_due``; not ``expected_due`` -> ``StaleOccurrenceError``.
    3. Lookup override for ``(rule_id, due_date)``:
       - ``skipped`` → raise ``CannotPromoteSkippedError``.
       - ``overridden`` → merge amount / description / date defaults.
    4. Overlay explicit ``edits`` (a formula converts through ``fx``, T-Q286).
    5. Validate direction via shared validator (currency match for transit,
       zero-amount guard, adjustment-direction rejection).
    6. Single DB transaction: insert the txn (recurring provenance stamped), advance
       ``next_due`` (or deactivate past ``end_date``), consume the override, audit the rule.
    7. Return the new ``Transaction``.
    """
    # ADR-0137: guard reads and writes share one write-locked transaction.
    with db_transaction(conn):
        rule = load_active_rule(conn, user_id, rule_id)
        due_date = require_due(rule, expected_due)
        overrides = recurring_repo.list_overrides(conn, user_id, rule_id)
        match = _resolve_override_for_next_due(overrides, due_date)
        amount, description, operation_date = _promotion_values(
            conn, user_id, rule, due_date, match=match, edits=edits, fx=fx
        )
        new_txn = _validated_promotion_txn(
            conn,
            user_id,
            rule,
            due_date,
            amount=amount,
            description=description,
            operation_date=operation_date,
        )
        txn = create_promoted_transaction(conn, user_id, new_txn)
        _apply_next_due(conn, user_id, rule, floor=due_date, last_promoted_date=due_date)
        if match is not None:
            # ADR-0046: soft-consume (stamp the txn id) so formula history keeps seeing it.
            mark_override_promoted(conn, user_id, match.id, txn_id=txn.id)
        _audit_rule_update(conn, user_id, rule)
    return txn


def _validated_promotion_txn(
    conn: sqlite3.Connection,
    user_id: int,
    rule: RecurringRule,
    due_date: dt.date,
    *,
    amount: int,
    description: str,
    operation_date: dt.date,
) -> NewTransaction:
    """Validate the promotion (direction, currency, amount) and build the new transaction."""
    category = categories_repo.find_by_id(conn, user_id, rule.category_id, include_deleted=True)
    if category is None:  # pragma: no cover - FK guarantees existence
        raise ValidationError(f"category {rule.category_id} not found")
    validate_promotion(
        conn,
        user_id,
        direction=category.direction,
        account_id=rule.account_id,
        dest_account_id=rule.dest_account_id,
        amount=amount,
    )
    return NewTransaction(
        operation_date=operation_date,
        category_id=rule.category_id,
        account_id=rule.account_id,
        dest_account_id=rule.dest_account_id,
        amount=amount,
        description=description,
        promoted_from_recurring_rule_id=rule.id,
        promoted_from_recurring_date=due_date,
    )


def _promotion_values(
    conn: sqlite3.Connection,
    user_id: int,
    rule: RecurringRule,
    due_date: dt.date,
    *,
    match: RecurringOverride | None,
    edits: PromotionEdits,
    fx: FormulaFx,
) -> tuple[int, str, dt.date]:
    """Resolve (amount, description, operation date): rule -> override -> explicit edits."""
    # Defaults start from the rule. Formula rules recompute from the
    # live source-rule state for the next_due month (ADR-0045).
    try:
        live_amount = resolve_rule_amount(conn, user_id, rule, due_date, fx=fx)
    except FormulaCycleError as exc:
        raise ValidationError(
            f"{exc} \N{EM DASH} edit the formula or override this occurrence"
        ) from exc
    default_amount, default_description, effective_date = apply_override(
        match,
        rule,
        amount=live_amount,
        description=rule.default_description,
        due_date=due_date,
    )

    operation_date = edits.operation_date or effective_date
    amount = edits.amount_minor if edits.amount_minor is not None else default_amount
    description = edits.description if edits.description is not None else default_description

    # ADR-0047: formulas may resolve to zero or negative when term sums
    # cancel. User-explicit edits (``edits.amount_minor``) take precedence,
    # so the guard only trips on live-formula resolution.
    if rule.amount_formula is not None and edits.amount_minor is None and amount <= 0:
        raise ValidationError(
            "formula resolved to a non-positive amount — "
            "edit the formula or override this occurrence"
        )
    return amount, description, operation_date


def _apply_next_due(
    conn: sqlite3.Connection,
    user_id: int,
    rule: RecurringRule,
    *,
    floor: dt.date,
    last_promoted_date: dt.date | None,
) -> dt.date | None:
    """Recompute and persist ``next_due`` (or deactivate an ended rule); returns the new value."""
    new_next_due = recompute_next_due(conn, user_id, rule, floor=floor)
    if new_next_due is None:
        set_inactive(conn, user_id, rule.id)
    else:
        set_next_due(
            conn, user_id, rule.id, next_due=new_next_due, last_promoted_date=last_promoted_date
        )
    return new_next_due


def _audit_rule_update(conn: sqlite3.Connection, user_id: int, prev: RecurringRule) -> None:
    """Audit the rule mutation against its re-read post-state."""
    updated_rule = recurring_repo.find_rule(conn, user_id, prev.id, include_deleted=True)
    audit_svc.write_audit(
        conn,
        entity_type="recurring_rule",
        entity_id=prev.id,
        operation="update",
        prev=prev,
        new=updated_rule,
        user_id=user_id,
    )


def refresh_next_due(
    conn: sqlite3.Connection, user_id: int, rule: RecurringRule, *, floor: dt.date
) -> dt.date | None:
    """Recompute ``next_due`` from ``floor``; audit the rule only when it changed."""
    new_next_due = _apply_next_due(
        conn, user_id, rule, floor=floor, last_promoted_date=rule.last_promoted_date
    )
    if new_next_due != rule.next_due or not rule.active:
        _audit_rule_update(conn, user_id, rule)
    return new_next_due


def skip_occurrence(
    conn: sqlite3.Connection,
    user_id: int,
    rule_id: int,
    occurrence_date: dt.date,
    *,
    expected_due: dt.date | None = None,
) -> dt.date | None:
    """Keep a ``skipped`` override for any canonical occurrence and recompute ``next_due`` (D6).

    ``expected_due`` (skip-next) must equal the rule's ``next_due`` else
    ``StaleOccurrenceError``. A non-occurrence or already promoted date is a
    ``ValidationError`` (422). Returns the new ``next_due`` (``None``: rule ended).
    """
    with db_transaction(conn):
        rule = load_active_rule(conn, user_id, rule_id)
        if expected_due is not None:
            require_due(rule, expected_due)
        already_skipped = ensure_skippable(conn, user_id, rule, occurrence_date)
        if not already_skipped:
            kept = override_on(conn, user_id, rule_id, occurrence_date)
            recurring_repo.upsert_override(
                conn,
                user_id,
                with_state(kept, OverrideState.SKIPPED)
                if kept is not None
                else NewRecurringOverride(
                    rule_id=rule_id, occurrence_date=occurrence_date, state=OverrideState.SKIPPED
                ),
            )
        return refresh_next_due(conn, user_id, rule, floor=rule.next_due)


def undo_skip(
    conn: sqlite3.Connection, user_id: int, rule_id: int, occurrence_date: dt.date
) -> dt.date | None:
    """Undo a skip: restore a kept override edit or delete the row; rewind ``next_due`` (F3.6).

    A rule that ended because this skip handled its final occurrence is reactivated.
    """
    with db_transaction(conn):
        rule = recurring_repo.find_rule(conn, user_id, rule_id)
        if rule is None:
            raise RecurringNotFoundError(rule_id)
        if not rule.active and (
            rule.end_date is None
            or recompute_next_due(conn, user_id, rule, floor=rule.start_date) is not None
        ):
            raise InactiveRecurringError(rule_id)
        skipped = override_on(conn, user_id, rule_id, occurrence_date)
        if skipped is None or skipped.state is not OverrideState.SKIPPED:
            raise ValidationError(f"{occurrence_date.isoformat()} is not skipped")
        if has_kept_edit(skipped):
            recurring_repo.upsert_override(
                conn, user_id, with_state(skipped, OverrideState.OVERRIDDEN)
            )
        else:
            recurring_repo.delete_override(conn, user_id, rule_id, occurrence_date)
        if not rule.active:
            restore_rule_progress(
                conn,
                user_id,
                rule_id,
                next_due=rule.next_due,
                last_promoted_date=rule.last_promoted_date,
                active=True,
            )
        return refresh_next_due(conn, user_id, rule, floor=min(rule.next_due, occurrence_date))


def skip_and_advance(
    conn: sqlite3.Connection,
    user_id: int,
    rule_id: int,
    *,
    expected_due: dt.date,
) -> dt.date | None:
    """Skip the next-due occurrence (F3.9) via :func:`skip_occurrence`."""
    return skip_occurrence(conn, user_id, rule_id, expected_due, expected_due=expected_due)


# ---------------------------------------------------------------------------
# T-R45 — Batch promote-due (ADR-0056 §6, ADR-0038)
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class BatchPromoteResult:
    """Summary of a batch recurring promote-due pass.

    ``promoted_txn_ids`` carries the id of every transaction created.
    ``advanced_rule_ids`` carries the id of every rule whose ``next_due``
    was advanced (one per promotion) and ``advance_audit_ids`` the id of the
    ``audit_log`` row each advance wrote (parallel to ``promoted_txn_ids``;
    the undo targets exactly these rows). ``skipped_rule_ids`` carries the id
    of every active due rule that was intentionally not promoted (e.g. a
    skipped override on next_due).
    """

    promoted_txn_ids: tuple[int, ...]
    advanced_rule_ids: tuple[int, ...]
    skipped_rule_ids: tuple[int, ...]
    advance_audit_ids: tuple[int, ...] = ()


def batch_promote_due(
    conn: sqlite3.Connection,
    user_id: int,
    today: dt.date,
    *,
    fx: FormulaFx,
) -> BatchPromoteResult:
    """Promote every active rule whose ``next_due`` is on-or-before ``today``.

    Runs inside a single DB transaction. If any inner promote raises
    (``ValidationError`` from a formula resolving to a non-positive amount,
    etc.), the whole batch rolls back. Skipped-override rows advance via
    :func:`skip_and_advance` so the caller does not have to re-run the
    batch after a skip.
    """
    promoted: list[int] = []
    advanced: list[int] = []
    advance_audits: list[int] = []
    skipped: list[int] = []
    with db_transaction(conn):
        for rule in recurring_repo.list_rules(conn, user_id, active_only=True):
            if rule.next_due > today:
                continue
            override = _resolve_override_for_next_due(
                recurring_repo.list_overrides(conn, user_id, rule.id), rule.next_due
            )
            if override is not None and override.state is OverrideState.SKIPPED:
                # Advance past the skip without creating a transaction.
                skip_and_advance(conn, user_id, rule.id, expected_due=rule.next_due)
                skipped.append(rule.id)
                continue
            txn = promote_recurring(
                conn, user_id, rule.id, PromotionEdits(), fx=fx, expected_due=rule.next_due
            )
            promoted.append(txn.id)
            advanced.append(rule.id)
            audit_id = audit_repo.latest_entry_id(conn, user_id, "recurring_rule", rule.id)
            if audit_id is None:
                raise LookupError(f"no audit row for recurring_rule {rule.id}")
            advance_audits.append(audit_id)
    return BatchPromoteResult(
        promoted_txn_ids=tuple(promoted),
        advanced_rule_ids=tuple(advanced),
        skipped_rule_ids=tuple(skipped),
        advance_audit_ids=tuple(advance_audits),
    )


def unpromote_override(conn: sqlite3.Connection, user_id: int, rule_id: int, txn_id: int) -> bool:
    """Clear the ``promoted_to_txn_id`` stamp a promotion left on an override; audited.

    Compare-and-set (T-Q288): only an override of ``rule_id`` still stamped with
    ``txn_id`` is touched. Returns whether one was cleared.
    """
    for prev in recurring_repo.list_overrides_all(conn, user_id, rule_id):
        if prev.promoted_to_txn_id != txn_id:
            continue
        if clear_override_promoted(conn, user_id, prev.id, txn_id=txn_id) == 0:
            return False
        updated = next(
            o for o in recurring_repo.list_overrides_all(conn, user_id, rule_id) if o.id == prev.id
        )
        audit_svc.write_audit(
            conn,
            entity_type="recurring_override",
            entity_id=prev.id,
            operation="update",
            prev=prev,
            new=updated,
            user_id=user_id,
        )
        return True
    return False


def restore_progress(
    conn: sqlite3.Connection,
    user_id: int,
    rule_id: int,
    prev: Mapping[str, object],
) -> None:
    """Restore a rule's ``next_due`` / ``last_promoted_date`` / ``active`` from a prior state.

    Audit-free by itself: ``services/recurring_undo.undo_batch`` writes the paired
    audit row in the same transaction (T-Q228).
    """
    last_promoted = prev.get("last_promoted_date")
    restore_rule_progress(
        conn,
        user_id,
        rule_id,
        next_due=dt.date.fromisoformat(str(prev["next_due"])),
        last_promoted_date=dt.date.fromisoformat(str(last_promoted)) if last_promoted else None,
        active=bool(prev["active"]),
    )


PendingKind = Literal["planned", "recurring"]
_PENDING_STATES = frozenset({"to_come", "due_today", "overdue"})


@dataclass(frozen=True, slots=True)
class PendingItem:
    """One unpromoted commitment: a persisted planned row or a virtual rule occurrence.

    ``due_date`` is where the item falls on the calendar (planned
    ``operation_date`` / occurrence ``effective_date``); ``on_date`` is where a
    consumer should place it (equal to ``due_date`` except for an overdue item
    placed on ``overdue_on``, ADR-0105 amendment 2026-11-21). ``occurrence_date``
    is the canonical schedule date (recurring only).
    """

    kind: PendingKind
    due_date: dt.date
    on_date: dt.date
    category_id: int
    direction: Direction
    account_id: int
    dest_account_id: int | None
    amount: int
    description: str
    is_overdue: bool
    planned_id: int | None
    rule_id: int | None
    occurrence_date: dt.date | None
    is_overridden: bool


@dataclass(frozen=True, slots=True)
class _Window:
    """Canonical-date window plus the overdue policy of one expansion."""

    start: dt.date | None
    end: dt.date | None
    today: dt.date | None
    include_overdue: bool
    overdue_on: dt.date | None
    due_today_overdue: bool = False

    def _before_cutoff(self, day: dt.date) -> bool:
        """``day < today``, or ``day <= today`` when an item due today counts as overdue."""
        if self.today is None:
            return False
        return day <= self.today if self.due_today_overdue else day < self.today

    def contains(self, day: dt.date) -> bool:
        """``[start, end)`` membership; dates before ``today`` also pass when overdue counts."""
        if self.end is not None and day >= self.end:
            return False
        if self.start is None or day >= self.start:
            return True
        return self.include_overdue and self._before_cutoff(day)

    def is_overdue(self, day: dt.date) -> bool:
        return self._before_cutoff(day)

    def placed(self, due: dt.date, day: dt.date) -> dt.date:
        """Where to put an item: its own date, or ``overdue_on`` when it is overdue."""
        if self.overdue_on is not None and self.is_overdue(day) and due < self.overdue_on:
            return self.overdue_on
        return due


def _planned_item(o: ExpandedOccurrence, win: _Window) -> PendingItem:
    return PendingItem(
        kind="planned",
        due_date=o.effective_date,
        on_date=win.placed(o.effective_date, o.occurrence_date),
        category_id=o.category_id,
        direction=o.direction,
        account_id=o.account_id,
        dest_account_id=o.dest_account_id,
        amount=o.amount,
        description=o.description,
        is_overdue=win.is_overdue(o.occurrence_date),
        planned_id=o.planned_id,
        rule_id=None,
        occurrence_date=None,
        is_overridden=False,
    )


def _rule_item(o: ExpandedOccurrence, win: _Window) -> PendingItem:
    return PendingItem(
        kind="recurring",
        due_date=o.effective_date,
        on_date=win.placed(o.effective_date, o.occurrence_date),
        category_id=o.category_id,
        direction=o.direction,
        account_id=o.account_id,
        dest_account_id=o.dest_account_id,
        amount=o.amount,
        description=o.description,
        is_overdue=win.is_overdue(o.occurrence_date),
        planned_id=None,
        rule_id=o.rule_id,
        occurrence_date=o.occurrence_date,
        is_overridden=o.is_overridden,
    )


def _from_next_due(
    o: ExpandedOccurrence, rules: Mapping[int, RecurringRule], *, next_only: bool
) -> bool:
    """Active rule only; from its ``next_due`` on (``next_only``: that day)."""
    rule = rules.get(o.rule_id or 0)
    if rule is None:
        return False
    return o.occurrence_date == rule.next_due if next_only else o.occurrence_date >= rule.next_due


def _is_pending_wanted(
    o: ExpandedOccurrence,
    win: _Window,
    category_ids: Collection[int] | None,
    directions: Collection[Direction] | None,
) -> bool:
    """Pending state, inside the window, and passing the category / direction filters."""
    return (
        o.state in _PENDING_STATES
        and win.contains(o.occurrence_date)
        and (category_ids is None or o.category_id in category_ids)
        and (directions is None or o.direction in directions)
    )


def _pending_items(
    occs: Iterable[ExpandedOccurrence],
    win: _Window,
    rules: Mapping[int, RecurringRule],
    *,
    category_ids: Collection[int] | None,
    directions: Collection[Direction] | None,
    next_only: bool,
) -> tuple[PendingItem, ...]:
    """Planned rows first, then each active rule's occurrences in rule order."""
    wanted = [o for o in occs if _is_pending_wanted(o, win, category_ids, directions)]
    planned = [_planned_item(o, win) for o in wanted if o.source == "planned"]
    order = {rule_id: i for i, rule_id in enumerate(rules)}
    recurring = sorted(
        (
            o
            for o in wanted
            if o.source == "recurring" and _from_next_due(o, rules, next_only=next_only)
        ),
        key=lambda o: order.get(o.rule_id or 0, 0),  # stable: date order within a rule
    )
    return tuple(planned + [_rule_item(o, win) for o in recurring])


def _expansion_bounds(
    rules: Iterable[RecurringRule],
    planned: Iterable[dt.date],
    win: _Window,
    *,
    next_only: bool,
) -> tuple[dt.date, dt.date] | None:
    """``[lo, hi)`` that covers every candidate; ``None`` when nothing can be pending."""
    firsts = [r.next_due for r in rules]
    days = [*firsts, *planned]
    if not days:
        return None
    lo = min(days)
    if win.start is not None and not win.include_overdue:
        lo = max(lo, win.start)
    if win.end is not None:
        hi = win.end
    elif next_only:
        hi = max(days) + dt.timedelta(days=1)
    else:
        raise ValueError("an unbounded end needs next_only")
    return (lo, hi) if lo < hi else None


def _expand_pending(
    conn: sqlite3.Connection,
    user_id: int,
    rules: Mapping[int, RecurringRule],
    win: _Window,
    *,
    fx: FormulaFx | DatesOnly,
    next_only: bool,
) -> tuple[ExpandedOccurrence, ...] | None:
    """Occurrences of the active rules and live unpromoted planned rows; ``None``: nothing."""
    live = planned_repo.list_filtered(
        conn, user_id, PlannedFilter(promoted=False, live_accounts_only=True)
    )
    bounds = _expansion_bounds(
        rules.values(), [p.operation_date for p in live], win, next_only=next_only
    )
    if bounds is None:
        return None
    # Pending is to_come | due_today | overdue, so any ``today`` works when the caller has none.
    as_of = bounds[0] if win.today is None else win.today
    return expand_unpromoted(
        conn,
        user_id,
        fx=fx,
        start=bounds[0],
        end=bounds[1],
        today=as_of,
        rules=list(rules.values()),
        planned_rows=live,
    )


def pending_occurrences(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    fx: FormulaFx | DatesOnly,
    start: dt.date | None,
    end: dt.date | None,
    today: dt.date | None,
    include_overdue: bool,
    overdue_on: dt.date | None = None,
    directions: Collection[Direction] | None = None,
    category_ids: Collection[int] | None = None,
    next_only: bool = False,
    due_today_overdue: bool = False,
) -> tuple[PendingItem, ...]:
    """Every unpromoted planned row and rule occurrence in ``[start, end)`` (ADR-0087, ADR-0138).

    Reads the range expander ``occurrences`` (T-LU13): pending is to_come | due_today | overdue,
    so promoted and skipped drop. ``None`` bounds are open; membership is on the canonical
    date. ``include_overdue`` adds items dated before ``today`` below ``start`` (ADR-0105),
    placed on ``overdue_on``. Kept from the old expansion: active rules only, each from its
    ``next_due`` on, planned rows on live accounts only, ``next_only`` = the ``next_due``
    occurrence per rule. ``fx`` converts formula amounts; ``DATES_ONLY`` for date-only callers.
    ``due_today_overdue`` also counts an item dated ``today`` as overdue (F4.6e(7)).
    """
    if include_overdue and start is not None and today is None:
        raise ValueError("include_overdue with a bounded start needs today")
    win = _Window(start, end, today, include_overdue, overdue_on, due_today_overdue)

    rules = {r.id: r for r in recurring_repo.list_rules(conn, user_id, active_only=True)}
    occs = _expand_pending(conn, user_id, rules, win, fx=fx, next_only=next_only)
    if occs is None:
        return ()
    return _pending_items(
        occs,
        win,
        rules,
        category_ids=category_ids,
        directions=directions,
        next_only=next_only,
    )


__all__ = [
    "BatchPromoteResult",
    "CannotPromoteSkippedError",
    "InactiveRecurringError",
    "PendingItem",
    "PromotionEdits",
    "RecurringNotFoundError",
    "StaleOccurrenceError",
    "advance_next_due",
    "apply_overrides",
    "batch_promote_due",
    "create_rule",
    "deactivate_rule",
    "default_day_of_month",
    "delete_override",
    "expand",
    "find_rule",
    "first_due_on_or_after",
    "generate_occurrences",
    "list_overrides",
    "list_rules",
    "occurrence_in_month",
    "pending_occurrences",
    "promote_recurring",
    "refresh_next_due",
    "resolve_rule_amount",
    "restore_progress",
    "rt_expand",
    "skip_and_advance",
    "skip_occurrence",
    "undo_skip",
    "update_rule",
    "upsert_override",
    "with_anchor_day",
]
