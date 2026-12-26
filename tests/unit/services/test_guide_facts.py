"""Guide facts and refresh (#334): rules over one user's data, monotonic, user-scoped, cheap."""

from __future__ import annotations

import datetime as dt
import sqlite3
from datetime import UTC, datetime

import pytest

from budget_planner.domain import guide
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.budgets import (
    NewBudgetDefault,
    NewBudgetOneOffOverride,
    NewBudgetRecurringOverride,
)
from budget_planner.domain.categories import Category, NewCategory
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.goals import GoalKind, NewGoal, NewGoalAllocation
from budget_planner.domain.guide import BudgetFact, RuleFact
from budget_planner.domain.planned import NewPlannedTransaction
from budget_planner.domain.recurring import NewRecurringRule
from budget_planner.domain.system_categories import RECONCILIATION_CATEGORY_NAME
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    budgets as budgets_repo,
    categories as categories_repo,
    goal_allocations as allocations_repo,
    goals as goals_repo,
    guide as guide_repo,
    planned as planned_repo,
    recurring as recurring_repo,
    transactions as transactions_repo,
)
from budget_planner.services import guide as guide_svc, guide_facts, preferences as preferences_svc

NOW = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
LATER = datetime(2026, 12, 2, 10, 0, tzinfo=UTC)
DAY = dt.date(2026, 11, 10)
PERIOD = guide.PeriodFact(dt.date(2026, 11, 1), dt.date(2026, 12, 9), 11, 30)  # 1st to payday
A = 11
B = 12
pytestmark = pytest.mark.usefixtures("pinned_default_clock")  # dates are relative to 2026-11-21


def _user(conn: sqlite3.Connection, user_id: int) -> None:
    conn.execute(
        "INSERT INTO users (id, name, email, password_hash) VALUES (?, ?, ?, ?)",
        (user_id, f"u{user_id}", f"u{user_id}@example.test", "x"),
    )


def _account(conn: sqlite3.Connection, user_id: int, name: str = "main") -> int:
    return accounts_repo.create(
        conn, user_id, NewAccount(name=name, currency="PLN", opening_balance=100)
    ).id


def _category(
    conn: sqlite3.Connection,
    user_id: int,
    name: str,
    direction: Direction = Direction.EXPENSE,
    *,
    system: bool = False,
) -> Category:
    return categories_repo.create(
        conn, user_id, NewCategory(name=name, direction=direction, is_system=system)
    )


def _rule(
    conn: sqlite3.Connection,
    user_id: int,
    category_id: int,
    account_id: int,
    *,
    active: bool = True,
) -> int:
    return recurring_repo.create_rule(
        conn,
        user_id,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=DAY,
            category_id=category_id,
            account_id=account_id,
            default_amount=500,
            default_description="rule",
            active=active,
        ),
    ).id


def _txn(conn: sqlite3.Connection, user_id: int, category_id: int, account_id: int) -> None:
    transactions_repo.create(
        conn,
        user_id,
        NewTransaction(
            operation_date=DAY,
            category_id=category_id,
            account_id=account_id,
            amount=100,
            description="t",
        ),
    )


def test_empty_user_has_all_zero_facts(conn: sqlite3.Connection) -> None:
    _user(conn, A)
    month = guide.PeriodFact(dt.date(2026, 11, 1), dt.date(2026, 11, 30), 11, 21)
    assert guide_facts.build(conn, A, DAY) == guide.GuideFacts(period=month)


def test_counts_each_fact_from_the_users_data(conn: sqlite3.Connection) -> None:
    _user(conn, A)
    account = _account(conn, A)
    expense = _category(conn, A, "food")
    income = _category(conn, A, "pay", Direction.INCOME)
    _rule(conn, A, income.id, account)
    _rule(conn, A, expense.id, account)
    _rule(conn, A, expense.id, account)
    _txn(conn, A, expense.id, account)
    planned_repo.create(
        conn,
        A,
        NewPlannedTransaction(
            operation_date=DAY,
            category_id=expense.id,
            account_id=account,
            amount=50,
            description="p",
        ),
    )
    budgets_repo.set_default(conn, A, NewBudgetDefault(category_id=expense.id, amount=900))
    preferences_svc.set_income_anchor_category_id(conn, A, income.id)
    goals_repo.insert_goal(
        conn, A, NewGoal(kind=GoalKind.NET_WORTH, name="g", target_amount=10, currency="PLN")
    )
    assert guide_facts.build(conn, A, DAY) == guide.GuideFacts(
        accounts=1,
        same_currency_accounts=1,
        own_categories=2,
        active_recurring_income=1,
        income_anchor_set=True,
        budget_this_period=1,
        actual_entries=1,
        planned_entries=1,
        recurring_expenses=2,
        goals=1,
        goal_target_minor=10,
        goal_currency="PLN",
        salary_category_id=income.id,
        budget_total_minor=900,
        goal_name="g",
        own_income_categories=1,
        own_expense_categories=1,
        recurring_expense_rules=2,
        anchor_choice="set",
        focus_account_id=account,
        focus_entry_id=1,
        focus_planned_id=1,
        focus_pay_rule_id=1,
        focus_bill_rule_id=2,
        focus_budget_category_id=expense.id,
        pay_rule=RuleFact("rule", "monthly", dt.date(2026, 12, 10)),
        bill_rule=RuleFact("rule", "monthly", dt.date(2026, 12, 10)),
        budget_category_name="",
        budget_set=BudgetFact("food", 900),
        account=guide.AccountFact("main", 100, "PLN"),
        entry=guide.EntryFact("t", expense=True, budgeted=True),
        planned=guide.PlannedFact("p", dt.date(2026, 11, 10), 0),
        period=PERIOD,
        income_category="pay",
        unbudgeted_categories=0,
    )


def test_system_category_alone_does_not_tick_categories(conn: sqlite3.Connection) -> None:
    _user(conn, A)
    _category(conn, A, "Transit", Direction.TRANSIT, system=True)
    facts = guide_facts.build(conn, A, DAY)
    assert facts.own_categories == 0
    assert guide.is_done("categories", facts) is False


def test_deactivated_income_rule_does_not_tick_pay(conn: sqlite3.Connection) -> None:
    _user(conn, A)
    account = _account(conn, A)
    income = _category(conn, A, "pay", Direction.INCOME)
    _rule(conn, A, income.id, account, active=False)
    facts = guide_facts.build(conn, A, DAY)
    assert facts.active_recurring_income == 0
    assert guide.is_done("pay", facts) is False
    _rule(conn, A, income.id, account)
    facts = guide_facts.build(conn, A, DAY)
    assert (facts.active_recurring_income, facts.income_anchor_set) == (1, False)
    assert guide.is_done("pay", facts) is True


def test_planned_row_and_reconciliation_do_not_tick_entry(conn: sqlite3.Connection) -> None:
    _user(conn, A)
    account = _account(conn, A)
    food = _category(conn, A, "food")
    recon = _category(conn, A, RECONCILIATION_CATEGORY_NAME, Direction.ADJUSTMENT, system=True)
    planned_repo.create(
        conn,
        A,
        NewPlannedTransaction(
            operation_date=DAY, category_id=food.id, account_id=account, amount=5, description="p"
        ),
    )
    _txn(conn, A, recon.id, account)
    facts = guide_facts.build(conn, A, DAY)
    assert (facts.actual_entries, facts.planned_entries) == (0, 1)
    assert guide.is_done("entry", facts) is False
    assert guide.is_done("planned", facts) is True


def test_other_users_accounts_do_not_tick_the_step(conn: sqlite3.Connection) -> None:
    _user(conn, A)
    _user(conn, B)
    for name in ("one", "two", "three"):
        _account(conn, B, name)
    assert guide_facts.build(conn, B, DAY).accounts == 3
    assert guide_facts.build(conn, A, DAY).accounts == 0
    assert guide_svc.refresh(conn, A, NOW).steps == ()
    assert guide_svc.refresh(conn, B, NOW).steps == (("account", "done"),)
    assert guide_repo.list_steps(conn, A) == []


def test_refresh_ticks_with_done_at_and_never_unticks(conn: sqlite3.Connection) -> None:
    _user(conn, A)
    account = _account(conn, A)
    state = guide_svc.refresh(conn, A, NOW)
    assert state.steps == (("account", "done"),)
    row = guide_repo.get_step(conn, A, "account")
    assert row is not None and (row.status, row.done_at) == ("done", NOW)
    accounts_repo.soft_delete(conn, A, account)
    state = guide_svc.refresh(conn, A, LATER)
    assert state.steps == (("account", "done"),)
    row = guide_repo.get_step(conn, A, "account")
    assert row is not None and (row.status, row.done_at) == ("done", NOW)


def test_start_opens_on_first_step_not_done(conn: sqlite3.Connection) -> None:
    _user(conn, A)
    _account(conn, A)
    _category(conn, A, "food")
    _category(conn, A, "pay", Direction.INCOME)  # v2: step 3 needs one of each direction
    state = guide_svc.start(conn, A, NOW)
    assert (state.status, state.current_step) == ("in_progress", "accounts_tour")
    assert state.steps == (("account", "done"), ("categories", "done"))
    chapter_one = guide_svc.start(conn, A, NOW, scope=1)
    assert chapter_one.current_step == "accounts_tour"
    assert guide_repo.get_state(conn, A) is not None


def _count_queries(conn: sqlite3.Connection, run: object) -> int:
    seen: list[str] = []
    conn.set_trace_callback(seen.append)
    try:
        assert callable(run)
        run()
    finally:
        conn.set_trace_callback(None)
    return sum(1 for s in seen if s.lstrip().upper().startswith(("SELECT", "INSERT", "UPDATE")))


# N = 19 for a refresh that changes nothing (the card-render case): state 2, step rows 0, facts
# at most FACTS_QUERY_BUDGET (18, see `guide_facts`); measured 17 with an entry, 18 with a
# transfer too.
# Each newly ticked step adds its writes (select, insert, audit row): at most 6.
REFRESH_QUERY_BUDGET = 19
PER_TICK_QUERIES = 6


def test_refresh_query_budget(conn: sqlite3.Connection) -> None:
    _user(conn, A)
    account = _account(conn, A)
    food = _category(conn, A, "food")
    _category(conn, A, "pay", Direction.INCOME)  # v2: step 3 needs one of each direction
    _rule(conn, A, food.id, account)
    _txn(conn, A, food.id, account)
    ticking = _count_queries(conn, lambda: guide_svc.refresh(conn, A, NOW))
    assert guide_svc.state_for(conn, A).steps == (
        ("account", "done"),
        ("categories", "done"),
        ("entry", "done"),
        ("bill", "done"),
    )
    assert ticking <= REFRESH_QUERY_BUDGET + 4 * PER_TICK_QUERIES
    steady = _count_queries(conn, lambda: guide_svc.refresh(conn, A, LATER))
    assert steady <= REFRESH_QUERY_BUDGET


def _seed_v2(conn: sqlite3.Connection, user_id: int) -> dict[str, int]:
    """2 own income + 1 own expense category, a transfer, an override and a set-aside."""
    first = _account(conn, user_id, "main")
    second = _account(conn, user_id, "savings")
    pay = _category(conn, user_id, "pay", Direction.INCOME)
    _category(conn, user_id, "gift", Direction.INCOME)
    food = _category(conn, user_id, "food")
    _category(conn, user_id, "Transit", Direction.TRANSIT, system=True)
    return {"first": first, "second": second, "pay": pay.id, "food": food.id}


def test_v2_category_counts_split_by_direction_and_skip_system(conn: sqlite3.Connection) -> None:
    _user(conn, A)
    _user(conn, B)
    _seed_v2(conn, A)
    _category(conn, B, "other income", Direction.INCOME)
    _category(conn, B, "other bill")
    mine = guide_facts.build(conn, A, DAY)
    assert (mine.own_income_categories, mine.own_expense_categories) == (2, 1)
    assert mine.own_categories == 3
    theirs = guide_facts.build(conn, B, DAY)
    assert (theirs.own_income_categories, theirs.own_expense_categories) == (1, 1)


def test_v2_fresh_user_has_no_v2_facts(conn: sqlite3.Connection) -> None:
    _user(conn, A)
    facts = guide_facts.build(conn, A, DAY)
    assert (facts.anchor_choice, facts.transit_entries, facts.budget_overrides) == (None, 0, 0)
    assert (facts.goal_allocations, facts.focus_account_id, facts.focus_transfer_id) == (0, 0, 0)


def test_v2_transfers_overrides_and_anchor_choice_are_the_users_own(
    conn: sqlite3.Connection,
) -> None:
    _user(conn, A)
    _user(conn, B)
    ids = _seed_v2(conn, A)
    transit = _category(conn, B, "Transit", Direction.TRANSIT, system=True)
    transit_a = next(
        c for c in categories_repo.list_all(conn, A) if c.direction == Direction.TRANSIT
    )
    transactions_repo.create(
        conn,
        A,
        NewTransaction(
            operation_date=DAY,
            category_id=transit_a.id,
            account_id=ids["first"],
            dest_account_id=ids["second"],
            amount=40,
            description="move",
        ),
    )
    b_account = _account(conn, B)
    _txn(conn, B, transit.id, b_account)
    budgets_repo.set_one_off(
        conn, A, NewBudgetOneOffOverride(category_id=ids["food"], year=2026, month=12, amount=70)
    )
    budgets_repo.set_recurring(
        conn, A, NewBudgetRecurringOverride(category_id=ids["food"], month=12, amount=80)
    )
    facts = guide_facts.build(conn, A, DAY)
    assert (facts.transit_entries, facts.actual_entries, facts.budget_overrides) == (1, 1, 2)
    assert (facts.focus_transfer_id, facts.focus_entry_id) == (1, 0)
    assert facts.anchor_choice is None
    guide_repo.save_step(
        conn, A, "anchor", status="done", done_at=NOW, reason=None, tasks_json=None
    )
    assert guide_facts.build(conn, A, DAY).anchor_choice == "calendar"
    assert guide_facts.build(conn, B, DAY).anchor_choice is None
    assert guide_facts.build(conn, B, DAY).budget_overrides == 0


def test_v2_goal_allocations_count_pairs_with_money_set_aside(conn: sqlite3.Connection) -> None:
    _user(conn, A)
    _user(conn, B)
    account = _account(conn, A)
    goal = goals_repo.insert_goal(
        conn, A, NewGoal(kind=GoalKind.NET_WORTH, name="g", target_amount=10, currency="PLN")
    )
    allocations_repo.insert(
        conn, A, NewGoalAllocation(goal_id=goal.id, account_id=account, op_date=DAY, amount=300)
    )
    assert guide_facts.build(conn, A, DAY).goal_allocations == 1
    assert guide_facts.build(conn, B, DAY).goal_allocations == 0


def test_over_allocated_accounts_true_only_when_goals_hold_more_than_the_balance(
    conn: sqlite3.Connection,
) -> None:
    _user(conn, A)
    _user(conn, B)
    account = _account(conn, A)  # opening balance 100
    goal = goals_repo.insert_goal(
        conn, A, NewGoal(kind=GoalKind.NET_WORTH, name="g", target_amount=10, currency="PLN")
    )
    assert guide_facts.build(conn, A, DAY).over_allocated_accounts == 0  # nothing set aside
    allocations_repo.insert(
        conn, A, NewGoalAllocation(goal_id=goal.id, account_id=account, op_date=DAY, amount=50)
    )
    assert guide_facts.build(conn, A, DAY).over_allocated_accounts == 0  # 50 of 100
    allocations_repo.insert(
        conn, A, NewGoalAllocation(goal_id=goal.id, account_id=account, op_date=DAY, amount=250)
    )
    assert guide_facts.build(conn, A, DAY).over_allocated_accounts == 1  # 300 of 100
    assert guide_facts.build(conn, B, DAY).over_allocated_accounts == 0


def test_facts_query_budget_with_everything_present(conn: sqlite3.Connection) -> None:
    _user(conn, A)
    ids = _seed_v2(conn, A)
    _txn(conn, A, ids["food"], ids["first"])
    transit_a = next(
        c for c in categories_repo.list_all(conn, A) if c.direction == Direction.TRANSIT
    )
    _txn(conn, A, transit_a.id, ids["first"])
    used = _count_queries(conn, lambda: guide_facts.build(conn, A, DAY))
    assert used <= guide_facts.FACTS_QUERY_BUDGET - 2  # the net worth reads two more (#813)
    with_net_worth = _count_queries(
        conn, lambda: guide_facts.build(conn, A, DAY, base_currency="PLN")
    )
    assert with_net_worth == used + 2  # the balance legs and the cached rates
    assert with_net_worth <= guide_facts.FACTS_QUERY_BUDGET


def _expense(cat_id: int, name: str) -> Category:
    now = datetime(2026, 11, 1, tzinfo=UTC)
    return Category(
        id=cat_id,
        user_id=A,
        name=name,
        direction=Direction.EXPENSE,
        is_system=False,
        color=None,
        created_at=now,
        updated_at=now,
        deleted_at=None,
    )


def test_budget_target_prefers_the_first_category_by_name_with_activity() -> None:
    apple, banana = _expense(1, "Apple"), _expense(2, "Banana")
    assert guide_facts.budget_target([banana, apple], frozenset({2})) == 2
    assert guide_facts.budget_target([banana, apple], frozenset()) == 1
    assert guide_facts.budget_target([], frozenset()) == 0
