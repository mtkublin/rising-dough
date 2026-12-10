"""Formula evaluation core and per-period derivation (ADR-0047, ADR-0086; F3.11, F3.11b).

One evaluation path serves both the total (``compute_formula_amount``) and the
derivation a formula row shows ("19 % x 16,213.97 Salary - 19 % x 0.00 Bank
fees = 3,080.65"): ``evaluate_terms`` walks the linear-combination terms once and
the total is the signed sum of the term amounts, so the two can never differ.
The base of a term is every recurring occurrence of its source categories in the
month, overrides included (a skipped occurrence reads 0), chained formulas
recursing through the same path.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import sqlite3
from collections.abc import Iterable, Mapping

from budget_planner.domain.money import round_div
from budget_planner.domain.periods import month_bounds
from budget_planner.domain.recurring import AmountFormula, RecurringRule, TermSign
from budget_planner.domain.recurring_schedule import generate_occurrences
from budget_planner.repositories import categories as categories_repo, recurring as recurring_repo
from budget_planner.services.fx import FxConverter
from budget_planner.services.recurring_formula_terms import FormulaCycleError
from budget_planner.services.recurring_overrides import apply_overrides

_FULL_BPS = 10_000  # 100% in basis points.

FormulaMemo = Mapping[tuple[int, int, int], int]


@dataclasses.dataclass(frozen=True, slots=True)
class FormulaFx:
    """Cache-only FX context so formula source sums convert across currencies (T-Q215).

    A formula's value is in its own rule's account currency; each source rule's
    monthly value is converted from the source account's currency at the rate
    on the first day of the month. Required everywhere a formula amount is
    computed (T-Q286, ADR-0139 amendment 2026-11-22): there is no same-currency
    fallback, so one rule shows one number on every surface.
    """

    converter: FxConverter
    currency_by_account: Mapping[int, str]

    def currency_of(self, account_id: int) -> str:
        return self.currency_by_account.get(account_id, self.converter.base_currency)


@dataclasses.dataclass(frozen=True, slots=True)
class FormulaTermBreakdown:
    """One evaluated term: ``sign`` x ``coefficient_bps`` x ``source_sum_minor``.

    ``amount_minor`` is the term's magnitude (positive coefficient applied to the
    source sum); ``sign`` says whether it is added to or taken off the total.
    """

    sign: TermSign
    coefficient_bps: int
    source_category_ids: tuple[int, ...]
    source_category_names: tuple[str, ...]
    source_sum_minor: int
    amount_minor: int

    @property
    def contribution_minor(self) -> int:
        return self.amount_minor if self.sign == "+" else -self.amount_minor


@dataclasses.dataclass(frozen=True, slots=True)
class FormulaBreakdown:
    """The derivation of a formula amount for one month, in the target currency."""

    terms: tuple[FormulaTermBreakdown, ...]
    total_minor: int


def apply_coefficient(sum_minor: int, coefficient_bps: int) -> int:
    """Return ``round_half_even(sum_minor * coefficient_bps / 10 000)`` as int."""
    return round_div(sum_minor * coefficient_bps, _FULL_BPS)


def _into_target(value: int, account_id: int, fx: FormulaFx, target_ccy: str, on: dt.date) -> int:
    """``value`` (in the source account's currency) in ``target_ccy``."""
    return fx.converter.to_currency(value, fx.currency_of(account_id), target_ccy, on)


def _source_rule_month_value(
    conn: sqlite3.Connection,
    user_id: int,
    rule: RecurringRule,
    start: dt.date,
    end: dt.date,
    *,
    in_progress: frozenset[int],
    cache: FormulaMemo,
    fx: FormulaFx,
) -> tuple[int, FormulaMemo]:
    """Sum the effective amounts of ``rule``'s occurrences in ``[start, end]``.

    Per ADR-0086 every source rule (fixed or formula) contributes its
    *effective* per-occurrence amount: the computed formula value (or
    ``default_amount`` for fixed rules) replaced by any ``amount_override``;
    ``skipped`` occurrences contribute 0. Overrides come from
    ``list_overrides_all`` so soft-consumed (promoted) overrides stay visible
    (ADR-0046). A formula source whose schedule has no occurrence in the
    month contributes 0 without being evaluated (ADR-0047 month-scope gate).
    """
    occs = generate_occurrences(rule, start, end)
    if not occs:
        return 0, cache
    if rule.amount_formula is not None:
        terms, cache = evaluate_terms(
            conn,
            user_id,
            rule.amount_formula,
            start.year,
            start.month,
            exclude_rule_id=rule.id,
            in_progress=in_progress | {rule.id},
            cache=cache,
            fx=fx,
            target_ccy=fx.currency_of(rule.account_id),
        )
        per_occurrence = sum(t.contribution_minor for t in terms)
        occs = tuple(dataclasses.replace(occ, amount=per_occurrence) for occ in occs)
    overrides = recurring_repo.list_overrides_all(conn, user_id, rule.id)
    return sum(occ.amount for occ in apply_overrides(occs, overrides)), cache


def sum_category_in_month(
    conn: sqlite3.Connection,
    user_id: int,
    category_ids: Iterable[int],
    year: int,
    month: int,
    *,
    exclude_rule_id: int | None,
    in_progress: frozenset[int],
    cache: FormulaMemo,
    fx: FormulaFx,
    target_ccy: str,
) -> tuple[int, FormulaMemo]:
    """Sum monthly occurrence amounts across rules in ``category_ids``.

    Recurses into formula source rules (chaining per ADR-0047). ``in_progress``
    tracks the current ancestor chain for runtime cycle protection; ``cache``
    memoises child-rule results (an immutable mapping, threaded through and
    returned, never mutated) keyed by ``(rule_id, year, month)`` so diamond
    deps compute once.

    Fixed source rules go through :func:`services.recurring.expand` with
    ``list_overrides_all`` (ADR-0046 soft-consume contract; historical
    overrides stay visible).
    """
    start, end = month_bounds(year, month)
    cat_set = set(category_ids)
    total = 0
    for rule in recurring_repo.list_rules(conn, user_id, active_only=True):
        if rule.id == exclude_rule_id:
            continue
        if rule.category_id not in cat_set:
            continue
        if rule.id in in_progress:
            raise FormulaCycleError(
                f"formula cycle detected via rule {rule.id} (ancestors: {sorted(in_progress)})"
            )
        key = (rule.id, year, month)
        if key not in cache:
            value, cache = _source_rule_month_value(
                conn, user_id, rule, start, end, in_progress=in_progress, cache=cache, fx=fx
            )
            cache = {**cache, key: value}
        total += _into_target(cache[key], rule.account_id, fx, target_ccy, start)
    return total, cache


def evaluate_terms(
    conn: sqlite3.Connection,
    user_id: int,
    formula: AmountFormula,
    year: int,
    month: int,
    *,
    exclude_rule_id: int | None,
    in_progress: frozenset[int],
    cache: FormulaMemo,
    fx: FormulaFx,
    target_ccy: str,
) -> tuple[tuple[FormulaTermBreakdown, ...], FormulaMemo]:
    """Evaluate each linear-combination term of ``formula`` for ``(year, month)``.

    The shared evaluation path: the formula total is the signed sum of the terms.
    Category names are left empty here; :func:`formula_breakdown` fills them.
    """
    out: list[FormulaTermBreakdown] = []
    for term in formula.terms:
        term_sum, cache = sum_category_in_month(
            conn,
            user_id,
            term.source_category_ids,
            year,
            month,
            exclude_rule_id=exclude_rule_id,
            in_progress=in_progress,
            cache=cache,
            fx=fx,
            target_ccy=target_ccy,
        )
        out.append(
            FormulaTermBreakdown(
                sign=term.sign,
                coefficient_bps=term.coefficient_bps,
                source_category_ids=term.source_category_ids,
                source_category_names=(),
                source_sum_minor=term_sum,
                amount_minor=apply_coefficient(term_sum, term.coefficient_bps),
            )
        )
    return tuple(out), cache


def evaluate_rule_terms(
    conn: sqlite3.Connection,
    user_id: int,
    formula: AmountFormula,
    year: int,
    month: int,
    *,
    fx: FormulaFx,
    target_ccy: str,
    exclude_rule_id: int | None = None,
) -> tuple[FormulaTermBreakdown, ...]:
    """Terms of ``formula`` for the month, with the owning rule's cycle guard seeded."""
    in_progress: frozenset[int] = (
        frozenset({exclude_rule_id}) if exclude_rule_id is not None else frozenset()
    )
    terms, _ = evaluate_terms(
        conn,
        user_id,
        formula,
        year,
        month,
        exclude_rule_id=exclude_rule_id,
        in_progress=in_progress,
        cache={},
        fx=fx,
        target_ccy=target_ccy,
    )
    return terms


def formula_breakdown(
    conn: sqlite3.Connection,
    user_id: int,
    rule: RecurringRule,
    year: int,
    month: int,
    *,
    fx: FormulaFx,
) -> FormulaBreakdown | None:
    """The derivation of ``rule``'s formula amount for ``(year, month)``; ``None`` for a fixed rule.

    Amounts are in the rule's account currency. Raises :class:`FormulaCycleError`
    for a cyclic stored formula and ``FxUnavailableError`` for a missing rate,
    exactly like ``compute_formula_amount``.
    """
    if rule.amount_formula is None:
        return None
    terms = evaluate_rule_terms(
        conn,
        user_id,
        rule.amount_formula,
        year,
        month,
        fx=fx,
        target_ccy=fx.currency_of(rule.account_id),
        exclude_rule_id=rule.id,
    )
    names = {c.id: c.name for c in categories_repo.list_all(conn, user_id, include_deleted=True)}
    named = tuple(
        dataclasses.replace(
            t, source_category_names=tuple(names.get(i, "") for i in t.source_category_ids)
        )
        for t in terms
    )
    return FormulaBreakdown(terms=named, total_minor=sum(t.contribution_minor for t in named))


__all__ = [
    "FormulaBreakdown",
    "FormulaFx",
    "FormulaMemo",
    "FormulaTermBreakdown",
    "apply_coefficient",
    "evaluate_rule_terms",
    "evaluate_terms",
    "formula_breakdown",
    "sum_category_in_month",
]
