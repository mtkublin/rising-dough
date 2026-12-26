"""First-visit page tours (#784, spec guide-tours): which tour opens by itself, and the reset.

A tour opens once per page per user while the `page tours on first visit` switch is on; opening
it records it in `guide_tours_seen`, so the next visit finds it seen. A guide step that shows a
page's pins marks that page's tour seen too. `reset tours` deletes the caller's seen rows (and
only those), each audited, in one transaction.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Collection, Mapping
from types import MappingProxyType

from budget_planner.domain.guide import GuideFacts
from budget_planner.repositories import guide as guide_repo
from budget_planner.repositories._shared import transaction as db_transaction
from budget_planner.services import guide as guide_svc, preferences as preferences_svc

# The one fact a page needs before its tour has anything to point at (#784); a page without an
# entry is always ready.
_PAGE_FACT: Mapping[str, Callable[[GuideFacts], bool]] = MappingProxyType(
    {
        "/accounts": lambda f: f.accounts >= 1,
        "/settings?tab=categories": lambda f: f.own_categories >= 1,
        "/plan/rules": lambda f: f.active_recurring_income + f.recurring_expense_rules >= 1,
        "/plan?tab=budget": lambda f: f.budget_this_period >= 1,
        "/plan?tab=year": lambda f: f.budget_this_period >= 1,
        "/ledger": lambda f: f.actual_entries >= 1,
        "/plan?tab=analytics": lambda f: f.actual_entries >= 1,
        "/ledger?view=upcoming": lambda f: f.planned_entries >= 1,
        "/plan?tab=goals": lambda f: f.goals >= 1,
        "/goals/{goal_id}": lambda f: f.goals >= 1,
    }
)


def page_has_data(tour_id: str, facts: GuideFacts) -> bool:
    """Whether the page's own data fact holds (an empty page has nothing to explain yet)."""
    check = _PAGE_FACT.get(tour_id)
    return check is None or check(facts)


def open_on_first_visit(
    conn: sqlite3.Connection,
    user_id: int,
    tour_id: str,
    *,
    blocked: bool,
    ready: Callable[[], bool],
) -> bool:
    """Whether `tour_id` opens by itself now; if so it is marked seen (one open per page).

    `blocked` is set while another surface owns the page: the welcome dialog is pending or a
    guide step is on it. `ready` is asked last (it reads the facts): a page without the data its
    points name opens nothing and stays unseen, so it opens on a later visit.
    """
    if blocked or not preferences_svc.get_tours_auto(conn, user_id):
        return False
    if guide_svc.tour_seen(conn, user_id, tour_id) or not ready():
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
        return guide_repo.delete_tours_seen(conn, user_id)
