"""Plan > Rules view model (T-LU20, ADR-0107).

Pure: rule rows and totals in; the strings, ids and flags ``pages/plan/rules.html`` prints out.
Rules are grouped by cadence and sorted by day of month, then id, so a row never moves when an
occurrence is promoted (``next_due`` is shown, never sorted on). Money text comes from
``domain.money.format_figure``, the signed effect from ``services.ledger_totals.signed_effect``,
hues from ``domain.category_colors``. Templates print these values and do no math.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Final

from budget_planner.domain import category_colors
from budget_planner.domain.accounts import Account
from budget_planner.domain.categories import Category
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.money import format_figure
from budget_planner.domain.recurring import RecurringRule
from budget_planner.services.ledger_totals import RecurringTotals, signed_effect
from budget_planner.web.view_models import MONTH_SHORT, HeroFit, hero_fit

RULES_URL: Final = "/plan/rules"
_SEP: Final = " \N{MIDDLE DOT} "
_ARROW: Final = "\N{RIGHTWARDS ARROW}"
_TRANSIT_GLYPH: Final = "\N{RIGHTWARDS ARROW OVER LEFTWARDS ARROW}"
_REPEAT: Final = "\N{ANTICLOCKWISE OPEN CIRCLE ARROW}"
_OVERDUE: Final = "\N{BLACK UP-POINTING TRIANGLE}"
_WEEKDAYS: Final = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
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
class RuleRowView:
    """One rule row; the expand button and the row menu are rendered, their content is T-LU21."""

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


def _rule_hue(category: Category | None) -> str:
    return category_colors.category_color(category.color if category else None).name or ""


def next_text(due: date, today: date) -> str:
    """``sun 01 nov``; the year follows once it is not the current one."""
    text = f"{_WEEKDAYS[due.weekday()]} {due.day:02d} {MONTH_SHORT[due.month - 1].lower()}"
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


def rule_row(
    rule: RecurringRule,
    *,
    category: Category | None,
    account: Account | None,
    dest: Account | None,
    amount_minor: int,
    override_count: int,
    cycle: bool,
    today: date,
) -> RuleRowView:
    """One row; ``amount_minor`` is the effective amount on ``next_due`` (formula, override)."""
    currency = account.currency if account else ""
    title = rule.default_description or "\N{EM DASH}"
    if cycle:
        title = f"{title} (formula cycle)"
    overdue = rule.next_due < today
    return RuleRowView(
        dom_id=f"rule-{rule.id}",
        rule_id=rule.id,
        day_text=_day_text(rule),
        title=title,
        sub=_rule_sub_text(rule, account, dest),
        category_name=category.name if category else "",
        category_hue=_rule_hue(category),
        amount_text=_rule_amount_text(
            amount_minor, category.direction if category else None, currency
        ),
        currency=currency,
        next_text=(
            f"{_OVERDUE} {_day_label(rule.next_due)} overdue"
            if overdue
            else next_text(rule.next_due, today)
        ),
        overdue=overdue,
        overrides_badge=(
            f"{_REPEAT} {override_count} override{'' if override_count == 1 else 's'}"
            if override_count
            else ""
        ),
        formula=rule.amount_formula is not None,
        expandable=bool(override_count) or rule.amount_formula is not None,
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
