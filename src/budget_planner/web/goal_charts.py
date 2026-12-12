"""Goal detail net-worth bars: server-built SVG geometry (T-GS06d, ADR-0123).

Follows the handoff ``pages/goals/detail--networth.html`` chart: one rounded bar per month from
"now" to the deadline month and a dashed line at the target. Every coordinate is a ready string
(``charts.svg_number``), so the template only prints. Pure: no I/O, no clock.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from budget_planner.domain.money import major_float
from budget_planner.web.charts import svg_number as _fmt

_GOAL_WIDTH = 720.0
_GOAL_BASE_Y = 260.0
_GOAL_TOP_Y = 42.0
_GOAL_LABEL_Y = 278.0
_GOAL_MIN_LABEL_GAP = 40.0
_GOAL_BAR_GAP = 12.0
_GOAL_PITCH = 60.0  # the board's month pitch: 48 px pill bars in 60 px
_GOAL_CAP = 12.0  # the flat base cap under each pill bar


@dataclass(frozen=True, slots=True)
class GoalChartBar:
    """One month bar of the goal chart (classes and coordinates as ready strings)."""

    css: str
    label_css: str
    x: str
    y: str
    width: str
    height: str
    radius: str
    label: str
    label_x: str
    cap_y: str
    cap_height: str


@dataclass(frozen=True, slots=True)
class GoalNetWorthChart:
    """Bars up to the deadline with a dashed target line (all coordinates as strings)."""

    view_box: str
    width: str
    base_y: str
    label_y: str
    target_y: str
    target_label_y: str
    target_text: str
    note_text: str
    note_x: str
    note_y: str
    aria_label: str
    bars: tuple[GoalChartBar, ...]


_GOAL_BAR_CSS = (
    "rd-gchart__now",
    "rd-gchart__forecast",
    "rd-gchart__forecast rd-gchart__forecast--end",
)
_GOAL_LABEL_CSS = ("rd-gchart__label--now", "", "rd-gchart__label--strong")


def _goal_bars(labels: Sequence[str], ys: Sequence[float], slot: float) -> tuple[GoalChartBar, ...]:
    """One bar per month: the first is "now", the last is the deadline month."""
    every = 1
    while every * slot < _GOAL_MIN_LABEL_GAP:
        every += 1
    width = max(slot - _GOAL_BAR_GAP, 2.0)
    cap = _GOAL_BASE_Y - _GOAL_CAP
    last = len(labels) - 1
    bars: list[GoalChartBar] = []
    for i, (label, y) in enumerate(zip(labels, ys, strict=True)):
        x = i * slot
        kind = 0 if i == 0 else (2 if i == last else 1)
        bars.append(
            GoalChartBar(
                css=_GOAL_BAR_CSS[kind],
                label_css=_GOAL_LABEL_CSS[kind],
                x=_fmt(x),
                y=_fmt(y),
                width=_fmt(width),
                height=_fmt(_GOAL_BASE_Y - y),
                radius=_fmt(min(width / 2, 24.0)),
                label=label if i % every == 0 or i == last else "",
                label_x=_fmt(x + width / 2),
                cap_y=_fmt(max(cap, y)),
                cap_height=_fmt(min(_GOAL_CAP, _GOAL_BASE_Y - y)),
            )
        )
    return tuple(bars)


def goal_networth(
    months: Sequence[tuple[str, int]],
    target: int,
    currency: str,
    *,
    target_text: str,
    note_text: str,
    aria_label: str,
) -> GoalNetWorthChart:
    """Bars for ``months`` (label, minor balance; the first is "now") and the target line.

    The y scale runs from zero to the larger of the target and the highest balance, so the
    dashed target line sits at or above every bar.
    """
    values = [major_float(v, currency) for _, v in months]
    goal = major_float(target, currency)
    top = max([goal, *values]) or 1.0

    def y_of(value: float) -> float:
        return _GOAL_BASE_Y - max(value, 0.0) / top * (_GOAL_BASE_Y - _GOAL_TOP_Y)

    count = max(len(months), 1)
    slot = min(_GOAL_PITCH, _GOAL_WIDTH / count)
    target_y = y_of(goal)
    return GoalNetWorthChart(
        view_box=f"0 -24 {_fmt(_GOAL_WIDTH)} 310",
        width=_fmt(_GOAL_WIDTH),
        base_y=_fmt(_GOAL_BASE_Y),
        label_y=_fmt(_GOAL_LABEL_Y),
        target_y=_fmt(target_y),
        target_label_y=_fmt(target_y - 8.0),
        target_text=target_text,
        note_text=note_text,
        note_x=_fmt((count - 1) * slot - 2.0),
        note_y=_fmt((y_of(values[-1]) if values else _GOAL_BASE_Y) + 14.0),
        aria_label=aria_label,
        bars=_goal_bars([label for label, _ in months], [y_of(v) for v in values], slot),
    )
