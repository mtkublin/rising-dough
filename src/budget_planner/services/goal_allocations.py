"""Goal allocation service: allocate, release, edit, delete, first-reached stamp (G1.3-G1.8).

An allocation earmarks asset-account money for an envelope goal without writing a
transaction. Callers pass positive amounts; rows store allocate (+) and release (-).
Every rejection raises :class:`ValidationError` (or :class:`NotFoundError`) before any
write. Today and instants come in as arguments (ADR-0140).
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from budget_planner.domain.accounts import Account
from budget_planner.domain.errors import NotFoundError, ValidationError
from budget_planner.domain.goal_progress import envelope_progress, reached
from budget_planner.domain.goals import Goal, GoalAllocation, GoalKind, NewGoalAllocation
from budget_planner.domain.money import format_money
from budget_planner.repositories import (
    accounts as accounts_repo,
    goal_allocations as allocations_repo,
    goals as goals_repo,
)
from budget_planner.repositories._shared import transaction as db_transaction
from budget_planner.services import accounts as accounts_svc, fx
from budget_planner.services.goals import owned_goal


def _reject(field: str, message: str) -> ValidationError:
    return ValidationError({field: message})


def _owned_account(conn: sqlite3.Connection, user_id: int, account_id: int) -> Account:
    account = accounts_repo.find_by_id(conn, user_id, account_id)
    if account is None:
        raise NotFoundError("account", account_id)
    return account


def _check_target(goal: Goal, account: Account) -> None:
    if goal.kind is GoalKind.NET_WORTH:
        raise _reject("goal", "A net-worth goal cannot hold allocations")
    if goal.archived_at is not None:
        raise _reject("goal", "An archived goal cannot hold allocations")
    if account.is_liability:
        raise _reject("account", "Only asset accounts can be allocated from")


def _held(conn: sqlite3.Connection, user_id: int, goal_id: int, account_id: int) -> int:
    return allocations_repo.sums_by_goal_account(conn, user_id).get((goal_id, account_id), 0)


def _check_free(
    conn: sqlite3.Connection, user_id: int, account: Account, amount: int, *, counted_back: int
) -> None:
    """Reject ``amount`` above the account's free balance (``counted_back`` re-added)."""
    free = (
        accounts_svc.goal_figures(conn, user_id, account.id)[account.id].free_minor + counted_back
    )
    if amount > free:
        raise _reject(
            "amount",
            f"Only {format_money(max(free, 0), account.currency)} is free in {account.name}",
        )


def _check_held(goal: Goal, account: Account, amount: int, held: int) -> None:
    if amount > held:
        raise _reject(
            "amount",
            f"Only {format_money(max(held, 0), account.currency)} is held for "
            f"{goal.name} in {account.name}",
        )


def _positive(amount: int) -> None:
    if amount <= 0:
        raise _reject("amount", "Amount must be greater than zero")


def _checked_write[T](
    conn: sqlite3.Connection, check: Callable[[], None], write: Callable[[], T]
) -> T:
    """Run ``check`` then ``write`` in one transaction; a failed check writes nothing.

    The rejection is raised after the transaction closes (the frozen error cannot pass
    through the transaction context manager).
    """
    failure: ValidationError | None = None
    with db_transaction(conn):
        try:
            check()
        except ValidationError as exc:
            failure = exc
        else:
            return write()
    raise failure


def _stamp_after_write(
    conn: sqlite3.Connection,
    user_id: int,
    goal: Goal,
    settings: fx.HasBaseCurrency,
    today: date,
) -> None:
    """Compute the goal's envelope progress and stamp a first reach (ADR-0139 skip policy)."""
    if goal.archived_at is not None:
        return
    converter = fx.converter_for(conn, settings, today)
    ccy_of = fx.currency_by_account(conn, user_id, include_deleted=True)

    def to_goal_ccy(row: GoalAllocation) -> int:
        ccy = ccy_of[row.account_id]
        if not (
            converter.has_rate(ccy, row.op_date) and converter.has_rate(goal.currency, row.op_date)
        ):
            return 0
        return converter.to_currency(row.amount, ccy, goal.currency, row.op_date)

    progress = envelope_progress(
        allocations_repo.list_for_goal(conn, user_id, goal.id), to_goal_ccy
    )
    stamp_reached_if_needed(conn, user_id, goal, progress)


def allocate(
    conn: sqlite3.Connection,
    user_id: int,
    goal_id: int,
    account_id: int,
    amount: int,
    *,
    op_date: date,
    settings: fx.HasBaseCurrency,
    today: date,
) -> GoalAllocation:
    """Earmark ``amount`` (positive, account currency) of an asset account for an envelope goal."""
    goal = owned_goal(conn, user_id, goal_id)
    account = _owned_account(conn, user_id, account_id)
    _check_target(goal, account)
    _positive(amount)

    def write() -> GoalAllocation:
        row = allocations_repo.insert(
            conn,
            user_id,
            NewGoalAllocation(
                goal_id=goal_id, account_id=account_id, op_date=op_date, amount=amount
            ),
        )
        _stamp_after_write(conn, user_id, goal, settings, today)
        return row

    return _checked_write(
        conn, lambda: _check_free(conn, user_id, account, amount, counted_back=0), write
    )


def release(
    conn: sqlite3.Connection,
    user_id: int,
    goal_id: int,
    account_id: int,
    amount: int,
    *,
    op_date: date,
    settings: fx.HasBaseCurrency,
    today: date,
) -> GoalAllocation:
    """Free ``amount`` (positive) the goal holds on the account; stored as ``-amount``."""
    goal = owned_goal(conn, user_id, goal_id)
    account = _owned_account(conn, user_id, account_id)
    _positive(amount)

    def write() -> GoalAllocation:
        row = allocations_repo.insert(
            conn,
            user_id,
            NewGoalAllocation(
                goal_id=goal_id, account_id=account_id, op_date=op_date, amount=-amount
            ),
        )
        _stamp_after_write(conn, user_id, goal, settings, today)
        return row

    return _checked_write(
        conn,
        lambda: _check_held(goal, account, amount, _held(conn, user_id, goal_id, account_id)),
        write,
    )


def _owned_allocation(
    conn: sqlite3.Connection, user_id: int, goal_id: int, allocation_id: int
) -> GoalAllocation:
    for row in allocations_repo.list_for_goal(conn, user_id, goal_id):
        if row.id == allocation_id:
            return row
    raise NotFoundError("goal_allocation", allocation_id)


def edit_allocation(
    conn: sqlite3.Connection,
    user_id: int,
    goal_id: int,
    allocation_id: int,
    *,
    amount: int,
    op_date: date,
    settings: fx.HasBaseCurrency,
    today: date,
) -> GoalAllocation:
    """Change amount (positive) and date; the event kind and account never change."""
    goal = owned_goal(conn, user_id, goal_id)
    row = _owned_allocation(conn, user_id, goal_id, allocation_id)
    account = _owned_account(conn, user_id, row.account_id)
    _positive(amount)

    def check() -> None:
        if row.amount > 0:
            _check_free(conn, user_id, account, amount, counted_back=row.amount)
        else:
            held = _held(conn, user_id, goal_id, row.account_id) - row.amount
            _check_held(goal, account, amount, held)

    def write() -> GoalAllocation:
        stored = amount if row.amount > 0 else -amount
        updated = allocations_repo.update(
            conn, user_id, allocation_id, op_date=op_date, amount=stored
        )
        _stamp_after_write(conn, user_id, goal, settings, today)
        return updated

    return _checked_write(conn, check, write)


def delete_allocation(
    conn: sqlite3.Connection,
    user_id: int,
    goal_id: int,
    allocation_id: int,
    *,
    settings: fx.HasBaseCurrency,
    today: date,
) -> None:
    """Soft-delete one allocation event (deleting a release can reach the target)."""
    goal = owned_goal(conn, user_id, goal_id)
    _owned_allocation(conn, user_id, goal_id, allocation_id)
    with db_transaction(conn):
        allocations_repo.soft_delete(conn, user_id, allocation_id)
        _stamp_after_write(conn, user_id, goal, settings, today)


def restore_allocation(
    conn: sqlite3.Connection,
    user_id: int,
    allocation_id: int,
    *,
    settings: fx.HasBaseCurrency,
    today: date,
) -> GoalAllocation:
    """Undo a delete: bring the event back if the account still has room, then re-stamp.

    An allocate row must fit the account's free balance again; a release row must still be
    covered by what the goal holds (same messages as a new write).
    """
    deleted = allocations_repo.find_deleted(conn, user_id, allocation_id)
    if deleted is None:
        raise NotFoundError("goal_allocation", allocation_id)
    goal = owned_goal(conn, user_id, deleted.goal_id)
    account = _owned_account(conn, user_id, deleted.account_id)

    def check() -> None:
        if deleted.amount > 0:
            _check_free(conn, user_id, account, deleted.amount, counted_back=0)
        else:
            held = _held(conn, user_id, deleted.goal_id, deleted.account_id)
            _check_held(goal, account, -deleted.amount, held)

    def write() -> GoalAllocation:
        row = allocations_repo.restore(conn, user_id, allocation_id)
        _stamp_after_write(conn, user_id, goal, settings, today)
        return row

    return _checked_write(conn, check, write)


def owned_allocation(conn: sqlite3.Connection, user_id: int, allocation_id: int) -> GoalAllocation:
    """The caller's live allocation event by id; :class:`NotFoundError` otherwise."""
    for goal in goals_repo.list_goals(conn, user_id, include_archived=True):
        for row in allocations_repo.list_for_goal(conn, user_id, goal.id):
            if row.id == allocation_id:
                return row
    raise NotFoundError("goal_allocation", allocation_id)


@dataclass(frozen=True)
class AllocationPreview:
    """Result line of the allocate / release dialog before saving (G1.4).

    ``progress_after`` and ``amount_goal_ccy`` are in the goal currency and ``None`` when a
    needed rate is missing (ADR-0139); ``free_after`` is in the account currency.
    """

    goal_name: str
    goal_currency: str
    target: int
    account_name: str
    account_currency: str
    amount: int
    amount_goal_ccy: int | None
    progress_after: int | None
    reached_after: bool
    free_after: int


def preview_allocation(
    conn: sqlite3.Connection,
    user_id: int,
    goal_id: int,
    account_id: int,
    amount: int,
    *,
    settings: fx.HasBaseCurrency,
    today: date,
) -> AllocationPreview:
    """What allocating ``amount`` (positive, account currency) would leave; writes nothing."""
    goal = owned_goal(conn, user_id, goal_id)
    account = _owned_account(conn, user_id, account_id)
    converter = fx.converter_for(conn, settings, today)
    ccy_of = fx.currency_by_account(conn, user_id, include_deleted=True)

    def to_goal_ccy(row: GoalAllocation) -> int:
        ccy = ccy_of[row.account_id]
        if not (
            converter.has_rate(ccy, row.op_date) and converter.has_rate(goal.currency, row.op_date)
        ):
            return 0
        return converter.to_currency(row.amount, ccy, goal.currency, row.op_date)

    progress = envelope_progress(
        allocations_repo.list_for_goal(conn, user_id, goal.id), to_goal_ccy
    )
    free = accounts_svc.goal_figures(conn, user_id, account.id)[account.id].free_minor
    usable = converter.has_rate(account.currency, today) and converter.has_rate(
        goal.currency, today
    )
    added = (
        converter.to_currency(amount, account.currency, goal.currency, today) if usable else None
    )
    after = None if added is None else progress + added
    return AllocationPreview(
        goal_name=goal.name,
        goal_currency=goal.currency,
        target=goal.target_amount,
        account_name=account.name,
        account_currency=account.currency,
        amount=amount,
        amount_goal_ccy=added,
        progress_after=after,
        reached_after=after is not None and reached(after, goal.target_amount),
        free_after=free - amount,
    )


def stamp_reached_if_needed(
    conn: sqlite3.Connection, user_id: int, goal: Goal, progress: int
) -> Goal:
    """Stamp ``first_reached_at`` once when ``progress`` meets the target; never cleared (G1.5).

    The repository stamps with the single clock, so no instant is passed in.
    """
    if goal.first_reached_at is not None or not reached(progress, goal.target_amount):
        return goal
    return goals_repo.stamp_first_reached(conn, user_id, goal.id)


def edit_limit(conn: sqlite3.Connection, user_id: int, allocation: GoalAllocation) -> int:
    """The largest amount an edit of ``allocation`` accepts, account currency, never negative.

    An allocate row: the account's free balance with this row counted back. A release row:
    what the goal holds on the account with this row counted back (the ``held`` aside).
    """
    if allocation.amount > 0:
        free = accounts_svc.goal_figures(conn, user_id, allocation.account_id)[
            allocation.account_id
        ].free_minor
        return max(free + allocation.amount, 0)
    held = _held(conn, user_id, allocation.goal_id, allocation.account_id)
    return max(held - allocation.amount, 0)
