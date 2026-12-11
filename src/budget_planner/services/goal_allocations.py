"""Goal allocation service: allocate, release, edit, delete, first-reached stamp (G1.3-G1.8).

An allocation earmarks asset-account money for an envelope goal without writing a
transaction. Callers pass positive amounts; rows store allocate (+) and release (-).
Every rejection raises :class:`ValidationError` (or :class:`NotFoundError`) before any
write. Today and instants come in as arguments (ADR-0140).
"""

from __future__ import annotations

import sqlite3
from datetime import date

from budget_planner.domain.accounts import Account
from budget_planner.domain.errors import NotFoundError, ValidationError
from budget_planner.domain.goal_progress import free_balance, reached
from budget_planner.domain.goals import Goal, GoalAllocation, GoalKind, NewGoalAllocation
from budget_planner.domain.money import format_money
from budget_planner.repositories import (
    accounts as accounts_repo,
    goal_allocations as allocations_repo,
    goals as goals_repo,
)
from budget_planner.repositories._shared import transaction as db_transaction
from budget_planner.services.balance import derive_balance


def _reject(field: str, message: str) -> ValidationError:
    return ValidationError({field: message})


def _live_goal(conn: sqlite3.Connection, user_id: int, goal_id: int) -> Goal:
    goal = goals_repo.get_goal(conn, user_id, goal_id)
    if goal is None:
        raise NotFoundError("goal", goal_id)
    return goal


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


def _allocated_on(conn: sqlite3.Connection, user_id: int, account_id: int) -> int:
    return sum(a.amount for a in allocations_repo.list_for_account(conn, user_id, account_id))


def _held(conn: sqlite3.Connection, user_id: int, goal_id: int, account_id: int) -> int:
    return allocations_repo.sums_by_goal_account(conn, user_id).get((goal_id, account_id), 0)


def _check_free(
    conn: sqlite3.Connection, user_id: int, account: Account, amount: int, *, counted_back: int
) -> None:
    """Reject ``amount`` above the account's free balance (``counted_back`` re-added)."""
    balance = derive_balance(conn, user_id, account.id)
    free = free_balance(balance, _allocated_on(conn, user_id, account.id) - counted_back)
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


def allocate(
    conn: sqlite3.Connection,
    user_id: int,
    goal_id: int,
    account_id: int,
    amount: int,
    *,
    op_date: date,
) -> GoalAllocation:
    """Earmark ``amount`` (positive, account currency) of an asset account for an envelope goal."""
    goal = _live_goal(conn, user_id, goal_id)
    account = _owned_account(conn, user_id, account_id)
    _check_target(goal, account)
    _positive(amount)
    _check_free(conn, user_id, account, amount, counted_back=0)
    return allocations_repo.insert(
        conn,
        user_id,
        NewGoalAllocation(goal_id=goal_id, account_id=account_id, op_date=op_date, amount=amount),
    )


def release(
    conn: sqlite3.Connection,
    user_id: int,
    goal_id: int,
    account_id: int,
    amount: int,
    *,
    op_date: date,
) -> GoalAllocation:
    """Free ``amount`` (positive) the goal holds on the account; stored as ``-amount``."""
    goal = _live_goal(conn, user_id, goal_id)
    account = _owned_account(conn, user_id, account_id)
    _positive(amount)
    _check_held(goal, account, amount, _held(conn, user_id, goal_id, account_id))
    return allocations_repo.insert(
        conn,
        user_id,
        NewGoalAllocation(goal_id=goal_id, account_id=account_id, op_date=op_date, amount=-amount),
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
) -> GoalAllocation:
    """Change amount (positive) and date; the event kind and account never change."""
    goal = _live_goal(conn, user_id, goal_id)
    row = _owned_allocation(conn, user_id, goal_id, allocation_id)
    account = _owned_account(conn, user_id, row.account_id)
    _positive(amount)
    if row.amount > 0:
        _check_free(conn, user_id, account, amount, counted_back=row.amount)
        stored = amount
    else:
        held = _held(conn, user_id, goal_id, row.account_id) - row.amount
        _check_held(goal, account, amount, held)
        stored = -amount
    return allocations_repo.update(conn, user_id, allocation_id, op_date=op_date, amount=stored)


def delete_allocation(
    conn: sqlite3.Connection, user_id: int, goal_id: int, allocation_id: int
) -> None:
    """Soft-delete one allocation event."""
    _owned_allocation(conn, user_id, goal_id, allocation_id)
    with db_transaction(conn):
        allocations_repo.soft_delete(conn, user_id, allocation_id)


def stamp_reached_if_needed(
    conn: sqlite3.Connection, user_id: int, goal: Goal, progress: int
) -> Goal:
    """Stamp ``first_reached_at`` once when ``progress`` meets the target; never cleared (G1.5).

    The repository stamps with the single clock, so no instant is passed in.
    """
    if goal.first_reached_at is not None or not reached(progress, goal.target_amount):
        return goal
    return goals_repo.stamp_first_reached(conn, user_id, goal.id)
