"""Display strings of the allocate and release dialogs (T-GS06f, G1.4).

Pure view building for ``goal-allocate.html``, ``goal-release.html`` and the live result line:
labels, quick fixes and the preview line, from service figures. Amounts through ``domain.money``,
the exchange rate through the FX owner; the templates print the strings as they are.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from urllib.parse import urlencode

from budget_planner.config import Settings
from budget_planner.domain.accounts import Account
from budget_planner.domain.money import format_figure, format_major, format_money
from budget_planner.services import fx as fx_service, goal_allocations, goal_views
from budget_planner.web.paths import GOALS_PATH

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


def verb(*, release: bool) -> str:
    """The dialog's route segment and title word."""
    return "release" if release else "allocate"


def dialog_url(goal_id: int, *, release: bool) -> str:
    """Route of the allocate or release dialog of a goal."""
    return f"{GOALS_PATH}/{goal_id}/{verb(release=release)}"


def _rate_text(rate: Decimal) -> str:
    """``4.30``: four decimals at most, two at least."""
    whole, _, frac = format(rate, ".4f").partition(".")
    return f"{whole}.{frac.rstrip('0').ljust(2, '0')}"


def result_line(
    conn: sqlite3.Connection,
    preview: goal_allocations.AllocationPreview,
    *,
    settings: Settings,
    today: date,
) -> ResultLine:
    """Result line of a preview: the goal after, the conversion when foreign, what stays free."""
    goal_ccy, account_ccy = preview.goal_currency, preview.account_currency
    if preview.progress_after is None or preview.amount_goal_ccy is None:
        return ResultLine(f"No exchange rate for {account_ccy} today, so no result yet", ())
    foreign = goal_ccy != account_ccy
    approx = "\N{ALMOST EQUAL TO} " if foreign else ""
    becomes = (
        f"{preview.goal_name} becomes {approx}{format_figure(preview.progress_after, goal_ccy)}"
        f" of {format_figure(preview.target, goal_ccy)}"
    )
    if preview.reached_after:
        becomes += ", goal reached"
    detail: list[str] = []
    if foreign:
        converted = (
            f"{format_money(preview.amount, account_ccy)} \N{ALMOST EQUAL TO} "
            f"{format_money(preview.amount_goal_ccy, goal_ccy)}"
        )
        if goal_ccy == settings.base_currency:
            rate = fx_service.converter_for(conn, settings, today).rate_for(account_ccy, today)
            converted += f" at {_rate_text(rate)} today"
        detail.append(converted)
    if preview.free_after < 0:
        detail.append("more than is free")
    elif foreign:
        detail.append(f"{format_money(preview.free_after, account_ccy)} stays free")
    else:
        detail.append(f"{format_figure(preview.free_after, account_ccy)} stays free")
    return ResultLine(becomes, tuple(detail))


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
        "title": f"{verb(release=release)} \N{MIDDLE DOT} {goal.name}",
        "action": dialog_url(goal.id, release=release),
        "preview_url": dialog_url(goal.id, release=False),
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
