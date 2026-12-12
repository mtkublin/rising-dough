"""Pure goal progress, free balance and reached tests (requirements G1.4-G1.8, ADR-0021)."""

from __future__ import annotations

from collections.abc import Callable, Iterable

from budget_planner.domain.goals import GoalAllocation

# Maps one allocation event (signed ``amount`` in its account's currency) to signed minor units
# of the goal currency. The caller builds it from the FX owner (``services.fx.converter_for``).
type AllocationConverter = Callable[[GoalAllocation], int]


def envelope_progress(
    allocations: Iterable[GoalAllocation], to_goal_ccy: AllocationConverter
) -> int:
    """Sum of allocate (+) and release (-) events in the goal currency (minor units)."""
    return sum(to_goal_ccy(a) for a in allocations)


def free_balance(balance: int, allocated: int) -> int:
    """Account balance not earmarked by goals; negative when over-allocated."""
    return balance - allocated


def over_allocation(balance: int, allocated: int) -> int:
    """How far ``allocated`` exceeds ``balance``; 0 when not over or nothing is allocated.

    A negative balance alone (an overdrawn asset with no earmark) is not an over-allocation.
    """
    if allocated <= 0:
        return 0
    return max(0, allocated - balance)


def reached(progress: int, target: int) -> bool:
    """Whether ``progress`` has met the goal ``target``."""
    return progress >= target
