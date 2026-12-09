"""Ledger > Upcoming: the derivation of one formula occurrence (T-LU18, F3.12, ADR-0086).

Pure read. One call returns what the expanded formula row prints: the T-LU09 breakdown of the
rule's formula for the occurrence's month, whether that month carries an override on the rule,
and how many overrides the rule has. The evaluation is ``formula_breakdown``'s, so the figures
equal the ones the row amount and the override dialog read.
"""

from __future__ import annotations

import datetime as dt
import sqlite3
from collections.abc import Mapping
from dataclasses import dataclass

from budget_planner.domain.categories import Category
from budget_planner.domain.enums import OverrideState
from budget_planner.domain.recurring import RecurringRule
from budget_planner.repositories import categories as categories_repo, recurring as recurring_repo
from budget_planner.services.fx import FxUnavailableError
from budget_planner.services.recurring_formula_breakdown import (
    FormulaBreakdown,
    FormulaFx,
    formula_breakdown,
)
from budget_planner.services.recurring_formula_terms import FormulaCycleError


@dataclass(frozen=True, slots=True, kw_only=True)
class FormulaDerivation:
    """A rule's formula for one month; ``breakdown`` is ``None`` when it cannot be worked out."""

    rule: RecurringRule
    month: dt.date
    currency: str
    breakdown: FormulaBreakdown | None
    problem: str
    month_override: OverrideState | None
    override_count: int
    categories: Mapping[int, Category]


def formula_derivation(
    conn: sqlite3.Connection,
    user_id: int,
    rule_id: int,
    occurrence_date: dt.date,
    *,
    fx: FormulaFx,
) -> FormulaDerivation | None:
    """The derivation for the month of ``occurrence_date``; ``None`` for no such formula rule."""
    rule = recurring_repo.find_rule(conn, user_id, rule_id)
    if rule is None or rule.amount_formula is None:
        return None
    breakdown: FormulaBreakdown | None = None
    problem = ""
    try:
        breakdown = formula_breakdown(
            conn, user_id, rule, occurrence_date.year, occurrence_date.month, fx=fx
        )
    except FormulaCycleError:
        problem = "this formula refers back to itself"
    except FxUnavailableError:
        problem = "a currency rate is missing for this month"
    overrides = recurring_repo.list_overrides_all(conn, user_id, rule_id)
    in_month = [
        o.state
        for o in overrides
        if (o.occurrence_date.year, o.occurrence_date.month)
        == (occurrence_date.year, occurrence_date.month)
    ]
    return FormulaDerivation(
        rule=rule,
        month=occurrence_date,
        currency=fx.currency_of(rule.account_id),
        breakdown=breakdown,
        problem=problem,
        month_override=in_month[0] if in_month else None,
        override_count=len(overrides),
        categories={c.id: c for c in categories_repo.list_all(conn, user_id, include_deleted=True)},
    )


__all__ = ["FormulaDerivation", "formula_derivation"]
