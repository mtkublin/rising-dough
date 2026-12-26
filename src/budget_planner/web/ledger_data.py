"""Ledger page data assembly (T-064, T-Q265).

Filter parsing, row hydration and template-context building for the unified
``/ledger`` page and its fragments. Services compute; this module only reads
them through service entry points and names the template keys (ADR-0142), so
the router stays parse, call, render (ADR-0130).
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from typing import Final
from zoneinfo import ZoneInfo

from fastapi import Request
from fastapi.responses import HTMLResponse

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.domain import category_colors
from budget_planner.domain.accounts import Account
from budget_planner.domain.categories import Category
from budget_planner.domain.enums import Direction
from budget_planner.domain.limits import PAGE_SIZE_MAX
from budget_planner.domain.periods import UpcomingRange
from budget_planner.domain.planned import PlannedTransaction
from budget_planner.domain.recurring import RecurringRule
from budget_planner.domain.transactions import Transaction, TransactionFilter
from budget_planner.services import (
    account_planned as account_planned_service,
    accounts as accounts_service,
    categories as categories_service,
    fx as fx_service,
    guide as guide_service,
    ledger_totals,
    occurrence_link,
    planned as planned_service,
    recurring as recurring_service,
    recurring_formula as formula_svc,
    recurring_rules,
    transactions as transactions_service,
    upcoming_ledger,
    upcoming_range,
)
from budget_planner.web import ledger_upcoming_view as upcoming_view, ledger_view, upcoming_params
from budget_planner.web.htmx import HX_TRIGGER
from budget_planner.web.http_headers import HX_PUSH_URL
from budget_planner.web.ledger_export import ExportLinks, export_links
from budget_planner.web.ledger_types import LedgerFilters, ViewKind, view_kinds
from budget_planner.web.params import query_choice, query_date, query_int
from budget_planner.web.rendering import render_context

FILTER_FORM_ID: Final = "ledger-filters"
_PAGE_SIZE_DEFAULT: Final = 50
_DIRECTIONS: Final = tuple(d.value for d in Direction)
_SCOPES: Final = ("all", "unpromoted")
_PLANNED_LOOKBACK: Final = timedelta(days=30)
_PLANNED_LOOKAHEAD: Final = timedelta(days=180)
_DELETED_DAYS: Final = 90

Row = Mapping[str, object]


@dataclass(frozen=True, slots=True)
class TxnRow:
    """One hydrated transaction row for the ledger Actual view and the entry-row partial."""

    id: int
    operation_date: date
    amount: int
    description: str | None
    category: Category | None
    account: Account | None
    dest_account: Account | None
    currency: str


def parse_filters(request: Request) -> LedgerFilters:
    """Parse the shared ledger filter from the request's query params."""
    q = request.query_params
    account_id = query_int("account_id", q.get("account_id"))
    category_id = query_int("category_id", q.get("category_id"))
    page = max(1, query_int("page", q.get("page")) or 1)
    size = query_int("page_size", q.get("page_size")) or _PAGE_SIZE_DEFAULT
    size = max(1, min(size, PAGE_SIZE_MAX))
    return LedgerFilters(
        date_from=query_date("date_from", q.get("date_from")),
        date_to=query_date("date_to", q.get("date_to")),
        account_ids=(account_id,) if account_id is not None else (),
        category_ids=(category_id,) if category_id is not None else (),
        direction=query_choice("direction", q.get("direction"), _DIRECTIONS),
        search=q.get("q") or None,
        page=page,
        page_size=size,
    )


def txn_filter(filters: LedgerFilters) -> TransactionFilter:
    """The one mapping from the shared ledger filter to a transaction filter (list and export)."""
    return TransactionFilter(
        date_from=filters.date_from,
        date_to=filters.date_to,
        account_ids=filters.account_ids,
        category_ids=filters.category_ids,
        directions=_direction_tuple(filters.direction),
        description_contains=filters.search,
    )


def parse_txn_filter(request: Request) -> TransactionFilter:
    """Parse the transaction export filter: the ledger filter plus the amount bounds."""
    q = request.query_params
    return replace(
        txn_filter(parse_filters(request)),
        amount_min=query_int("min_amount", q.get("min_amount")),
        amount_max=query_int("max_amount", q.get("max_amount")),
    )


def _lookups(
    conn: sqlite3.Connection, user_id: int
) -> tuple[dict[int, Category], dict[int, Account]]:
    cats = {c.id: c for c in categories_service.list_all(conn, user_id, include_deleted=True)}
    accts = {a.id: a for a in accounts_service.list_all(conn, user_id, include_deleted=True)}
    return cats, accts


def hydrate_txn_rows(
    conn: sqlite3.Connection, user_id: int, rows: Sequence[Transaction]
) -> list[TxnRow]:
    """Attach category and account objects to transactions for display and export."""
    cats, accts = _lookups(conn, user_id)
    out: list[TxnRow] = []
    for r in rows:
        acc = accts.get(r.account_id)
        out.append(
            TxnRow(
                id=r.id,
                operation_date=r.operation_date,
                amount=r.amount,
                description=r.description,
                category=cats.get(r.category_id),
                account=acc,
                dest_account=accts.get(r.dest_account_id)
                if r.dest_account_id is not None
                else None,
                currency=acc.currency if acc else "",
            )
        )
    return out


def _direction_tuple(raw: str | None) -> tuple[Direction, ...]:
    """Map the string filter from the chip select to a `Direction` tuple.

    Empty / unknown value → no filter. V.34 — fixes the dead Direction chip.
    """
    if not raw:
        return ()
    try:
        return (Direction(raw),)
    except ValueError:
        return ()


def _actual_rows(conn: sqlite3.Connection, user_id: int, filters: LedgerFilters) -> list[TxnRow]:
    txn_filter_ = replace(
        txn_filter(filters),
        limit=filters.page_size,
        offset=(filters.page - 1) * filters.page_size,
        order_desc=True,
    )
    return hydrate_txn_rows(
        conn, user_id, transactions_service.list_filtered(conn, user_id, txn_filter_)
    )


def _ledger_day_nets(
    conn: sqlite3.Connection, settings: Settings, rows: Sequence[TxnRow]
) -> dict[str, int | None]:
    """Per-day net for the Actual view via ``ledger_totals.actual_day_nets`` (ADR-0008, T-D48)."""
    items = [
        (r.operation_date, r.amount, r.category.direction if r.category else None, r.currency)
        for r in rows
    ]
    # Cached rates only (ADR-0139): rendering never touches the network. Each row
    # converts at its own day's rate; the reference day is the newest one shown.
    fx = fx_service.converter_for(conn, settings, max((i[0] for i in items), default=date.min))
    return ledger_totals.actual_day_nets(
        items, lambda amount, day, ccy: fx.to_base(amount, ccy, day)
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class FilterSummary:
    """Structured description of the active ledger filters for the no-matches state (T-UR34c)."""

    category_names: tuple[str, ...] = ()
    account_names: tuple[str, ...] = ()
    direction: str | None = None
    search: str | None = None
    date_from: date | None = None
    date_to: date | None = None

    @property
    def is_active(self) -> bool:
        """True when at least one filter narrows the list."""
        return bool(
            self.category_names
            or self.account_names
            or self.direction
            or self.search
            or self.date_from
            or self.date_to
        )


def filter_summary(
    filters: LedgerFilters,
    categories: Mapping[int, Category],
    accounts: Mapping[int, Account],
) -> FilterSummary:
    """Describe the active filters by name (unknown ids are skipped); no formatting."""
    return FilterSummary(
        category_names=tuple(categories[i].name for i in filters.category_ids if i in categories),
        account_names=tuple(accounts[i].name for i in filters.account_ids if i in accounts),
        direction=filters.direction,
        search=filters.search,
        date_from=filters.date_from,
        date_to=filters.date_to,
    )


def period_spent_minor(
    conn: sqlite3.Connection, user_id: int, settings: Settings, today: date
) -> int | None:
    """Actual hero "spent this period": expenses in the Budget/Today pay window, base currency.

    The window is resolved as Budget and Today resolve it (``resolve_period_start`` +
    ``fiscal_window``, ADR-0151 section 2), not the calendar month.

    ``None`` when a needed FX rate is not cached (the hero omits a wrong figure).
    """
    window = account_planned_service.resolve_window(conn, user_id, today)
    rows = hydrate_txn_rows(
        conn,
        user_id,
        transactions_service.list_filtered(
            conn,
            user_id,
            TransactionFilter(
                date_from=window.start,
                date_to=window.last_day,
                directions=(Direction.EXPENSE,),
                live_accounts_only=True,
            ),
        ),
    )
    fx = fx_service.converter_for(conn, settings, today)
    items = [
        (r.operation_date, r.amount, r.category.direction if r.category else None, r.currency)
        for r in rows
    ]
    return ledger_totals.spent_minor(items, lambda amount, day, ccy: fx.to_base(amount, ccy, day))


def _tab_counts(
    conn: sqlite3.Connection, user_id: int, settings: Settings, today: date, *, upcoming: int | None
) -> dict[str, int]:
    """Ledger tab counts: every transaction, and the items the Upcoming tab lists.

    ``upcoming`` is the count of the page being rendered; for the Actual view it is the
    count of the default range (the current pay period), so the tab reads the same everywhere.
    """
    if upcoming is None:
        fx = formula_svc.formula_fx_for(conn, user_id, settings, today)
        default = upcoming_ledger.build_upcoming(
            conn,
            user_id,
            fx=fx,
            range=upcoming_range.current(conn, user_id, today),
            filters=upcoming_ledger.UpcomingFilters(),
            today=today,
        )
        upcoming = upcoming_view.item_count(default)
    return {"actual": transactions_service.count_filtered(conn, user_id), "upcoming": upcoming}


def _page_keys(
    view: ViewKind, rows: Sequence[object], filters: LedgerFilters, today: date
) -> dict[str, object]:
    return {
        "view": view,
        "rows": rows,
        "page": filters.page,
        "page_size": filters.page_size,
        "has_next": view == "actual" and len(rows) == filters.page_size,
        "today_date": today,
    }


def _focus_entry_id(conn: sqlite3.Connection, user_id: int, settings: Settings) -> int:
    """The guide's newest actual entry while a run is on; 0 otherwise."""
    facts = guide_service.focus_facts(
        conn, user_id, clock.today_local(settings), ("entry", "transfer")
    )
    return facts.focus_entry_id if facts else 0


def _upcoming_groups(
    conn: sqlite3.Connection,
    user_id: int,
    view: upcoming_ledger.UpcomingView,
    look: upcoming_view.Lookups,
    *,
    base_currency: str,
    today: date,
) -> tuple[upcoming_view.UpcomingDayView, ...]:
    """The Upcoming day groups; the guide's bill row (step 8) carries its slot during a run."""
    facts = guide_service.focus_facts(conn, user_id, today, ("bill",))
    return upcoming_view.day_views(
        view,
        today=today,
        base_currency=base_currency,
        look=look,
        bill_rule_id=facts.focus_bill_rule_id if facts else 0,
    )


def _actual_keys(
    conn: sqlite3.Connection,
    user_id: int,
    settings: Settings,
    *,
    filters: LedgerFilters,
    rows: Sequence[TxnRow],
    day_nets: Mapping[str, int | None],
) -> dict[str, object]:
    """Keys of ``fragments/ledger/actual-table.html``: day groups, pagination, empty states."""
    cats, accts = _lookups(conn, user_id)
    summary = filter_summary(filters, cats, accts)
    has_next = len(rows) == filters.page_size
    return {
        "days": ledger_view.actual_days(
            rows, day_nets, settings.base_currency, _focus_entry_id(conn, user_id, settings)
        ),
        "links": ledger_view.page_links(filters, has_next=has_next),
        "color_rules": category_colors.color_rules(r.category.color for r in rows if r.category),
        "no_matches": not rows and (summary.is_active or filters.page > 1),
        "summary_text": ledger_view.no_matches_text(summary),
    }


def _view_template(view: ViewKind) -> str:
    return f"fragments/ledger/{view}-table.html"


def _upcoming_bar(
    conn: sqlite3.Connection,
    user_id: int,
    params: Mapping[str, str],
    shown: UpcomingRange,
    today: date,
) -> tuple[upcoming_view.RangeBar, UpcomingRange | None]:
    """The range bar for ``shown`` and the range one step on (``None`` when cleared)."""
    current = upcoming_range.current(conn, user_id, today)
    cells = [
        (k, upcoming_range.stepped(conn, user_id, today, current, k) if k else current)
        for k in upcoming_view.picker_steps()
    ]
    bar = upcoming_view.range_bar(
        params,
        shown=shown,
        step_now=query_int("step", params.get("step")) or 0,
        current=current,
        cells=cells,
    )
    following = (
        None if shown.kind == "all" else upcoming_range.stepped(conn, user_id, today, shown, 1)
    )
    return bar, following


def _upcoming_filter_keys(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    params: Mapping[str, str],
    view: upcoming_ledger.UpcomingView,
    bar: upcoming_view.RangeBar,
    filters: upcoming_ledger.UpcomingFilters,
) -> dict[str, object]:
    """Keys of the filter bar and the no-match state (T-LU16)."""
    return {
        "filter_bar": upcoming_view.filter_bar(
            params,
            categories_service.list_all(conn, user_id),
            accounts_service.list_all(conn, user_id),
        ),
        "no_match": upcoming_view.no_match(view, bar, filters),
    }


def _upcoming_lookups(
    conn: sqlite3.Connection, user_id: int, view: upcoming_ledger.UpcomingView
) -> upcoming_view.Lookups:
    """Categories, accounts, rules and the linked payments the Upcoming rows read."""
    cats, accts = _lookups(conn, user_id)
    rules = {r.id: r for r in recurring_service.list_rules(conn, user_id, active_only=False)}
    linked = occurrence_link.linked_transactions(
        conn, user_id, upcoming_view.promoted_txn_ids(view)
    )
    return upcoming_view.Lookups(cats=cats, accts=accts, rules=rules, linked=linked)


def upcoming_context(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    settings: Settings,
    params: Mapping[str, str],
    today: date,
) -> dict[str, object]:
    """Template keys of the Upcoming view: hero, range bar, day groups, footer, tabs (F3.12a-g)."""
    base_ccy = settings.base_currency
    shown = upcoming_params.parse_upcoming_range(conn, user_id, params, today)
    filters = upcoming_params.parse_upcoming_filters(params)
    view = upcoming_ledger.build_upcoming(
        conn,
        user_id,
        fx=formula_svc.formula_fx_for(conn, user_id, settings, today),
        range=shown,
        filters=filters,
        today=today,
    )
    bar, following = _upcoming_bar(conn, user_id, params, shown, today)
    look = _upcoming_lookups(conn, user_id, view)
    cats = look.cats
    csv_url, parquet_url = upcoming_view.export_links_for(params)
    count = upcoming_view.item_count(view)
    hero = upcoming_view.upcoming_hero(view, bar, base_ccy)
    return {
        "view": "upcoming",
        "nav_current": "ledger",
        "new_entry_url": "/add?when=planned&dialog=1",  # Upcoming adds a planned entry (T-LU23)
        "title": hero.label,
        "hero": hero,
        "tabs": ledger_view.ledger_tabs(
            "upcoming", _tab_counts(conn, user_id, settings, today, upcoming=count)
        ),
        "range_bar": bar,
        "day_groups": _upcoming_groups(
            conn, user_id, view, look, base_currency=base_ccy, today=today
        ),
        "footer": upcoming_view.footer(view, bar, following, filters.type),
        **_upcoming_filter_keys(conn, user_id, params=params, view=view, bar=bar, filters=filters),
        "color_rules": upcoming_view.color_rules_of(view, cats),
        "is_empty": count == 0,
        "empty_text": f"Nothing planned or repeating in {bar.name or bar.span}.",
        "show_all_url": None if shown.kind == "all" else bar.all_url,
        "refresh_url": upcoming_view.refresh_url(params),
        "export": ExportLinks(csv=csv_url, parquet=parquet_url),
        "today_date": today,
    }


def table_context(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    settings: Settings,
    view: ViewKind,
    filters: LedgerFilters,
    today: date,
    params: Mapping[str, str] | None = None,
) -> dict[str, object]:
    """Template keys for the ``/ledger/table`` fragment."""
    if view == "upcoming":
        return {
            **upcoming_context(conn, user_id, settings=settings, params=params or {}, today=today),
            "oob_export": True,  # the menu sits outside the swapped region; refresh it with it
            "oob": True,
        }
    actual = _actual_rows(conn, user_id, filters)
    day_nets = _ledger_day_nets(conn, settings, actual)
    view_keys = _actual_keys(
        conn, user_id, settings, filters=filters, rows=actual, day_nets=day_nets
    )
    hero = ledger_view.ledger_hero(
        period_spent_minor(conn, user_id, settings, today), settings.base_currency
    )
    cats = {c.id: c for c in categories_service.list_all(conn, user_id, include_deleted=True)}
    return {
        **_page_keys(view, actual, filters, today),
        **view_keys,
        "day_nets": day_nets,
        "categories_by_id": cats,
        "export": export_links(view, filters),
        "oob_export": True,  # the menu sits outside the swapped region; refresh it with it
        # hero and tab counts sit outside the swapped region too: they refresh with the rows
        "title": ledger_view.VIEW_TITLES[view],
        "hero": hero,
        "tabs": ledger_view.ledger_tabs(
            view, _tab_counts(conn, user_id, settings, today, upcoming=None)
        ),
        "oob": True,
    }


def render_table_for(
    request: Request,
    conn: sqlite3.Connection,
    user_id: int,
    *,
    settings: Settings,
    view: ViewKind,
    today: date,
) -> HTMLResponse:
    """Render the ledger table fragment for ``view`` (shared by the legacy fragment aliases)."""
    filters = parse_filters(request)
    ctx = table_context(
        conn,
        user_id,
        settings=settings,
        view=view,
        filters=filters,
        today=today,
        params=request.query_params,
    )
    response = render_context(request, _view_template(view), ctx)
    if request.headers.get(HX_TRIGGER) == FILTER_FORM_ID:
        # A filter change keeps the URL in step, so a reload or Back reopens the same filters.
        response.headers[HX_PUSH_URL] = (
            upcoming_view.upcoming_url(request.query_params)
            if view == "upcoming"
            else ledger_view.ledger_url(view, filters)
        )
    return response


def _deleted_stamp(deleted_at: datetime | None, tz_name: str) -> str:
    """``29 OCT 20:30`` in the display timezone (a naive stamp is UTC, ADR-0007)."""
    if deleted_at is None:
        return ""
    aware = deleted_at if deleted_at.tzinfo else deleted_at.replace(tzinfo=UTC)
    return aware.astimezone(ZoneInfo(tz_name)).strftime("%d %b %H:%M").upper()


def _hues(*groups: Sequence[Category | None]) -> list[str | None]:
    """The stored colours of the categories in ``groups`` (a missing category has none)."""
    return [c.color if c else None for group in groups for c in group]


def deleted_rule_rows(
    ended: Sequence[RecurringRule],
    gone: Sequence[RecurringRule],
    cats: Mapping[int, Category],
    tz: str,
) -> tuple[ledger_view.DeletedRowView, ...]:
    """The recently deleted rules (with restore), then the ended ones (read-only)."""
    return (
        *(
            ledger_view.deleted_rule_row(
                r, cats.get(r.category_id), deleted_at=_deleted_stamp(r.deleted_at, tz)
            )
            for r in gone
        ),
        *(ledger_view.ended_rule_row(r, cats.get(r.category_id)) for r in ended),
    )


def _deleted_money_rows(
    kind: str,
    items: Sequence[Transaction | PlannedTransaction],
    cats: Mapping[int, Category],
    accts: Mapping[int, Account],
    tz: str,
) -> tuple[ledger_view.DeletedRowView, ...]:
    """Deleted transactions (``kind`` txn) or planned items (planned) as rows."""
    return tuple(
        ledger_view.deleted_money_row(
            kind,
            i.id,
            deleted_at=_deleted_stamp(i.deleted_at, tz),
            day=i.operation_date,
            description=i.description,
            amount=i.amount,
            category=cats.get(i.category_id),
            account=accts.get(i.account_id),
        )
        for i in items
    )


def _mark_first(
    rows: tuple[ledger_view.DeletedRowView, ...],
) -> tuple[ledger_view.DeletedRowView, ...]:
    """Flag the first row, the one the page tour pins; no rows stay as they are."""
    return (replace(rows[0], tour_first=True), *rows[1:]) if rows else rows


def deleted_context(
    conn: sqlite3.Connection, user_id: int, settings: Settings
) -> dict[str, object]:
    """Template keys of the Recently deleted page: soft-deleted rows of the last 90 days."""
    cats, accts = _lookups(conn, user_id)
    tz = settings.display_timezone
    txns = transactions_service.list_recently_deleted(conn, user_id, days=_DELETED_DAYS)
    planned = planned_service.list_recently_deleted(conn, user_id, days=_DELETED_DAYS)
    archived = categories_service.list_recently_deleted(conn, user_id, days=_DELETED_DAYS)
    ended = recurring_rules.list_ended(conn, user_id)
    gone = recurring_rules.list_recently_deleted(conn, user_id, days=_DELETED_DAYS)
    txn_rows = _deleted_money_rows("txn", txns, cats, accts, tz)
    planned_rows = _deleted_money_rows("planned", planned, cats, accts, tz)
    if txn_rows:
        txn_rows = _mark_first(txn_rows)
    else:
        planned_rows = _mark_first(planned_rows)
    return {
        "nav_current": "ledger",
        "txn_rows": txn_rows,
        "planned_rows": planned_rows,
        "category_rows": tuple(
            ledger_view.deleted_category_row(c, deleted_at=_deleted_stamp(c.deleted_at, tz))
            for c in archived
        ),
        "rule_rows": deleted_rule_rows(ended, gone, cats, tz),
        "color_rules": category_colors.color_rules(
            _hues(
                [cats.get(t.category_id) for t in txns],
                [cats.get(p.category_id) for p in planned],
                [cats.get(r.category_id) for r in (*ended, *gone)],
                archived,
            )
        ),
    }


def _lookup_keys(
    conn: sqlite3.Connection,
    user_id: int,
    filters: LedgerFilters,
    live: tuple[list[Category], list[Account]],
) -> dict[str, object]:
    """Category and account lists, the id lookup and the no-matches filter summary."""
    cats_all = categories_service.list_all(conn, user_id, include_deleted=True)
    accts_all = accounts_service.list_all(conn, user_id, include_deleted=True)
    return {
        "categories": live[0],
        "accounts": live[1],
        "categories_by_id": {c.id: c for c in cats_all},
        "filter_summary": filter_summary(
            filters, {c.id: c for c in cats_all}, {a.id: a for a in accts_all}
        ),
    }


def _chrome_keys(
    conn: sqlite3.Connection,
    user_id: int,
    settings: Settings,
    today: date,
    *,
    view: ViewKind,
    filters: LedgerFilters,
    spent: int | None,
) -> dict[str, object]:
    """Keys of the Actual page chrome: hero, view tabs, filter bar, export links, lookups."""
    live = (categories_service.list_all(conn, user_id), accounts_service.list_all(conn, user_id))
    tab_counts = _tab_counts(conn, user_id, settings, today, upcoming=None)
    return {
        **_lookup_keys(conn, user_id, filters, live),
        "nav_current": "ledger",
        "title": ledger_view.VIEW_TITLES[view],
        "hero": ledger_view.ledger_hero(spent, settings.base_currency),
        "tabs": ledger_view.ledger_tabs(view, tab_counts),
        "bar": ledger_view.filter_bar(filters, live[0], live[1]),
        "export": export_links(view, filters),
        "views": view_kinds(),
        "filters": filters,
        "tab_counts": tab_counts,
    }


def index_context(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    settings: Settings,
    view: ViewKind,
    filters: LedgerFilters,
    today: date,
    params: Mapping[str, str] | None = None,
) -> dict[str, object]:
    """Template keys for the ``/ledger`` page shell (``params`` = the query, for Upcoming)."""
    if view == "upcoming":
        return upcoming_context(conn, user_id, settings=settings, params=params or {}, today=today)
    actual = _actual_rows(conn, user_id, filters)
    day_nets = _ledger_day_nets(conn, settings, actual)
    spent = period_spent_minor(conn, user_id, settings, today)
    page_keys = _actual_keys(
        conn, user_id, settings, filters=filters, rows=actual, day_nets=day_nets
    )
    chrome = _chrome_keys(conn, user_id, settings, today, view=view, filters=filters, spent=spent)
    return {
        **_page_keys(view, actual, filters, today),
        **chrome,
        **page_keys,
        "spent_minor": spent,
        "day_nets": day_nets,
    }
