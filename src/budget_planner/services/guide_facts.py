"""Guide facts: counts over one user's data for the step rules (ADR-0192 decision 2).

Built from the owners' public service functions (accounts, categories, recurring rules,
budget overrides, transactions, planned, preferences) and the goals list; no SQL here.
Counts and flags only: the rules themselves are `domain.guide.is_done`.
`FACTS_QUERY_BUDGET` is the most queries `build` issues.
"""

from __future__ import annotations

import sqlite3
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date

from budget_planner.domain import guide
from budget_planner.domain.accounts import Account
from budget_planner.domain.budgets import BudgetDefault, BudgetOneOffOverride
from budget_planner.domain.categories import Category
from budget_planner.domain.enums import Direction
from budget_planner.domain.guide import (
    AccountFact,
    AnchorChoice,
    AnchorPeriod,
    AnchorPreview,
    BudgetFact,
    EntryFact,
    GuideFacts,
    NetWorthFact,
    PeriodFact,
    PlannedFact,
    RuleFact,
    TransferFact,
)
from budget_planner.domain.periods import PeriodWindow, days_remaining, window_label_month
from budget_planner.domain.planned import PlannedFilter, PlannedTransaction
from budget_planner.domain.recurring import RecurringRule
from budget_planner.domain.system_categories import RECONCILIATION_CATEGORY_NAME
from budget_planner.domain.transactions import Transaction, TransactionFilter
from budget_planner.repositories import (
    budgets as budgets_repo,
    goal_allocations as allocations_repo,
    goals as goals_repo,
    guide as guide_repo,
)
from budget_planner.services import (
    accounts as accounts_svc,
    balance as balance_svc,
    budget_overrides as budget_overrides_svc,
    categories as categories_svc,
    fortune as fortune_svc,
    fx as fx_svc,
    income as income_svc,
    pay_periods as pay_periods_svc,
    planned as planned_svc,
    preferences as preferences_svc,
    recurring_rules as recurring_rules_svc,
    transactions as transactions_svc,
)

# accounts, categories, income anchor preference, active rules, budget defaults, entries,
# planned rows, goals, goal allocations (9); v2: anchor step row, recurring and one-off
# overrides, transit count, newest actual entry, newest transfer (6),
# the budget period and its entries (2, #779); measured 18. With a base currency (the Accounts
# tour's net worth, #813) two more: the balance legs and the cached rates; measured 20.
FACTS_QUERY_BUDGET = 20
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
    window: PeriodWindow,
) -> frozenset[int]:
    """Ids among `open_ids` with an entry in the current period or an active bill due by its end."""
    if not open_ids:
        return frozenset()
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
    window: PeriodWindow,
) -> tuple[int, int]:
    """The ringed category (0 without) and how many own expense categories lack a budget."""
    budgeted = {d.category_id for d in defaults}
    open_own = [
        c
        for c in live.values()
        if not c.is_system and c.direction == Direction.EXPENSE and c.id not in budgeted
    ]
    active = _active_in_period(conn, user_id, tuple(c.id for c in open_own), rules, window)
    return budget_target(open_own, active), len(open_own)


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


def anchor_preview(conn: sqlite3.Connection, user_id: int, today: date) -> AnchorPreview | None:
    """The anchor step's windows (#778): those of the anchor category when set, else of the pay
    rule's income category; `None` without either. The paydays are the ones the period service
    reads (`income.anchor_boundaries`), so the preview equals the period once the anchor is set.
    """
    live = {c.id: c for c in categories_svc.list_all(conn, user_id)}
    anchor = preferences_svc.resolve_income_anchor_category(conn, user_id)
    if anchor is not None:
        return guide.anchor_preview(
            anchor.name, income_svc.anchor_boundaries(conn, user_id, today), today
        )
    rule = _salary_rule(recurring_rules_svc.list_rules(conn, user_id, active_only=True), live)
    if rule is None:
        return None
    paydays = (
        *income_svc.landed_boundary_dates(conn, user_id, rule.category_id),
        *income_svc.anchor_occurrence_dates(conn, user_id, rule.category_id, today=today),
    )
    return guide.anchor_preview(live[rule.category_id].name, paydays, today)


def _same_currency(accounts: Sequence[Account]) -> int:
    """The most live accounts that share one currency (a transfer needs two)."""
    return max(Counter(a.currency for a in accounts).values(), default=0)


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
) -> tuple[int, str, int, str, int, int, str]:
    """Goal count, the first live goal's name, money set aside, the account holding most, the
    pairs set aside and the first live goal's target with its currency."""
    goals = goals_repo.list_goals(conn, user_id, include_archived=True)
    first = next((g for g in goals if g.archived_at is None), None)
    name = first.name if first else ""
    aside = _set_aside(conn, user_id, {a.id: a.name for a in accounts})
    target = (first.target_amount, first.currency) if first else (0, "")
    return (len(goals), name, *aside, *target)


def _over_allocated(
    conn: sqlite3.Connection, user_id: int, accounts: Sequence[Account], *, pairs: int
) -> int:
    """Asset accounts whose goals hold more than the balance; no query without set-aside money."""
    if pairs == 0:
        return 0
    figures = accounts_svc.goal_figures(conn, user_id, accounts=accounts)
    return sum(1 for f in figures.values() if f.over_allocated_by_minor > 0)


def _anchor_choice(conn: sqlite3.Connection, user_id: int) -> AnchorChoice | None:
    """`set` under an income anchor, `calendar` once the anchor step was answered without one."""
    if preferences_svc.get_income_anchor_category_id(conn, user_id) is not None:
        return "set"
    row = guide_repo.get_step(conn, user_id, ANCHOR_STEP)
    return "calendar" if row is not None and row.status == "done" else None


def _newest(
    conn: sqlite3.Connection, user_id: int, filters: TransactionFilter, *, known: bool
) -> Transaction | None:
    """The newest entry matching `filters`; `None` (no query) when `known` says none."""
    if not known:
        return None
    found = transactions_svc.list_filtered(
        conn, user_id, replace(filters, limit=1, order_desc=True)
    )
    return found[0] if found else None


def _row_id(row: Transaction | None) -> int:
    return row.id if row else 0


def _rule_fact(
    rules: Sequence[RecurringRule], live: dict[int, Category], way: Direction
) -> RuleFact | None:
    """The first active rule of `way` as the done card names it: note, else category name."""
    rule = next(
        (r for r in rules if r.category_id in live and live[r.category_id].direction == way), None
    )
    if rule is None:
        return None
    name = rule.default_description.strip() or live[rule.category_id].name
    return RuleFact(name, rule.cadence.value, rule.next_due)


def _transfer_fact(
    transfer: Transaction | None, accounts: Sequence[Account]
) -> TransferFact | None:
    """The newest transfer with its two live account names; `None` when either is gone."""
    by_id = {a.id: a for a in accounts}
    source = by_id.get(transfer.account_id) if transfer else None
    dest = by_id.get(transfer.dest_account_id or 0) if transfer else None
    if transfer is None or source is None or dest is None:
        return None
    return TransferFact(transfer.amount, source.currency, source.name, dest.name)


def _budget_facts(
    live: dict[int, Category],
    defaults: Sequence[BudgetDefault],
    one_offs: Sequence[BudgetOneOffOverride],
) -> tuple[BudgetFact | None, BudgetFact | None]:
    """The newest saved default and the newest one-off change, with their category names."""
    newest = max(defaults, key=lambda d: d.id, default=None)
    one_off = max(one_offs, key=lambda o: o.id, default=None)
    default = (
        BudgetFact(live[newest.category_id].name, newest.amount)
        if newest and newest.category_id in live
        else None
    )
    change = (
        BudgetFact(live[one_off.category_id].name, one_off.amount, one_off.month)
        if one_off and one_off.category_id in live
        else None
    )
    return default, change


def _entry_fact(
    entry: Transaction | None, live: dict[int, Category], defaults: Sequence[BudgetDefault]
) -> EntryFact | None:
    """The newest plain entry: its note, else its category name; expense and budgeted flags."""
    category = live.get(entry.category_id) if entry else None
    if entry is None or category is None:
        return None
    return EntryFact(
        entry.description.strip() or category.name,
        category.direction == Direction.EXPENSE,
        any(d.category_id == category.id for d in defaults),
    )


def _planned_fact(
    planned: Sequence[PlannedTransaction],
    live: dict[int, Category],
    today: date,
    window: PeriodWindow,
) -> PlannedFact | None:
    """The planned item the guide rings: the first of this period (its Upcoming list opens on
    it, overdue first), else the newest; its note, else its category name, and its due date."""
    here = [p for p in planned if p.operation_date < window.end]
    item = (
        min(here, key=lambda p: (p.operation_date, p.id))
        if here
        else max(planned, key=lambda p: p.id, default=None)
    )
    category = live.get(item.category_id) if item else None
    if item is None or category is None:
        return None
    return PlannedFact(
        item.description.strip() or category.name,
        item.operation_date,
        (item.operation_date - today).days,
    )


def _account_fact(accounts: Sequence[Account]) -> AccountFact | None:
    """The earliest created account (the one step 1 made), with the balance it was opened with."""
    first = min(accounts, key=lambda a: (a.created_at, a.id), default=None)
    return AccountFact(first.name, first.opening_balance, first.currency) if first else None


def _period_fact(window: PeriodWindow, today: date) -> PeriodFact:
    return PeriodFact(
        window.start,
        window.last_day,
        window_label_month(window)[1],
        days_remaining(today, window.end),
    )


def _first_rule(rules: Sequence[RecurringRule], live: dict[int, Category], way: Direction) -> int:
    return next(
        (r.id for r in rules if r.category_id in live and live[r.category_id].direction == way), 0
    )


def _named_facts(
    live: dict[int, Category],
    rules: Sequence[RecurringRule],
    defaults: Sequence[BudgetDefault],
    accounts: Sequence[Account],
    one_offs: Sequence[BudgetOneOffOverride],
    *,
    actual: int,
) -> GuideFacts:
    """The counts and the names and values the v5 cards print (#799, #811)."""
    budget_set, month_change = _budget_facts(live, defaults, one_offs)
    return GuideFacts(
        accounts=len(accounts),
        same_currency_accounts=_same_currency(accounts),
        own_categories=sum(1 for c in live.values() if not c.is_system),
        active_recurring_income=_rules_in(rules, live, Direction.INCOME),
        budget_this_period=len(defaults),
        actual_entries=actual,
        recurring_expenses=_rules_in(rules, live, Direction.EXPENSE),
        budget_total_minor=_budget_total(defaults),
        focus_account_id=max((a.id for a in accounts), default=0),
        focus_pay_rule_id=_first_rule(rules, live, Direction.INCOME),
        focus_bill_rule_id=_first_rule(rules, live, Direction.EXPENSE),
        focus_budget_category_id=max(defaults, key=lambda d: d.id).category_id if defaults else 0,
        account=_account_fact(accounts),
        pay_rule=_rule_fact(rules, live, Direction.INCOME),
        bill_rule=_rule_fact(rules, live, Direction.EXPENSE),
        budget_set=budget_set,
        month_change=month_change,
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
    today: date,
    window: PeriodWindow,
    base_currency: str = "",
) -> GuideFacts:
    """The v2 facts (#771) on an empty `GuideFacts`; `build` overlays the 3.9.0 ones."""
    transit_filter = TransactionFilter(directions=(Direction.TRANSIT,))
    transit = transactions_svc.count_filtered(conn, user_id, transit_filter)
    planned = planned_svc.list_filtered(conn, user_id, PlannedFilter())
    own = [c for c in live.values() if not c.is_system]
    plain_ids = tuple(c.id for c in live.values() if c.direction != Direction.TRANSIT)
    entry = _newest(
        conn,
        user_id,
        TransactionFilter(category_ids=plain_ids),
        known=actual > transit and bool(plain_ids),
    )
    newest_transfer = _newest(conn, user_id, transit_filter, known=transit > 0)
    one_offs = budgets_repo.list_one_off(conn, user_id)
    named = _named_facts(live, rules, defaults, accounts, one_offs, actual=actual)
    return replace(
        named,
        entry=_entry_fact(entry, live, defaults),
        planned=_planned_fact(planned, live, today, window),
        transfer=_transfer_fact(newest_transfer, accounts),
        planned_entries=len(planned),
        own_income_categories=sum(1 for c in own if c.direction == Direction.INCOME),
        own_expense_categories=sum(1 for c in own if c.direction == Direction.EXPENSE),
        transit_entries=transit,
        recurring_expense_rules=_rules_in(rules, live, Direction.EXPENSE),
        anchor_choice=_anchor_choice(conn, user_id),
        budget_overrides=len(budgets_repo.list_recurring(conn, user_id)) + len(one_offs),
        goal_allocations=pairs,
        over_allocated_accounts=_over_allocated(conn, user_id, accounts, pairs=pairs),
        focus_entry_id=_row_id(entry),
        focus_transfer_id=_row_id(newest_transfer),
        focus_planned_id=max((p.id for p in planned), default=0),
        net_worth=_accounts_worth(conn, user_id, accounts, base_currency, today),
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


@dataclass(frozen=True)
class _PeriodFacts:
    window: PeriodFact
    ring: int  # the category the budget step rings; 0 without one
    unbudgeted: int
    anchor_set: bool
    income_category: str
    salary: tuple[int, int]  # category and day of the first active income rule


def _period_facts(
    conn: sqlite3.Connection,
    user_id: int,
    today: date,
    window: PeriodWindow,
    *,
    live: dict[int, Category],
    defaults: Sequence[BudgetDefault],
    rules: Sequence[RecurringRule],
) -> _PeriodFacts:
    """The current period, the budget ring and the income category the periods name."""
    salary = _salary_facts(rules, live)
    ring, unbudgeted = _budget_target(
        conn, user_id, live=live, defaults=defaults, rules=rules, window=window
    )
    anchor_id = preferences_svc.get_income_anchor_category_id(conn, user_id)
    named = live.get(anchor_id or salary[0])
    return _PeriodFacts(
        _period_fact(window, today),
        ring,
        unbudgeted,
        anchor_id is not None,
        named.name if named else "",
        salary,
    )


def _accounts_worth(
    conn: sqlite3.Connection,
    user_id: int,
    accounts: Sequence[Account],
    base_currency: str,
    today: date,
) -> NetWorthFact | None:
    """The net worth in `base_currency` through the FX owner and the fortune owner (cached
    rates); `None` without a base currency, without accounts or when a currency has no rate."""
    if not base_currency or not accounts:
        return None
    fortune = fortune_svc.compute_fortune(
        conn,
        user_id,
        fx_svc.converter_for(conn, fx_svc.BaseCurrency(base_currency), today),
        skip_unconvertible=True,
        loaded=(accounts, balance_svc.derive_balances(conn, user_id, accounts)),
    )
    if fortune.unconverted_ccys:
        return None
    foreign = any(a.currency != base_currency for a in accounts)
    return NetWorthFact(fortune.net_base, base_currency, foreign)


def build(
    conn: sqlite3.Connection, user_id: int, today: date, *, base_currency: str = ""
) -> GuideFacts:
    """The caller's `GuideFacts`; another user's rows never count.

    `today` places the budget step's period. `base_currency` (the Accounts tour only) adds the
    net worth, two more queries.
    """
    categories = categories_svc.list_all(conn, user_id, include_deleted=True)
    live = {c.id: c for c in categories if c.deleted_at is None}
    rules = recurring_rules_svc.list_rules(conn, user_id, active_only=True)
    actual = _actual_count(conn, user_id, categories)
    defaults = budget_overrides_svc.list_defaults(conn, user_id)
    accounts = accounts_svc.list_all(conn, user_id)
    goals, goal_name, allocated, allocated_account, pairs, target, target_ccy = _goal_facts(
        conn, user_id, accounts
    )
    window = pay_periods_svc.current_period(conn, user_id, today)
    v2 = _v2_facts(
        conn,
        user_id,
        live=live,
        rules=rules,
        defaults=defaults,
        accounts=accounts,
        actual=actual,
        pairs=pairs,
        today=today,
        window=window,
        base_currency=base_currency,
    )
    period = _period_facts(conn, user_id, today, window, live=live, defaults=defaults, rules=rules)
    return replace(
        v2,
        income_anchor_set=period.anchor_set,
        period=period.window,
        income_category=period.income_category,
        unbudgeted_categories=period.unbudgeted,
        goals=goals,
        salary_category_id=period.salary[0],
        salary_day=period.salary[1],
        budget_category_id=period.ring,
        budget_category_name=live[period.ring].name if period.ring in live else "",
        goal_name=goal_name,
        goal_target_minor=target,
        goal_currency=target_ccy,
        allocated_minor=allocated,
        allocated_account=allocated_account,
    )
