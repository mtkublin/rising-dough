"""Ledger > Upcoming formula row view-model (T-LU18, F3.12, ADR-0176).

Pure: a ``FormulaDerivation`` (from ``services.upcoming_formula``) in; the terms, the one-line
derivation and the override note the ``fragments/ledger/upcoming-formula.html`` template prints.
The figures come from the breakdown as they are (no arithmetic here or in the template).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final

from budget_planner.domain.categories import Category
from budget_planner.domain.enums import OverrideState
from budget_planner.domain.money import bps_to_percent, format_figure
from budget_planner.domain.periods import MONTH_ABBR
from budget_planner.services.recurring_formula_breakdown import FormulaTermBreakdown
from budget_planner.services.upcoming_formula import FormulaDerivation
from budget_planner.web.ledger_upcoming_view import noun_count
from budget_planner.web.ledger_view import SEP, category_hue
from budget_planner.web.paths import PLAN_RULES_PATH

_ARROW: Final = "\N{RIGHTWARDS ARROW}"


@dataclass(frozen=True, slots=True)
class FormulaTermView:
    """One term of the derivation: ``+ 19 % of [Salary] [Side Income]`` and its source total."""

    sign: str
    percent: str
    sources: tuple[tuple[str, str], ...]
    source_label: str
    source_total: str


@dataclass(frozen=True, slots=True)
class FormulaDetailView:
    """The expanded formula row: terms, the one-line derivation, the override note and link."""

    caption: str
    terms: tuple[FormulaTermView, ...]
    derivation: str
    currency: str
    problem: str
    override_note: str
    overridden: bool
    rules_text: str
    rules_url: str


_SIGNS: Final[Mapping[str, str]] = MappingProxyType({"+": "+", "-": "\N{MINUS SIGN}"})
_TIMES: Final = "\N{MULTIPLICATION SIGN}"


def _percent_text(bps: int) -> str:
    return f"{format(bps_to_percent(bps).normalize(), 'f')} %"


def _term_view(
    t: FormulaTermBreakdown, currency: str, cats: Mapping[int, Category]
) -> FormulaTermView:
    names = ", ".join(t.source_category_names)
    return FormulaTermView(
        sign=_SIGNS[t.sign],
        percent=_percent_text(t.coefficient_bps),
        sources=tuple(
            (name, category_hue(cats.get(cid)))
            for cid, name in zip(t.source_category_ids, t.source_category_names, strict=False)
        ),
        source_label=f"{names}{SEP}this month",
        source_total=format_figure(t.source_sum_minor, currency),
    )


def _derivation_text(terms: Sequence[FormulaTermBreakdown], total: int, currency: str) -> str:
    """``19 % x 16,213.97 Salary - 19 % x 0.00 Bank fees = 3,080.65``: the service's figures."""
    parts: list[str] = []
    for i, t in enumerate(terms):
        sign = _SIGNS[t.sign]
        lead = f"{sign} " if i or t.sign == "-" else ""
        names = ", ".join(t.source_category_names)
        figure = format_figure(t.source_sum_minor, currency)
        parts.append(f"{lead}{_percent_text(t.coefficient_bps)} {_TIMES} {figure} {names}")
    return f"{' '.join(parts)} = {format_figure(total, currency)}"


def _override_note(d: FormulaDerivation) -> tuple[str, bool]:
    month = MONTH_ABBR[d.month.month - 1]
    if d.month_override is OverrideState.OVERRIDDEN:
        return f"overridden for {month}", True
    if d.month_override is OverrideState.SKIPPED:
        return f"skipped for {month}", True
    return f"no override for {month}", False


def formula_detail(d: FormulaDerivation) -> FormulaDetailView:
    """The view of one rule's derivation; the figures come from the breakdown as they are."""
    month = MONTH_ABBR[d.month.month - 1]
    note, overridden = _override_note(d)
    b = d.breakdown
    count = noun_count(d.override_count, "override")
    return FormulaDetailView(
        caption=f"FORMULA{SEP}{month.upper()}",
        terms=tuple(_term_view(t, d.currency, d.categories) for t in b.terms) if b else (),
        derivation=_derivation_text(b.terms, b.total_minor, d.currency) if b else "",
        currency=d.currency,
        problem=d.problem,
        override_note=f"{note}{SEP}{count} on this rule" if d.override_count else note,
        overridden=overridden,
        rules_text=f"open in rules {_ARROW}",
        rules_url=f"{PLAN_RULES_PATH}?rule={d.rule.id}",
    )


__all__ = ["FormulaDetailView", "FormulaTermView", "formula_detail"]
