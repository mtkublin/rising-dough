"""Goal CRUD service: create, edit, reorder, delete, bring back (G1.1, G1.2, G1.8, G1.9).

Routers call one entry point (ADR-0142). Today comes in as an argument (ADR-0140).
Validation failures raise :class:`ValidationError` with field names and change nothing;
a goal that is not the caller's raises :class:`NotFoundError`.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from datetime import date

from budget_planner.domain.errors import NotFoundError, ValidationError
from budget_planner.domain.goals import Goal, GoalKind, NewGoal, NewGoalAllocation
from budget_planner.domain.periods import clamp_day, shift_month
from budget_planner.repositories import goal_allocations as allocations_repo, goals as goals_repo
from budget_planner.repositories._shared import transaction as db_transaction

MAX_NET_WORTH_MONTHS = 60
"""A net-worth deadline is at most today + 60 months (G1.2)."""


def _latest_deadline(today: date) -> date:
    year, month = shift_month(today.year, today.month, MAX_NET_WORTH_MONTHS)
    return clamp_day(year, month, today.day)


def _name_taken(
    conn: sqlite3.Connection, user_id: int, name: str, *, exclude_id: int | None = None
) -> bool:
    wanted = name.casefold()
    return any(
        g.name.casefold() == wanted and g.id != exclude_id
        for g in goals_repo.list_goals(conn, user_id, include_archived=True)
    )


def _goal_errors(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    kind: GoalKind,
    name: str,
    target_amount: int,
    deadline: date | None,
    today: date,
    deadline_changed: bool,
    exclude_id: int | None = None,
) -> dict[str, str]:
    errors: dict[str, str] = {}
    if not name:
        errors["name"] = "Name is required"
    elif _name_taken(conn, user_id, name, exclude_id=exclude_id):
        errors["name"] = "You already have a goal with this name"
    if target_amount <= 0:
        errors["target_amount"] = "Target must be greater than zero"
    if deadline is None:
        if kind is GoalKind.NET_WORTH:
            errors["deadline"] = "A net-worth goal needs a deadline"
    elif deadline_changed and deadline < today:
        errors["deadline"] = "Deadline cannot be in the past"
    elif kind is GoalKind.NET_WORTH and deadline > _latest_deadline(today):
        errors["deadline"] = f"Deadline is at most {MAX_NET_WORTH_MONTHS} months away"
    return errors


def owned_goal(conn: sqlite3.Connection, user_id: int, goal_id: int) -> Goal:
    """The caller's live goal; :class:`NotFoundError` otherwise."""
    goal = goals_repo.get_goal(conn, user_id, goal_id)
    if goal is None:
        raise NotFoundError("goal", goal_id)
    return goal


def has_allocations(conn: sqlite3.Connection, user_id: int, goal_id: int) -> bool:
    """Whether the caller's goal has live allocation events (its kind is then fixed in the form)."""
    owned_goal(conn, user_id, goal_id)
    return bool(allocations_repo.list_for_goal(conn, user_id, goal_id))


def _next_sort_order(conn: sqlite3.Connection, user_id: int, *, skip_id: int | None = None) -> int:
    live = goals_repo.list_goals(conn, user_id, include_archived=True)
    return max((g.sort_order for g in live if g.id != skip_id), default=-1) + 1


def create_goal(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    kind: GoalKind,
    name: str,
    target_amount: int,
    currency: str,
    deadline: date | None,
    color: str | None,
    note: str | None,
    today: date,
) -> Goal:
    """Create a goal at the end of the live order."""
    name = name.strip()
    errors = _goal_errors(
        conn,
        user_id,
        kind=kind,
        name=name,
        target_amount=target_amount,
        deadline=deadline,
        today=today,
        deadline_changed=True,
    )
    if errors:
        raise ValidationError(errors)
    with db_transaction(conn):
        return goals_repo.insert_goal(
            conn,
            user_id,
            NewGoal(
                kind=kind,
                name=name,
                target_amount=target_amount,
                currency=currency,
                deadline=deadline,
                color=color,
                note=note,
                sort_order=_next_sort_order(conn, user_id),
            ),
        )


def edit_goal(
    conn: sqlite3.Connection,
    user_id: int,
    goal_id: int,
    *,
    name: str,
    target_amount: int,
    deadline: date | None,
    color: str | None,
    note: str | None,
    today: date,
    kind: GoalKind | None = None,
    currency: str | None = None,
) -> Goal:
    """Edit name, target, deadline, colour and note; ``kind`` / ``currency`` are immutable."""
    goal = owned_goal(conn, user_id, goal_id)
    name = name.strip()
    errors = _goal_errors(
        conn,
        user_id,
        kind=goal.kind,
        name=name,
        target_amount=target_amount,
        deadline=deadline,
        today=today,
        deadline_changed=deadline != goal.deadline,
        exclude_id=goal.id,
    )
    if kind is not None and kind is not goal.kind:
        errors["kind"] = "Kind cannot be changed"
    if currency is not None and currency != goal.currency:
        errors["currency"] = "Currency cannot be changed"
    if errors:
        raise ValidationError(errors)
    return goals_repo.update_goal(
        conn,
        user_id,
        goal_id,
        {
            "name": name,
            "target_amount": target_amount,
            "deadline": deadline,
            "color": color,
            "note": note,
        },
    )


def reorder_goals(conn: sqlite3.Connection, user_id: int, ordered_ids: Sequence[int]) -> None:
    """Store ``sort_order`` 0..n-1 in the given order; a foreign id raises and changes nothing."""
    try:
        goals_repo.set_sort_orders(conn, user_id, ordered_ids)
    except LookupError as exc:
        raise NotFoundError("goal", ",".join(map(str, ordered_ids))) from exc


def delete_goal(conn: sqlite3.Connection, user_id: int, goal_id: int) -> None:
    """Soft-delete the goal and its live allocations in one transaction (G1.8)."""
    owned_goal(conn, user_id, goal_id)
    with db_transaction(conn):
        for allocation in allocations_repo.list_for_goal(conn, user_id, goal_id):
            allocations_repo.soft_delete(conn, user_id, allocation.id)
        goals_repo.soft_delete_goal(conn, user_id, goal_id)


def unarchive_goal(conn: sqlite3.Connection, user_id: int, goal_id: int) -> Goal:
    """Bring an archived goal back at the end of the live order; no allocation is written."""
    goal = owned_goal(conn, user_id, goal_id)
    if goal.archived_at is None:
        return goal
    with db_transaction(conn):
        return goals_repo.unarchive_goal(
            conn, user_id, goal_id, _next_sort_order(conn, user_id, skip_id=goal_id)
        )


def archive_goal(conn: sqlite3.Connection, user_id: int, goal_id: int, today: date) -> Goal:
    """Archive; release what the goal still holds, one dated row per account (G1.8).

    Rows and ``archived_at`` land in one transaction, so an archived goal never earmarks money.
    """
    goal = owned_goal(conn, user_id, goal_id)
    if goal.archived_at is not None:
        return goal
    with db_transaction(conn):
        held = allocations_repo.sums_by_goal_account(conn, user_id)
        for (held_goal, account_id), total in sorted(held.items()):
            if held_goal == goal_id and total > 0:
                allocations_repo.insert(
                    conn,
                    user_id,
                    NewGoalAllocation(
                        goal_id=goal_id, account_id=account_id, op_date=today, amount=-total
                    ),
                )
        return goals_repo.archive_goal(conn, user_id, goal_id)
