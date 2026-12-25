"""Ledger page view-models for the new shell (T-UR09, ADR-0107 section 3).

Pure: rows, day totals and filters in; the strings, ids and flags the handoff
markup prints out (``pages/ledger/actual*.html``). Money text comes from
``domain.money.format_figure`` (U+2212 and ``+`` owned there), the signed
effect of a row from ``services.ledger_totals.signed_effect``, category hues
from ``domain.category_colors``. Templates print these values and do no math.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from types import MappingProxyType
from typing import TYPE_CHECKING, Final
from urllib.parse import urlencode

from budget_planner.domain import category_colors
from budget_planner.domain.accounts import Account
from budget_planner.domain.categories import Category
from budget_planner.domain.enums import Direction
from budget_planner.domain.money import format_figure
from budget_planner.domain.recurring import RecurringRule
from budget_planner.services.ledger_totals import (
    signed_effect,
)
from budget_planner.web.ledger_export import filter_query
from budget_planner.web.ledger_types import LedgerFilters, ViewKind, view_kinds
from budget_planner.web.paths import EDIT_PATH
from budget_planner.web.view_models import MONTH_SHORT, HeroFit, hero_fit

if TYPE_CHECKING:
    from budget_planner.web.ledger_data import FilterSummary, TxnRow

WEEKDAYS: Final = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
TRANSIT_GLYPH: Final = "\N{RIGHTWARDS ARROW OVER LEFTWARDS ARROW}"  # U+21C4, the handoff glyph
_ARROW: Final = "\N{RIGHTWARDS ARROW}"
_EN_DASH: Final = "\N{EN DASH}"
_QUOTES: Final = ("\N{LEFT DOUBLE QUOTATION MARK}", "\N{RIGHT DOUBLE QUOTATION MARK}")
SEP: Final = " \N{MIDDLE DOT} "
_DIRECTION_LABELS: Final[Mapping[str, str]] = MappingProxyType(
    {"expense": "expense", "income": "income", "transit": "transfer"}
)


VIEW_TITLES: Final[Mapping[ViewKind, str]] = MappingProxyType(
    {
        "actual": "spent this period",
        "upcoming": "upcoming",
    }
)


@dataclass(frozen=True, slots=True)
class LedgerTab:
    """One view tab (``actual 616``)."""

    label: str
    href: str
    current: bool
    tour_pin: int = 0  # the ledger tour's slot 1, on the actual tab of the actual view; 0 = none


def ledger_tabs(view: ViewKind, counts: Mapping[str, int]) -> tuple[LedgerTab, ...]:
    """The view tabs (actual, upcoming) with their counts; actual links to the bare /ledger."""
    return tuple(
        LedgerTab(
            label=f"{kind} {counts[kind]}" if kind in counts else kind,
            href="/ledger" if kind == "actual" else f"/ledger?view={kind}",
            current=kind == view,
            tour_pin=1 if kind == view == "actual" else 0,
        )
        for kind in view_kinds()
    )


@dataclass(frozen=True, slots=True)
class LedgerHero:
    """The "spent this period" figure (omitted when a needed FX rate is not cached)."""

    figure: str
    fit: HeroFit
    currency: str
    label: str = ""
    unit: str = ""
    note: str = ""
    wide: bool = False


def ledger_hero(spent_minor: int | None, currency: str) -> LedgerHero | None:
    """Hero of the Actual view; ``None`` when the figure is unknown."""
    if spent_minor is None:
        return None
    return LedgerHero(
        figure=format_figure(spent_minor, currency),
        fit=hero_fit(spent_minor, currency),
        currency=currency,
        unit=currency,
    )


@dataclass(frozen=True, slots=True)
class FilterOption:
    """One ``<option>`` of a filter select."""

    value: str
    label: str
    selected: bool


@dataclass(frozen=True, slots=True)
class FilterBar:
    """Values of ``fragments/ledger/filter-bar.html`` (query names stay the contract's)."""

    date_from: str
    date_to: str
    search: str
    categories: tuple[FilterOption, ...]
    accounts: tuple[FilterOption, ...]
    directions: tuple[FilterOption, ...]
    expanded: bool


def filter_bar(
    filters: LedgerFilters,
    categories: Sequence[Category],
    accounts: Sequence[Account],
) -> FilterBar:
    """Select options with the active filter marked; the bar opens for a category or account filter
    (the date window is the pay-period default, as the handoff's collapsed bar)."""
    return FilterBar(
        date_from=filters.date_from.isoformat() if filters.date_from else "",
        date_to=filters.date_to.isoformat() if filters.date_to else "",
        search=filters.search or "",
        categories=tuple(
            FilterOption(str(c.id), c.name, c.id in filters.category_ids) for c in categories
        ),
        accounts=tuple(
            FilterOption(str(a.id), a.name, a.id in filters.account_ids) for a in accounts
        ),
        directions=tuple(
            FilterOption(value, label, filters.direction == value)
            for value, label in _DIRECTION_LABELS.items()
        ),
        expanded=bool(filters.category_ids or filters.account_ids),
    )


def short_date(day: date) -> str:
    return f"{day.day:02d} {MONTH_SHORT[day.month - 1].upper()}"


def due_text(day: date) -> str:
    """``mon 07 dec``: lower-case weekday and short date (the Upcoming due-date wording)."""
    return f"{WEEKDAYS[day.weekday()].lower()} {short_date(day).lower()}"


def _numeric_date(day: date) -> str:
    return f"{day.day:02d}/{day.month:02d}/{day.year}"


def no_matches_text(summary: FilterSummary) -> str:
    """The active filters by name for the no-matches state (names, direction, dates, search)."""
    parts: list[str] = [*summary.category_names, *summary.account_names]
    if summary.direction:
        parts.append(_DIRECTION_LABELS.get(summary.direction, summary.direction))
    if summary.date_from and summary.date_to:
        span = f"{_numeric_date(summary.date_from)} {_EN_DASH} {_numeric_date(summary.date_to)}"
        parts.append(span)
    elif summary.date_from:
        parts.append(f"from {_numeric_date(summary.date_from)}")
    elif summary.date_to:
        parts.append(f"until {_numeric_date(summary.date_to)}")
    if summary.search:
        parts.append(f"{_QUOTES[0]}{summary.search}{_QUOTES[1]}")
    return SEP.join(parts)


MenuItem = Mapping[str, str | bool]
"""One row-menu item: the keys ``fragments/menus/row-menu.html`` reads (unset keys omitted)."""


@dataclass(frozen=True, slots=True)
class TxnRowView:
    """One transaction row of the Actual table."""

    id: int
    title: str
    sub: str
    category_name: str
    category_hue: str
    amount_text: str
    currency: str
    select_label: str
    menu_id: str
    menu_title: str
    menu_sub: str
    menu_items: tuple[MenuItem, ...]
    guide_focus: bool = (
        False  # the newest actual entry of the page: slots 2 and 3 of the ledger tour
    )
    tour_transfer: bool = False  # the newest transfer: slot 4, the guide's step 5 point (#778)


@dataclass(frozen=True, slots=True)
class TxnDayView:
    """A day group: the heading with its net, then the day's rows."""

    label: str
    net_text: str
    rows: tuple[TxnRowView, ...]


def signed_text(amount: int, direction: Direction | None, currency: str) -> str:
    """Signed figure in the account's currency (ADR-0008); a transit shows ``⇄ amount``."""
    if direction is Direction.TRANSIT:
        return f"{TRANSIT_GLYPH} {format_figure(amount, currency)}"
    if direction is None:
        return format_figure(amount, currency)
    return format_figure(signed_effect(amount, direction), currency, plus=True)


def _amount_text(row: TxnRow) -> str:
    return signed_text(row.amount, row.category.direction if row.category else None, row.currency)


def _txn_row_view(row: TxnRow) -> TxnRowView:
    title = row.description or "\N{EM DASH}"
    account = row.account.name if row.account else ""
    sub = f"{account} {_ARROW} {row.dest_account.name}" if row.dest_account else account
    amount = _amount_text(row)
    category = row.category.name if row.category else ""
    colour = category_colors.category_color(row.category.color if row.category else None)
    base = f"/transactions/{row.id}"
    return TxnRowView(
        id=row.id,
        title=title,
        sub=sub,
        category_name=category,
        category_hue=colour.name or "",
        amount_text=amount,
        currency=row.currency,
        select_label=f"Select {title}, {amount} {row.currency}",
        menu_id=f"menu-txn-{row.id}",
        menu_title=f"{title}{SEP}{amount} {row.currency}",
        menu_sub=f"{short_date(row.operation_date)}{SEP}{sub}",
        menu_items=(
            {"label": "edit", "hx_get": f"{base}{EDIT_PATH}"},
            {
                "label": "delete",
                "hx_post": f"{base}/delete",
                "hx_target": f"#txn-{row.id}",
                "hx_swap": "outerHTML",
                "hx_confirm": "Delete this transaction?",
                "danger": True,
            },
        ),
    )


def _flag_transfer(days: list[tuple[date, list[TxnRowView]]], rows: Sequence[TxnRow]) -> None:
    """The newest transfer on the page (rows are newest first) carries the guide's slot 4."""
    transit = {r.id for r in rows if r.category and r.category.direction is Direction.TRANSIT}
    for _day, views in days:
        for i, view in enumerate(views):
            if view.id in transit:
                views[i] = replace(view, tour_transfer=True)
                return


def _is_actual(row: TxnRow) -> bool:
    """A real entry: not a transfer (transit), which the guide's entry step never targets."""
    return row.category is None or row.category.direction is not Direction.TRANSIT


def actual_days(
    rows: Sequence[TxnRow],
    day_nets: Mapping[str, int | None],
    base_currency: str,
    focus_id: int = 0,
) -> tuple[TxnDayView, ...]:
    """Group rows (already newest first) by operation date; the net is in the base currency."""
    days: list[tuple[date, list[TxnRowView]]] = []
    for row in rows:
        if not days or days[-1][0] != row.operation_date:
            days.append((row.operation_date, []))
        days[-1][1].append(_txn_row_view(row))
    actual_ids = {r.id for r in rows if _is_actual(r)}
    newest = focus_id if focus_id in actual_ids else max(actual_ids, default=0)  # guide focus
    for _, views in days:
        views[:] = [replace(v, guide_focus=v.id == newest) for v in views]
    _flag_transfer(days, rows)
    out: list[TxnDayView] = []
    for day, views in days:
        net = day_nets.get(day.isoformat())
        out.append(
            TxnDayView(
                label=f"{WEEKDAYS[day.weekday()]} {short_date(day)}",
                net_text=""
                if net is None
                else f"NET {format_figure(net, base_currency, plus=True)}",
                rows=tuple(views),
            )
        )
    return tuple(out)


def ledger_url(view: ViewKind, filters: LedgerFilters) -> str:
    """The canonical page URL of a view under the live filters (what a reload must reopen)."""
    return "/ledger?" + urlencode([("view", view), *filter_query(filters)])


@dataclass(frozen=True, slots=True)
class PageLinks:
    """Pagination of the Actual view (plain links; page 1 has no newer link)."""

    page: int
    newer_url: str | None
    older_url: str | None


def page_links(filters: LedgerFilters, *, has_next: bool) -> PageLinks:
    """Links to the neighbouring pages, carrying the live filters."""
    base = [("view", "actual"), *filter_query(filters)]
    if filters.page_size != LedgerFilters().page_size:
        base.append(("page_size", str(filters.page_size)))

    def url(page: int) -> str:
        return "/ledger?" + urlencode([*base, ("page", str(page))])

    return PageLinks(
        page=filters.page,
        newer_url=url(filters.page - 1) if filters.page > 1 else None,
        older_url=url(filters.page + 1) if has_next else None,
    )


# --- T-UR10a: the recently-deleted view ---------------------------------------------------------

_RESTORE: Final = "restore"


def category_hue(category: Category | None) -> str:
    return category_colors.category_color(category.color if category else None).name or ""


@dataclass(frozen=True, slots=True)
class DeletedRowView:
    """One recently-deleted row (transaction, planned item or category)."""

    dom_id: str
    deleted_at: str
    due_text: str
    title: str
    category_name: str
    category_hue: str
    direction_text: str
    amount_text: str
    restore_url: str
    status: str = ""
    when: str = ""
    tour_first: bool = False  # the first row of the page: the page tour's slots 2 and 3 (#350)


_DIRECTION_ARROWS: Final[Mapping[str, str]] = MappingProxyType(
    {"income": "\N{UPWARDS ARROW}", "expense": "\N{DOWNWARDS ARROW}", "transit": TRANSIT_GLYPH}
)


def _restore_url(collection: str, entity_id: int) -> str:
    return f"/{collection}/{entity_id}/{_RESTORE}"


def deleted_money_row(
    kind: str,
    entity_id: int,
    *,
    deleted_at: str,
    day: date,
    description: str | None,
    amount: int,
    category: Category | None,
    account: Account | None,
) -> DeletedRowView:
    """A deleted transaction (``kind`` txn) or planned item (planned): signed figure and restore."""
    currency = account.currency if account else ""
    direction = category.direction if category else None
    return DeletedRowView(
        dom_id=f"deleted-{kind}-{entity_id}",
        deleted_at=deleted_at,
        due_text=short_date(day),
        title=description or "\N{EM DASH}",
        category_name=category.name if category else "",
        category_hue=category_hue(category),
        direction_text="",
        amount_text=f"{signed_text(amount, direction, currency)} {currency}".strip(),
        restore_url=_restore_url("transactions" if kind == "txn" else "planned", entity_id),
    )


def deleted_category_row(category: Category, *, deleted_at: str) -> DeletedRowView:
    """A deleted (archived) category: name chip, direction and restore."""
    value = category.direction.value
    return DeletedRowView(
        dom_id=f"deleted-category-{category.id}",
        deleted_at=deleted_at,
        due_text="",
        title="",
        category_name=category.name,
        category_hue=category_hue(category),
        direction_text=f"{_DIRECTION_ARROWS.get(value, '')} {_DIRECTION_LABELS.get(value, value)}",
        amount_text="",
        restore_url=_restore_url("categories", category.id),
    )


def ended_rule_row(rule: RecurringRule, category: Category | None) -> DeletedRowView:
    """A stopped rule (inactive, not deleted), read-only: ``31 DEC 2025`` or ``stopped``."""
    ended = (
        f"{short_date(rule.end_date)} {rule.end_date.year}"
        if rule.end_date is not None
        else "stopped"
    )
    return DeletedRowView(
        dom_id=f"ended-rule-{rule.id}",
        deleted_at="",
        status="stopped" if rule.end_date is None else "ended",
        when="" if rule.end_date is None else ended,
        due_text="",
        title=_rule_name(rule, category),
        category_name=category.name if category else "",
        category_hue=category_hue(category),
        direction_text="",
        amount_text="",
        restore_url="",
    )


def deleted_rule_row(
    rule: RecurringRule, category: Category | None, *, deleted_at: str
) -> DeletedRowView:
    """A soft-deleted rule: name, category chip, when, restore."""
    return DeletedRowView(
        dom_id=f"deleted-rule-{rule.id}",
        deleted_at=deleted_at,
        status="deleted",
        when=deleted_at,
        due_text="",
        title=_rule_name(rule, category),
        category_name=category.name if category else "",
        category_hue=category_hue(category),
        direction_text="",
        amount_text="",
        restore_url=_restore_url("recurring", rule.id),
    )


def _rule_name(rule: RecurringRule, category: Category | None) -> str:
    return rule.default_description or (category.name if category else "\N{EM DASH}")
