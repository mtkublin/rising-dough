"""Rows and columns of the Upcoming export (T-LU14, F1.4): one row per listed occurrence."""

from __future__ import annotations

import sqlite3
from typing import Final

from budget_planner.services import (
    accounts as accounts_service,
    categories as categories_service,
    export as export_service,
)
from budget_planner.services.occurrences import Occurrence
from budget_planner.services.upcoming_ledger import UpcomingView

COLUMNS: Final = (
    export_service.ExportColumn(key="id", header="id", kind="int"),
    export_service.ExportColumn(key="date", header="date", kind="date"),
    export_service.ExportColumn(key="type", header="type", kind="str"),
    export_service.ExportColumn(key="state", header="state", kind="str"),
    export_service.ExportColumn(key="amount_minor", header="amount_minor", kind="money_minor"),
    export_service.ExportColumn(key="currency", header="currency", kind="str"),
    export_service.ExportColumn(key="description", header="description", kind="str"),
    export_service.ExportColumn(key="category", header="category", kind="str"),
    export_service.ExportColumn(key="account", header="account", kind="str"),
    export_service.ExportColumn(key="dest_account", header="dest_account", kind="str"),
)


def _state(o: Occurrence) -> str:
    """F1.4 states: ``pending`` covers to-come and due today."""
    return "pending" if o.state in ("to_come", "due_today") else o.state


def _id(o: Occurrence) -> int:
    """The planned row id, else the rule id of a recurring occurrence."""
    if o.source == "planned" and o.planned_id is not None:
        return o.planned_id
    return o.rule_id if o.rule_id is not None else -1


def export_rows(
    conn: sqlite3.Connection, user_id: int, view: UpcomingView
) -> list[dict[str, object]]:
    """Overdue rows first, then the day groups, as :data:`COLUMNS` read them."""
    cats = {c.id: c.name for c in categories_service.list_all(conn, user_id, include_deleted=True)}
    accts = {a.id: a for a in accounts_service.list_all(conn, user_id, include_deleted=True)}
    occurrences = [r.occurrence for r in view.overdue]
    occurrences += [r.occurrence for day in view.days for r in day.rows]
    rows: list[dict[str, object]] = []
    for o in occurrences:
        dest = accts.get(o.dest_account_id) if o.dest_account_id is not None else None
        rows.append(
            {
                "id": _id(o),
                "date": o.effective_date,
                "type": o.source,
                "state": _state(o),
                "amount_minor": o.amount,
                "currency": accts[o.account_id].currency,
                "description": o.description,
                "category": cats.get(o.category_id, ""),
                "account": accts[o.account_id].name,
                "dest_account": dest.name if dest else "",
            }
        )
    return rows
