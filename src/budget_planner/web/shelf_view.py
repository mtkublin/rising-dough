"""Plan > Goals tab: the bakery shelf view model (requirements G1.13).

Turns ``services.shelf.Loaf`` rows into display strings and shelves of at most
``LOAVES_PER_SHELF`` loaves, so the template only loops.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from budget_planner.domain.shelf import LOAVES_PER_SHELF
from budget_planner.services.shelf import Loaf
from budget_planner.web import view_models

EMPTY_LEAD = "The shelf is ready."
EMPTY_REST = "Reach a goal and its loaf comes out here."


@dataclass(frozen=True, slots=True, kw_only=True)
class LoafView:
    """One loaf button: drawing, goal colour, accessible label and tip text."""

    shape: str
    color: str
    label: str
    tip: str
    is_new: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class ShelfView:
    """The shelf block: heading count and the shelves, loaves newest first."""

    count_label: str
    shelves: tuple[tuple[LoafView, ...], ...]


def _reached(loaf: Loaf) -> str:
    day = loaf.reached_on
    month = view_models.MONTH_SHORT[day.month - 1].lower()
    return f"{day.day:02d} {month} {day.year}"


def _loaf_view(loaf: Loaf) -> LoafView:
    when = _reached(loaf)
    return LoafView(
        shape=loaf.shape,
        color=loaf.color,
        label=f"{loaf.name}, reached {when}",
        tip=f"{loaf.name} · {when}",
        is_new=loaf.is_new,
    )


def _loaves_label(count: int) -> str:
    if count == 0:
        return "nothing baked yet"
    return f"{count} {'loaf' if count == 1 else 'loaves'}"


def shelf_view(loaves: Sequence[Loaf]) -> ShelfView:
    """Display model of the shelf: ``2 loaves``, shelves of ``LOAVES_PER_SHELF``."""
    views = [_loaf_view(loaf) for loaf in loaves]
    count = len(views)
    return ShelfView(
        count_label=_loaves_label(count),
        shelves=tuple(
            tuple(views[i : i + LOAVES_PER_SHELF]) for i in range(0, count, LOAVES_PER_SHELF)
        ),
    )
