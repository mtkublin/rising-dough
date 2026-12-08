"""Plan hub — Rising Dough v2 (ADR-0051 §5).

Renders a tabbed shell (Budget · Year · Forecast · Analytics) with the
period header above tabs. Each tab assembles data from the existing
service helpers and renders a v2 template.
"""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, Response

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.services import (
    budget as budget_service,
    export as export_service,
    forecast as forecast_service,
    upcoming_ledger,
)
from budget_planner.services.recurring_formula import FormulaFx
from budget_planner.web import plan_data, upcoming_export, upcoming_params
from budget_planner.web.deps import (
    current_user_id,
    get_db,
    get_formula_fx,
    get_settings_dep,
    get_today,
)
from budget_planner.web.http_headers import (
    CONTENT_DISPOSITION,
    CSV_MEDIA_TYPE,
    PARQUET_MEDIA_TYPE,
)
from budget_planner.web.params import (
    EXPORT_FORMATS,
    query_choice,
    query_int,
    require_year_month,
)
from budget_planner.web.paths import UPCOMING_EXPORT_PATH
from budget_planner.web.rendering import render

router = APIRouter(tags=["plan"])

PlanTab = Literal["budget", "year", "forecast", "analytics"]
_VALID: tuple[PlanTab, ...] = ("budget", "year", "forecast", "analytics")


@router.get("/plan", response_class=HTMLResponse)
def plan(
    request: Request,
    tab: str = "budget",
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
) -> HTMLResponse:
    tab_norm: PlanTab = query_choice("tab", tab, _VALID) or "budget"
    today_d = clock.today_local(settings)
    month_scoped = tab_norm in {"budget", "analytics"}
    query = request.query_params if month_scoped else {}
    require_year_month(request.query_params.get("year"), query.get("month"))
    picked = budget_service.resolve_picker_month(
        conn, user_id, today_d, year_raw=query.get("year"), month_raw=query.get("month")
    )
    ctx: dict[str, Any] = plan_data.base_context(tab_norm, today_d, settings.base_currency, picked)
    if tab_norm == "budget":
        budget = plan_data.budget_view_for(conn, user_id, picked, today_d, settings)
        ctx["budget"] = budget
        ctx["period"] = plan_data.budget_period_for(picked, budget, query.get("pick_year"))
        return render(request, "pages/plan/budget.html", nav_current="plan", **ctx)
    if tab_norm == "year":
        ctx["year_page"] = plan_data.year_page_for(
            conn, user_id, today_d, request.query_params.get("year"), settings=settings
        )
        return render(request, "pages/plan/year.html", nav_current="plan", **ctx)
    if tab_norm == "forecast":
        requested = query_int(
            "horizon",
            request.query_params.get("horizon"),
            choices=plan_data.FORECAST_HORIZON_CHOICES,
        )
        horizon = forecast_service.normalize_horizon(
            None if requested is None else str(requested), plan_data.FORECAST_HORIZON_CHOICES
        )
        ctx["forecast"] = plan_data.forecast_page_for(
            conn,
            user_id,
            settings,
            today_d,
            horizon=horizon,
            choices=plan_data.FORECAST_HORIZON_CHOICES,
        )
        ctx["unconverted_note"] = plan_data.forecast_rate_note(conn, user_id, settings, today_d)
        return render(request, "pages/plan/forecast.html", nav_current="plan", **ctx)
    ctx["analytics"] = plan_data.analytics_page_for(
        conn, user_id, picked, request.query_params, settings=settings
    )
    return render(request, "pages/plan/analytics.html", nav_current="plan", **ctx)


@router.get(UPCOMING_EXPORT_PATH)
def upcoming_export_download(
    request: Request,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
    fx: FormulaFx = Depends(get_formula_fx),
) -> Response:
    """Ledger > Upcoming export (F1.4): every row of the view for the query's range and filters.

    Lives here because this router has no path prefix (the URL is ``/upcoming/export``).
    """
    params = request.query_params
    fmt = query_choice("format", params.get("format"), EXPORT_FORMATS) or "csv"
    view = upcoming_ledger.build_upcoming(
        conn,
        user_id,
        fx=fx,
        range=upcoming_params.parse_upcoming_range(conn, user_id, params, today),
        filters=upcoming_params.parse_upcoming_filters(params),
        today=today,
    )
    rows = upcoming_export.export_rows(conn, user_id, view)
    columns = upcoming_export.COLUMNS
    stamp = today.strftime("%Y%m%d")
    if fmt == "parquet":
        return Response(
            content=export_service.export_parquet(rows, columns),
            media_type=PARQUET_MEDIA_TYPE,
            headers={CONTENT_DISPOSITION: f'attachment; filename="upcoming_{stamp}.parquet"'},
        )
    return Response(
        content=export_service.export_csv(rows, columns),
        media_type=CSV_MEDIA_TYPE,
        headers={CONTENT_DISPOSITION: f'attachment; filename="upcoming_{stamp}.csv"'},
    )
