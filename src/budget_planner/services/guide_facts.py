"""Guide facts: counts over one user's data for the step rules (ADR-0192 decision 2).

Built from the owners' public service functions (accounts, categories, recurring rules,
budget overrides, transactions, planned, preferences) and the goals list; no SQL here.
Counts and flags only: the rules themselves are `domain.guide.is_done`.
`FACTS_QUERY_BUDGET` is the most queries `build` issues.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from dataclasses import replace
from datetime import date

from budget_planner import clock
from budget_planner.domain import guide
from budget_planner.domain.accounts import Account
from budget_planner.domain.budgets import BudgetDefault
from budget_planner.domain.categories import Category
from budget_planner.domain.enums import Direction
from budget_planner.domain.guide import AnchorChoice, AnchorPeriod, GuideFacts
from budget_planner.domain.periods import days_remaining
from budget_planner.domain.planned import PlannedFilter
from budget_planner.domain.recurring import RecurringRule
from budget_planner.domain.system_categories import RECONCILIATION_CATEGORY_NAME
from budget_planner.domain.transactions import TransactionFilter
from budget_planner.repositories import (
    budgets as budgets_repo,
    goal_allocations as allocations_repo,
    goals as goals_repo,
    guide as guide_repo,
)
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
# planned rows, goals, goal allocations (9); v2: anchor step row, recurring and one-off
# overrides, transit count, newest actual entry, newest transfer (6),
# the budget period and its entries (2, #779); measured 18
FACTS_QUERY_BUDGET = 18
ANCHOR_STEP = "anchor"  # its `done` row without an anchor preference is the calendar choice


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


def budget_target(open_own: Sequence[Category], active_ids: frozenset[int]) -> int:
    """The category the budget step rings: of the own expense categories without a default
    budget, the first by name that has spending or a bill this period, else the first by name;
    0 when none. The budget page uses this value (#779), so ring and page cannot disagree."""
    ordered = sorted(open_own, key=lambda c: c.name)
    return next((c.id for c in ordered if c.id in active_ids), ordered[0].id if ordered else 0)


def _active_in_period(
    conn: sqlite3.Connection,
    user_id: int,
    open_ids: tuple[int, ...],
    rules: Sequence[RecurringRule],
    today: date,
) -> frozenset[int]:
    """Ids among `open_ids` with an entry in the current period or an active bill due by its end."""
    if not open_ids:
        return frozenset()
    window = pay_periods_svc.current_period(conn, user_id, today)
    spent = transactions_svc.list_filtered(
        conn,
        user_id,
        TransactionFilter(date_from=window.start, date_to=window.last_day, category_ids=open_ids),
    )
    billed = (r.category_id for r in rules if r.next_due < window.end)
    return frozenset(t.category_id for t in spent) | (frozenset(billed) & set(open_ids))


def _budget_target(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    live: dict[int, Category],
    defaults: Sequence[BudgetDefault],
    rules: Sequence[RecurringRule],
    today: date | None,
) -> int:
    budgeted = {d.category_id for d in defaults}
    open_own = [
        c
        for c in live.values()
        if not c.is_system and c.direction == Direction.EXPENSE and c.id not in budgeted
    ]
    when = today or clock.utc_now().date()
    active = _active_in_period(conn, user_id, tuple(c.id for c in open_own), rules, when)
    return budget_target(open_own, active)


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


def _set_aside(
    conn: sqlite3.Connection, user_id: int, accounts: dict[int, str]
) -> tuple[int, str, int]:
    """Net money set aside, the account holding the most of it and the (goal, account) pairs
    with money set aside."""
    per_account: dict[int, int] = {}
    pairs = 0
    for _goal, _name, account_id, total in allocations_repo.sums_with_goal_names(conn, user_id):
        per_account[account_id] = per_account.get(account_id, 0) + total
        pairs += 1 if total > 0 else 0
    held = {a: t for a, t in per_account.items() if t > 0}
    if not held:
        return 0, "", pairs
    top = max(held, key=lambda a: (held[a], -a))
    return sum(held.values()), accounts.get(top, ""), pairs


def _budget_total(defaults: Sequence[BudgetDefault]) -> int:
    return sum(d.amount for d in defaults)


def _goal_facts(
    conn: sqlite3.Connection, user_id: int, accounts: Sequence[Account]
) -> tuple[int, str, int, str, int]:
    """Goal count, the first live goal's name, money set aside, the account holding most and
    the pairs set aside."""
    goals = goals_repo.list_goals(conn, user_id, include_archived=True)
    name = next((g.name for g in goals if g.archived_at is None), "")
    return (len(goals), name, *_set_aside(conn, user_id, {a.id: a.name for a in accounts}))


def _anchor_choice(conn: sqlite3.Connection, user_id: int) -> AnchorChoice | None:
    """`set` under an income anchor, `calendar` once the anchor step was answered without one."""
    if preferences_svc.get_income_anchor_category_id(conn, user_id) is not None:
        return "set"
    row = guide_repo.get_step(conn, user_id, ANCHOR_STEP)
    return "calendar" if row is not None and row.status == "done" else None


def _newest_id(
    conn: sqlite3.Connection, user_id: int, filters: TransactionFilter, *, known: bool
) -> int:
    """Id of the newest entry matching `filters`; 0 (no query) when `known` says none."""
    if not known:
        return 0
    found = transactions_svc.list_filtered(
        conn, user_id, replace(filters, limit=1, order_desc=True)
    )
    return found[0].id if found else 0


def _first_rule(rules: Sequence[RecurringRule], live: dict[int, Category], way: Direction) -> int:
    return next(
        (r.id for r in rules if r.category_id in live and live[r.category_id].direction == way), 0
    )


def _v2_facts(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    live: dict[int, Category],
    rules: Sequence[RecurringRule],
    defaults: Sequence[BudgetDefault],
    accounts: Sequence[Account],
    actual: int,
    pairs: int,
) -> GuideFacts:
    """The v2 facts (#771) on an empty `GuideFacts`; `build` overlays the 3.9.0 ones."""
    transit_filter = TransactionFilter(directions=(Direction.TRANSIT,))
    transit = transactions_svc.count_filtered(conn, user_id, transit_filter)
    planned = planned_svc.list_filtered(conn, user_id, PlannedFilter())
    own = [c for c in live.values() if not c.is_system]
    plain_ids = tuple(c.id for c in live.values() if c.direction != Direction.TRANSIT)
    newest_default = max(defaults, key=lambda d: d.id, default=None)
    return GuideFacts(
        planned_entries=len(planned),
        own_income_categories=sum(1 for c in own if c.direction == Direction.INCOME),
        own_expense_categories=sum(1 for c in own if c.direction == Direction.EXPENSE),
        transit_entries=transit,
        recurring_expense_rules=_rules_in(rules, live, Direction.EXPENSE),
        anchor_choice=_anchor_choice(conn, user_id),
        budget_overrides=len(budgets_repo.list_recurring(conn, user_id))
        + len(budgets_repo.list_one_off(conn, user_id)),
        goal_allocations=pairs,
        focus_account_id=max((a.id for a in accounts), default=0),
        focus_entry_id=_newest_id(
            conn,
            user_id,
            TransactionFilter(category_ids=plain_ids),
            known=actual > transit and bool(plain_ids),
        ),
        focus_transfer_id=_newest_id(conn, user_id, transit_filter, known=transit > 0),
        focus_planned_id=max((p.id for p in planned), default=0),
        focus_pay_rule_id=_first_rule(rules, live, Direction.INCOME),
        focus_bill_rule_id=_first_rule(rules, live, Direction.EXPENSE),
        focus_budget_category_id=newest_default.category_id if newest_default else 0,
    )


def _actual_count(conn: sqlite3.Connection, user_id: int, categories: Sequence[Category]) -> int:
    """Entries other than reconciliations (the app's rows, not the user's)."""
    ids = tuple(
        c.id for c in categories if not (c.is_system and c.name == RECONCILIATION_CATEGORY_NAME)
    )
    return (
        transactions_svc.count_filtered(conn, user_id, TransactionFilter(category_ids=ids))
        if ids
        else 0
    )


def _salary_facts(rules: Sequence[RecurringRule], live: dict[int, Category]) -> tuple[int, int]:
    """Category and day of the month of the first active income rule; zeros without one."""
    salary = _salary_rule(rules, live)
    return (salary.category_id, salary.day_of_month or 0) if salary else (0, 0)


def build(conn: sqlite3.Connection, user_id: int, today: date | None = None) -> GuideFacts:
    """The caller's `GuideFacts`; another user's rows never count.

    `today` places the budget step's period (the current UTC date when omitted).
    """
    categories = categories_svc.list_all(conn, user_id, include_deleted=True)
    live = {c.id: c for c in categories if c.deleted_at is None}
    rules = recurring_rules_svc.list_rules(conn, user_id, active_only=True)
    actual = _actual_count(conn, user_id, categories)
    defaults = budget_overrides_svc.list_defaults(conn, user_id)
    accounts = accounts_svc.list_all(conn, user_id)
    goals, goal_name, allocated, allocated_account, pairs = _goal_facts(conn, user_id, accounts)
    v2 = _v2_facts(
        conn,
        user_id,
        live=live,
        rules=rules,
        defaults=defaults,
        accounts=accounts,
        actual=actual,
        pairs=pairs,
    )
    salary = _salary_facts(rules, live)
    return replace(
        v2,
        accounts=len(accounts),
        own_categories=sum(1 for c in live.values() if not c.is_system),
        active_recurring_income=_rules_in(rules, live, Direction.INCOME),
        income_anchor_set=preferences_svc.get_income_anchor_category_id(conn, user_id) is not None,
        budget_this_period=len(defaults),
        actual_entries=actual,
        recurring_expenses=_rules_in(rules, live, Direction.EXPENSE),
        goals=goals,
        salary_category_id=salary[0],
        salary_day=salary[1],
        budget_category_id=_budget_target(
            conn, user_id, live=live, defaults=defaults, rules=rules, today=today
        ),
        budget_total_minor=_budget_total(defaults),
        goal_name=goal_name,
        allocated_minor=allocated,
        allocated_account=allocated_account,
    )
