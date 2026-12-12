"""Starter check-in view helpers: day parsing and the control response (T-GS15, S1.3)."""

from __future__ import annotations

from datetime import date

from fastapi import Request
from fastapi.responses import HTMLResponse

from budget_planner.domain.errors import ValidationError
from budget_planner.services.starter import CheckinControl
from budget_planner.web.htmx import Event, trigger
from budget_planner.web.params import parse_date
from budget_planner.web.rendering import render


def parse_checkin_day(value: str | None) -> date:
    """The ISO ``day`` of a check-in request; a missing or malformed one is a visible 422."""
    parsed = parse_date(value)
    if parsed is None:
        raise ValidationError(fields={"day": "day must be a date like 2026-01-31"})
    return parsed


def control_response(
    request: Request, control: CheckinControl, *, mutated: bool, focus_open: bool = False
) -> HTMLResponse:
    """The check-in control fragment; a mutation also sends ``starter-changed`` (never a toast)."""
    response = render(
        request, "fragments/starter/checkin-control.html", control=control, focus_open=focus_open
    )
    if mutated:
        trigger(response, Event.STARTER_CHANGED)
    return response
