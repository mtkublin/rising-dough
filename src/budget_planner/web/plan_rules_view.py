"""Plan > Rules view model (T-LU20, ADR-0107).

Pure: rule rows and totals in; the strings, ids and flags ``pages/plan/rules.html`` prints out.
Rules are grouped by cadence and sorted by day of month, then id, so a row never moves when an
occurrence is promoted (``next_due`` is shown, never sorted on). Money text comes from
``domain.money.format_figure``, the signed effect from ``services.ledger_totals.signed_effect``,
hues from ``domain.category_colors``. Templates print these values and do no math.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Final

from budget_planner.domain import category_colors
from budget_planner.domain.accounts import Account
from budget_planner.domain.categories import Category
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.money import bps_to_percent, format_figure
from budget_planner.domain.recurring import AmountFormula, RecurringOverride, RecurringRule
from budget_planner.services.ledger_totals import (
    DeltaDirection,
    RecurringTotals,
    override_delta,
    signed_effect,
)
from budget_planner.web.ledger_view import due_text
from budget_planner.web.paths import RECURRING_PATH
from budget_planner.web.view_models import MONTH_SHORT, HeroFit, hero_fit

RULES_URL: Final = "/plan/rules"
_SEP: Final = " \N{MIDDLE DOT} "
_ARROW: Final = "\N{RIGHTWARDS ARROW}"
_TRANSIT_GLYPH: Final = "\N{RIGHTWARDS ARROW OVER LEFTWARDS ARROW}"
_REPEAT: Final = "\N{ANTICLOCKWISE OPEN CIRCLE ARROW}"
_OVERDUE: Final = "\N{BLACK UP-POINTING TRIANGLE}"
_MINUS: Final = "\N{MINUS SIGN}"
CADENCE_ORDER: Final = (Cadence.MONTHLY, Cadence.QUARTERLY, Cadence.YEARLY)
_DIRECTION_LABELS: Final = (
    (Direction.EXPENSE, "expense"),
    (Direction.INCOME, "income"),
    (Direction.TRANSIT, "transfer"),
)


@dataclass(frozen=True, slots=True)
class PlanRulesFilters:
    """The parsed query of the Rules tab; ``None`` / empty means "no filter"."""

    cadence: Cadence | None = None
    category_id: int | None = None
    account_id: int | None = None
    direction: Direction | None = None
    search: str = ""

    @property
    def active(self) -> bool:
        """True when any filter narrows the list."""
        return bool(
            self.cadence or self.category_id or self.account_id or self.direction or self.search
        )


@dataclass(frozen=True, slots=True)
class FilterOption:
    """One ``<option>`` of a filter select."""

    value: str
    label: str
    selected: bool


@dataclass(frozen=True, slots=True)
class RulesFilterBar:
    """The filter form: option lists with the current choice marked, and the search text."""

    cadences: tuple[FilterOption, ...]
    categories: tuple[FilterOption, ...]
    accounts: tuple[FilterOption, ...]
    directions: tuple[FilterOption, ...]
    search: str


@dataclass(frozen=True, slots=True)
class RulesHero:
    """Recurring per month: out as the figure, in and net in the note."""

    figure: str
    fit: HeroFit
    unit: str
    note: str


@dataclass(frozen=True, slots=True)
class SettingLine:
    """One ``label  value`` line of the settings card."""

    label: str
    value: str


@dataclass(frozen=True, slots=True)
class FormulaLine:
    """One formula term: sign, ``19 %`` and the source category chips (name, hue)."""

    sign: str
    label: str
    sources: tuple[tuple[str, str], ...]


@dataclass(frozen=True, slots=True)
class OverrideLine:
    """One override of the history; a consumed one has no remove link."""

    label: str
    amount_text: str
    delta_text: str
    consumed: bool
    remove_url: str
    remove_label: str


@dataclass(frozen=True, slots=True)
class RuleDetail:
    """The expanded panel: settings, formula terms and the override history (newest first)."""

    expand_id: str
    settings: tuple[SettingLine, ...]
    formula: tuple[FormulaLine, ...]
    formula_next: str
    overrides: tuple[OverrideLine, ...]
    new_override_url: str
    upcoming_url: str


@dataclass(frozen=True, slots=True)
class RuleRowView:
    """One rule row with its expandable detail and its row menu."""

    dom_id: str
    rule_id: int
    day_text: str
    title: str
    sub: str
    category_name: str
    category_hue: str
    amount_text: str
    currency: str
    next_text: str
    overdue: bool
    overrides_badge: str
    formula: bool
    expandable: bool
    expanded: bool
    focus: bool
    detail: RuleDetail
    menu_id: str
    menu_title: str
    menu_sub: str
    menu_items: tuple[Mapping[str, str | bool], ...]


@dataclass(frozen=True, slots=True)
class CadenceGroup:
    """Rules of one cadence under its label."""

    label: str
    rows: tuple[RuleRowView, ...]


@dataclass(frozen=True, slots=True)
class EndedRuleView:
    """One rule that no longer runs, for the closed section."""

    name: str
    hue: str
    ended_text: str


@dataclass(frozen=True, slots=True)
class PlanRulesView:
    """Everything ``pages/plan/rules.html`` prints."""

    hero: RulesHero
    groups: tuple[CadenceGroup, ...]
    ended: tuple[EndedRuleView, ...]
    bar: RulesFilterBar
    tab_count: int
    filtered: bool
    no_rules: bool
    summary_text: str
    color_rules: str = ""  # style rules for custom category hues (presets need none)


def _rule_hue(category: Category | None) -> str:
    return category_colors.category_color(category.color if category else None).name or ""


def next_text(due: date, today: date) -> str:
    """``sun 01 nov``; the year follows once it is not the current one."""
    text = due_text(due)
    return text if due.year == today.year else f"{text} {due.year}"


def _day_label(day: date) -> str:
    return f"{day.day:02d} {MONTH_SHORT[day.month - 1].lower()}"


def day_anchor(rule: RecurringRule) -> int:
    """Day of month the rule runs on: the stored anchor, else the start day."""
    return rule.day_of_month if rule.day_of_month is not None else rule.start_date.day


def month_anchor(rule: RecurringRule) -> int:
    """Month a yearly rule runs in: the stored month, else the start month."""
    return rule.month_of_year if rule.month_of_year is not None else rule.start_date.month


def sort_key(rule: RecurringRule) -> tuple[int, int, int]:
    """Stable order inside a cadence: (month for yearly, day of month, id)."""
    month = month_anchor(rule) if rule.cadence is Cadence.YEARLY else 0
    return (month, day_anchor(rule), rule.id)


def _day_text(rule: RecurringRule) -> str:
    day = f"{day_anchor(rule):02d}"
    if rule.cadence is Cadence.YEARLY:
        return f"{day} {MONTH_SHORT[month_anchor(rule) - 1].lower()}"
    return day


def _account_text(account: Account | None, dest: Account | None) -> str:
    name = account.name if account else ""
    return f"{name} {_ARROW} {dest.name}" if dest is not None else name


def _rule_sub_text(rule: RecurringRule, account: Account | None, dest: Account | None) -> str:
    parts = [_account_text(account, dest)]
    if rule.cadence is Cadence.QUARTERLY:
        months = sorted((rule.next_due.month - 1 + 3 * i) % 12 for i in range(4))
        parts.append(_SEP.join(MONTH_SHORT[m].lower() for m in months))
    if rule.end_date is not None:
        parts.append(f"ends {_day_label(rule.end_date)} {rule.end_date.year}")
    return _SEP.join(p for p in parts if p)


def _rule_amount_text(amount: int, direction: Direction | None, currency: str) -> str:
    if direction is Direction.TRANSIT:
        return f"{_TRANSIT_GLYPH} {format_figure(amount, currency)}"
    if direction is None:
        return format_figure(amount, currency)
    return format_figure(signed_effect(amount, direction), currency, plus=True)


@dataclass(frozen=True, slots=True)
class RuleContext:
    """What a row needs beside the rule: lookups, the live amount and the override history."""

    category: Category | None
    account: Account | None
    dest: Account | None
    names: Mapping[int, Category]
    amount_minor: int
    overrides: Sequence[RecurringOverride]
    formula_amounts: Mapping[date, int]
    cycle: bool
    today: date
    upcoming_url: str


def _coef_percent(bps: int) -> str:
    return format(bps_to_percent(bps).normalize(), "f")


def _override_month(day: date) -> str:
    return f"{MONTH_SHORT[day.month - 1]} {day.year}"


def _override_diff_text(rule_amount: int, override_amount: int, currency: str) -> str:
    diff = override_delta(rule_amount, override_amount)
    if diff.direction is DeltaDirection.UP:
        return format_figure(diff.magnitude_minor, currency, plus=True)
    if diff.direction is DeltaDirection.DOWN:
        return format_figure(-diff.magnitude_minor, currency)
    return format_figure(0, currency)


def _new_override_url(rule_id: int) -> str:
    return "/".join((RECURRING_PATH, str(rule_id), "overrides", "new"))


def _remove_url(rule_id: int, occurrence: date) -> str:
    return f"{_new_override_url(rule_id)}?occurrence_date={occurrence.isoformat()}&remove=1"


def _override_line(
    rule: RecurringRule, ov: RecurringOverride, currency: str, formula_amounts: Mapping[date, int]
) -> OverrideLine:
    label = _override_month(ov.occurrence_date)
    if ov.amount_override is None:
        amount, delta = "skipped", ""
    else:
        amount = f"{format_figure(ov.amount_override, currency)} {currency}"
        base = formula_amounts.get(ov.occurrence_date)
        if rule.amount_formula is None:
            delta = _override_diff_text(rule.default_amount, ov.amount_override, currency)
        elif base is not None:
            delta = f"formula {format_figure(base, currency)}"
        else:
            delta = ""
    consumed = ov.promoted_to_txn_id is not None
    return OverrideLine(
        label=label,
        amount_text=amount,
        delta_text="promoted" if consumed else delta,
        consumed=consumed,
        remove_url="" if consumed else _remove_url(rule.id, ov.occurrence_date),
        remove_label=f"Remove override {label}",
    )


def _formula_lines(
    formula: AmountFormula, names: Mapping[int, Category]
) -> tuple[FormulaLine, ...]:
    return tuple(
        FormulaLine(
            sign=_MINUS if t.sign == "-" else "+",
            label=f"{_coef_percent(t.coefficient_bps)} %",
            sources=tuple(
                (names[cid].name, _rule_hue(names[cid]))
                for cid in t.source_category_ids
                if cid in names
            ),
        )
        for t in formula.terms
    )


def _cadence_text(rule: RecurringRule) -> str:
    day = f"day {day_anchor(rule):02d}"
    if rule.cadence is Cadence.YEARLY:
        day = f"{day} {MONTH_SHORT[month_anchor(rule) - 1].lower()}"
    return f"{rule.cadence.value}{_SEP}{day}"


def rule_delete_url(rule_id: int) -> str:
    """The delete-rule confirm dialog and its action (``GET`` shows, ``POST`` deletes)."""
    return "/".join((RULES_URL, str(rule_id), "delete"))


def _settings(rule: RecurringRule, ctx: RuleContext, currency: str) -> tuple[SettingLine, ...]:
    amount = (
        "formula"
        if rule.amount_formula is not None
        else f"{format_figure(rule.default_amount, currency)} {currency}{_SEP}fixed"
    )
    end = f"{_day_label(rule.end_date)} {rule.end_date.year}" if rule.end_date else "no end"
    start = f"{_day_label(rule.start_date)} {rule.start_date.year}"
    return (
        SettingLine("amount", amount),
        SettingLine("cadence", _cadence_text(rule)),
        SettingLine("start \N{MIDDLE DOT} stop", f"{start}{_SEP}{end}"),
        SettingLine("account", _account_text(ctx.account, ctx.dest)),
    )


def _menu(
    rule: RecurringRule, title: str, amount: str, sub: str, upcoming: str
) -> tuple[str, str, tuple[Mapping[str, str | bool], ...]]:
    """Menu title, sub line and items: edit, view in upcoming, delete (the only delete path)."""
    items: tuple[Mapping[str, str | bool], ...] = (
        {"label": "edit", "hx_get": "/".join((RECURRING_PATH, str(rule.id), "edit"))},
        {"label": f"view in upcoming {_ARROW}", "href": upcoming},
        {
            "label": "delete",
            "hx_get": rule_delete_url(rule.id),
            "danger": True,
        },
    )
    return f"{title}{_SEP}{amount}", sub, items


def _formula_note(rule: RecurringRule, ctx: RuleContext, currency: str) -> str:
    """Handoff description line: how the amount is worked out and the next date with its amount."""
    due = next_text(rule.next_due, ctx.today)
    amount = f"{format_figure(ctx.amount_minor, currency)} {currency}"
    return (
        "worked out per period from the recurring occurrences of these categories, "
        f"overrides included{_SEP}next: {due} {_ARROW} {amount}"
    )


def _detail(rule: RecurringRule, ctx: RuleContext, currency: str) -> RuleDetail:
    """The expanded panel: settings, formula terms and the override history, newest first."""
    history = sorted(ctx.overrides, key=lambda o: o.occurrence_date, reverse=True)
    formula = rule.amount_formula
    return RuleDetail(
        expand_id=f"detail-rule-{rule.id}",
        settings=_settings(rule, ctx, currency),
        formula=_formula_lines(formula, ctx.names) if formula else (),
        formula_next=_formula_note(rule, ctx, currency) if formula else "",
        overrides=tuple(_override_line(rule, o, currency, ctx.formula_amounts) for o in history),
        new_override_url=_new_override_url(rule.id),
        upcoming_url=ctx.upcoming_url,
    )


def rule_row(
    rule: RecurringRule, ctx: RuleContext, *, expanded: bool = False, focus: bool = False
) -> RuleRowView:
    """One row; ``ctx.amount_minor`` is the effective amount on ``next_due`` (formula, override)."""
    category, account = ctx.category, ctx.account
    currency = account.currency if account else ""
    title = rule.default_description or "\N{EM DASH}"
    if ctx.cycle:
        title = f"{title} (formula cycle)"
    overdue = rule.next_due < ctx.today
    count = len(ctx.overrides)
    amount_text = _rule_amount_text(
        ctx.amount_minor, category.direction if category else None, currency
    )
    sub = _rule_sub_text(rule, account, ctx.dest)
    detail = _detail(rule, ctx, currency)
    menu_title, menu_sub, menu_items = _menu(
        rule, title, f"{amount_text} {currency}", sub, ctx.upcoming_url
    )
    return RuleRowView(
        dom_id=f"rule-{rule.id}",
        rule_id=rule.id,
        day_text=_day_text(rule),
        title=title,
        sub=sub,
        category_name=category.name if category else "",
        category_hue=_rule_hue(category),
        amount_text=amount_text,
        currency=currency,
        next_text=(
            f"{_OVERDUE} {_day_label(rule.next_due)} overdue"
            if overdue
            else next_text(rule.next_due, ctx.today)
        ),
        overdue=overdue,
        overrides_badge=(f"{_REPEAT} {count} override{'' if count == 1 else 's'}" if count else ""),
        formula=rule.amount_formula is not None,
        expandable=True,
        expanded=expanded,
        focus=focus,
        detail=detail,
        menu_id=f"menu-rule-{rule.id}",
        menu_title=menu_title,
        menu_sub=menu_sub,
        menu_items=menu_items,
    )


def group_rows(rows: Sequence[tuple[Cadence, RuleRowView]]) -> tuple[CadenceGroup, ...]:
    """Rows (already sorted) under their cadence label, in fixed cadence order, empty ones out."""
    return tuple(
        CadenceGroup(cadence.value.upper(), tuple(r for c, r in rows if c is cadence))
        for cadence in CADENCE_ORDER
        if any(c is cadence for c, _ in rows)
    )


def ended_rule(rule: RecurringRule, category: Category | None) -> EndedRuleView:
    """A stopped rule: ``Gifts · ended 31 dec 2025``."""
    name = rule.default_description or (category.name if category else "\N{EM DASH}")
    ended = (
        f"ended {_day_label(rule.end_date)} {rule.end_date.year}"
        if rule.end_date is not None
        else "stopped"
    )
    return EndedRuleView(name=name, hue=_rule_hue(category), ended_text=ended)


def recurring_hero(totals: RecurringTotals, currency: str) -> RulesHero:
    """Out as the figure; in, net, count and the spread note below (quarterly, yearly per month)."""
    out = -totals.monthly_out_minor
    note = _SEP.join(
        (
            f"in {format_figure(totals.monthly_in_minor, currency, plus=True)}",
            f"net {format_figure(totals.net_minor, currency, plus=True)}",
            f"{totals.rule_count} rule{'' if totals.rule_count == 1 else 's'}",
            "quarterly and yearly rules spread per month",
        )
    )
    return RulesHero(
        figure=format_figure(out, currency),
        fit=hero_fit(out, currency),
        unit=f"{currency} out",
        note=note,
    )


def _options(pairs: Sequence[tuple[str, str]], selected: str | None) -> tuple[FilterOption, ...]:
    return tuple(FilterOption(value, label, value == selected) for value, label in pairs)


def filter_bar(
    filters: PlanRulesFilters, *, categories: Sequence[Category], accounts: Sequence[Account]
) -> RulesFilterBar:
    """Option lists for the five filters with the current choice marked."""
    return RulesFilterBar(
        cadences=_options(
            [(c.value, c.value) for c in CADENCE_ORDER],
            filters.cadence.value if filters.cadence else None,
        ),
        categories=_options(
            [(str(c.id), c.name) for c in categories],
            str(filters.category_id) if filters.category_id else None,
        ),
        accounts=_options(
            [(str(a.id), a.name) for a in accounts],
            str(filters.account_id) if filters.account_id else None,
        ),
        directions=_options(
            [(d.value, label) for d, label in _DIRECTION_LABELS],
            filters.direction.value if filters.direction else None,
        ),
        search=filters.search,
    )


def summary_text(
    filters: PlanRulesFilters, *, categories: Sequence[Category], accounts: Sequence[Account]
) -> str:
    """The active filters by name for the no-matches state."""
    parts: list[str] = []
    if filters.cadence:
        parts.append(filters.cadence.value)
    parts.extend(c.name for c in categories if c.id == filters.category_id)
    parts.extend(a.name for a in accounts if a.id == filters.account_id)
    if filters.direction:
        parts.append(dict(_DIRECTION_LABELS)[filters.direction])
    if filters.search:
        parts.append(
            f"\N{LEFT DOUBLE QUOTATION MARK}{filters.search}\N{RIGHT DOUBLE QUOTATION MARK}"
        )
    return _SEP.join(parts)
