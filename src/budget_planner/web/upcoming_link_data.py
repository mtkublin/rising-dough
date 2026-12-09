"""Data assembly of the "paid by existing..." picker and its toasts (T-LU19, F3.12k).

Reads through the services only (the occurrence expander, the link service, the lookups) and hands
the pure builders of ``upcoming_link_view`` what they print. Routers parse and call this.
"""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta

from budget_planner.domain.transactions import Transaction
from budget_planner.services import (
    accounts as accounts_service,
    categories as categories_service,
    occurrence_link,
    occurrences,
    recurring as recurring_service,
)
from budget_planner.services._promotion import ValidationError
from budget_planner.services.occurrence_link import Occurrence as LinkKey
from budget_planner.services.occurrences import Occurrence
from budget_planner.services.recurring_formula import FormulaFx
from budget_planner.web import upcoming_link_view as view
from budget_planner.web.ledger_upcoming_view import Lookups
from budget_planner.web.params import ParamError, required_query_date


def parse_occurrence(
    planned_id: int | None, rule_id: int | None, occurrence_date: str
) -> tuple[LinkKey, date]:
    """The occurrence the query names: a planned item or a rule, and the day it falls on."""
    day = required_query_date("occurrence_date", occurrence_date)
    if planned_id is not None and rule_id is None:
        return occurrence_link.PlannedOccurrence(planned_id), day
    if rule_id is not None and planned_id is None:
        return occurrence_link.RuleOccurrence(rule_id, day), day
    raise ParamError({"occurrence_date": "name one planned item or one rule"})


def entity_of(planned_id: int | None, rule_id: int | None) -> tuple[str, int]:
    return ("planned item", planned_id) if planned_id is not None else ("rule", rule_id or 0)


def find_occurrence(
    conn: sqlite3.Connection,
    user_id: int,
    key: LinkKey,
    *,
    day: date,
    fx: FormulaFx,
    today: date,
) -> Occurrence | None:
    """The listed occurrence ``key`` names on ``day`` (its amount, state and texts), if any.

    A promoted row is listed at its transaction's date (F3.12c), so when ``day`` finds
    nothing the search widens by a year around it.
    """
    reach = timedelta(days=366)
    for start, end in ((day, day + timedelta(days=1)), (day - reach, day + reach)):
        window = occurrences.list_occurrences(
            conn, user_id, fx=fx, start=start, end=end, today=today
        )
        for o in window:
            if isinstance(key, occurrence_link.PlannedOccurrence):
                if o.planned_id == key.planned_id:
                    return o
            elif o.rule_id == key.rule_id and o.occurrence_date == key.occurrence_date:
                return o
    return None


def lookups(conn: sqlite3.Connection, user_id: int) -> Lookups:
    """The names a picker prints: categories, accounts and rules by id."""
    return Lookups(
        cats={c.id: c for c in categories_service.list_all(conn, user_id, include_deleted=True)},
        accts={a.id: a for a in accounts_service.list_all(conn, user_id, include_deleted=True)},
        rules={r.id: r for r in recurring_service.list_rules(conn, user_id, active_only=False)},
    )


def picker_view(
    conn: sqlite3.Connection,
    user_id: int,
    key: LinkKey,
    o: Occurrence,
    *,
    search: str,
    today: date,
    error: str = "",
    picked: str = "",
) -> view.PickerView:
    """The picker of ``o``: the candidates for ``search``, of the unfiltered window total.

    A target that can no longer be linked (promoted, skipped, ended) lists nothing and says why.
    """
    shown: list[Transaction] = []
    total = 0
    try:
        window = occurrence_link.candidates(conn, user_id, key)
        shown = (
            window if not search else occurrence_link.candidates(conn, user_id, key, search=search)
        )
        total = len(window)
    except ValidationError as exc:
        error = str(exc) or error
    return view.picker(
        o,
        shown,
        total=total,
        search=search,
        today=today,
        look=lookups(conn, user_id),
        error=error,
        picked=picked,
    )


def _currency(conn: sqlite3.Connection, user_id: int, o: Occurrence) -> str:
    acct = accounts_service.find_by_id(conn, user_id, o.account_id, include_deleted=True)
    return acct.currency if acct else ""


def link_message(conn: sqlite3.Connection, user_id: int, o: Occurrence, txn: Transaction) -> str:
    """The toast text of a link."""
    return view.link_message(o, txn, _currency(conn, user_id, o))
