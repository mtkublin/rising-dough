"""Test helper: the occurrence a skip or promote acts on (T-MT13)."""

from __future__ import annotations

import datetime as dt
import sqlite3

from budget_planner.repositories import recurring as recurring_repo

_UNKNOWN_RULE_DUE = dt.date(2000, 1, 1)


def due_of(conn: sqlite3.Connection, user_id: int, rule_id: int) -> dt.date:
    """The rule's current ``next_due`` (a fixed date when the rule does not exist for the user)."""
    rule = recurring_repo.find_rule(conn, user_id, rule_id, include_deleted=True)
    return rule.next_due if rule is not None else _UNKNOWN_RULE_DUE
