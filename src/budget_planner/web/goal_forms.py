"""Goal form parsing (T-GS05): submitted strings to typed fields or per-field errors.

Pure request parsing for the goals router; amounts via ``domain.money.parse_amount_minor``,
dates and ids via ``web.params``. Rules that need the database (name taken, deadline window)
stay in ``services.goals`` and come back as a ``ValidationError``.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from datetime import date

from fastapi import Request
from fastapi.responses import Response

from budget_planner.domain.accounts import currency_error
from budget_planner.domain.errors import ValidationError
from budget_planner.domain.goals import GoalKind
from budget_planner.domain.money import parse_amount_minor
from budget_planner.services import goals as goals_service
from budget_planner.web.dialogs import invalid_dialog_response, saved_response
from budget_planner.web.htmx import Event
from budget_planner.web.http_headers import HX_RESWAP
from budget_planner.web.params import parse_date, parse_int

GOAL_FORM = "fragments/dialogs/goal-form.html"
GOAL_ARCHIVE = "fragments/dialogs/goal-archive.html"
GOAL_DELETE = "fragments/dialogs/goal-delete.html"


@dataclass(frozen=True)
class ParsedGoal:
    """Result of parsing a goal form: typed fields, or per-field errors."""

    kind: GoalKind | None = None
    name: str = ""
    target_amount: int = 0
    currency: str = ""
    deadline: date | None = None
    color: str | None = None
    note: str | None = None
    errors: dict[str, str] = field(default_factory=dict)
    values: dict[str, str] = field(default_factory=dict)  # the submitted strings, to re-render


def _parse_kind(raw: str, fixed: GoalKind | None) -> tuple[GoalKind | None, dict[str, str]]:
    if fixed is not None:
        return fixed, {}
    try:
        return GoalKind(raw.strip()), {}
    except ValueError:
        return None, {"kind": "Choose envelope or net worth"}


def _parse_target(raw: str, ccy: str) -> tuple[int, dict[str, str]]:
    bad = currency_error(ccy)
    if bad is not None:
        return 0, {"currency": bad}
    minor = parse_amount_minor(raw, ccy)
    if minor is None:
        return 0, {"target_amount": "Enter a target amount"}
    return minor, {}


def parse_goal_form(
    *,
    kind: str,
    name: str,
    target_amount: str,
    currency: str,
    deadline: str,
    color: str,
    note: str,
    fixed_kind: GoalKind | None = None,
) -> ParsedGoal:
    """Parse the goal dialog; on edit ``fixed_kind`` and ``currency`` are the goal's own."""
    values = {
        "kind": kind,
        "name": name,
        "target_amount": target_amount,
        "currency": currency,
        "deadline": deadline,
        "color": color,
        "note": note,
    }
    parsed_kind, kind_errors = _parse_kind(kind, fixed_kind)
    ccy = currency.strip().upper()
    minor, target_errors = _parse_target(target_amount, ccy)
    parsed_deadline = parse_date(deadline.strip())
    deadline_errors = (
        {"deadline": "Enter a date as YYYY-MM-DD"}
        if deadline.strip() and parsed_deadline is None
        else {}
    )
    errors = {**kind_errors, **target_errors, **deadline_errors}
    return ParsedGoal(
        kind=parsed_kind,
        name=name,
        target_amount=minor,
        currency=ccy,
        deadline=parsed_deadline,
        color=color.strip() or None,
        note=note.strip() or None,
        errors=errors,
        values=values,
    )


SAVED_EVENTS = (Event.TODAY_STALE,)
"""Fired after a goal write: the Today card refetches; the tab and detail refetch via the swap."""


def saved_goal_response(
    request: Request, message: str, *, toast: dict[str, object] | None = None
) -> Response:
    """A goal write succeeded: close the dialog, flash or toast, no row swap."""
    response = saved_response(request, None, {}, message=message, events=SAVED_EVENTS, toast=toast)
    response.headers[HX_RESWAP] = "none"
    return response


def goal_form_error(
    request: Request, parsed: ParsedGoal, errors: dict[str, str], goal_id: int | None
) -> Response:
    """422 with the goal dialog re-rendered and the typed values kept."""
    return invalid_dialog_response(
        request, GOAL_FORM, {"goal_id": goal_id, "values": parsed.values}, errors
    )


def create_from_form(
    request: Request, conn: sqlite3.Connection, user_id: int, parsed: ParsedGoal, today: date
) -> Response:
    """Create the goal from a parsed form, or answer with the dialog and its errors."""
    errors = parsed.errors
    if parsed.kind is not None and not errors:
        try:
            goal = goals_service.create_goal(
                conn,
                user_id,
                kind=parsed.kind,
                name=parsed.name,
                target_amount=parsed.target_amount,
                currency=parsed.currency,
                deadline=parsed.deadline,
                color=parsed.color,
                note=parsed.note,
                today=today,
            )
        except ValidationError as exc:
            errors = exc.fields
        else:
            return saved_goal_response(request, f"{goal.name} created")
    return goal_form_error(request, parsed, errors, None)


def edit_from_form(
    request: Request,
    conn: sqlite3.Connection,
    user_id: int,
    goal_id: int,
    parsed: ParsedGoal,
    *,
    today: date,
) -> Response:
    """Edit the goal from a parsed form, or answer with the dialog and its errors."""
    errors = parsed.errors
    if not errors:
        try:
            goal = goals_service.edit_goal(
                conn,
                user_id,
                goal_id,
                name=parsed.name,
                target_amount=parsed.target_amount,
                deadline=parsed.deadline,
                color=parsed.color,
                note=parsed.note,
                today=today,
            )
        except ValidationError as exc:
            errors = exc.fields
        else:
            return saved_goal_response(request, f"{goal.name} saved")
    return goal_form_error(request, parsed, errors, goal_id)


def parse_order(raw: str) -> list[int] | None:
    """Comma-separated goal ids to a list; ``None`` when empty or any part is not an id."""
    ids = [parse_int(part.strip(), minimum=1) for part in raw.split(",") if part.strip()]
    clean = [i for i in ids if i is not None]
    if not clean or len(clean) != len(ids):
        return None
    return clean
