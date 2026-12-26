"""Ledger > Upcoming view-models (T-LU15, F3.12a-g, ADR-0176).

Pure: an ``UpcomingView`` (from ``services.upcoming_ledger``) and the lookups in; the strings,
ids, urls and flags the ``fragments/ledger/upcoming-*.html`` templates print out. Money text
comes from ``domain.money.format_figure`` (U+2212 and ``+`` owned there), the signed effect of
a row from ``services.ledger_totals.signed_effect``, dates and day counts are worked out here
so the templates do no arithmetic (G9, G23).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from types import MappingProxyType
from typing import Final
from urllib.parse import urlencode

from budget_planner.domain import category_colors
from budget_planner.domain.accounts import Account
from budget_planner.domain.categories import Category
from budget_planner.domain.enums import Direction
from budget_planner.domain.money import format_figure
from budget_planner.domain.periods import MONTH_ABBR, UpcomingRange
from budget_planner.domain.recurring import RecurringRule
from budget_planner.domain.transactions import Transaction
from budget_planner.services.ledger_totals import signed_effect
from budget_planner.services.occurrences import Occurrence
from budget_planner.services.upcoming_ledger import (
    UpcomingDay,
    UpcomingFilters,
    UpcomingHero,
    UpcomingRow,
    UpcomingView,
)
from budget_planner.web.ledger_view import (
    SEP,
    WEEKDAYS,
    FilterOption,
    LedgerHero,
    MenuItem,
    category_hue,
    due_text,
    short_date,
    signed_text,
)
from budget_planner.web.paths import (
    DELETE_PATH,
    EDIT_PATH,
    LEDGER_PATH,
    PLANNED_PATH,
    PROMOTE_PATH,
    RECURRING_PATH,
    TABLE_PATH,
    UPCOMING_EXPORT_PATH,
    UPCOMING_PAID_BY_PATH,
    UPCOMING_UNLINK_PATH,
)
from budget_planner.web.plan_rules_view import RULES_URL
from budget_planner.web.view_models import hero_fit

_ARROW: Final = "\N{RIGHTWARDS ARROW}"
_CHECK: Final = "\N{CHECK MARK}"
_EM_DASH: Final = "\N{EM DASH}"
# the query keys the range bar and the filters carry from page to page
_RANGE_KEYS: Final = ("all", "from", "to", "periods", "step")
_FILTER_KEYS: Final = ("type", "category_id", "account_id", "direction", "q")
_CARRIED: Final = (*_RANGE_KEYS, *_FILTER_KEYS)
_NO_RANGE: Final[Mapping[str, str | None]] = dict.fromkeys(_RANGE_KEYS)
_PICKER_BACK: Final = 5
_PICKER_AHEAD: Final = 6


def noun_count(count: int, noun: str) -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def _long_date(day: date) -> str:
    """``07 oct 2026``."""
    return f"{day.day:02d} {MONTH_ABBR[day.month - 1]} {day.year}"


def _url(path: str, params: Mapping[str, str], changes: Mapping[str, str | None]) -> str:
    merged = {k: v for k, v in params.items() if k in _CARRIED and v}
    for key, value in changes.items():
        if value is None:
            merged.pop(key, None)
        else:
            merged[key] = value
    pairs = [(k, merged[k]) for k in _CARRIED if k in merged]
    return f"{path}?{urlencode([('view', 'upcoming'), *pairs])}"


def upcoming_url(params: Mapping[str, str], changes: Mapping[str, str | None] | None = None) -> str:
    """The page url for ``params`` (range and filter keys only) with ``changes`` applied.

    A ``None`` change drops the key. Keys keep one stable order, so equal states give equal urls.
    """
    return _url(LEDGER_PATH, params, changes or {})


def refresh_url(params: Mapping[str, str]) -> str:
    """The table fragment url for the same range and filters (the stale-refetch target)."""
    return _url(f"{LEDGER_PATH}{TABLE_PATH}", params, {})


@dataclass(frozen=True, slots=True)
class PickerCell:
    """One period cell of the range picker."""

    label: str
    title: str
    url: str
    current: bool


@dataclass(frozen=True, slots=True)
class RangeBar:
    """The range bar: label, arrows (``None`` = disabled), this-period link, picker, form."""

    name: str
    span: str
    kind: str
    prev_url: str | None
    next_url: str | None
    this_url: str | None
    all_url: str
    cells: tuple[PickerCell, ...]
    note: str
    from_value: str
    to_value: str
    hidden: tuple[tuple[str, str], ...]


def _split_label(rng: UpcomingRange) -> tuple[str, str]:
    """Name and span: oct / 07 oct - 06 nov for a period, all / until 31 oct 2027, else no name."""
    if rng.kind == "all":
        return "all", f"until {_long_date(rng.end)}"
    name, _, span = rng.label.partition(SEP)
    return (name, span) if span else ("", name)


def _step_param(n: int) -> str | None:
    """The ``step`` value for ``n`` steps from the base range (none for the base itself)."""
    return str(n) if n else None


def picker_steps() -> range:
    """The steps (relative to the current period) of the picker cells."""
    return range(-_PICKER_BACK, _PICKER_AHEAD + 1)


def _picker_cell(
    params: Mapping[str, str], step: int, period: UpcomingRange, shown: UpcomingRange
) -> PickerCell:
    name, span = _split_label(period)
    url = upcoming_url(params, {**_NO_RANGE, "step": _step_param(step)})
    return PickerCell(label=name or span, title=span, url=url, current=period == shown)


def _arrow_urls(
    params: Mapping[str, str], step_now: int, *, cleared: bool
) -> tuple[str | None, str | None]:
    """The ← and → urls: one step back and on from the query's step; none when cleared."""
    if cleared:
        return None, None
    ranged = {k: v for k, v in params.items() if k in _RANGE_KEYS}
    return (
        upcoming_url(ranged, {"step": _step_param(step_now - 1)}),
        upcoming_url(ranged, {"step": _step_param(step_now + 1)}),
    )


def range_bar(
    params: Mapping[str, str],
    *,
    shown: UpcomingRange,
    step_now: int,
    current: UpcomingRange,
    cells: Sequence[tuple[int, UpcomingRange]],
) -> RangeBar:
    """The bar for ``shown`` (``step_now`` = the query's step); ``cells`` are (step, period)."""
    name, span = _split_label(shown)
    cleared = shown.kind == "all"
    prev_url, next_url = _arrow_urls(params, step_now, cleared=cleared)
    cur_name, cur_span = _split_label(current)
    return RangeBar(
        name=name,
        span=span,
        kind=shown.kind,
        prev_url=prev_url,
        next_url=next_url,
        this_url=None if shown == current else upcoming_url(params, _NO_RANGE),
        all_url=upcoming_url(params, {**_NO_RANGE, "all": "1"}),
        cells=tuple(_picker_cell(params, k, p, shown) for k, p in cells),
        note=f"{cur_name} = {cur_span}" if cur_name else "",
        from_value="" if cleared else shown.start.isoformat(),
        to_value="" if cleared else shown.last_day.isoformat(),
        hidden=tuple((k, v) for k, v in params.items() if k in _FILTER_KEYS and v),
    )


@dataclass(frozen=True, slots=True)
class UpcomingRowView:
    """One occurrence row: title with tags, sub line, chip, amount and the state cell."""

    dom_id: str
    css_class: str
    title: str
    tags: tuple[str, ...]
    sub: str
    phone_status: str
    category_name: str
    category_hue: str
    amount_text: str
    currency: str
    state: str
    status_text: str
    status_muted: bool
    txn_url: str | None
    promote_url: str | None
    menu_label: str
    menu_id: str
    menu_sub: str
    menu_items: tuple[MenuItem, ...]
    undo_url: str | None
    linked: bool = False
    tour_tag: bool = False  # the first tagged row of the page: slot 5 of the page tour (#350)
    tour_first: bool = False  # the first row of the page: slots 3 and 4 of the page tour
    tour_bill: bool = False  # the guide's bill (step 8): slot 7 (#813)
    focus_id: str = ""  # p-<planned id>: the saved entry's id the guide targets (#773)


@dataclass(frozen=True, slots=True)
class UpcomingDayView:
    """A day group (or the pinned overdue group): heading, net, rows."""

    label: str
    net_text: str
    is_today: bool
    pinned: bool
    rows: tuple[UpcomingRowView, ...]


@dataclass(frozen=True, slots=True)
class Lookups:
    """The names a row prints: categories, accounts and rules by id."""

    cats: Mapping[int, Category]
    accts: Mapping[int, Account]
    rules: Mapping[int, RecurringRule]
    # the transactions that pay a row by a link (not by promote), by id (T-LU19)
    linked: Mapping[int, Transaction] = field(default_factory=lambda: MappingProxyType({}))


# states with a fixed state cell: its text and the row class (promoted: muted, skipped: struck)
_FIXED_STATES: Final[Mapping[str, tuple[str, str]]] = MappingProxyType(
    {
        "promoted": (f"{_CHECK} promoted", " rd-up-row--done"),
        "skipped": ("\N{EN DASH} skipped", " rd-up-row--skipped"),
    }
)


def _state_cell(o: Occurrence, today: date) -> tuple[str, bool]:
    """``(text, muted)`` of a row's state cell."""
    if o.state in _FIXED_STATES:
        return _FIXED_STATES[o.state][0], False
    if o.state == "overdue":
        days = (today - o.effective_date).days
        return f"\N{BLACK UP-POINTING TRIANGLE} overdue {noun_count(days, 'day')}", False
    if o.state == "due_today":
        return "\N{BLACK CIRCLE} due today", False
    return f"in {noun_count((o.effective_date - today).days, 'day')}", True


def _is_planned(o: Occurrence) -> bool:
    return o.source == "planned"


def _source_text(o: Occurrence, rule: RecurringRule | None) -> str:
    if _is_planned(o) or rule is None:
        return "planned"
    text = f"repeats {rule.cadence.value}"
    if rule.end_date is not None:
        text += f"{SEP}ends {_long_date(rule.end_date)}"
    return text


def _occurrence_amount(o: Occurrence, currency: str) -> str:
    return signed_text(o.amount, Direction.TRANSIT if o.is_transfer else o.direction, currency)


def _sub_text(o: Occurrence, look: Lookups) -> str:
    """Account (``a -> b`` for a transfer), source, and the due date of an overdue row."""
    acct = look.accts.get(o.account_id)
    where = acct.name if acct else ""
    dest = look.accts.get(o.dest_account_id) if o.dest_account_id is not None else None
    if dest is not None:
        where = f"{where} {_ARROW} {dest.name}"
    rule = look.rules.get(o.rule_id) if o.rule_id is not None else None
    parts = [where, _source_text(o, rule)]
    if o.state == "overdue":
        parts.append(f"due {due_text(o.effective_date)}")
    return SEP.join(p for p in parts if p)


def _marks(o: Occurrence) -> tuple[str, ...]:
    marks = (
        ("\N{LATIN SMALL LETTER F WITH HOOK} formula", o.is_formula),
        ("\N{CLOCKWISE OPEN CIRCLE ARROW} override", o.is_overridden),
    )
    return tuple(text for text, on in marks if on)


def promote_dialog_url(o: Occurrence) -> str | None:
    """The promote dialog of a row that can still be promoted (the existing routes)."""
    if o.state not in ("to_come", "due_today", "overdue"):
        return None
    if _is_planned(o):
        return f"{PLANNED_PATH}/{o.planned_id}{PROMOTE_PATH}"
    day = o.occurrence_date.isoformat()
    return f"{RECURRING_PATH}/{o.rule_id}{PROMOTE_PATH}?occurrence_date={day}"


_RULES_PATH: Final = RULES_URL


def picker_note(o: Occurrence, today: date, look: Lookups) -> str:
    """The paid-by hero note: ``due sun 18 oct . Checking . repeats monthly . overdue 13 days``."""
    acct = look.accts.get(o.account_id)
    rule = look.rules.get(o.rule_id) if o.rule_id is not None else None
    parts = [
        f"due {due_text(o.effective_date)}",
        acct.name if acct else "",
        _source_text(o, rule),
        _state_cell(o, today)[0],
    ]
    return SEP.join(p for p in parts if p)


def _occurrence_query(occurrence: date) -> str:
    return urlencode({"occurrence_date": occurrence.isoformat()})


def skip_url(rule_id: int, occurrence: date) -> str:
    """POST: skip the occurrence (T-LU07 ``skip_occurrence``)."""
    return f"{RECURRING_PATH}/{rule_id}/skip?{_occurrence_query(occurrence)}"


def undo_skip_url(rule_id: int, occurrence: date) -> str:
    """POST: undo the skip of the occurrence (T-LU07 ``undo_skip``)."""
    return f"{RECURRING_PATH}/{rule_id}/undo-skip?{_occurrence_query(occurrence)}"


def occurrence_query(o: Occurrence) -> str:
    """The query naming an occurrence: ``planned_id`` or ``rule_id``, and ``occurrence_date``."""
    key = {"planned_id": o.planned_id} if _is_planned(o) else {"rule_id": o.rule_id}
    return urlencode({**key, "occurrence_date": o.occurrence_date.isoformat()})


def paid_by_url(o: Occurrence) -> str:
    """GET: the paid-by-existing picker; POST: link the picked transaction (T-LU19)."""
    return f"{LEDGER_PATH}{UPCOMING_PAID_BY_PATH}?{occurrence_query(o)}"


def unlink_url(o: Occurrence) -> str:
    """POST: return a row paid by a link to pending (T-LU19)."""
    return f"{LEDGER_PATH}{UPCOMING_UNLINK_PATH}?{occurrence_query(o)}"


def _paid_by_item(o: Occurrence) -> MenuItem:
    return {"label": "paid by existing\N{HORIZONTAL ELLIPSIS}", "hx_get": paid_by_url(o)}


def _upcoming_rule_menu(o: Occurrence, rule_id: int) -> list[MenuItem]:
    """Rule rows: month actions (not promoted), edit rule (from now on), open in rules."""
    rule = f"{RECURRING_PATH}/{rule_id}"
    edit_rule: MenuItem = {"label": "edit rule", "hx_get": f"{rule}{EDIT_PATH}"}
    to_rules: MenuItem = {
        "label": f"open in rules {_ARROW}",
        "href": f"{_RULES_PATH}?rule={rule_id}",
    }
    if o.state == "promoted":
        return [edit_rule]
    if o.state == "skipped":
        undo: MenuItem = {
            "label": "undo skip",
            "hx_post": undo_skip_url(rule_id, o.occurrence_date),
            "hx_swap": "none",
        }
        return [undo, edit_rule, to_rules]
    override: MenuItem = {
        "label": "override this month",
        "hx_get": f"{rule}/overrides/new?{_occurrence_query(o.occurrence_date)}",
    }
    skip: MenuItem = {
        "label": "skip this month",
        "hx_post": skip_url(rule_id, o.occurrence_date),
        "hx_swap": "none",
    }
    return [override, skip, _paid_by_item(o), edit_rule, to_rules]


def _upcoming_planned_menu(o: Occurrence, dom_id: str) -> list[MenuItem]:
    if o.state == "promoted":
        return []
    base = f"{PLANNED_PATH}/{o.planned_id}"
    delete: MenuItem = {
        "label": "delete",
        "hx_post": f"{base}{DELETE_PATH}",
        "hx_target": f"#{dom_id}",
        "hx_swap": "outerHTML",
        "hx_confirm": "Delete this planned entry?",
        "danger": True,
    }
    return [{"label": "edit", "hx_get": f"{base}{EDIT_PATH}"}, _paid_by_item(o), delete]


def _menu_items(
    o: Occurrence, txn_url: str | None, promote_url: str | None, *, linked: bool = False
) -> tuple[MenuItem, ...]:
    """The row menu per state; promote leads the phone sheet, unlink ends a link's (T-LU17)."""
    items: list[MenuItem] = []
    if promote_url is not None:
        items.append({"label": "promote", "hx_get": promote_url, "phone": True})
    if txn_url is not None:
        items.append({"label": f"view transaction {_ARROW}", "hx_get": txn_url})
    if _is_planned(o):
        items.extend(_upcoming_planned_menu(o, _dom_id(o)))
    elif o.rule_id is not None:
        items.extend(_upcoming_rule_menu(o, o.rule_id))
    if linked:
        items.append({"label": "unlink", "hx_post": unlink_url(o), "hx_swap": "none"})
    return tuple(items)


def _dom_id(o: Occurrence) -> str:
    key = f"p-{o.planned_id}" if _is_planned(o) else f"r-{o.rule_id}"
    return f"upcoming-{key}-{o.occurrence_date.isoformat()}"


def _linked_sub(row: UpcomingRow, txn: Transaction, currency: str) -> str:
    """``paid by BLIK, fri 16 oct . planned -1,900.00``: the payment and the plan it paid."""
    o = row.occurrence
    planned = signed_text(row.planned_amount or 0, o.direction, currency)
    paid = f"paid by {txn.description or _EM_DASH}, {due_text(txn.operation_date)}"
    return f"{paid}{SEP}planned {planned}"


def _occurrence_view(row: UpcomingRow, today: date, look: Lookups) -> UpcomingRowView:
    o = row.occurrence
    acct = look.accts.get(o.account_id)
    currency = acct.currency if acct else ""
    cat = look.cats.get(o.category_id)
    status, muted = _state_cell(o, today)
    promote = promote_dialog_url(o)
    amount = _occurrence_amount(o, currency)
    sub = _sub_text(o, look)
    linked_txn = look.linked.get(o.txn_id) if o.txn_id is not None else None
    if linked_txn is not None:  # the occurrence carries the payment's amount (the service)
        status = f"{_CHECK} linked"
        sub = _linked_sub(row, linked_txn, currency)
    txn_url = f"/transactions/{o.txn_id}{EDIT_PATH}" if o.txn_id is not None else None
    return UpcomingRowView(
        dom_id=_dom_id(o),
        css_class=f"rd-row rd-row--up{_FIXED_STATES.get(o.state, ('', ''))[1]}",
        title=o.description or _EM_DASH,
        tags=_marks(o),
        sub=sub,
        phone_status=status.removeprefix("\N{EN DASH} "),
        category_name=cat.name if cat else "",
        category_hue=category_hue(cat),
        amount_text=amount,
        currency=currency,
        state=o.state,
        status_text=status,
        status_muted=muted,
        txn_url=txn_url,
        promote_url=promote,
        menu_label=f"{o.description}{SEP}{amount} {currency}".strip(),
        menu_id=f"menu-{_dom_id(o)}",
        menu_sub=f"{short_date(o.effective_date)}{SEP}{_sub_text(o, look)}",
        menu_items=_menu_items(o, txn_url, promote, linked=linked_txn is not None),
        undo_url=undo_skip_url(o.rule_id, o.occurrence_date)
        if o.state == "skipped" and o.rule_id is not None
        else None,
        linked=linked_txn is not None,
        focus_id=f"p-{o.planned_id}" if _is_planned(o) else "",
    )


def _group_net_text(net: int | None, base_currency: str) -> str:
    return "" if net is None else f"NET {format_figure(net, base_currency, plus=True)}"


def _group_net(rows: Sequence[UpcomingRow]) -> int | None:
    """Net of the rows in base currency, transfers left out; ``None`` when a rate is missing."""
    total = 0
    for r in rows:
        if r.occurrence.is_transfer:
            continue
        if r.base_amount is None:
            return None
        total += signed_effect(r.base_amount, r.occurrence.direction)
    return total


def _day_group(
    day: UpcomingDay, rows: tuple[UpcomingRowView, ...], base_currency: str
) -> UpcomingDayView:
    label = f"{WEEKDAYS[day.day.weekday()]} {short_date(day.day)}"
    return UpcomingDayView(
        label=f"TODAY{SEP}{label}" if day.is_today else label,
        net_text=_group_net_text(day.net_base, base_currency),
        is_today=day.is_today,
        pinned=False,
        rows=rows,
    )


def day_views(
    view: UpcomingView, *, today: date, base_currency: str, look: Lookups, bill_rule_id: int = 0
) -> tuple[UpcomingDayView, ...]:
    """The overdue group (pinned, first) and the day groups, as the table prints them."""

    def rows_of(rows: Sequence[UpcomingRow]) -> tuple[UpcomingRowView, ...]:
        return tuple(_occurrence_view(r, today, look) for r in rows)

    groups: list[UpcomingDayView] = []
    if view.overdue:
        groups.append(
            UpcomingDayView(
                label=f"OVERDUE{SEP}{len(view.overdue)}",
                net_text=_group_net_text(_group_net(view.overdue), base_currency),
                is_today=False,
                pinned=True,
                rows=rows_of(view.overdue),
            )
        )
    groups.extend(_day_group(d, rows_of(d.rows), base_currency) for d in view.days)
    return _mark_bill(_mark_tour_slots(tuple(groups)), bill_rule_id)


def _flag_row(
    groups: tuple[UpcomingDayView, ...],
    where: tuple[int, int],
    flag: Callable[[UpcomingRowView], UpcomingRowView],
) -> tuple[UpcomingDayView, ...]:
    g, r = where
    group = groups[g]
    rows = (*group.rows[:r], flag(group.rows[r]), *group.rows[r + 1 :])
    return (*groups[:g], replace(group, rows=rows), *groups[g + 1 :])


def _mark_tour_slots(groups: tuple[UpcomingDayView, ...]) -> tuple[UpcomingDayView, ...]:
    """Flag the page tour's rows: the first row (promote, menu) and the first tagged row (tags)."""
    where = [(g, r) for g, grp in enumerate(groups) for r, _ in enumerate(grp.rows)]
    if not where:
        return groups
    groups = _flag_row(groups, where[0], lambda row: replace(row, tour_first=True))
    tagged = next((w for w in where if groups[w[0]].rows[w[1]].tags), None)
    return _flag_row(groups, tagged, lambda row: replace(row, tour_tag=True)) if tagged else groups


def _mark_bill(groups: tuple[UpcomingDayView, ...], rule_id: int) -> tuple[UpcomingDayView, ...]:
    """Flag the first row of the guide's bill rule (step 8, slot 7); none when it is not listed."""
    prefix = f"upcoming-r-{rule_id}-"
    where = next(
        (
            (g, r)
            for g, grp in enumerate(groups)
            for r, row in enumerate(grp.rows)
            if rule_id and row.dom_id.startswith(prefix)
        ),
        None,
    )
    return _flag_row(groups, where, lambda row: replace(row, tour_bill=True)) if where else groups


def promoted_txn_ids(view: UpcomingView) -> tuple[int, ...]:
    """The transactions that pay the listed promoted rows (to tell a link from a promote)."""
    rows = [*view.overdue, *(r for d in view.days for r in d.rows)]
    return tuple(r.occurrence.txn_id for r in rows if r.occurrence.txn_id is not None)


def item_count(view: UpcomingView) -> int:
    """Rows listed (overdue group and day groups): the number on the ``upcoming`` tab."""
    return len(view.overdue) + sum(len(d.rows) for d in view.days)


def _hero_note(hero: UpcomingHero, items: int, currency: str) -> str:
    counts = hero.counts
    parts = [
        f"in {format_figure(hero.in_base, currency, plus=True)}",
        f"out {format_figure(-hero.out_base, currency)}",
    ]
    if counts.to_come + counts.due_today:
        parts.append(f"still to come {format_figure(hero.still_to_come_base, currency, plus=True)}")
    parts.append(noun_count(items, "item"))
    for count, noun in (
        (counts.promoted, "promoted"),
        (counts.overdue, "overdue"),
        (counts.due_today, "due today"),
        (counts.skipped, "skipped"),
    ):
        if count:
            parts.append(f"{count} {noun}")
    if hero.fx_incomplete:
        parts.append("some rates missing")
    return SEP.join(parts)


def upcoming_hero(view: UpcomingView, bar: RangeBar, currency: str) -> LedgerHero:
    """The hero: label, the range net, and the in / out / still to come / counts note."""
    hero = view.hero
    fit = hero_fit(hero.net_base, currency)
    return LedgerHero(
        figure=format_figure(hero.net_base, currency, plus=True),
        fit=replace(fit, signs=1) if hero.net_base else fit,
        currency=currency,
        label=SEP.join(p for p in ("upcoming", bar.name, bar.span) if p),
        unit=f"{currency} net",
        note=_hero_note(hero, item_count(view), currency),
    )


@dataclass(frozen=True, slots=True)
class FooterView:
    """The line under the table: what the range holds and the link to the next period."""

    text: str
    next_label: str | None
    next_url: str | None


# the footer noun of a type filter and what the filter hides ("3 planned items · recurring hidden")
_TYPE_FOOTER: Final[Mapping[str, tuple[str, str]]] = MappingProxyType(
    {
        "planned": ("planned item", "recurring"),
        "recurring": ("recurring item", "planned"),
        "recurring_overridden": ("overridden item", "other"),
    }
)


def footer(
    view: UpcomingView,
    bar: RangeBar,
    next_range: UpcomingRange | None,
    kind: str = "all",
) -> FooterView:
    """``12 items · period ends fri 06 nov`` and the ``nov · 07 nov - 06 dec →`` link.

    A type filter names itself: ``3 planned items · recurring hidden by the type filter``.
    """
    noun, hidden = _TYPE_FOOTER.get(kind, ("item", ""))
    items = noun_count(item_count(view), noun)
    if hidden:
        items = f"{items}{SEP}{hidden} hidden by the type filter"
    if view.range.kind == "all" or next_range is None:
        return FooterView(text=items, next_label=None, next_url=None)
    ends = f"ends {due_text(view.range.last_day)}"
    when = f"period {ends}" if view.range.kind == "period" else ends
    name, span = _split_label(next_range)
    shown = f"{name}{SEP}{span}" if name else span
    return FooterView(
        text=f"{items}{SEP}{when}", next_label=f"{shown} {_ARROW}", next_url=bar.next_url
    )


@dataclass(frozen=True, slots=True)
class FilterBarView:
    """The filter bar: option lists with the active value marked, the search, the range kept."""

    types: tuple[FilterOption, ...]
    categories: tuple[FilterOption, ...]
    accounts: tuple[FilterOption, ...]
    directions: tuple[FilterOption, ...]
    search: str
    hidden: tuple[tuple[str, str], ...]
    expanded: bool


_TYPE_OPTIONS: Final[tuple[tuple[str, str], ...]] = (
    ("planned", "planned"),
    ("recurring", "recurring"),
    ("recurring_overridden", f"recurring{SEP}overridden only"),
)
_DIRECTION_OPTIONS: Final[tuple[tuple[str, str], ...]] = (
    ("expense", "expense"),
    ("income", "income"),
)


def filter_bar(
    params: Mapping[str, str], categories: Sequence[Category], accounts: Sequence[Account]
) -> FilterBarView:
    """The bar for the query ``params``; its hidden inputs carry the range (the filters are fields).

    On a phone the extra fields sit behind the ``filters`` button, open when one is in use.
    """

    def marked(key: str, options: Sequence[tuple[str, str]]) -> tuple[FilterOption, ...]:
        return tuple(FilterOption(v, label, params.get(key) == v) for v, label in options)

    in_use = any(params.get(k) for k in ("type", "category_id", "account_id", "direction"))
    return FilterBarView(
        types=marked("type", _TYPE_OPTIONS),
        categories=marked("category_id", [(str(c.id), c.name) for c in categories]),
        accounts=marked("account_id", [(str(a.id), a.name) for a in accounts]),
        directions=marked("direction", _DIRECTION_OPTIONS),
        search=params.get("q", ""),
        hidden=tuple((k, params[k]) for k in _RANGE_KEYS if params.get(k)),
        expanded=in_use,
    )


@dataclass(frozen=True, slots=True)
class NoMatchView:
    """No row matches the filters in the range: the message, the widen link, the next match."""

    text: str
    search_all_url: str | None
    next_text: str | None


def no_match(view: UpcomingView, bar: RangeBar, filters: UpcomingFilters) -> NoMatchView | None:
    """The no-match state when filters are active and the range lists nothing, else ``None``."""
    if item_count(view) or filters == UpcomingFilters():
        return None
    span = f"{bar.name}{SEP}{bar.span}" if bar.name else bar.span
    what = f"\N{LEFT DOUBLE QUOTATION MARK}{filters.search}\N{RIGHT DOUBLE QUOTATION MARK}"
    nxt = view.next_match_date
    return NoMatchView(
        text=f"No matches for {what if filters.search else 'these filters'} in {span}.",
        search_all_url=None if bar.kind == "all" else bar.all_url,
        next_text=None if nxt is None else f"next: {due_text(nxt)} {nxt.year}",
    )


def export_links_for(params: Mapping[str, str]) -> tuple[str, str]:
    """``(csv, parquet)`` hrefs of the export for the page's range and filters (F1.4)."""
    pairs = [(k, v) for k, v in params.items() if k in _CARRIED and v]
    return (
        f"{UPCOMING_EXPORT_PATH}?{urlencode([*pairs, ('format', 'csv')])}",
        f"{UPCOMING_EXPORT_PATH}?{urlencode([*pairs, ('format', 'parquet')])}",
    )


def color_rules_of(view: UpcomingView, cats: Mapping[int, Category]) -> str:
    """Custom hue rules for the categories listed (presets need none)."""
    rows = [*view.overdue, *(r for d in view.days for r in d.rows)]
    return category_colors.color_rules(
        cats[r.occurrence.category_id].color for r in rows if r.occurrence.category_id in cats
    )


__all__ = [
    "FilterBarView",
    "FooterView",
    "Lookups",
    "NoMatchView",
    "PickerCell",
    "RangeBar",
    "UpcomingDayView",
    "UpcomingRowView",
    "color_rules_of",
    "day_views",
    "export_links_for",
    "filter_bar",
    "footer",
    "item_count",
    "no_match",
    "noun_count",
    "picker_steps",
    "range_bar",
    "refresh_url",
    "upcoming_hero",
    "upcoming_url",
]
