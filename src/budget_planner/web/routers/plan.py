"""Plan hub — Rising Dough v2 (ADR-0051 §5).

Renders a tabbed shell (Budget · Year · Rules · Forecast · Analytics) with the
period header above tabs. Each tab assembles data from the existing
service helpers and renders a v2 template.
"""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.services import (
    export as export_service,
    goal_views,
    pay_periods,
    recurring as recurring_svc,
    recurring_rules as rules_svc,
    upcoming_ledger,
)
from budget_planner.services.recurring_formula import FormulaFx
from budget_planner.web import (
    plan_data,
    plan_rules_data,
    plan_rules_view,
    upcoming_export,
    upcoming_params,
)
from budget_planner.web.deps import (
    current_user_id,
    get_db,
    get_formula_fx,
    get_settings_dep,
    get_today,
)
from budget_planner.web.dialogs import dialog_response, saved_response
from budget_planner.web.errors import not_found_response
from budget_planner.web.htmx import Event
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
from budget_planner.web.rendering import render, render_context

router = APIRouter(tags=["plan"])

PlanTab = Literal["budget", "year", "rules", "forecast", "analytics", "goals"]
_VALID: tuple[PlanTab, ...] = ("budget", "year", "rules", "forecast", "analytics", "goals")


@router.get("/plan", response_class=HTMLResponse)
def plan(
    request: Request,
    tab: str = "budget",
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
) -> Response:
    tab_norm: PlanTab = query_choice("tab", tab, _VALID) or "budget"
    if tab_norm == "rules":
        return RedirectResponse(plan_rules_view.RULES_URL, status_code=307)
    today_d = clock.today_local(settings)
    month_scoped = tab_norm in {"budget", "analytics"}
    query = request.query_params if month_scoped else {}
    require_year_month(request.query_params.get("year"), query.get("month"))
    picked = pay_periods.resolve_picker_month(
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
        ctx |= plan_data.forecast_context(conn, user_id, settings, today_d, request.query_params)
        return render(request, "pages/plan/forecast.html", nav_current="plan", **ctx)
    if tab_norm == "goals":
        ctx["goals"] = goal_views.goals_overview(conn, user_id, today_d, settings)
        return render(request, "pages/plan/goals.html", nav_current="plan", **ctx)
    ctx["analytics"] = plan_data.analytics_page_for(
        conn, user_id, picked, request.query_params, settings=settings
    )
    return render(request, "pages/plan/analytics.html", nav_current="plan", **ctx)


@router.get(plan_rules_view.RULES_URL, response_class=HTMLResponse)
def plan_rules(
    request: Request,
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
) -> Response:
    """Plan > Rules: recurring rules by cadence with the per-month hero and filters (T-LU20).

    ``?rule=<id>`` (repeatable) renders those rules expanded and scrolls the first into view; an id
    that is not the caller's live rule is a 404 on a full page and ignored on an HTMX refetch of the
    results (a rule deleted since the page was drawn) (T-LU21).
    """
    refetch = request.headers.get("HX-Request") == "true"
    open_ids: list[int] = []
    for raw in request.query_params.getlist("rule"):
        rule_id = query_int("rule", raw, minimum=1)
        if rule_id is None:
            continue
        if recurring_svc.find_rule(conn, user_id, rule_id) is None:
            if refetch:
                continue
            return not_found_response(request, "rule", rule_id)
        open_ids.append(rule_id)
    today_d = clock.today_local(settings)
    context = plan_rules_data.page_context(
        conn, user_id, settings, today_d, request.query_params, open_ids=open_ids
    )
    return render_context(request, "pages/plan/rules.html", context)


@router.get(plan_rules_view.RULES_URL + "/{rule_id:int}/delete", response_class=HTMLResponse)
def plan_rule_delete_form(
    rule_id: int,
    request: Request,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """The delete-rule confirm dialog (T-LU21): the only delete path of a recurring rule."""
    rule = recurring_svc.find_rule(conn, user_id, rule_id)
    if rule is None:
        return not_found_response(request, "rule", rule_id)
    return dialog_response(
        request,
        "fragments/dialogs/rule-delete.html",
        {
            "action": plan_rules_view.rule_delete_url(rule_id),
            "name": rule.default_description or "this rule",
        },
    )


@router.post(plan_rules_view.RULES_URL + "/{rule_id:int}/delete")
def plan_rule_delete(
    rule_id: int,
    request: Request,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    """Soft-delete the rule (audited); promoted entries stay in the ledger."""
    rule = recurring_svc.find_rule(conn, user_id, rule_id)
    if rule is None:
        return not_found_response(request, "rule", rule_id)
    rules_svc.delete_rule(conn, user_id, rule_id)
    name = rule.default_description or "Rule"
    return saved_response(
        request,
        None,
        {},
        message=f"Rule {name} deleted",
        events=(Event.LEDGER_STALE, Event.FORECAST_STALE, Event.BUDGET_STALE),
    )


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
