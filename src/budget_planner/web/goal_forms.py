"""Goal form parsing (T-GS05): submitted strings to typed fields or per-field errors.

Pure request parsing for the goals router; amounts via ``domain.money.parse_amount_minor``,
dates and ids via ``web.params``. Rules that need the database (name taken, deadline window)
stay in ``services.goals`` and come back as a ``ValidationError``.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date

from fastapi import Request
from fastapi.responses import Response

from budget_planner.config import Settings
from budget_planner.domain import category_colors
from budget_planner.domain.accounts import Account, currency_error
from budget_planner.domain.errors import NotFoundError, ValidationError
from budget_planner.domain.goals import Goal, GoalAllocation, GoalKind
from budget_planner.domain.money import (
    format_major,
    format_money,
    parse_amount_minor,
)
from budget_planner.services import (
    accounts as accounts_service,
    goal_allocations as allocations_service,
    goal_views,
    goals as goals_service,
)
from budget_planner.web import goal_allocation_view as view
from budget_planner.web.dialogs import dialog_response, invalid_dialog_response, saved_response
from budget_planner.web.goal_allocation_view import Limits
from budget_planner.web.htmx import Event, toast_payload, trigger
from budget_planner.web.http_headers import HX_RESWAP
from budget_planner.web.params import parse_date, parse_int
from budget_planner.web.paths import GOALS_PATH, GOALS_TAB_URL, RESTORE_SEGMENT

GOAL_FORM = "fragments/dialogs/goal-form.html"
GOAL_ARCHIVE = "fragments/dialogs/goal-archive.html"
GOAL_DELETE = "fragments/dialogs/goal-delete.html"
GOAL_ALLOCATE = "fragments/dialogs/goal-allocate.html"
GOAL_RELEASE = "fragments/dialogs/goal-release.html"
ALLOCATION_EDIT = "fragments/dialogs/goal-allocation-edit.html"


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


def _swatches(current: str) -> tuple[str, ...]:
    """The category dialog's presets (ADR-0048), plus the goal's own preset when it is another."""
    names = category_colors.FORM_SWATCH_NAMES
    known = {preset.name for preset in category_colors.PRESETS}
    return (*names, current) if current in known and current not in names else names


def goal_currency(kind: str, currency: str, base: str) -> str:
    """The goal's currency: net worth is always in the base currency (G1.1), else as typed."""
    if kind.strip() == GoalKind.NET_WORTH:
        return base
    return currency.strip() or base


def dialog_context(
    conn: sqlite3.Connection,
    user_id: int,
    goal_id: int | None,
    values: dict[str, str],
    *,
    today: date,
    settings: Settings,
) -> dict[str, object]:
    """Context of ``goal-form.html``: new when ``goal_id`` is None, else the owned goal's edit."""
    goal = goals_service.owned_goal(conn, user_id, goal_id) if goal_id is not None else None
    base = settings.base_currency
    now = goals_service.fortune_today(conn, user_id, base, today, settings)
    return {
        "goal_id": goal_id,
        "goal": goal,
        "values": values,
        "title": f"edit \u00b7 {goal.name}" if goal else "new goal",
        "action": f"{GOALS_PATH}/{goal_id}" if goal else GOALS_PATH,
        "net_worth": values.get("kind") == str(GoalKind.NET_WORTH),
        "kind_locked": goal is not None and goals_service.has_allocations(conn, user_id, goal.id),
        "net_worth_today": format_major(now, base, grouped=True) if now is not None else "",
        "base_currency": base,
        "swatches": _swatches(values.get("color", "")),
        "errors": {},
    }


def goal_new_dialog(
    request: Request, conn: sqlite3.Connection, user_id: int, *, today: date, settings: Settings
) -> Response:
    """Open the new-goal dialog: an envelope in the base currency."""
    values = {"kind": str(GoalKind.ENVELOPE), "currency": settings.base_currency}
    context = dialog_context(conn, user_id, None, values, today=today, settings=settings)
    return dialog_response(request, GOAL_FORM, context)


def edit_values(goal: Goal) -> dict[str, str]:
    """The edit dialog's prefilled strings (the target as typed major units)."""
    return {
        "kind": str(goal.kind),
        "name": goal.name,
        "target_amount": format_major(goal.target_amount, goal.currency, grouped=True),
        "currency": goal.currency,
        "deadline": goal.deadline.isoformat() if goal.deadline else "",
        "color": goal.color or "",
        "note": goal.note or "",
    }


def goal_edit_dialog(
    request: Request,
    conn: sqlite3.Connection,
    user_id: int,
    goal_id: int,
    *,
    today: date,
    settings: Settings,
) -> Response:
    """Open the edit dialog of an owned goal (``NotFoundError`` otherwise)."""
    goal = goals_service.owned_goal(conn, user_id, goal_id)
    context = dialog_context(
        conn, user_id, goal_id, edit_values(goal), today=today, settings=settings
    )
    return dialog_response(request, GOAL_FORM, context)


def goal_form_error(
    request: Request,
    conn: sqlite3.Connection,
    user_id: int,
    parsed: ParsedGoal,
    *,
    errors: dict[str, str],
    goal_id: int | None,
    today: date,
    settings: Settings,
) -> Response:
    """422 with the goal dialog re-rendered and the typed values kept."""
    context = dialog_context(conn, user_id, goal_id, parsed.values, today=today, settings=settings)
    return invalid_dialog_response(request, GOAL_FORM, context, errors)


def create_from_form(
    request: Request,
    conn: sqlite3.Connection,
    user_id: int,
    parsed: ParsedGoal,
    *,
    today: date,
    settings: Settings,
) -> Response:
    """Create the goal from a parsed form, or answer with the dialog and its errors.

    A parse error does not hide the service's: both show on the first submit.
    """
    errors = dict(parsed.errors)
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
                settings=settings,
            )
        except ValidationError as exc:
            errors = exc.fields
        else:
            return saved_goal_response(request, f"{goal.name} created")
    elif parsed.kind is not None:
        found = goals_service.check_goal_fields(
            conn,
            user_id,
            kind=parsed.kind,
            name=parsed.name,
            target_amount=parsed.target_amount,
            currency=parsed.currency,
            deadline=parsed.deadline,
            today=today,
            settings=settings,
        )
        errors = {**found, **errors}
    return goal_form_error(
        request, conn, user_id, parsed, errors=errors, goal_id=None, today=today, settings=settings
    )


def edit_from_form(
    request: Request,
    conn: sqlite3.Connection,
    user_id: int,
    goal_id: int,
    parsed: ParsedGoal,
    *,
    today: date,
    settings: Settings,
    posted_kind: str = "",
) -> Response:
    """Edit the goal from a parsed form, or answer with the dialog and its errors.

    With money set aside the kind is fixed: a posted kind that differs from the goal's is a 422.
    """
    errors = dict(parsed.errors)
    if (
        posted_kind.strip()
        and posted_kind.strip() != parsed.values["kind"]
        and goals_service.has_allocations(conn, user_id, goal_id)
    ):
        errors["kind"] = "Kind cannot be changed once money is set aside"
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
                settings=settings,
            )
        except ValidationError as exc:
            errors = exc.fields
        else:
            return saved_goal_response(request, f"{goal.name} saved")
    return goal_form_error(
        request,
        conn,
        user_id,
        parsed,
        errors=errors,
        goal_id=goal_id,
        today=today,
        settings=settings,
    )


def parse_order(raw: str) -> list[int] | None:
    """Comma-separated goal ids to a list; ``None`` when empty or any part is not an id."""
    ids = [parse_int(part.strip(), minimum=1) for part in raw.split(",") if part.strip()]
    clean = [i for i in ids if i is not None]
    if not clean or len(clean) != len(ids):
        return None
    return clean


# --- allocation dialogs (T-GS05b) ---------------------------------------------------------------


@dataclass(frozen=True)
class AccountOption:
    """One asset account in the allocate / release dialog with its free balance (G1.4)."""

    account: Account
    free_minor: int


@dataclass(frozen=True)
class ParsedAllocation:
    """Parsed allocation form: typed fields, or per-field errors."""

    account_id: int | None = None
    amount: int = 0
    op_date: date | None = None
    errors: dict[str, str] = field(default_factory=dict)
    values: dict[str, str] = field(default_factory=dict)


def account_options(conn: sqlite3.Connection, user_id: int) -> tuple[AccountOption, ...]:
    """Live asset accounts with their free balance, for the account combobox."""
    figures = accounts_service.goal_figures(conn, user_id)
    return tuple(
        AccountOption(a, figures[a.id].free_minor)
        for a in accounts_service.list_all(conn, user_id)
        if a.id in figures
    )


def allocation_values(today: date, account_id: str = "", amount: str = "") -> dict[str, str]:
    """Initial dialog values: no account, no amount, today."""
    return {"account_id": account_id, "amount": amount, "op_date": today.isoformat()}


def _amount_field(raw: str, currency: str) -> tuple[int, dict[str, str]]:
    minor = parse_amount_minor(raw, currency)
    if minor is None:
        return 0, {"amount": "Enter an amount"}
    return minor, {}


def _parse_op_date(raw: str, today: date) -> tuple[date | None, dict[str, str]]:
    if not raw.strip():
        return today, {}
    parsed = parse_date(raw.strip())
    if parsed is None:
        return None, {"op_date": "Enter a date as YYYY-MM-DD"}
    return parsed, {}


def parse_allocation_form(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    account_id: str,
    amount: str,
    op_date: str,
    today: date,
) -> ParsedAllocation:
    """Parse the allocate / release form; an account that is not the caller's is a 404."""
    values = {"account_id": account_id, "amount": amount, "op_date": op_date}
    parsed_id = parse_int(account_id.strip(), minimum=1)
    if parsed_id is None:
        return ParsedAllocation(errors={"account": "Choose an account"}, values=values)
    account = accounts_service.find_by_id(conn, user_id, parsed_id)
    if account is None:
        raise NotFoundError("account", parsed_id)
    minor, amount_errors = _amount_field(amount, account.currency)
    parsed_date, date_errors = _parse_op_date(op_date, today)
    return ParsedAllocation(
        account_id=parsed_id,
        amount=minor,
        op_date=parsed_date,
        errors={**amount_errors, **date_errors},
        values=values,
    )


def parse_edit_form(
    conn: sqlite3.Connection,
    user_id: int,
    allocation: GoalAllocation,
    *,
    amount: str,
    op_date: str,
    today: date,
) -> ParsedAllocation:
    """Parse the edit form: the account is the row's own."""
    account = accounts_service.find_by_id(conn, user_id, allocation.account_id)
    if account is None:
        raise NotFoundError("account", allocation.account_id)
    minor, amount_errors = _amount_field(amount, account.currency)
    parsed_date, date_errors = _parse_op_date(op_date, today)
    return ParsedAllocation(
        account_id=account.id,
        amount=minor,
        op_date=parsed_date,
        errors={**amount_errors, **date_errors},
        values={"amount": amount, "op_date": op_date},
    )


def _ready(parsed: ParsedAllocation) -> tuple[int, date]:
    """Account id and date of a form that parsed without errors."""
    if parsed.account_id is None or parsed.op_date is None:
        raise ValidationError(parsed.errors)
    return parsed.account_id, parsed.op_date


def submit_allocation(
    request: Request,
    *,
    template: str,
    context: dict[str, object],
    parsed: ParsedAllocation,
    write: Callable[[], str],
    toast: Callable[[], dict[str, object] | None] | None = None,
) -> Response:
    """Run ``write`` (returns the success message) unless parsing failed; 422 re-renders.

    ``toast`` is asked after a successful write; a payload replaces the flash (loaf baked).
    """
    errors = parsed.errors
    if not errors:
        try:
            message = write()
        except ValidationError as exc:
            errors = exc.fields
        else:
            return saved_goal_response(request, message, toast=toast() if toast else None)
    return invalid_dialog_response(request, template, {**context, "values": parsed.values}, errors)


def allocation_message(*, release: bool, amount: int, account: Account, goal_name: str) -> str:
    """Success line, e.g. ``Allocated 300.00 EUR to Vacation from Revolut``."""
    money = format_money(amount, account.currency)
    if release:
        return f"Released {money} from {goal_name} to {account.name}"
    return f"Allocated {money} to {goal_name} from {account.name}"


def _success_toast(message: str, **extra: str) -> dict[str, object]:
    payload = toast_payload("success", message)
    payload.update(extra)
    return payload


def deleted_allocation_toast(
    conn: sqlite3.Connection, user_id: int, allocation: GoalAllocation
) -> tuple[str, dict[str, object]]:
    """Message and toast for a deleted allocation event."""
    account = accounts_service.find_by_id(conn, user_id, allocation.account_id)
    name = account.name if account else ""
    ccy = account.currency if account else ""
    kind = "Allocation" if allocation.amount > 0 else "Release"
    sign = "+" if allocation.amount > 0 else "\u2212"
    money = format_money(abs(allocation.amount), ccy) if account else ""
    message = f"{kind} deleted \u00b7 {sign}{money}, {name}."
    return message, _success_toast(
        message, undo_url=f"{GOALS_PATH}/allocations/{allocation.id}/{RESTORE_SEGMENT}"
    )


def loaf_baked_toast(goal_name: str) -> dict[str, object]:
    """The first-reach toast: ``Vacation reached. Loaf baked.`` linking to the shelf (G1.13)."""
    return _success_toast(
        f"{goal_name} reached. Loaf baked.",
        action_url=f"{GOALS_TAB_URL}#shelf-h",
        action_label="see the shelf",
    )


def first_reach_toast(
    conn: sqlite3.Connection, user_id: int, before: Goal
) -> dict[str, object] | None:
    """The loaf-baked toast when the write after ``before`` is what first reached the goal."""
    goal = goals_service.owned_goal(conn, user_id, before.id)
    if before.first_reached_at is None and goal.first_reached_at is not None:
        return loaf_baked_toast(goal.name)
    return None


def unarchive_toast(goal_id: int, message: str) -> dict[str, object]:
    """The bring-back toast with its ``allocate`` action link (goals-menus spec)."""
    return _success_toast(
        message, action_url=view.dialog_url(goal_id, release=False), action_label="allocate"
    )


def _goal_context(
    conn: sqlite3.Connection, user_id: int, goal_id: int, today: date, settings: Settings
) -> dict[str, object]:
    detail = goal_views.goal_detail(conn, user_id, goal_id, today, settings)
    if detail is None:
        raise NotFoundError("goal", goal_id)
    return {"detail": detail, "accounts": account_options(conn, user_id), "goal_id": goal_id}


def _limits(
    conn: sqlite3.Connection, user_id: int, detail: goal_views.GoalDetail, *, release: bool
) -> Limits:
    """Accounts the dialog offers with their limit: free to allocate, held to release."""
    if not release:
        options = account_options(conn, user_id)
        return tuple((o.account, o.free_minor) for o in options if o.free_minor >= 0)
    held = {share.account_id: share.amount for share in detail.breakdown if share.amount > 0}
    return tuple((a, held[a.id]) for a in accounts_service.list_all(conn, user_id) if a.id in held)


def _allocation_context(
    conn: sqlite3.Connection,
    user_id: int,
    goal_id: int,
    today: date,
    settings: Settings,
    *,
    release: bool,
    values: dict[str, str],
    parsed: ParsedAllocation | None = None,
) -> dict[str, object]:
    """Context of ``goal-allocate.html`` / ``goal-release.html``: goal line, accounts, quick fix."""
    detail = goal_views.goal_detail(conn, user_id, goal_id, today, settings)
    if detail is None:
        raise NotFoundError("goal", goal_id)
    limits = _limits(conn, user_id, detail, release=release)
    if release and parsed is None and not values.get("account_id") and len(limits) == 1:
        values = {**values, "account_id": str(limits[0][0].id)}
    quick = (
        view.quick_fix(
            detail,
            limits,
            account_id=parsed.account_id,
            amount=parsed.amount,
            op_date=parsed.values.get("op_date", ""),
            release=release,
        )
        if parsed
        else None
    )
    fields = view.dialog_fields(detail, limits, release=release, values=values, quick=quick)
    line = view.result_line_for_values(
        conn, user_id, goal_id, values, today=today, settings=settings, release=release
    )
    return {"detail": detail, "goal_id": goal_id, "line": line, **fields}


def allocation_dialog(
    request: Request,
    conn: sqlite3.Connection,
    user_id: int,
    goal_id: int,
    *,
    template: str,
    today: date,
    settings: Settings,
    account_id: str = "",
    amount: str = "",
    op_date: str = "",
) -> Response:
    """Open the allocate or release dialog for an owned goal (``NotFoundError`` otherwise).

    ``amount`` and ``op_date`` prefill the form: the quick fix of an over-limit amount reopens
    the dialog with the limit in them.
    """
    values = allocation_values(today, account_id, amount)
    if op_date.strip() and parse_date(op_date.strip()) is not None:
        values["op_date"] = op_date.strip()
    context = _allocation_context(
        conn, user_id, goal_id, today, settings, release=template == GOAL_RELEASE, values=values
    )
    return dialog_response(request, template, context)


def allocate_or_release(
    request: Request,
    conn: sqlite3.Connection,
    user_id: int,
    goal_id: int,
    *,
    release: bool,
    account_id: str,
    amount: str,
    op_date: str,
    today: date,
    settings: Settings,
) -> Response:
    """Save an allocate or release event, or answer 422 with the dialog and its errors."""
    parsed = parse_allocation_form(
        conn, user_id, account_id=account_id, amount=amount, op_date=op_date, today=today
    )
    context = _allocation_context(
        conn,
        user_id,
        goal_id,
        today,
        settings,
        release=release,
        values=parsed.values,
        parsed=parsed,
    )
    template = GOAL_RELEASE if release else GOAL_ALLOCATE

    def write() -> str:
        return _write_event(
            conn, user_id, goal_id, parsed, release=release, today=today, cfg=settings
        )

    before = goals_service.owned_goal(conn, user_id, goal_id)
    return submit_allocation(
        request,
        template=template,
        context=context,
        parsed=parsed,
        write=write,
        toast=lambda: None if release else first_reach_toast(conn, user_id, before),
    )


def _write_event(
    conn: sqlite3.Connection,
    user_id: int,
    goal_id: int,
    parsed: ParsedAllocation,
    *,
    release: bool,
    today: date,
    cfg: Settings,
) -> str:
    """Write the parsed allocate or release event; returns the success message."""
    write_row = allocations_service.release if release else allocations_service.allocate
    account_ref, when = _ready(parsed)
    row = write_row(
        conn, user_id, goal_id, account_ref, parsed.amount, op_date=when, settings=cfg, today=today
    )
    account = accounts_service.find_by_id(conn, user_id, row.account_id)
    if account is None:
        raise NotFoundError("account", row.account_id)
    goal = goals_service.owned_goal(conn, user_id, goal_id)
    return allocation_message(
        release=release, amount=parsed.amount, account=account, goal_name=goal.name
    )


def _edit_context(
    conn: sqlite3.Connection,
    user_id: int,
    row: GoalAllocation,
    today: date,
    settings: Settings,
) -> dict[str, object]:
    context = _goal_context(conn, user_id, row.goal_id, today, settings)
    context["allocation"] = row
    context["account"] = accounts_service.find_by_id(conn, user_id, row.account_id)
    context["limit"] = allocations_service.edit_limit(conn, user_id, row)
    return context


def edit_dialog(
    request: Request,
    conn: sqlite3.Connection,
    user_id: int,
    allocation_id: int,
    *,
    today: date,
    settings: Settings,
) -> Response:
    """Open the allocation-edit dialog (``NotFoundError`` when the row is not the caller's)."""
    row = allocations_service.owned_allocation(conn, user_id, allocation_id)
    context = _edit_context(conn, user_id, row, today, settings)
    account = context["account"]
    ccy = account.currency if isinstance(account, Account) else ""
    context["values"] = {
        "amount": format_major(abs(row.amount), ccy),
        "op_date": row.op_date.isoformat(),
    }
    context["errors"] = {}
    return dialog_response(request, ALLOCATION_EDIT, context)


def edit_from_allocation_form(
    request: Request,
    conn: sqlite3.Connection,
    user_id: int,
    allocation_id: int,
    *,
    amount: str,
    op_date: str,
    today: date,
    settings: Settings,
) -> Response:
    """Save an allocation edit, or answer 422 with the dialog and its errors."""
    row = allocations_service.owned_allocation(conn, user_id, allocation_id)
    context = _edit_context(conn, user_id, row, today, settings)
    parsed = parse_edit_form(conn, user_id, row, amount=amount, op_date=op_date, today=today)

    def write() -> str:
        _, when = _ready(parsed)
        allocations_service.edit_allocation(
            conn,
            user_id,
            row.goal_id,
            allocation_id,
            amount=parsed.amount,
            op_date=when,
            settings=settings,
            today=today,
        )
        return "Allocation saved"

    return submit_allocation(
        request, template=ALLOCATION_EDIT, context=context, parsed=parsed, write=write
    )


def delete_allocation_response(
    request: Request,
    conn: sqlite3.Connection,
    user_id: int,
    allocation_id: int,
    *,
    today: date,
    settings: Settings,
) -> Response:
    """Soft-delete one allocation event and answer with the deleted toast."""
    row = allocations_service.owned_allocation(conn, user_id, allocation_id)
    allocations_service.delete_allocation(
        conn, user_id, row.goal_id, allocation_id, settings=settings, today=today
    )
    message, toast = deleted_allocation_toast(conn, user_id, row)
    return saved_goal_response(request, message, toast=toast)


def restore_allocation_response(
    conn: sqlite3.Connection, user_id: int, allocation_id: int, *, today: date, settings: Settings
) -> Response:
    """Undo of an allocation delete: 204 and a toast, or 422 with the reason as an error toast."""
    response = Response(status_code=204)
    try:
        allocations_service.restore_allocation(
            conn, user_id, allocation_id, settings=settings, today=today
        )
    except ValidationError as exc:
        response = Response(status_code=422, content="; ".join(exc.fields.values()))
        response.headers[HX_RESWAP] = "none"
        trigger(response, toast=toast_payload("error", "; ".join(exc.fields.values())))
        return response
    trigger(response, *SAVED_EVENTS, toast=_success_toast("Allocation restored"))
    return response
