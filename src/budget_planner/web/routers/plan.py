"""Plan hub — Rising Dough v2 (ADR-0051 §5).

Renders a tabbed shell (Budget · Year · Rules · Forecast · Analytics) with the
period header above tabs. Each tab assembles data from the existing
service helpers and renders a v2 template.
"""

from __future__ import annotations

import sqlite3
from dataclasses import replace
from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.domain.errors import NotFoundError
from budget_planner.services import (
    export as export_service,
    goal_views,
    goals as goals_service,
    guide as guide_svc,
    pay_periods,
    recurring as recurring_svc,
    recurring_rules as rules_svc,
    shelf as shelf_svc,
    upcoming_ledger,
)
from budget_planner.services.recurring_formula import FormulaFx
from budget_planner.web import (
    goal_views as goal_tab,
    plan_data,
    plan_rules_data,
    plan_rules_view,
    shelf_view,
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
from budget_planner.web.goal_allocation_edit import (
    edit_dialog,
    edit_from_allocation_form,
    edit_preview_response,
)
from budget_planner.web.goal_allocation_view import preview_response
from budget_planner.web.goal_forms import (
    GOAL_ALLOCATE,
    GOAL_ARCHIVE,
    GOAL_DELETE,
    GOAL_RELEASE,
    allocate_or_release,
    allocation_dialog,
    create_from_form,
    delete_allocation_response,
    edit_from_form,
    goal_currency,
    goal_edit_dialog,
    goal_new_dialog,
    parse_goal_form,
    parse_order,
    restore_allocation_response,
    saved_goal_response,
    unarchive_toast,
)
from budget_planner.web.htmx import Event, add_events, redirect_headers_from, toast_payload
from budget_planner.web.http_headers import (
    CONTENT_DISPOSITION,
    CSV_MEDIA_TYPE,
    HX_REQUEST,
    PARQUET_MEDIA_TYPE,
)
from budget_planner.web.params import (
    EXPORT_FORMATS,
    ParamError,
    query_choice,
    query_int,
    require_year_month,
)
from budget_planner.web.paths import GOALS_TAB_URL, UPCOMING_EXPORT_PATH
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
        if guide_svc.running_step(conn, user_id) == "ripple":
            budget = replace(budget, ripple=True)
        ctx["budget"] = budget
        ctx["period"] = plan_data.budget_period_for(picked, budget, query.get("pick_year"))
        return render(request, "pages/plan/budget.html", nav_current="plan", **ctx)
    if tab_norm == "year":
        ctx["year_page"] = plan_data.year_page_for(
            conn, user_id, today_d, request.query_params.get("year"), settings=settings
        )
        return render(request, "pages/plan/year.html", nav_current="plan", **ctx)
    if tab_norm == "forecast":
        guide_svc.tour_opened(conn, user_id, clock.utc_now(), "ripple")  # opening it ends step 10
        ctx |= plan_data.forecast_context(conn, user_id, settings, today_d, request.query_params)
        return render(request, "pages/plan/forecast.html", nav_current="plan", **ctx)
    if tab_norm == "goals":
        overview = goal_views.goals_overview(conn, user_id, today_d, settings)
        ctx["goals"] = goal_tab.goals_tab(overview)
        ctx["shelf"] = shelf_view.shelf_view(
            shelf_svc.shelf(conn, user_id, now=clock.utc_now(), tz=settings.display_timezone)
        )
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


# --- Plan > Goals (T-GS05): detail page, dialogs and writes under /goals ---


@router.get("/goals/new", response_class=HTMLResponse)
def new_form(
    request: Request,
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
) -> Response:
    return goal_new_dialog(request, conn, user_id, today=today, settings=settings)


@router.post("/goals")
def create_goal(
    request: Request,
    *,
    kind: str = Form(""),
    name: str = Form(""),
    target_amount: str = Form(""),
    currency: str = Form(""),
    deadline: str = Form(""),
    color: str = Form(""),
    note: str = Form(""),
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
) -> Response:
    parsed = parse_goal_form(
        kind=kind,
        name=name,
        target_amount=target_amount,
        currency=goal_currency(kind, currency, settings.base_currency),
        deadline=deadline,
        color=color,
        note=note,
    )
    response = add_events(
        create_from_form(request, conn, user_id, parsed, today=today, settings=settings),
        Event.STARTER_CHANGED,
    )
    guide_svc.refresh(conn, user_id, clock.utc_now())  # a first goal may tick guide step 11
    return response


@router.get("/goals/{goal_id:int}", response_class=HTMLResponse)
def detail(
    goal_id: int,
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
) -> Response:
    view = goal_views.goal_detail(conn, user_id, goal_id, today, settings)
    if view is None:
        return not_found_response(request, "goal", goal_id)
    page = goal_tab.goal_detail_page(view, today)
    return render(
        request, "pages/goals/detail.html", nav_current="plan", detail=view, page=page, today=today
    )


@router.get("/goals/{goal_id:int}/edit", response_class=HTMLResponse)
def edit_form(
    goal_id: int,
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
) -> Response:
    try:
        return goal_edit_dialog(request, conn, user_id, goal_id, today=today, settings=settings)
    except NotFoundError:
        return not_found_response(request, "goal", goal_id)


@router.post("/goals/order")
def reorder(
    request: Request,
    order: str = Form(""),
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    ids = parse_order(order)
    if ids is None:
        raise ParamError({"order": "Send the goal ids in the new order"})
    try:
        goals_service.reorder_goals(conn, user_id, ids)
    except NotFoundError:
        return not_found_response(request, "goal", order)
    if request.headers.get(HX_REQUEST) != "true":
        return RedirectResponse(GOALS_TAB_URL, status_code=303)
    return saved_goal_response(request, "Order saved")


@router.post("/goals/{goal_id:int}")
def edit_goal(
    goal_id: int,
    request: Request,
    *,
    kind: str = Form(""),
    name: str = Form(""),
    target_amount: str = Form(""),
    deadline: str = Form(""),
    color: str = Form(""),
    note: str = Form(""),
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
) -> Response:
    try:
        current = goals_service.owned_goal(conn, user_id, goal_id)
    except NotFoundError:
        return not_found_response(request, "goal", goal_id)
    parsed = parse_goal_form(
        kind=str(current.kind),
        name=name,
        target_amount=target_amount,
        currency=current.currency,
        deadline=deadline,
        color=color,
        note=note,
        fixed_kind=current.kind,
    )
    return add_events(
        edit_from_form(
            request,
            conn,
            user_id,
            goal_id,
            parsed,
            today=today,
            settings=settings,
            posted_kind=kind,
        ),
        Event.STARTER_CHANGED,
    )


@router.get("/goals/{goal_id:int}/archive", response_class=HTMLResponse)
def archive_form(
    goal_id: int,
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
) -> Response:
    view = goal_views.goal_detail(conn, user_id, goal_id, today, settings)
    if view is None:
        return not_found_response(request, "goal", goal_id)
    return dialog_response(request, GOAL_ARCHIVE, {"detail": view})


@router.post("/goals/{goal_id:int}/archive")
def archive(
    goal_id: int,
    request: Request,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
) -> Response:
    try:
        goal = goals_service.archive_goal(conn, user_id, goal_id, today)
    except NotFoundError:
        return not_found_response(request, "goal", goal_id)
    return saved_goal_response(request, f"{goal.name} archived")


@router.post("/goals/{goal_id:int}/unarchive")
def unarchive(
    goal_id: int,
    request: Request,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    try:
        goal = goals_service.unarchive_goal(conn, user_id, goal_id)
    except NotFoundError:
        return not_found_response(request, "goal", goal_id)
    message = f"{goal.name} is back. Nothing is set aside yet."
    return saved_goal_response(request, message, toast=unarchive_toast(goal_id, message))


@router.get("/goals/{goal_id:int}/delete", response_class=HTMLResponse)
def delete_form(
    goal_id: int,
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
) -> Response:
    view = goal_views.goal_detail(conn, user_id, goal_id, today, settings)
    if view is None:
        return not_found_response(request, "goal", goal_id)
    return dialog_response(request, GOAL_DELETE, {"detail": view})


@router.post("/goals/{goal_id:int}/delete")
def delete(
    goal_id: int,
    request: Request,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    try:
        goal = goals_service.owned_goal(conn, user_id, goal_id)
        goals_service.delete_goal(conn, user_id, goal_id)
    except NotFoundError:
        return not_found_response(request, "goal", goal_id)
    message = f"{goal.name} deleted."
    response = saved_goal_response(request, message, toast=toast_payload("success", message))
    response.headers.update(redirect_headers_from(request, f"/goals/{goal_id}", GOALS_TAB_URL))
    return response


# --- Plan > Goals allocations (T-GS05b): allocate, release, edit and delete events ---


@router.get("/goals/{goal_id:int}/allocate", response_class=HTMLResponse)
def allocate_form(
    goal_id: int,
    request: Request,
    *,
    account_id: str = "",
    amount: str | None = None,
    use: str = "",
    op_date: str = "",
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
) -> Response:
    """The allocate dialog; with ``amount`` it is the live result-line fragment instead."""
    try:
        if amount is not None:
            return preview_response(
                request,
                conn,
                user_id,
                goal_id,
                account_id=account_id,
                amount=amount,
                today=today,
                settings=settings,
            )
        return allocation_dialog(
            request,
            conn,
            user_id,
            goal_id,
            template=GOAL_ALLOCATE,
            today=today,
            settings=settings,
            account_id=account_id,
            amount=use,
            op_date=op_date,
        )
    except NotFoundError:
        return not_found_response(request, "goal", goal_id)


@router.post("/goals/{goal_id:int}/allocate")
def allocate(
    goal_id: int,
    request: Request,
    *,
    account_id: str = Form(""),
    amount: str = Form(""),
    op_date: str = Form(""),
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
) -> Response:
    try:
        return add_events(
            allocate_or_release(
                request,
                conn,
                user_id,
                goal_id,
                release=False,
                account_id=account_id,
                amount=amount,
                op_date=op_date,
                today=today,
                settings=settings,
            ),
            Event.STARTER_CHANGED,
        )
    except NotFoundError:
        return not_found_response(request, "goal", goal_id)


@router.get("/goals/{goal_id:int}/release", response_class=HTMLResponse)
def release_form(
    goal_id: int,
    request: Request,
    *,
    account_id: str = "",
    amount: str | None = None,
    use: str = "",
    op_date: str = "",
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
) -> Response:
    try:
        if amount is not None:
            return preview_response(
                request,
                conn,
                user_id,
                goal_id,
                account_id=account_id,
                amount=amount,
                today=today,
                settings=settings,
                release=True,
            )
        return allocation_dialog(
            request,
            conn,
            user_id,
            goal_id,
            template=GOAL_RELEASE,
            today=today,
            settings=settings,
            account_id=account_id,
            amount=use,
            op_date=op_date,
        )
    except NotFoundError:
        return not_found_response(request, "goal", goal_id)


@router.post("/goals/{goal_id:int}/release")
def release(
    goal_id: int,
    request: Request,
    *,
    account_id: str = Form(""),
    amount: str = Form(""),
    op_date: str = Form(""),
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
) -> Response:
    try:
        return add_events(
            allocate_or_release(
                request,
                conn,
                user_id,
                goal_id,
                release=True,
                account_id=account_id,
                amount=amount,
                op_date=op_date,
                today=today,
                settings=settings,
            ),
            Event.STARTER_CHANGED,
        )
    except NotFoundError:
        return not_found_response(request, "goal", goal_id)


@router.get("/goals/allocations/{allocation_id:int}/edit", response_class=HTMLResponse)
def edit_allocation_form(
    allocation_id: int,
    request: Request,
    *,
    amount: str | None = None,
    use: str = "",
    op_date: str = "",
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
) -> Response:
    """The edit dialog; with ``amount`` it is the live result-line fragment instead."""
    try:
        if amount is not None:
            return edit_preview_response(
                request, conn, user_id, allocation_id, amount=amount, today=today, settings=settings
            )
        return edit_dialog(
            request,
            conn,
            user_id,
            allocation_id,
            today=today,
            settings=settings,
            use=use,
            op_date=op_date,
        )
    except NotFoundError:
        return not_found_response(request, "allocation", allocation_id)


@router.post("/goals/allocations/{allocation_id:int}/edit")
def edit_allocation(
    allocation_id: int,
    request: Request,
    *,
    amount: str = Form(""),
    op_date: str = Form(""),
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
) -> Response:
    try:
        return add_events(
            edit_from_allocation_form(
                request,
                conn,
                user_id,
                allocation_id,
                amount=amount,
                op_date=op_date,
                today=today,
                settings=settings,
            ),
            Event.STARTER_CHANGED,
        )
    except NotFoundError:
        return not_found_response(request, "allocation", allocation_id)


@router.post("/goals/allocations/{allocation_id:int}/delete")
def delete_allocation(
    allocation_id: int,
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
) -> Response:
    try:
        return add_events(
            delete_allocation_response(
                request, conn, user_id, allocation_id, today=today, settings=settings
            ),
            Event.STARTER_CHANGED,
        )
    except NotFoundError:
        return not_found_response(request, "allocation", allocation_id)


@router.post("/goals/allocations/{allocation_id:int}/restore")
def restore_allocation(
    allocation_id: int,
    request: Request,
    *,
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings_dep),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
) -> Response:
    try:
        return add_events(
            restore_allocation_response(
                conn, user_id, allocation_id, today=today, settings=settings
            ),
            Event.STARTER_CHANGED,
        )
    except NotFoundError:
        return not_found_response(request, "allocation", allocation_id)
