"""First-visit page tours (#784, spec guide-tours): which tour opens by itself, and the reset.

A tour opens once per page per user while the `page tours on first visit` switch is on; opening
it records it in `guide_tours_seen`, so the next visit finds it seen. A guide step that shows a
page's pins marks that page's tour seen too. `reset tours` deletes the caller's seen rows (and
only those), each audited, in one transaction.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Collection

from budget_planner.repositories import guide as guide_repo
from budget_planner.repositories._shared import transaction as db_transaction
from budget_planner.services import guide as guide_svc, preferences as preferences_svc


def open_on_first_visit(
    conn: sqlite3.Connection, user_id: int, tour_id: str, *, blocked: bool
) -> bool:
    """Whether `tour_id` opens by itself now; if so it is marked seen (one open per page).

    `blocked` is set while another surface owns the page: the welcome dialog is pending or a
    guide step card is on it. A blocked page opens nothing and marks nothing.
    """
    if blocked or not preferences_svc.get_tours_auto(conn, user_id):
        return False
    if guide_svc.tour_seen(conn, user_id, tour_id):
        return False
    guide_svc.mark_tour_seen(conn, user_id, tour_id)
    return True


def mark_seen(conn: sqlite3.Connection, user_id: int, tour_id: str) -> None:
    """A guide step showed this page's pins: its tour counts as seen."""
    guide_svc.mark_tour_seen(conn, user_id, tour_id)


def seen_count(conn: sqlite3.Connection, user_id: int, catalogue: Collection[str]) -> int:
    """How many tours of `catalogue` the caller has seen."""
    return sum(1 for row in guide_repo.list_tours_seen(conn, user_id) if row.tour_id in catalogue)


def reset(conn: sqlite3.Connection, user_id: int) -> int:
    """`reset tours`: delete the caller's seen rows (a second user's stay); returns how many."""
    with db_transaction(conn):
        rows = guide_repo.list_tours_seen(conn, user_id)
        for row in rows:
            guide_repo.delete_tour_seen(conn, user_id, row.tour_id)
    return len(rows)
