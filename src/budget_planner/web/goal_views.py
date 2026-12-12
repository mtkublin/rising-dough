"""Plan > Goals tab view model: rows, status lines, hero note, row menus (T-GS06c, G1.9).

Turns ``services.goal_views.GoalsOverview`` into display strings for
``pages/plan/goals.html``. Every amount is read from the service view; this module only
formats (``domain.money``) and words the status line, so the template does no arithmetic.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date

from budget_planner.domain.goal_projection import ProjectionStatus
from budget_planner.domain.goals import GoalKind
from budget_planner.domain.money import format_figure, percent_of, round_div
from budget_planner.services.goal_views import GoalProgressView, GoalsOverview
from budget_planner.web import view_models
from budget_planner.web.paths import GOALS_PATH

BAR_CELLS = 10
ORDER_URL = f"{GOALS_PATH}/order"

MenuItem = dict[str, object]


@dataclass(frozen=True, slots=True, kw_only=True)
class GoalRow:
    """One goal row: ids, display strings, status line and the ⋮ menu."""

    id: int
    name: str
    color: str
    url: str
    kind_line: str
    bar_fill: str
    bar_warn: str
    bar_rest: str
    bar_label: str
    saved: str
    target: str
    percent: str
    status_main: str
    status_detail: str
    reached: bool
    menu_id: str
    menu_title: str
    menu_sub: str
    menu_items: tuple[MenuItem, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class GoalsTabView:
    """The tab: hero figure and note, live rows, archived rows."""

    base_currency: str
    set_aside_base: int
    hero_note: str
    single: bool
    live: tuple[GoalRow, ...]
    archived: tuple[GoalRow, ...]


def _count_label(count: int, singular: str, plural: str) -> str:
    return f"{count} {singular if count == 1 else plural}"


def _kind_word(kind: GoalKind) -> str:
    return "envelope" if kind is GoalKind.ENVELOPE else "net worth"


def _day(day: date) -> str:
    return f"{view_models.day_month(day)} {day.year}"


def _month_year(day: date) -> str:
    return f"{view_models.MONTH_SHORT[day.month - 1].lower()} {day.year}"


def _cells(percent: int) -> int:
    return round_div(min(percent, 100) * BAR_CELLS, 100)


def _block_bar(percent: int, unbacked_percent: int = 0) -> tuple[str, str, str]:
    """Filled, unbacked (``▒``, part of the saved cells) and empty block cells of the bar."""
    saved = _cells(percent)
    fill = _cells(max(percent - unbacked_percent, 0))
    return "█" * fill, "▒" * (saved - fill), "░" * (BAR_CELLS - saved)


def _kind_line(view: GoalProgressView) -> str:
    goal = view.goal
    when = f"by {_day(goal.deadline)}" if goal.deadline else "no deadline"
    return f"{_kind_word(goal.kind)} · {when}"


def _over_detail(view: GoalProgressView) -> str:
    """One account is named with its overshoot; several are counted (G1.5)."""
    accounts = view.over_accounts
    if len(accounts) == 1:
        only = accounts[0]
        return f"{only.name} is over-allocated by {format_figure(only.over_by, only.currency)}"
    return f"{len(accounts)} accounts are over-allocated"


def _status(view: GoalProgressView) -> tuple[str, str]:
    """Main and detail text of the status line."""
    goal = view.goal
    ccy = goal.currency
    if view.unbacked:
        return (
            f"▲ {format_figure(view.unbacked_amount, ccy)} unbacked ▒",
            f"{_over_detail(view)} · release or top up",
        )
    if view.status is ProjectionStatus.REACHED:
        if goal.kind is GoalKind.NET_WORTH:
            return "✓ reached", "net worth is at or above the target"
        over = view.progress - goal.target_amount
        head = f"{format_figure(over, ccy)} over target" if over > 0 else "target met"
        return "✓ reached", f"{head} · release it any time"
    if goal.kind is GoalKind.NET_WORTH:
        return _balance_status(view)
    return _envelope_status(view)


def _balance_status(view: GoalProgressView) -> tuple[str, str]:
    ccy = view.goal.currency
    if view.status is ProjectionStatus.BEHIND and view.monthly_gap is not None:
        return (
            "◐ behind",
            f"about {format_figure(view.monthly_gap, ccy)} more a month makes it",
        )
    if view.status is ProjectionStatus.ON_TRACK and view.projected is not None:
        return (
            "● on track",
            f"projected {format_figure(view.projected, ccy)} by the deadline",
        )
    return "→ estimate", "no forecast for the deadline yet"


def _envelope_status(view: GoalProgressView) -> tuple[str, str]:
    ccy = view.goal.currency
    required = view.required_per_month
    if view.status is ProjectionStatus.BEHIND and required is not None:
        return (
            "◐ behind",
            f"save about {format_figure(required, ccy)} a month to make it",
        )
    if view.status is ProjectionStatus.ON_TRACK and required is not None:
        return (
            "● on track",
            f"about {format_figure(required, ccy)} a month keeps it that way",
        )
    if view.status is ProjectionStatus.ESTIMATE and view.eta is not None and view.pace:
        return (
            f"→ about {_month_year(view.eta)}",
            f"at your recent pace, ~{format_figure(view.pace, ccy)} a month",
        )
    if view.progress == 0:
        return "○ ready when you are", "allocate from an account to start"
    return "○ no recent saving", "no date until saving picks up"


def _menu_sub(view: GoalProgressView) -> str:
    goal = view.goal
    return (
        f"{_kind_word(goal.kind)} · {format_figure(view.progress, goal.currency)} of "
        f"{format_figure(goal.target_amount, goal.currency)} {goal.currency}"
    )


def _dialog(label: str, goal_id: int, action: str, *, danger: bool = False) -> MenuItem:
    url = f"{GOALS_PATH}/{goal_id}/{action}"
    item: MenuItem = {"label": label, "hx_get": url, "href": url}
    if danger:
        item["danger"] = True
    return item


def _move(label: str, ids: list[int], at: int, step: int) -> MenuItem:
    target = at + step
    if not 0 <= target < len(ids):
        return {"label": label, "disabled": True}
    order = ids.copy()
    order[at], order[target] = order[target], order[at]
    return {
        "label": label,
        "hx_post": ORDER_URL,
        "hx_vals": '{"order": "' + ",".join(str(i) for i in order) + '"}',
    }


def _live_menu(view: GoalProgressView, ids: list[int], at: int) -> tuple[MenuItem, ...]:
    gid = view.goal.id
    items: list[MenuItem] = [_dialog("edit", gid, "edit")]
    if view.goal.kind is GoalKind.ENVELOPE:
        items += [_dialog("allocate", gid, "allocate"), _dialog("release", gid, "release")]
    items += [
        {"sep": True},
        _move("move up", ids, at, -1),
        _move("move down", ids, at, 1),
        {"sep": True},
        _dialog("archive", gid, "archive"),
        _dialog("delete", gid, "delete", danger=True),
    ]
    return tuple(items)


def _archived_menu(view: GoalProgressView) -> tuple[MenuItem, ...]:
    gid = view.goal.id
    return (
        {"label": "bring back", "hx_post": f"{GOALS_PATH}/{gid}/unarchive"},
        _dialog("delete", gid, "delete", danger=True),
    )


def _tab_goal_row(view: GoalProgressView, menu: tuple[MenuItem, ...]) -> GoalRow:
    goal = view.goal
    unbacked_pct = percent_of(view.unbacked_amount, goal.target_amount)
    fill, warn, rest = _block_bar(view.percent, unbacked_pct)
    main, detail = _status(view)
    label = f"{view.percent} percent saved" + (", target reached" if view.is_reached else "")
    if view.unbacked:
        label += f", {format_figure(view.unbacked_amount, goal.currency)} unbacked"
    return GoalRow(
        id=goal.id,
        name=goal.name,
        color=goal.color or "",
        url=f"{GOALS_PATH}/{goal.id}",
        kind_line=_kind_line(view),
        bar_fill=fill,
        bar_warn=warn,
        bar_rest=rest,
        bar_label=label,
        saved=format_figure(view.progress, goal.currency),
        target=format_figure(goal.target_amount, goal.currency),
        percent=f"{view.percent}%",
        status_main=main,
        status_detail=detail,
        reached=view.status is ProjectionStatus.REACHED and not view.unbacked,
        menu_id=f"goal-menu-{goal.id}",
        menu_title=goal.name,
        menu_sub=_menu_sub(view),
        menu_items=menu,
    )


def _archived_row(view: GoalProgressView) -> GoalRow:
    goal = view.goal
    row = _tab_goal_row(view, _archived_menu(view))
    when = goal.archived_at.date() if goal.archived_at else None
    kind = f"{_kind_word(goal.kind)} · archived {_day(when)}" if when else _kind_line(view)
    if goal.first_reached_at is not None:
        main = "✓ reached, then released"
    else:
        main = "○ set down · money released"
    return replace(row, kind_line=kind, status_main=main, status_detail="", reached=False)


def _hero_counts(live: tuple[GoalProgressView, ...]) -> list[str]:
    parts = [_count_label(len(live), "goal", "goals")]
    envelopes = sum(v.goal.kind is GoalKind.ENVELOPE for v in live)
    if envelopes:
        parts.append(_count_label(envelopes, "envelope", "envelopes"))
    for count, text in (
        (sum(v.is_reached for v in live), "reached"),
        (sum(v.unbacked for v in live), "unbacked"),
    ):
        if count:
            parts.append(f"{count} {text}")
    return parts


def hero_note(overview: GoalsOverview) -> str:
    """The line under the figure: counts, then the net-worth goal's progress (G1.9)."""
    live = overview.live
    if not live:
        return "no goals yet"
    net_worth = next((v for v in live if v.goal.kind is GoalKind.NET_WORTH), None)
    if overview.set_aside_base == 0 and net_worth is None:
        return f"{_count_label(len(live), 'goal', 'goals')} · nothing set aside yet"
    parts = _hero_counts(live)
    if net_worth is not None:
        ccy = net_worth.goal.currency
        parts.append(
            f"net worth {format_figure(net_worth.progress, ccy)} of "
            f"{format_figure(net_worth.goal.target_amount, ccy)}"
        )
    return " · ".join(parts)


def goals_tab(overview: GoalsOverview) -> GoalsTabView:
    """Display model of the Goals tab for ``overview``."""
    ids = [v.goal.id for v in overview.live]
    return GoalsTabView(
        base_currency=overview.base_currency,
        set_aside_base=overview.set_aside_base,
        hero_note=hero_note(overview),
        single=len(overview.live) == 1,
        live=tuple(_tab_goal_row(v, _live_menu(v, ids, i)) for i, v in enumerate(overview.live)),
        archived=tuple(_archived_row(v) for v in overview.archived),
    )
