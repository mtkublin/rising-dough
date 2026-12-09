"""Template-context assembly for Plan > Rules (T-LU20, ADR-0138).

No business logic: services compute (``recurring_rules``, ``recurring_formula``, ``ledger_totals``),
this module only reads them and hands the rows to ``plan_rules_view``.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from budget_planner.config import Settings
from budget_planner.domain import category_colors
from budget_planner.domain.accounts import Account
from budget_planner.domain.categories import Category
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.recurring import RecurringOverride, RecurringRule
from budget_planner.services import (
    accounts as accounts_service,
    budget as budget_service,
    categories as categories_service,
    fx as fx_service,
    ledger_totals,
    recurring_formula as formula_svc,
    recurring_rules as rules_service,
    upcoming_range,
)
from budget_planner.web import ledger_upcoming_view as upcoming_view, plan_data, plan_rules_view
from budget_planner.web.params import query_choice, query_int


def parse_filters(query: Mapping[str, str]) -> plan_rules_view.PlanRulesFilters:
    """Rules-tab filters from the query; a malformed value is a 422 (``ParamError``)."""
    cadence = query_choice("cadence", query.get("cadence"), tuple(c.value for c in Cadence))
    direction = query_choice("direction", query.get("direction"), tuple(d.value for d in Direction))
    return plan_rules_view.PlanRulesFilters(
        cadence=Cadence(cadence) if cadence else None,
        category_id=query_int("category_id", query.get("category_id"), minimum=1),
        account_id=query_int("account_id", query.get("account_id"), minimum=1),
        direction=Direction(direction) if direction else None,
        search=(query.get("q") or "").strip(),
    )


def rules_count(conn: sqlite3.Connection, user_id: int) -> int:
    """Live rules, the count on the Rules tab."""
    return sum(1 for r in rules_service.list_rules(conn, user_id) if r.active)


def _ids_match(rule: RecurringRule, filters: plan_rules_view.PlanRulesFilters) -> bool:
    if filters.category_id is not None and rule.category_id != filters.category_id:
        return False
    return filters.account_id is None or filters.account_id in (
        rule.account_id,
        rule.dest_account_id,
    )


def _passes(
    rule: RecurringRule, category: Category | None, filters: plan_rules_view.PlanRulesFilters
) -> bool:
    if filters.cadence is not None and rule.cadence is not filters.cadence:
        return False
    if filters.direction is not None and (
        category is None or category.direction is not filters.direction
    ):
        return False
    needle = filters.search.lower()
    return _ids_match(rule, filters) and needle in rule.default_description.lower()


@dataclass(frozen=True, slots=True)
class _Lookups:
    """Categories and accounts by id (deleted ones included, rules may still point at them)."""

    categories: Mapping[int, Category]
    accounts: Mapping[int, Account]


def _upcoming_link(conn: sqlite3.Connection, user_id: int, rule: RecurringRule, today: date) -> str:
    """Ledger > Upcoming at the pay period that holds the rule's next date."""
    held = upcoming_range.holding(conn, user_id, today, rule.next_due)
    return upcoming_view.upcoming_url(
        {"from": held.start.isoformat(), "to": held.last_day.isoformat()}
    )


def _formula_amounts(
    conn: sqlite3.Connection,
    user_id: int,
    rule: RecurringRule,
    overrides: Sequence[RecurringOverride],
    formula_fx: formula_svc.FormulaFx,
) -> dict[date, int]:
    """The formula amount of each overridden month (empty for a fixed rule)."""
    if rule.amount_formula is None:
        return {}
    return {
        o.occurrence_date: formula_svc.live_rule_amount(
            conn, user_id, rule, o.occurrence_date, formula_fx
        )[0]
        for o in overrides
    }


def _row_and_totals(
    conn: sqlite3.Connection,
    user_id: int,
    rule: RecurringRule,
    *,
    look: _Lookups,
    formula_fx: formula_svc.FormulaFx,
    today: date,
    open_ids: Sequence[int],
) -> tuple[plan_rules_view.RuleRowView, dict[str, object]]:
    """The row of one rule and the mapping ``recurring_monthly_totals`` reads for it."""
    overrides = rules_service.list_overrides(conn, user_id, rule.id, include_consumed=True)
    amount, cycle = formula_svc.live_rule_amount(conn, user_id, rule, rule.next_due, formula_fx)
    on_due = next((o for o in overrides if o.occurrence_date == rule.next_due), None)
    if on_due is not None and on_due.amount_override is not None:
        amount = on_due.amount_override
    account = look.accounts.get(rule.account_id)
    category = look.categories.get(rule.category_id)
    dest = look.accounts.get(rule.dest_account_id) if rule.dest_account_id is not None else None
    formula_amounts = _formula_amounts(conn, user_id, rule, overrides, formula_fx)
    ctx = plan_rules_view.RuleContext(
        category=category,
        account=account,
        dest=dest,
        names=look.categories,
        amount_minor=amount,
        overrides=overrides,
        formula_amounts=formula_amounts,
        cycle=cycle,
        today=today,
        upcoming_url=_upcoming_link(conn, user_id, rule, today),
    )
    row = plan_rules_view.rule_row(
        rule, ctx, expanded=rule.id in open_ids, focus=rule.id in open_ids
    )
    totals_row: dict[str, object] = {
        "cadence": rule.cadence,
        "next_due": rule.next_due,
        "effective_amount_minor": amount,
        "category": category,
        "currency": account.currency if account else "",
    }
    return row, totals_row


def _ended(
    rules: Sequence[RecurringRule], look: _Lookups, filters: plan_rules_view.PlanRulesFilters
) -> tuple[plan_rules_view.EndedRuleView, ...]:
    stopped = sorted(
        (r for r in rules if not r.active), key=lambda r: (r.end_date or date.max, r.id)
    )
    return tuple(
        plan_rules_view.ended_rule(r, look.categories.get(r.category_id))
        for r in stopped
        if _passes(r, look.categories.get(r.category_id), filters)
    )


def _hue_ids(rules: Sequence[RecurringRule]) -> tuple[int, ...]:
    """Every category a rule row or an expanded formula source chip prints, once."""
    ids = {r.category_id for r in rules}
    ids.update(
        cid
        for r in rules
        if r.amount_formula is not None
        for t in r.amount_formula.terms
        for cid in t.source_category_ids
    )
    return tuple(sorted(ids))


def page_for(
    conn: sqlite3.Connection,
    user_id: int,
    settings: Settings,
    today: date,
    filters: plan_rules_view.PlanRulesFilters,
    *,
    open_ids: Sequence[int] = (),
) -> plan_rules_view.PlanRulesView:
    """Hero, grouped rows, ended rules and filter bar of Plan > Rules."""
    base_ccy = settings.base_currency
    look = _Lookups(
        {c.id: c for c in categories_service.list_all(conn, user_id, include_deleted=True)},
        {a.id: a for a in accounts_service.list_all(conn, user_id, include_deleted=True)},
    )
    fx = fx_service.converter_for(conn, settings, today)
    formula_fx = formula_svc.formula_fx(conn, user_id, fx)
    rules = rules_service.list_rules(conn, user_id)
    live = sorted((r for r in rules if r.active), key=plan_rules_view.sort_key)
    shown = [r for r in live if _passes(r, look.categories.get(r.category_id), filters)]
    built = [
        _row_and_totals(
            conn, user_id, r, look=look, formula_fx=formula_fx, today=today, open_ids=open_ids
        )
        for r in shown
    ]
    totals = ledger_totals.recurring_monthly_totals(
        [t for _, t in built], base_ccy, lambda amount, day, ccy: fx.to_base(amount, ccy, day)
    )
    picks = categories_service.list_all(conn, user_id)
    pick_accounts = accounts_service.list_all(conn, user_id)
    return plan_rules_view.PlanRulesView(
        hero=plan_rules_view.recurring_hero(totals, base_ccy),
        groups=plan_rules_view.group_rows(
            [(r.cadence, row) for r, (row, _) in zip(shown, built, strict=True)]
        ),
        ended=_ended(rules, look, filters),
        bar=plan_rules_view.filter_bar(filters, categories=picks, accounts=pick_accounts),
        tab_count=len(live),
        filtered=filters.active,
        no_rules=not rules,
        summary_text=plan_rules_view.summary_text(
            filters, categories=picks, accounts=pick_accounts
        ),
        color_rules=category_colors.color_rules(
            look.categories[cid].color for cid in _hue_ids(rules) if cid in look.categories
        ),
    )


def page_context(
    conn: sqlite3.Connection,
    user_id: int,
    settings: Settings,
    today: date,
    query: Mapping[str, str],
    *,
    open_ids: Sequence[int] = (),
) -> dict[str, object]:
    """Every template key of ``pages/plan/rules.html``: the shared Plan keys and the rules page."""
    filters = parse_filters(query)
    picked = budget_service.resolve_picker_month(conn, user_id, today)
    page = page_for(conn, user_id, settings, today, filters, open_ids=open_ids)
    return {
        **plan_data.base_context("rules", today, settings.base_currency, picked),
        "nav_current": "plan",
        "rules": page,
        "new_entry_url": "/add?when=repeats&dialog=1",  # Rules adds a repeating entry (T-LU23)
        "rules_count": page.tab_count,
    }
