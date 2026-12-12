"""Exact-value tests for pure goal progress and free balance (T-GS02)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

from budget_planner.domain.goal_progress import (
    envelope_progress,
    free_balance,
    over_allocation,
    reached,
)
from budget_planner.domain.goals import GoalAllocation

_TS = datetime(2026, 1, 1, tzinfo=UTC)
_CCY = {1: "PLN", 2: "EUR"}


def _alloc(account_id: int, amount: int) -> GoalAllocation:
    return GoalAllocation(
        id=1,
        user_id=1,
        goal_id=1,
        account_id=account_id,
        op_date=date(2026, 1, 1),
        amount=amount,
        created_at=_TS,
        updated_at=_TS,
        deleted_at=None,
    )


def _to_pln(a: GoalAllocation) -> int:
    """Fake converter: EUR at 4.30 into PLN (both 2 decimals)."""
    if _CCY[a.account_id] == "PLN":
        return a.amount
    return int(Decimal(a.amount) * Decimal("4.30"))


def test_progress_mixed_currencies() -> None:
    assert envelope_progress([_alloc(1, 500_000), _alloc(2, 100_000)], _to_pln) == 930_000


def test_release_lowers_progress() -> None:
    events = [_alloc(1, 500_000), _alloc(2, 100_000), _alloc(1, -200_000)]
    assert envelope_progress(events, _to_pln) == 730_000


def test_progress_empty() -> None:
    assert envelope_progress([], _to_pln) == 0


def test_free_balance_and_over_allocation() -> None:
    assert free_balance(2_500_000, 2_800_000) == -300_000
    assert over_allocation(2_500_000, 2_800_000) == 300_000


def test_not_over_allocated() -> None:
    assert free_balance(2_500_000, 1_000_000) == 1_500_000
    assert over_allocation(2_500_000, 1_000_000) == 0


def test_negative_balance_without_allocation_is_not_over_allocated() -> None:
    assert free_balance(-660_115, 0) == -660_115
    assert over_allocation(-660_115, 0) == 0
    assert over_allocation(-660_115, -5_000) == 0  # net releases are no earmark either
    assert over_allocation(-660_115, 1_000) == 661_115  # an earmark on an overdrawn asset is over


def test_reached_boundary() -> None:
    assert reached(1_000_000, 1_000_000) is True
    assert reached(999_999, 1_000_000) is False
