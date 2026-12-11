"""Goal and goal-allocation entities and DTOs (requirements section 12.1, ADR-0160)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum


class GoalKind(StrEnum):
    """Goal kind; matches the CHECK in ``migrations/0021_goals.sql``. Immutable per goal."""

    ENVELOPE = "envelope"
    NET_WORTH = "net_worth"


@dataclass(frozen=True, slots=True, kw_only=True)
class Goal:
    """Persisted goal row. ``target_amount`` is positive minor units of ``currency``."""

    id: int
    user_id: int
    kind: GoalKind
    name: str
    name_bidx: str | None
    target_amount: int
    currency: str
    deadline: date | None
    color: str | None
    note: str | None
    sort_order: int
    first_reached_at: datetime | None
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None


@dataclass(frozen=True, slots=True, kw_only=True)
class NewGoal:
    """Insertable fields for a new goal."""

    kind: GoalKind
    name: str
    target_amount: int
    currency: str
    deadline: date | None = None
    color: str | None = None
    note: str | None = None
    sort_order: int = 0
    name_bidx: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class GoalAllocation:
    """Persisted allocation event; ``amount`` is SIGNED minor units (allocate +, release -)."""

    id: int
    user_id: int
    goal_id: int
    account_id: int
    op_date: date
    amount: int
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None


@dataclass(frozen=True, slots=True, kw_only=True)
class NewGoalAllocation:
    """Insertable fields for a new allocation event."""

    goal_id: int
    account_id: int
    op_date: date
    amount: int
