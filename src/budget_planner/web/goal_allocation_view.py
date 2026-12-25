"""Display strings of the allocate and release dialogs (T-GS06f, G1.4).

Pure view building for ``goal-allocate.html``, ``goal-release.html`` and the live result line:
labels, quick fixes and the preview line, from service figures. Amounts through ``domain.money``,
the exchange rate through the FX owner; the templates print the strings as they are.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, replace
from datetime import date
from urllib.parse import urlencode

from fastapi import Request
from fastapi.responses import Response

from budget_planner.config import Settings
from budget_planner.domain.accounts import Account
from budget_planner.domain.errors import NotFoundError
from budget_planner.domain.goals import GoalAllocation
from budget_planner.domain.money import (
    format_figure,
    format_major,
    format_money,
    parse_amount_minor,
)
from budget_planner.services import (
    accounts as accounts_service,
    fx as fx_service,
    goal_allocations,
    goal_views,
)
from budget_planner.services.goals import owned_goal
from budget_planner.web.goal_views import rate_text
from budget_planner.web.params import parse_int
from budget_planner.web.paths import GOALS_PATH
from budget_planner.web.rendering import render_context

ALLOCATION_RESULT = "fragments/goals/allocation-result.html"

Limits = tuple[tuple[Account, int], ...]
"""Accounts the dialog offers with their limit: free for allocate, held for release."""


@dataclass(frozen=True)
class AccountChoice:
    """One option of the dialog's account select: id, label, currency, chosen or not."""

    id: int
    label: str
    currency: str
    selected: bool


@dataclass(frozen=True)
class QuickFix:
    """The quick fix of an over-limit amount: a GET that reopens the dialog filled in."""

    label: str
    url: str


@dataclass(frozen=True)
class ResultLine:
    """The live result line of the allocate dialog, as display strings."""

    becomes: str
    detail: tuple[str, ...]
    impossible: bool = False  # a release above what the account holds for the goal


def verb(*, release: bool) -> str:
    """The dialog's route segment and title word."""
    return "release" if release else "allocate"


def label(*, release: bool) -> str:
    """The dialog's user-visible verb (the route segment stays ``allocate``)."""
    return "release" if release else "set aside"


def dialog_url(goal_id: int, *, release: bool) -> str:
    """Route of the allocate or release dialog of a goal."""
    return f"{GOALS_PATH}/{goal_id}/{verb(release=release)}"


def _result_detail(
    conn: sqlite3.Connection,
    preview: goal_allocations.AllocationPreview,
    *,
    settings: Settings,
    today: date,
    release: bool,
) -> tuple[str, ...]:
    """The muted parts of the result line: conversion at today's rate, what is free."""
    goal_ccy, account_ccy = preview.goal_currency, preview.account_currency
    foreign = goal_ccy != account_ccy
    detail: list[str] = []
    if foreign and preview.amount_goal_ccy is not None:
        converted = (
            f"{format_money(abs(preview.amount), account_ccy)} \N{ALMOST EQUAL TO} "
            f"{format_money(abs(preview.amount_goal_ccy), goal_ccy)}"
        )
        if goal_ccy == settings.base_currency:
            rate = fx_service.converter_for(conn, settings, today).rate_for(account_ccy, today)
            converted += f" at {rate_text(rate)} today"
        detail.append(converted)
    free = (
        format_money(preview.free_after, account_ccy)
        if foreign
        else format_figure(preview.free_after, account_ccy)
    )
    if release:
        detail.append(f"{preview.account_name} free goes to {free}")
    elif preview.free_after < 0:
        detail.append("more than is free")
    else:
        detail.append(f"{free} stays free")
    return tuple(detail)


def result_line(
    conn: sqlite3.Connection,
    preview: goal_allocations.AllocationPreview,
    *,
    settings: Settings,
    today: date,
    release: bool = False,
) -> ResultLine:
    """Result line of a preview (a release previews a negative amount): the goal after, the
    conversion when foreign, and what the account has free."""
    goal_ccy, account_ccy = preview.goal_currency, preview.account_currency
    if preview.progress_after is None or preview.amount_goal_ccy is None:
        return ResultLine(f"No exchange rate for {account_ccy} today, so no result yet", ())
    foreign = goal_ccy != account_ccy
    approx = "\N{ALMOST EQUAL TO} " if foreign else ""
    becomes = (
        f"{preview.goal_name} becomes {approx}{format_figure(preview.progress_after, goal_ccy)}"
        f" of {format_figure(preview.target, goal_ccy)}"
    )
    if preview.reached_after and (release or preview.free_after >= 0):
        becomes += ", still reached" if release else ", goal reached"
    detail = _result_detail(conn, preview, settings=settings, today=today, release=release)
    return ResultLine(becomes, detail)


def quick_fix(
    detail: goal_views.GoalDetail,
    limits: Limits,
    *,
    account_id: int | None,
    amount: int,
    op_date: str,
    release: bool,
) -> QuickFix | None:
    """The fix for an amount above the account's limit: what is left to target, or the limit."""
    entry = next(((a, m) for a, m in limits if a.id == account_id), None)
    if entry is None or amount <= entry[1] or entry[1] <= 0:
        return None
    account, limit = entry
    fix, why = limit, "all it holds" if release else "all it has free"
    remaining = detail.view.remaining
    if not release and account.currency == detail.view.goal.currency and 0 < remaining < limit:
        fix, why = remaining, "what's left to target"
    text = format_major(fix, account.currency, grouped=True)
    query = urlencode({"account_id": account.id, "use": text, "op_date": op_date})
    url = f"{dialog_url(detail.view.goal.id, release=release)}?{query}"
    return QuickFix(f"use {text} \N{MIDDLE DOT} {why}", url)


def dialog_fields(
    detail: goal_views.GoalDetail,
    limits: Limits,
    *,
    release: bool,
    values: dict[str, str],
    quick: QuickFix | None,
) -> dict[str, object]:
    """Context keys of the allocate and release templates."""
    goal = detail.view.goal
    noun = "held" if release else "free"
    selected = values.get("account_id", "")
    choices = tuple(
        AccountChoice(
            id=account.id,
            label=f"{account.name} \N{MIDDLE DOT} {format_money(minor, account.currency)} {noun}",
            currency=account.currency,
            selected=str(account.id) == selected,
        )
        for account, minor in limits
    )
    return {
        "release": release,
        "verb": verb(release=release),
        "label": label(release=release),
        "title": f"{label(release=release)} \N{MIDDLE DOT} {goal.name}",
        "action": dialog_url(goal.id, release=release),
        "preview_url": dialog_url(goal.id, release=release),
        "goal_label": (
            f"{goal.name} \N{MIDDLE DOT} {format_figure(detail.view.progress, goal.currency)}"
            f" of {format_figure(goal.target_amount, goal.currency)}"
        ),
        "choices": choices,
        "unit": next((c.currency for c in choices if c.selected), ""),
        "quick": quick,
        "values": values,
        "errors": {},
    }


def _preview_account(conn: sqlite3.Connection, user_id: int, account_id: str) -> Account | None:
    """The asset account of a preview request: none if unset or a liability; 404 if not owned."""
    parsed_id = parse_int(account_id.strip(), minimum=1)
    if parsed_id is None:
        return None
    account = accounts_service.find_by_id(conn, user_id, parsed_id)
    if account is None:
        raise NotFoundError("account", parsed_id)
    return None if account.is_liability else account


def preview_line(
    conn: sqlite3.Connection,
    user_id: int,
    goal_id: int,
    account: Account | None,
    amount: str,
    *,
    today: date,
    settings: Settings,
    release: bool = False,
) -> ResultLine | None:
    """The result line for an account and a raw amount; none until both parse."""
    minor = parse_amount_minor(amount, account.currency) if account else None
    if account is None or not minor:
        return None
    if release:
        detail = goal_views.goal_detail(conn, user_id, goal_id, today, settings)
        held = (
            next((s.amount for s in detail.breakdown if s.account_id == account.id), 0)
            if detail
            else 0
        )
        if minor > held:
            return ResultLine("more than is held", (), impossible=True)
    preview = goal_allocations.preview_allocation(
        conn,
        user_id,
        goal_id,
        account.id,
        -minor if release else minor,
        settings=settings,
        today=today,
    )
    return result_line(conn, preview, settings=settings, today=today, release=release)


def result_line_for_values(
    conn: sqlite3.Connection,
    user_id: int,
    goal_id: int,
    values: dict[str, str],
    *,
    today: date,
    settings: Settings,
    release: bool,
) -> ResultLine | None:
    """The result line of a dialog (re)rendered with ``values`` (quick fix, 422)."""
    account_id = parse_int(values.get("account_id", "").strip(), minimum=1)
    account = accounts_service.find_by_id(conn, user_id, account_id) if account_id else None
    if account is not None and account.is_liability:
        account = None
    line = preview_line(
        conn,
        user_id,
        goal_id,
        account,
        values.get("amount", ""),
        today=today,
        settings=settings,
        release=release,
    )
    return None if line is not None and line.impossible else line


def preview_response(
    request: Request,
    conn: sqlite3.Connection,
    user_id: int,
    goal_id: int,
    *,
    account_id: str,
    amount: str,
    today: date,
    settings: Settings,
    release: bool = False,
) -> Response:
    """The live result line of the allocate or release dialog; empty until both inputs parse."""
    account = _preview_account(conn, user_id, account_id)
    line = preview_line(
        conn, user_id, goal_id, account, amount, today=today, settings=settings, release=release
    )
    if line is None:
        owned_goal(conn, user_id, goal_id)
    unit = account.currency if account is not None else ""
    return render_context(request, ALLOCATION_RESULT, {"line": line, "unit": unit})


def edit_preview(
    conn: sqlite3.Connection,
    user_id: int,
    row: GoalAllocation,
    amount: str,
    *,
    today: date,
    settings: Settings,
    limit: int,
) -> ResultLine | None:
    """The result line of an allocation edit: the goal with ``row`` replaced by ``amount``.

    None until the amount parses, or when it is above ``limit`` (the form error says so).
    """
    account = accounts_service.find_by_id(conn, user_id, row.account_id)
    minor = parse_amount_minor(amount, account.currency) if account else None
    if account is None or not minor or minor > limit:
        return None
    signed = minor if row.amount > 0 else -minor
    by_delta = goal_allocations.preview_allocation(
        conn, user_id, row.goal_id, account.id, signed - row.amount, settings=settings, today=today
    )
    shown = goal_allocations.preview_allocation(
        conn, user_id, row.goal_id, account.id, signed, settings=settings, today=today
    )
    combined = replace(by_delta, amount=signed, amount_goal_ccy=shown.amount_goal_ccy)
    return result_line(conn, combined, settings=settings, today=today, release=True)
