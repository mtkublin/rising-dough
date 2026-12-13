"""Starter persistence entities and the milestone enum (requirements section 12.2 S1.3-S1.6)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum


class Milestone(StrEnum):
    """The 14 one-time milestones of S1.5 (stored as plaintext text, never renamed)."""

    FIRST_ACCOUNT = "first_account"
    FIRST_CATEGORY = "first_category"
    FIRST_ENTRY = "first_entry"
    FIRST_RECURRING_RULE = "first_recurring_rule"
    FIRST_PLANNED_PAYMENT = "first_planned_payment"
    FIRST_BUDGET = "first_budget"
    FIRST_RECONCILIATION = "first_reconciliation"
    FIRST_GOAL = "first_goal"
    FIRST_ALLOCATION = "first_allocation"
    FIRST_PASSKEY = "first_passkey"
    FIRST_GOAL_REACHED = "first_goal_reached"
    FIRST_PERIOD_WITHIN_BUDGET = "first_period_within_budget"
    FIRST_NO_SPEND_CHECKIN = "first_no_spend_checkin"
    FOUR_HEALTHY_WEEKS = "four_healthy_weeks"


@dataclass(frozen=True, slots=True, kw_only=True)
class StarterMilestone:
    """Persisted milestone row. ``retro`` marks a launch-time retroactive unlock (S1.6)."""

    id: int
    user_id: int
    milestone: Milestone
    unlocked_at: datetime
    retro: bool
    announced_at: datetime | None
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None


@dataclass(frozen=True, slots=True, kw_only=True)
class StarterCheckin:
    """A "nothing to log" check-in for the naive date ``day``; undo is a soft delete."""

    id: int
    user_id: int
    day: date
    created_at: datetime
    deleted_at: datetime | None


@dataclass(frozen=True, slots=True, kw_only=True)
class StarterStateRow:
    """UI bookkeeping only, never health (S1.6); one row per user."""

    user_id: int
    launched_at: datetime | None
    welcomed_at: datetime | None
    last_seen_feed_at: datetime | None


@dataclass(frozen=True, slots=True, kw_only=True)
class StarterBadgeSnapshot:
    """Derived header badge state, valid while ``fingerprint`` matches its sources (#721)."""

    user_id: int
    fingerprint: str
    state: str
    fed: bool
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class BudgetBaseline:
    """Write-once resolved budget (minor units, 0 when none) before the first change (S1.4)."""

    id: int
    user_id: int
    year: int
    month: int
    category_id: int
    amount: int
    created_at: datetime
