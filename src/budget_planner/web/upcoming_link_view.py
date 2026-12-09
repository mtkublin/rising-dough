"""Upcoming > "paid by existing..." picker view-models and toasts (T-LU19, F3.12k, D7).

Pure: an occurrence, the candidates the service returned and the lookups in; the strings the
``fragments/dialogs/paid-by-picker.html`` template prints out. Money text comes from
``domain.money`` (U+2212 and ``+`` owned there), the difference between a candidate and the
occurrence is worked out here so the template does no arithmetic (G9, G23).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Final

from budget_planner.domain.categories import Category
from budget_planner.domain.enums import Direction
from budget_planner.domain.money import format_figure, sign_glyph
from budget_planner.domain.transactions import Transaction
from budget_planner.services.occurrence_link import WINDOW_DAYS
from budget_planner.services.occurrences import Occurrence
from budget_planner.web.ledger_upcoming_view import (
    Lookups,
    paid_by_url,
    picker_note,
    promote_dialog_url,
)
from budget_planner.web.ledger_view import SEP, due_text, short_date, signed_text

_QUOTES: Final = ("\N{LEFT DOUBLE QUOTATION MARK}", "\N{RIGHT DOUBLE QUOTATION MARK}")
_EM_DASH: Final = "\N{EM DASH}"
_SAME: Final = "same amount"
PICKER_ID: Final = "paid-by-dialog"
RESULTS_ID: Final = "paid-by-results"
LINK_FAILED: Final = (
    "That payment was linked to another item a moment ago, or no longer matches. "
    "Pick another payment."
)
TRANSACTION_GONE: Final = "That transaction is gone. Pick another payment."
PICK_ONE: Final = "Pick the payment to link."


@dataclass(frozen=True, slots=True)
class CandidateView:
    """One radio row: date, description with category and account, amount with its difference."""

    value: str
    date_text: str
    desc: str
    sub: str
    amount_text: str
    currency: str
    diff_text: str
    label: str
    picked: bool


@dataclass(frozen=True, slots=True)
class PickerView:
    """The paid-by dialog: hero of the occurrence, search, context line, list or empty state."""

    title: str
    sign: str
    amount: str
    currency: str
    note: str
    action: str
    search: str
    ctx: str
    candidates: tuple[CandidateView, ...]
    empty_msg: str
    empty_sub: str
    promote_url: str | None
    error: str
    show_search: bool


def _span(o: Occurrence) -> str:
    """``03 oct - 02 nov``: the days a payment may sit on, around the occurrence's date."""
    lo = o.occurrence_date - timedelta(days=WINDOW_DAYS)
    hi = o.occurrence_date + timedelta(days=WINDOW_DAYS)
    return f"{short_date(lo).lower()} \N{EN DASH} {short_date(hi).lower()}"


def _candidate(
    txn: Transaction,
    o: Occurrence,
    *,
    currency: str,
    cats: Mapping[int, Category],
    account_name: str,
    picked: bool,
) -> CandidateView:
    amount = signed_text(txn.amount, o.direction, currency)
    if txn.amount == o.amount:
        diff = _SAME
    else:
        diff = f"{format_figure(abs(txn.amount - o.amount), currency)} "
        diff += "more" if txn.amount > o.amount else "less"
    cat = cats.get(txn.category_id)
    desc = txn.description or _EM_DASH
    day = due_text(txn.operation_date)
    return CandidateView(
        value=str(txn.id),
        date_text=day,
        desc=desc,
        sub=SEP.join(p for p in (cat.name if cat else "", account_name) if p),
        amount_text=amount,
        currency=currency,
        diff_text=diff,
        label=f"{desc}, {day}, {amount} {currency}",
        picked=picked,
    )


def _ctx_line(o: Occurrence, *, account_name: str, search: str, shown: int, total: int) -> str:
    scope = SEP.join((account_name, o.direction.value, _span(o)))
    if search:
        q = f"{_QUOTES[0]}{search}{_QUOTES[1]}"
        return f"{shown} of {total} in the window match {q}{SEP}{scope}"
    reach = f"(\N{PLUS-MINUS SIGN} {WINDOW_DAYS} days)"
    return f"{scope} {reach}{SEP}not linked yet{SEP}closest amount first"


def _empty(o: Occurrence, *, account_name: str, search: str, total: int) -> tuple[str, str]:
    if search and total:
        q = f"{_QUOTES[0]}{search}{_QUOTES[1]}"
        return f"No transaction matches {q}.", "Clear the search to see the others in the window."
    where = (
        f"{account_name}, {o.direction.value}, between {_span(o).replace(' \N{EN DASH} ', ' and ')}"
    )
    return (
        f"No transaction within {WINDOW_DAYS} days.",
        f"Nothing on {where} that isn\N{RIGHT SINGLE QUOTATION MARK}t already linked. "
        "Record the payment with promote, or check the account.",
    )


def picker(
    o: Occurrence,
    shown: Sequence[Transaction],
    *,
    total: int,
    search: str,
    today: date,
    look: Lookups,
    error: str = "",
    picked: str = "",
) -> PickerView:
    """The dialog for ``o`` listing ``shown`` (the search result of ``total`` in the window)."""
    acct = look.accts.get(o.account_id)
    currency = acct.currency if acct else ""
    account_name = acct.name if acct else ""
    name = o.description or _EM_DASH
    empty_msg, empty_sub = ("", "")
    if not shown:
        empty_msg, empty_sub = _empty(o, account_name=account_name, search=search, total=total)
    return PickerView(
        title=f"paid by existing{SEP}{name}",
        sign=sign_glyph(o.direction is Direction.EXPENSE),
        amount=format_figure(o.amount, currency),
        currency=currency,
        note=picker_note(o, today, look),
        action=paid_by_url(o),
        search=search,
        ctx=_ctx_line(o, account_name=account_name, search=search, shown=len(shown), total=total),
        candidates=tuple(
            _candidate(
                t,
                o,
                currency=currency,
                cats=look.cats,
                account_name=account_name,
                picked=str(t.id) == picked,
            )
            for t in shown
        ),
        empty_msg=empty_msg,
        empty_sub=empty_sub,
        promote_url=promote_dialog_url(o),
        error=error,
        show_search=bool(total or search),  # nothing in the window: nothing to search
    )


def link_message(o: Occurrence, txn: Transaction, currency: str) -> str:
    """``Rent . linked to tue 20 oct . -1,900.00 PLN``: the toast of a link (undo unlinks)."""
    amount = signed_text(txn.amount, o.direction, currency)
    name = o.description or _EM_DASH
    return f"{name}{SEP}linked to {due_text(txn.operation_date)}{SEP}{amount} {currency}"


def unlink_message(o: Occurrence) -> str:
    """``Rent . unlinked . pending again``: the toast of an unlink (undo links again)."""
    return f"{o.description or _EM_DASH}{SEP}unlinked{SEP}pending again"
