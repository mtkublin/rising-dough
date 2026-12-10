"""Pure parts of a recurring promotion: edit DTO, skipped-occurrence error, override merge.

Split from ``services/recurring.py`` (G25 size); ``recurring`` re-exports the public names.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from budget_planner.domain.enums import OverrideState
from budget_planner.domain.recurring import RecurringOverride, RecurringRule


@dataclass(frozen=True, slots=True)
class PromotionEdits:
    """Explicit per-call overrides merged on top of override + default values."""

    operation_date: dt.date | None = None
    amount_minor: int | None = None
    description: str | None = None


class CannotPromoteSkippedError(RuntimeError):
    """Raised when the next-due occurrence has a ``state=skipped`` override.

    The user must first delete the override (or wait for next_due to
    advance via ``skip_and_advance``) before promoting the rule.
    """


def apply_override(
    match: RecurringOverride | None,
    rule: RecurringRule,
    *,
    amount: int,
    description: str,
    due_date: dt.date,
) -> tuple[int, str, dt.date]:
    """Merge an ``overridden`` row over the rule defaults; a ``skipped`` one cannot promote."""
    if match is None:
        return amount, description, due_date
    if match.state is OverrideState.SKIPPED:
        raise CannotPromoteSkippedError(rule.id)
    return (
        amount if match.amount_override is None else match.amount_override,
        description if match.description_override is None else match.description_override,
        due_date if match.date_override is None else match.date_override,
    )


__all__ = ["CannotPromoteSkippedError", "PromotionEdits", "apply_override"]
