"""Guide facts: counts over one user's data for the step rules (ADR-0192 decision 2).

Built from the owners' public service functions (accounts, categories, recurring rules,
budget overrides, transactions, planned, preferences) and the goals list; no SQL here.
Counts and flags only: the rules themselves are `domain.guide.is_done`.
`FACTS_QUERY_BUDGET` is the most queries `build` issues.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence

from budget_planner.domain.categories import Category
from budget_planner.domain.enums import Direction
from budget_planner.domain.guide import GuideFacts
from budget_planner.domain.planned import PlannedFilter
from budget_planner.domain.recurring import RecurringRule
from budget_planner.domain.system_categories import RECONCILIATION_CATEGORY_NAME
from budget_planner.domain.transactions import TransactionFilter
from budget_planner.repositories import goals as goals_repo
from budget_planner.services import (
    accounts as accounts_svc,
    budget_overrides as budget_overrides_svc,
    categories as categories_svc,
    planned as planned_svc,
    preferences as preferences_svc,
    recurring_rules as recurring_rules_svc,
    transactions as transactions_svc,
)

# accounts, categories, income anchor preference, active rules, budget defaults, entries,
# planned rows, goals
FACTS_QUERY_BUDGET = 8


def _rules_in(rules: Sequence[RecurringRule], live: dict[int, Category], way: Direction) -> int:
    return sum(1 for r in rules if r.category_id in live and live[r.category_id].direction == way)


def build(conn: sqlite3.Connection, user_id: int) -> GuideFacts:
    """The caller's `GuideFacts`; another user's rows never count."""
    categories = categories_svc.list_all(conn, user_id, include_deleted=True)
    live = {c.id: c for c in categories if c.deleted_at is None}
    rules = recurring_rules_svc.list_rules(conn, user_id, active_only=True)
    # reconciliation rows are the app's, not the user's entries
    entry_category_ids = tuple(
        c.id for c in categories if not (c.is_system and c.name == RECONCILIATION_CATEGORY_NAME)
    )
    actual = (
        transactions_svc.count_filtered(
            conn, user_id, TransactionFilter(category_ids=entry_category_ids)
        )
        if entry_category_ids
        else 0
    )
    return GuideFacts(
        accounts=len(accounts_svc.list_all(conn, user_id)),
        own_categories=sum(1 for c in live.values() if not c.is_system),
        active_recurring_income=_rules_in(rules, live, Direction.INCOME),
        income_anchor_set=preferences_svc.get_income_anchor_category_id(conn, user_id) is not None,
        budget_this_period=len(budget_overrides_svc.list_defaults(conn, user_id)),
        actual_entries=actual,
        planned_entries=len(planned_svc.list_filtered(conn, user_id, PlannedFilter())),
        recurring_expenses=_rules_in(rules, live, Direction.EXPENSE),
        goals=len(goals_repo.list_goals(conn, user_id, include_archived=True)),
    )
