"""Goals router (T-GS05, requirements section 12.1, ADR-0142).

The Goals tab itself is ``GET /plan?tab=goals`` (``routers/plan.py``). This router owns the goal
detail page, the create/edit/archive/delete dialogs and their POSTs, bring back and reorder.
Allocation routes are T-GS05b. Business rules live in ``services.goals``; this router parses,
calls one service entry point and answers with a dialog or a saved response.
"""

from __future__ import annotations

import sqlite3
from datetime import date

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from budget_planner.config import Settings
from budget_planner.domain.errors import NotFoundError
from budget_planner.services import goal_views, goals as goals_service
from budget_planner.web.deps import current_user_id, get_db, get_settings_dep, get_today
from budget_planner.web.dialogs import dialog_response
from budget_planner.web.errors import not_found_response
from budget_planner.web.goal_forms import (
    GOAL_ARCHIVE,
    GOAL_DELETE,
    GOAL_FORM,
    create_from_form,
    edit_from_form,
    parse_goal_form,
    parse_order,
    saved_goal_response,
)
from budget_planner.web.htmx import toast_payload
from budget_planner.web.http_headers import HX_REQUEST
from budget_planner.web.params import ParamError
from budget_planner.web.paths import NEW_PATH
from budget_planner.web.rendering import render

router = APIRouter(prefix="/goals", tags=["goals"])

GOALS_TAB_URL = "/plan?tab=goals"


@router.get(NEW_PATH, response_class=HTMLResponse)
def new_form(request: Request, settings: Settings = Depends(get_settings_dep)) -> HTMLResponse:
    values = {"kind": "envelope", "currency": settings.base_currency}
    return dialog_response(
        request, GOAL_FORM, {"goal_id": None, "goal": None, "values": values, "errors": {}}
    )


@router.post("")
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
        currency=currency or settings.base_currency,
        deadline=deadline,
        color=color,
        note=note,
    )
    return create_from_form(request, conn, user_id, parsed, today)


@router.get("/{goal_id:int}", response_class=HTMLResponse)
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
    return render(request, "pages/goals/detail.html", nav_current="plan", detail=view, today=today)


@router.get("/{goal_id:int}/edit", response_class=HTMLResponse)
def edit_form(
    goal_id: int,
    request: Request,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> Response:
    try:
        goal = goals_service.owned_goal(conn, user_id, goal_id)
    except NotFoundError:
        return not_found_response(request, "goal", goal_id)
    values = {
        "kind": str(goal.kind),
        "name": goal.name,
        "currency": goal.currency,
        "deadline": goal.deadline.isoformat() if goal.deadline else "",
        "color": goal.color or "",
        "note": goal.note or "",
    }
    return dialog_response(
        request, GOAL_FORM, {"goal_id": goal_id, "goal": goal, "values": values, "errors": {}}
    )


@router.post("/order")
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


@router.post("/{goal_id:int}")
def edit_goal(
    goal_id: int,
    request: Request,
    *,
    name: str = Form(""),
    target_amount: str = Form(""),
    deadline: str = Form(""),
    color: str = Form(""),
    note: str = Form(""),
    conn: sqlite3.Connection = Depends(get_db),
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
    return edit_from_form(request, conn, user_id, goal_id, parsed, today=today)


@router.get("/{goal_id:int}/archive", response_class=HTMLResponse)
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


@router.post("/{goal_id:int}/archive")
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


@router.post("/{goal_id:int}/unarchive")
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
    message = f"{goal.name} is back. Nothing is allocated yet."
    return saved_goal_response(request, message, toast=toast_payload("success", message))


@router.get("/{goal_id:int}/delete", response_class=HTMLResponse)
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


@router.post("/{goal_id:int}/delete")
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
    return saved_goal_response(request, message, toast=toast_payload("success", message))
