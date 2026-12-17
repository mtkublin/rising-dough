"""Guide facts: counts over one user's data for the step rules (ADR-0192 decision 2).

Built from the owners' public service functions (accounts, categories, recurring rules,
budget overrides, transactions, planned, preferences) and the goals list; no SQL here.
Counts and flags only: the rules themselves are `domain.guide.is_done`.
`FACTS_QUERY_BUDGET` is the most queries `build` issues.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from datetime import date

from budget_planner.domain import guide
from budget_planner.domain.accounts import Account
from budget_planner.domain.budgets import BudgetDefault
from budget_planner.domain.categories import Category
from budget_planner.domain.enums import Direction
from budget_planner.domain.guide import AnchorPeriod, GuideFacts
from budget_planner.domain.periods import days_remaining
from budget_planner.domain.planned import PlannedFilter
from budget_planner.domain.recurring import RecurringRule
from budget_planner.domain.system_categories import RECONCILIATION_CATEGORY_NAME
from budget_planner.domain.transactions import TransactionFilter
from budget_planner.repositories import goal_allocations as allocations_repo, goals as goals_repo
from budget_planner.services import (
    accounts as accounts_svc,
    budget_overrides as budget_overrides_svc,
    categories as categories_svc,
    pay_periods as pay_periods_svc,
    planned as planned_svc,
    preferences as preferences_svc,
    recurring_rules as recurring_rules_svc,
    transactions as transactions_svc,
)

# accounts, categories, income anchor preference, active rules, budget defaults, entries,
# planned rows, goals, goal allocations
FACTS_QUERY_BUDGET = 9


def _rules_in(rules: Sequence[RecurringRule], live: dict[int, Category], way: Direction) -> int:
    return sum(1 for r in rules if r.category_id in live and live[r.category_id].direction == way)


def _salary_rule(rules: Sequence[RecurringRule], live: dict[int, Category]) -> RecurringRule | None:
    return next(
        (
            r
            for r in rules
            if r.category_id in live and live[r.category_id].direction == Direction.INCOME
        ),
        None,
    )


def _budget_target(live: dict[int, Category], budgeted: set[int]) -> int:
    """The first own expense category (by name) with no default budget; 0 when none."""
    open_ones = sorted(
        (c for c in live.values() if not c.is_system and c.direction == Direction.EXPENSE),
        key=lambda c: c.name,
    )
    return next((c.id for c in open_ones if c.id not in budgeted), 0)


def anchor_period(conn: sqlite3.Connection, user_id: int, today: date) -> AnchorPeriod | None:
    """The period the salary step's done card names: the real one under an anchor, else the
    one the salary's payday would give; `None` when the salary has no day of the month."""
    if preferences_svc.get_income_anchor_category_id(conn, user_id) is not None:
        window = pay_periods_svc.current_period(conn, user_id, today)
        return AnchorPeriod(
            pay_periods_svc.anchor_day_for_picker(conn, user_id),
            window.start,
            window.end,
            days_remaining(today, window.end),
        )
    rules = recurring_rules_svc.list_rules(conn, user_id, active_only=True)
    live = {c.id: c for c in categories_svc.list_all(conn, user_id)}
    rule = _salary_rule(rules, live)
    if rule is None or rule.day_of_month is None:
        return None
    return guide.payday_window(today, rule.day_of_month)


def _set_aside(conn: sqlite3.Connection, user_id: int, accounts: dict[int, str]) -> tuple[int, str]:
    """Net money set aside for goals and the name of the account holding the most of it."""
    per_account: dict[int, int] = {}
    for _goal, _name, account_id, total in allocations_repo.sums_with_goal_names(conn, user_id):
        per_account[account_id] = per_account.get(account_id, 0) + total
    held = {a: t for a, t in per_account.items() if t > 0}
    if not held:
        return 0, ""
    top = max(held, key=lambda a: (held[a], -a))
    return sum(held.values()), accounts.get(top, "")


def _budget_total(defaults: Sequence[BudgetDefault]) -> int:
    return sum(d.amount for d in defaults)


def _goal_facts(
    conn: sqlite3.Connection, user_id: int, accounts: Sequence[Account]
) -> tuple[int, str, int, str]:
    """Goal count, the first live goal's name, money set aside and the account holding most."""
    goals = goals_repo.list_goals(conn, user_id, include_archived=True)
    name = next((g.name for g in goals if g.archived_at is None), "")
    return (len(goals), name, *_set_aside(conn, user_id, {a.id: a.name for a in accounts}))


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
    salary = _salary_rule(rules, live)
    defaults = budget_overrides_svc.list_defaults(conn, user_id)
    accounts = accounts_svc.list_all(conn, user_id)
    goals, goal_name, allocated, allocated_account = _goal_facts(conn, user_id, accounts)
    return GuideFacts(
        accounts=len(accounts),
        own_categories=sum(1 for c in live.values() if not c.is_system),
        active_recurring_income=_rules_in(rules, live, Direction.INCOME),
        income_anchor_set=preferences_svc.get_income_anchor_category_id(conn, user_id) is not None,
        budget_this_period=len(defaults),
        actual_entries=actual,
        planned_entries=len(planned_svc.list_filtered(conn, user_id, PlannedFilter())),
        recurring_expenses=_rules_in(rules, live, Direction.EXPENSE),
        goals=goals,
        salary_category_id=salary.category_id if salary else 0,
        salary_day=(salary.day_of_month or 0) if salary else 0,
        budget_category_id=_budget_target(live, {d.category_id for d in defaults}),
        budget_total_minor=_budget_total(defaults),
        goal_name=goal_name,
        allocated_minor=allocated,
        allocated_account=allocated_account,
    )
