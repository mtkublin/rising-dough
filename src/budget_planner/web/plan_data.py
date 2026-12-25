"""Template-context assembly for the Plan hub (ADR-0051 section 5, ADR-0138).

No business logic: services compute, this module only names the template keys.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping
from datetime import date
from typing import get_args

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.services import (
    analytics as analytics_service,
    budget as budget_service,
    budget_overrides as budget_overrides_service,
    categories as categories_service,
    forecast as forecast_service,
    fortune as fortune_service,
    fx as fx_service,
    guide as guide_svc,
    pay_periods,
)
from budget_planner.services.forecast import MonthlyProjectionPoint
from budget_planner.web import accounts_data, plan_views, plan_year_view, view_models
from budget_planner.web.params import query_choice, query_int

BUDGET_TAB_URL = "/plan?tab=budget"
"""Base of the budget tab's period links (``&year=&month=`` follow)."""
FORECAST_TAB_URL = "/plan?tab=forecast&horizon="
"""Base of the forecast tab's horizon links (the months follow)."""
FORECAST_HORIZON_CHOICES: tuple[int, ...] = (6, 12, 24, 60)
"""The horizons (months) the forecast tab accepts; any other value is a 422."""


def forecast_summary(
    conn: sqlite3.Connection,
    user_id: int,
    settings: Settings,
    today: date,
    projection: tuple[MonthlyProjectionPoint, ...],
) -> forecast_service.ProjectionSummary | None:
    """Summary strip whose NOW is today's net worth, as on Accounts (ADR-0151 section 2)."""
    net_worth = _fortune(conn, user_id, settings, today).net_base
    return forecast_service.projection_summary(projection, now_value=net_worth)


def _fortune(
    conn: sqlite3.Connection, user_id: int, settings: Settings, today: date
) -> fortune_service.FortuneTotals:
    """Today's net worth; an account with no cached rate is left out (T-UR100)."""
    return fortune_service.compute_fortune(
        conn, user_id, fx_service.converter_for(conn, settings, today), skip_unconvertible=True
    )


def forecast_rate_note(
    conn: sqlite3.Connection, user_id: int, settings: Settings, today: date
) -> str | None:
    """Note naming the currencies the forecast leaves out for want of a rate (T-UR100)."""
    return accounts_data.rate_note(_fortune(conn, user_id, settings, today).unconverted_ccys)


def forecast_page_for(
    conn: sqlite3.Connection,
    user_id: int,
    settings: Settings,
    today: date,
    *,
    horizon: int,
    choices: tuple[int, ...],
) -> plan_views.ForecastPageView:
    """Hero, chart and table values of Plan · forecast for ``horizon`` months."""
    projection = forecast_service.monthly_projection(
        conn, user_id, settings, today, horizon=horizon
    )
    return plan_views.forecast_page(
        projection,
        forecast_summary(conn, user_id, settings, today, projection),
        horizon=horizon,
        choices=choices,
        currency=settings.base_currency,
        base_url=FORECAST_TAB_URL,
    )


def base_context(
    tab: str, today: date, base_ccy: str, picked: pay_periods.PickerMonth
) -> dict[str, object]:
    """Return the keys every Plan tab shares: selected month and its neighbours."""
    return {
        "tab": tab,
        "header": view_models.plan_header(tab, picked.year, picked.month),
        "today": today,
        "year": picked.year,
        "month": picked.month,
        "base_ccy": base_ccy,
        "period_prev_year": picked.prev_year,
        "period_prev_month": picked.prev_month,
        "period_next_year": picked.next_year,
        "period_next_month": picked.next_month,
    }


def budget_view_for(
    conn: sqlite3.Connection,
    user_id: int,
    picked: pay_periods.PickerMonth,
    today: date,
    settings: Settings,
) -> view_models.BudgetView:
    """Return the Plan · Budget view model for the picked month."""
    summary = budget_service.month_summary_for_picker(
        conn,
        user_id,
        picked,
        today,
        base_currency=settings.base_currency,
        display_timezone=settings.display_timezone,
    )
    edit_urls = {
        line.category_id: plan_year_view.OverrideTarget(
            line.category_id, line.category_name, picked.year, picked.month
        ).url(
            plan_year_view.row_tier(
                override_state(conn, user_id, line.category_id, picked.year, picked.month)
            )
        )
        for line in summary.lines
        if line.budgeted_minor is not None
    }
    facts = guide_svc.focus_facts(conn, user_id, today, ("budget", "one_month"))
    return view_models.budget_view(
        summary,
        today,
        settings.base_currency,
        edit_urls,
        focus_id=facts.budget_category_id if facts else 0,
        guided=facts is not None and guide_svc.running_step(conn, user_id) == "budget",
    )


def budget_period_for(
    picked: pay_periods.PickerMonth,
    budget: view_models.BudgetView,
    pick_year_raw: str | None = None,
) -> view_models.BudgetPeriod:
    """Return the Plan · Budget period nav (arrows and picker) for the picked month."""
    return view_models.budget_period(
        picked, budget.summary, BUDGET_TAB_URL, picker_view_year(pick_year_raw)
    )


def picker_view_year(raw: str | None) -> int | None:
    """Year the month picker grid shows (``?pick_year=``, F4.6b); ``None`` is the picked year."""
    return query_int("pick_year", raw, minimum=1900, maximum=2200)


def year_page_for(
    conn: sqlite3.Connection,
    user_id: int,
    today: date,
    year_raw: str | None,
    *,
    settings: Settings,
) -> plan_year_view.YearPage:
    """Plan · year values for the requested (or fiscal) year."""
    selected = pay_periods.resolve_picker_month(conn, user_id, today, year_raw=year_raw).year
    rows = budget_service.yearly_grid(
        conn, user_id, selected, display_timezone=settings.display_timezone
    )
    return plan_year_view.year_page(
        rows,
        selected,
        current=(today.year, today.month),
        currency=settings.base_currency,
        linkable=frozenset(
            c.id
            for c in categories_service.expense_categories(conn, user_id, include_archived=False)
        ),
    )


def override_state(
    conn: sqlite3.Connection, user_id: int, category_id: int, year: int, month: int
) -> plan_year_view.OverrideState:
    """The stored one-off, recurring and default amounts of a category and month."""
    one_off = budget_overrides_service.get_one_off(conn, user_id, category_id, year, month)
    recurring = budget_overrides_service.get_recurring(conn, user_id, category_id, month)
    default = budget_overrides_service.get_default(conn, user_id, category_id)
    return plan_year_view.OverrideState(
        one_off=None if one_off is None else one_off.amount,
        recurring=None if recurring is None else recurring.amount,
        default=None if default is None else default.amount,
    )


def override_dialog_for(
    conn: sqlite3.Connection,
    user_id: int,
    target: plan_year_view.OverrideTarget,
    *,
    tier: str,
    currency: str,
    amount_text: str | None = None,
    error: str | None = None,
) -> plan_year_view.OverrideDialog:
    """The override dialog of a category and month on scope ``tier``."""
    state = override_state(conn, user_id, target.category_id, target.year, target.month)
    return plan_year_view.override_dialog(
        target, tier=tier, state=state, currency=currency, amount_text=amount_text, error=error
    )


def remove_confirm_for(
    conn: sqlite3.Connection,
    user_id: int,
    target: plan_year_view.OverrideTarget,
    *,
    tier: str,
    currency: str,
) -> plan_year_view.RemoveConfirm:
    """The remove confirm for the ``tier`` override of a category and month."""
    state = override_state(conn, user_id, target.category_id, target.year, target.month)
    return plan_year_view.remove_confirm(target, tier=tier, state=state, currency=currency)


def analytics_page_for(
    conn: sqlite3.Connection,
    user_id: int,
    picked: pay_periods.PickerMonth,
    query: Mapping[str, str],
    *,
    settings: Settings,
) -> plan_views.AnalyticsPageView:
    """Plan · analytics values for the picked month and the requested range."""
    today = clock.today_local(settings)
    period = analytics_service.normalize_period(
        query_choice("period", query.get("period"), get_args(analytics_service.Period))
    )
    reference = analytics_service.reference_today(today, picked.year, picked.month)
    bundle = analytics_service.bundle(
        conn,
        user_id,
        fx_service.converter_for(conn, settings, today),
        today=today if picked.is_fiscal else reference,
        period=period,
        month_range=analytics_service.month_window(conn, user_id, today, picked),
    )
    colors = {
        c.id: c.color for c in categories_service.list_all(conn, user_id, include_deleted=True)
    }
    return plan_views.analytics_page(
        bundle, picked, colors, settings.base_currency, picker_view_year(query.get("pick_year"))
    )


def forecast_context(
    conn: sqlite3.Connection,
    user_id: int,
    settings: Settings,
    today: date,
    query: Mapping[str, str],
) -> dict[str, object]:
    """Template keys the forecast tab adds to the shared Plan context (hero, chart, rate note)."""
    requested = query_int("horizon", query.get("horizon"), choices=FORECAST_HORIZON_CHOICES)
    horizon = forecast_service.normalize_horizon(
        None if requested is None else str(requested), FORECAST_HORIZON_CHOICES
    )
    return {
        "forecast": forecast_page_for(
            conn, user_id, settings, today, horizon=horizon, choices=FORECAST_HORIZON_CHOICES
        ),
        "unconverted_note": forecast_rate_note(conn, user_id, settings, today),
    }
