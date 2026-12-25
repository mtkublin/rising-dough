"""Plan > Goals tab view model: rows, status lines, hero note, row menus (T-GS06c, G1.9).

Turns ``services.goal_views.GoalsOverview`` into display strings for
``pages/plan/goals.html``. Every amount is read from the service view; this module only
formats (``domain.money``) and words the status line, so the template does no arithmetic.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal

from budget_planner.domain.goal_projection import ProjectionStatus, months_left
from budget_planner.domain.goals import GoalKind
from budget_planner.domain.money import format_figure, percent_of, round_div
from budget_planner.services.goal_views import (
    AccountShare,
    GoalDetail,
    GoalProgressView,
    GoalsOverview,
    HistoryEntry,
)
from budget_planner.web import goal_charts, view_models
from budget_planner.web.paths import ALLOCATIONS_PATH, GOALS_PATH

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
    tour_first: bool = False  # the first live goal: slots 2, 3 (page tour, #351) and 6 (#778)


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
        over = format_figure(only.over_by, only.currency)
        return f"{only.name} has {over} more set aside than it holds"
    return f"{len(accounts)} accounts have more set aside than they hold"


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
        return "○ ready when you are", "set money aside from an account to start"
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
        items += [_dialog("set aside", gid, "allocate"), _dialog("release", gid, "release")]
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


def _flag_first_goal(rows: tuple[GoalRow, ...]) -> tuple[GoalRow, ...]:
    """Flag the first row, the one the page tour pins; no rows stay as they are."""
    return (replace(rows[0], tour_first=True), *rows[1:]) if rows else rows


def goals_tab(overview: GoalsOverview) -> GoalsTabView:
    """Display model of the Goals tab for ``overview``."""
    ids = [v.goal.id for v in overview.live]
    return GoalsTabView(
        base_currency=overview.base_currency,
        set_aside_base=overview.set_aside_base,
        hero_note=hero_note(overview),
        single=len(overview.live) == 1,
        live=_flag_first_goal(
            tuple(_tab_goal_row(v, _live_menu(v, ids, i)) for i, v in enumerate(overview.live))
        ),
        archived=tuple(_archived_row(v) for v in overview.archived),
    )


# --- Goal detail page (T-GS06d, G1.6, G1.7) ---

_NOTE_SEP = " \N{MIDDLE DOT} "
_FORECAST_URL = "/plan?tab=forecast"
_NO_DEADLINE_ESTIMATE = "No deadline, so the date is an estimate from the last three months."


@dataclass(frozen=True, slots=True, kw_only=True)
class DetailAction:
    """One button of the action row; it opens its dialog in the modal root."""

    label: str
    url: str
    css: str


@dataclass(frozen=True, slots=True, kw_only=True)
class HeldRow:
    """One account the envelope is held in: native amount and the goal-currency figure."""

    name: str
    allocated: str
    currency: str
    in_goal: str
    rate_note: str


@dataclass(frozen=True, slots=True, kw_only=True)
class DetailStat:
    """One stat of the progress block; ``now`` highlights the figure."""

    label: str
    value: str
    now: bool = False


@dataclass(frozen=True, slots=True, kw_only=True)
class HistoryRow:
    """One allocation event: display strings and its row menu."""

    date: str
    event: str
    is_allocate: bool
    account: str
    amount: str
    currency: str
    in_goal: str
    menu_id: str
    menu_title: str
    menu_sub: str
    menu_items: tuple[MenuItem, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class NetWorthPanel:
    """Net-worth goal: forecast chart and the "at the deadline" block (no chart: no forecast)."""

    chart: goal_charts.GoalNetWorthChart | None
    legend_range: str
    legend_note: str
    projected: str
    projected_note: str
    stats: tuple[DetailStat, ...]
    body: str
    forecast_url: str


@dataclass(frozen=True, slots=True, kw_only=True)
class GoalDetailPage:
    """Everything ``pages/goals/detail.html`` prints."""

    id: int
    name: str
    color: str
    label: str
    pill: str
    progress: int
    currency: str
    note: str
    actions: tuple[DetailAction, ...]
    is_networth: bool
    held_caption: str
    held: tuple[HeldRow, ...]
    held_total: str
    bar_fill: str
    bar_warn: str
    bar_rest: str
    bar_label: str
    stats: tuple[DetailStat, ...]
    body: str
    networth: NetWorthPanel | None
    history: tuple[HistoryRow, ...]


def rate_text(rate: Decimal) -> str:
    """``4.30``: four decimals at most, two at least."""
    whole, _, frac = format(rate, ".4f").partition(".")
    return f"{whole}.{frac.rstrip('0').ljust(2, '0')}"


def _detail_approx(figure: str, converted: bool) -> str:
    return f"\N{ALMOST EQUAL TO} {figure}" if converted else figure


def _detail_actions(view: GoalProgressView) -> tuple[DetailAction, ...]:
    goal = view.goal
    if goal.archived_at is not None:
        return ()
    base = f"{GOALS_PATH}/{goal.id}"
    quiet = "rd-btn rd-btn--secondary-rule"
    archive = DetailAction(label="archive", url=f"{base}/archive", css=quiet)
    if goal.kind is GoalKind.NET_WORTH:
        return (DetailAction(label="edit", url=f"{base}/edit", css="rd-btn"), archive)
    return (
        DetailAction(label="[ set aside ]", url=f"{base}/allocate", css="rd-btn rd-btn--primary"),
        DetailAction(label="release", url=f"{base}/release", css="rd-btn"),
        DetailAction(label="edit", url=f"{base}/edit", css=quiet),
        archive,
    )


def _detail_note(view: GoalProgressView, today: date) -> str:
    goal = view.goal
    parts = [
        f"of {format_figure(goal.target_amount, goal.currency)}",
        f"{view.percent}%",
        f"by {_day(goal.deadline)}" if goal.deadline else "no deadline",
    ]
    if view.is_reached and goal.first_reached_at is not None:
        parts.append(f"reached {_day(goal.first_reached_at.date())}")
    elif goal.deadline is not None and not view.is_reached:
        left = months_left(today, goal.deadline)
        if left >= 1:
            parts.append(_count_label(left, "month left", "months left"))
    return _NOTE_SEP.join(parts)


def _detail_held(shares: tuple[AccountShare, ...], goal_ccy: str) -> tuple[HeldRow, ...]:
    return tuple(
        HeldRow(
            name=share.name,
            allocated=format_figure(share.amount, share.currency),
            currency=share.currency,
            in_goal=_detail_approx(
                format_figure(share.amount_goal_ccy, goal_ccy), share.currency != goal_ccy
            ),
            rate_note=f"at {rate_text(share.rate)} today" if share.rate else "",
        )
        for share in shares
    )


def _detail_reached_stats(view: GoalProgressView) -> tuple[DetailStat, ...]:
    goal = view.goal
    ccy = goal.currency
    over = view.progress - goal.target_amount
    stats = [
        DetailStat(label="target", value=format_figure(goal.target_amount, ccy)),
        DetailStat(label="over target", value=format_figure(over, ccy, plus=True), now=True),
    ]
    if goal.deadline:
        stats.append(DetailStat(label="deadline", value=_day(goal.deadline)))
    if goal.first_reached_at is not None:
        stats.append(DetailStat(label="reached", value=_day(goal.first_reached_at.date())))
    return tuple(stats)


def _detail_open_stats(view: GoalProgressView) -> tuple[tuple[DetailStat, ...], str]:
    """Stats and sentence of an envelope that has not reached its target yet."""
    goal = view.goal
    ccy = goal.currency
    pace = view.pace
    stats = [
        DetailStat(label="target", value=format_figure(goal.target_amount, ccy)),
        DetailStat(label="to go", value=format_figure(view.remaining, ccy)),
    ]
    if goal.deadline is None:
        if not pace or view.eta is None:
            return tuple(stats), "No recent saving, so there is no date yet."
        stats += [
            DetailStat(label="recent pace", value=f"~{format_figure(pace, ccy)} a month"),
            DetailStat(label="estimate", value=f"about {_month_year(view.eta)}"),
        ]
        return tuple(stats), _NO_DEADLINE_ESTIMATE
    stats.append(DetailStat(label="deadline", value=_day(goal.deadline)))
    if view.pace_eta is not None:
        stats.append(DetailStat(label="at your pace", value=f"about {_month_year(view.pace_eta)}"))
    required = format_figure(view.required_per_month or 0, ccy)
    if view.status is ProjectionStatus.ON_TRACK:
        return tuple(stats), f"On track: about {required} a month keeps it that way."
    text = f"Save about {required} a month to make it by {view_models.day_month(goal.deadline)}."
    if pace and view.pace_eta is not None:
        month = view_models.MONTH_LONG[view.pace_eta.month - 1].lower()
        text += f" At ~{format_figure(pace, ccy)} a month it lands around {month}."
    return tuple(stats), text


def _detail_reached_text(view: GoalProgressView) -> str:
    """``Reached, 6 months early.``: the reached month against the deadline month."""
    goal = view.goal
    if goal.deadline is None or goal.first_reached_at is None:
        return "Reached."
    reached_on = goal.first_reached_at.date()
    early = months_left(reached_on, goal.deadline)
    late = months_left(goal.deadline, reached_on)
    if early:
        return f"Reached, {_count_label(early, 'month', 'months')} early."
    if late:
        return f"Reached, {_count_label(late, 'month', 'months')} after the deadline."
    return "Reached on time."


def _detail_envelope_stats(view: GoalProgressView) -> tuple[tuple[DetailStat, ...], str]:
    """Stat list and the sentence under it for an envelope goal."""
    if view.is_reached:
        return _detail_reached_stats(view), _detail_reached_text(view)
    return _detail_open_stats(view)


def _detail_networth_stats(view: GoalProgressView, gap: int) -> tuple[DetailStat, ...]:
    """Target, shortfall, current pace and the pace needed (``gap`` is projected minus target)."""
    ccy = view.goal.currency
    stats = [DetailStat(label="target", value=format_figure(view.goal.target_amount, ccy))]
    if gap < 0:
        stats.append(DetailStat(label="short by", value=format_figure(-gap, ccy)))
    pace = view.net_pace
    if pace is None:
        return tuple(stats)
    stats.append(
        DetailStat(label="current pace", value=f"{format_figure(pace, ccy, plus=True)} a month")
    )
    if gap < 0 and view.monthly_gap:
        need = format_figure(pace + view.monthly_gap, ccy, plus=True)
        stats.append(DetailStat(label="to make it", value=f"{need} a month", now=True))
    return tuple(stats)


def _detail_networth_chart(
    detail: GoalDetail, today: date, projected: int
) -> goal_charts.GoalNetWorthChart:
    view = detail.view
    goal = view.goal
    ccy = goal.currency
    target = format_figure(goal.target_amount, ccy)
    now_label = view_models.MONTH_SHORT[today.month - 1].upper()
    months = [(now_label, view.progress)] + [
        (view_models.MONTH_SHORT[m.month.month - 1].upper(), m.balance) for m in detail.forecast
    ]
    last = detail.forecast[-1].month if detail.forecast else today
    gap = projected - goal.target_amount
    side = "below" if gap < 0 else "above"
    return goal_charts.goal_networth(
        months,
        goal.target_amount,
        ccy,
        target_text=f"TARGET {target}",
        note_text=(
            f"{format_figure(projected, ccy)} PROJECTED{_NOTE_SEP}"
            f"{format_figure(gap, ccy, plus=True)}"
        ),
        aria_label=(
            f"Net worth by month. {format_figure(view.progress, ccy)} now in "
            f"{view_models.MONTH_LONG[today.month - 1]}. Forecast reaches "
            f"{format_figure(projected, ccy)} by {_month_year(last)}, "
            f"{format_figure(abs(gap), ccy)} {side} the {target} target."
        ),
    )


def _detail_networth(detail: GoalDetail, today: date) -> NetWorthPanel:
    view = detail.view
    goal = view.goal
    ccy = goal.currency
    target = format_figure(goal.target_amount, ccy)
    projected = view.projected
    if projected is None:
        return NetWorthPanel(
            chart=None,
            legend_range="",
            legend_note="",
            projected=format_figure(view.progress, ccy),
            projected_note=f"{ccy} now",
            stats=(DetailStat(label="target", value=target),),
            body="No forecast for the deadline yet.",
            forecast_url=_FORECAST_URL,
        )
    gap = projected - goal.target_amount
    first = view_models.MONTH_SHORT[today.month - 1].upper()
    last = detail.forecast[-1].month if detail.forecast else today
    needs_more = gap < 0 and bool(view.monthly_gap)
    body = (
        f"About {format_figure(view.monthly_gap or 0, ccy)} more a month gets you there."
        if needs_more
        else "On track at the current pace."
    )
    arrow = "\N{RIGHTWARDS ARROW}"
    last_label = view_models.MONTH_SHORT[last.month - 1].upper()
    return NetWorthPanel(
        chart=_detail_networth_chart(detail, today, projected),
        legend_range=f"NET WORTH{_NOTE_SEP}{first} {today.year} {arrow} {last_label} {last.year}",
        legend_note=f"now{_NOTE_SEP}forecast{_NOTE_SEP}target {target}",
        projected=format_figure(projected, ccy),
        projected_note=f"{ccy} projected",
        stats=_detail_networth_stats(view, gap),
        body=body,
        forecast_url=_FORECAST_URL,
    )


def _detail_entry_url(entry_id: int, action: str) -> str:
    return f"{ALLOCATIONS_PATH}/{entry_id}/{action}"


def _detail_history_row(entry: HistoryEntry, goal_ccy: str) -> HistoryRow:
    allocate = entry.amount > 0
    when = view_models.day_month_upper(entry.op_date, padded=True)
    amount = format_figure(entry.amount, entry.currency, plus=True)
    edit_url = _detail_entry_url(entry.id, "edit")
    return HistoryRow(
        date=when,
        event="+ set aside" if allocate else "\N{MINUS SIGN} release",
        is_allocate=allocate,
        account=entry.account_name,
        amount=amount,
        currency=entry.currency,
        in_goal=_detail_approx(
            format_figure(entry.amount_goal_ccy, goal_ccy), entry.currency != goal_ccy
        ),
        menu_id=f"goal-alloc-menu-{entry.id}",
        menu_title=(
            f"{amount} {entry.currency}{_NOTE_SEP}{'set aside' if allocate else 'release'}"
        ),
        menu_sub=f"{when}{_NOTE_SEP}{entry.account_name}",
        menu_items=(
            {"label": "edit", "hx_get": edit_url, "href": edit_url},
            {"sep": True},
            {"label": "delete", "hx_post": _detail_entry_url(entry.id, "delete"), "danger": True},
        ),
    )


def goal_detail_page(detail: GoalDetail, today: date) -> GoalDetailPage:
    """Display model of ``/goals/{id}`` for the service ``detail`` (G1.6, G1.7)."""
    view = detail.view
    goal = view.goal
    ccy = goal.currency
    networth = goal.kind is GoalKind.NET_WORTH
    fill, warn, rest = _block_bar(
        view.percent, percent_of(view.unbacked_amount, goal.target_amount)
    )
    stats: tuple[DetailStat, ...] = ()
    body = ""
    panel: NetWorthPanel | None = None
    if networth:
        panel = _detail_networth(detail, today)
    else:
        stats, body = _detail_envelope_stats(view)
    count = len(detail.breakdown)
    return GoalDetailPage(
        id=goal.id,
        name=goal.name,
        color=goal.color or "",
        label=f"{goal.name}{_NOTE_SEP}{'net-worth goal' if networth else 'envelope'}",
        pill=_status(view)[0],
        progress=view.progress,
        currency=ccy,
        note=_detail_note(view, today),
        actions=_detail_actions(view),
        is_networth=networth,
        held_caption=f"HELD IN{_NOTE_SEP}{count} {'ACCOUNT' if count == 1 else 'ACCOUNTS'}",
        held=_detail_held(detail.breakdown, ccy),
        held_total=format_figure(view.progress, ccy),
        bar_fill=fill,
        bar_warn=warn,
        bar_rest=rest,
        bar_label=f"{view.percent} percent saved" + (", target reached" if view.is_reached else ""),
        stats=stats,
        body=body,
        networth=panel,
        history=tuple(_detail_history_row(e, ccy) for e in detail.history),
    )
