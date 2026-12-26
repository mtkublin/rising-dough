"""A pin's `needs` fact and the readiness of a page tour (#784, spec guide-rework D12).

Split out of `guide_view` (file size, G25), which re-exports them. Pure: no I/O.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import date
from types import MappingProxyType
from typing import Final

from budget_planner.domain import guide
from budget_planner.web import guide_copy as copy

_TWO: Final = 2  # a formula reads another rule


def _after_period(facts: guide.GuideFacts, day: date) -> bool:
    return facts.period is not None and day > facts.period.last_day


# A pin's `needs` fact (guide_copy.PinCopy.needs): the point shows only while it holds, so no
# point targets an element the page does not draw (spec guide-rework D12).
PIN_NEEDS: Final[Mapping[str, Callable[[guide.GuideFacts], bool]]] = MappingProxyType(
    {
        "page": lambda _f: True,  # the page always draws it (the budget hero, the forecast)
        "transfer": lambda f: f.transit_entries >= 1,
        "anchor_choice": lambda f: f.anchor_choice is not None,
        "rule": lambda f: f.active_recurring_income + f.recurring_expense_rules >= 1,
        "pay_rule": lambda f: f.active_recurring_income >= 1,
        "bill_rule": lambda f: f.recurring_expense_rules >= 1,
        "two_rules": lambda f: f.active_recurring_income + f.recurring_expense_rules >= _TWO,
        "goal": lambda f: f.goals >= 1,
        "set_aside": lambda f: f.goal_allocations > 0,
        "over_held": lambda f: f.over_allocated_accounts > 0,
        # the Upcoming row of the step's own item is on the page (not in a later period, #813)
        "planned_row": lambda f: f.planned is not None and not _after_period(f, f.planned.due),
        "bill_row": lambda f: (
            f.bill_rule is not None and not _after_period(f, f.bill_rule.next_due)
        ),
    }
)


def tour_pin_copy(tour: copy.PageTourCopy) -> tuple[copy.PinCopy, ...]:
    """The points of a page tour: its own, or its step's (a point shown both while doing and once
    done is one point of the tour)."""
    if tour.pins:
        return tour.pins
    text = copy.STEP_COPY[tour.step]
    return tuple({p.target: p for p in (*text.pins, *text.done_pins)}.values())


def pins_ready(tour: copy.PageTourCopy, facts: guide.GuideFacts) -> bool:
    """At least half of the tour's points have the fact they point at (a point without a `needs`
    always has it): the readiness of a first-visit tour (#784)."""
    pins = tour_pin_copy(tour)
    shown = sum(1 for p in pins if not p.needs or PIN_NEEDS[p.needs](facts))
    return shown * 2 >= len(pins)
