"""T-LU09: the derivation of a formula amount for a period (F3.11, F3.11b)."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from datetime import date

import pytest

from budget_planner.domain.enums import Direction, OverrideState
from budget_planner.domain.recurring import (
    AmountFormula,
    FormulaTerm,
    NewRecurringOverride,
    RecurringRule,
)
from budget_planner.repositories import recurring as recurring_repo
from budget_planner.services.recurring_formula import compute_formula_amount
from budget_planner.services.recurring_formula_breakdown import (
    FormulaBreakdown,
    FormulaTermBreakdown,
    formula_breakdown,
)
from tests.formula_fx_support import formula_fx_of

pytestmark = pytest.mark.integration

USER_ID = 1
SALARY = 1_621_397  # 16,213.97
NOV = date(2026, 11, 1)


def _term(sign: str, bps: int, *cats: int) -> FormulaTerm:
    assert sign in ("+", "-")
    return FormulaTerm(sign=sign, coefficient_bps=bps, source_category_ids=cats)  # type: ignore[arg-type]  # test narrows str to TermSign


def _rule(conn: sqlite3.Connection, rule_id: int) -> RecurringRule:
    rule = recurring_repo.find_rule(conn, USER_ID, rule_id)
    assert rule is not None
    return rule


def _scaffold(
    conn: sqlite3.Connection,
    make_account: Callable[..., int],
    make_category: Callable[..., int],
    make_rule: Callable[..., int],
) -> tuple[int, int, int, int, int]:
    """Salary rule, an empty Bank fees category and a Taxes rule: 19 % Salary - 19 % Bank fees."""
    acct = make_account(name="Main")
    salary = make_category(name="Salary", direction=Direction.INCOME)
    fees = make_category(name="Bank fees")
    taxes = make_category(name="Taxes")
    salary_rule = make_rule(account_id=acct, category_id=salary, amount=SALARY, start_date=NOV)
    taxes_rule = make_rule(
        account_id=acct,
        category_id=taxes,
        amount=1,
        start_date=NOV,
        amount_formula=AmountFormula(terms=(_term("+", 1900, salary), _term("-", 1900, fees))),
    )
    return acct, salary, fees, salary_rule, taxes_rule


def test_canvas_example_taxes_for_november(
    conn: sqlite3.Connection,
    make_account: Callable[..., int],
    make_category: Callable[..., int],
    make_rule: Callable[..., int],
) -> None:
    _, salary, fees, _, taxes_rule = _scaffold(conn, make_account, make_category, make_rule)

    got = formula_breakdown(
        conn, USER_ID, _rule(conn, taxes_rule), 2026, 11, fx=formula_fx_of(conn, USER_ID)
    )

    assert got == FormulaBreakdown(
        terms=(
            FormulaTermBreakdown("+", 1900, (salary,), ("Salary",), SALARY, 308_065),
            FormulaTermBreakdown("-", 1900, (fees,), ("Bank fees",), 0, 0),
        ),
        total_minor=308_065,
    )


def test_overridden_source_month_feeds_the_term(
    conn: sqlite3.Connection,
    make_account: Callable[..., int],
    make_category: Callable[..., int],
    make_rule: Callable[..., int],
) -> None:
    _, _, _, salary_rule, taxes_rule = _scaffold(conn, make_account, make_category, make_rule)
    recurring_repo.upsert_override(
        conn,
        USER_ID,
        NewRecurringOverride(
            rule_id=salary_rule,
            occurrence_date=NOV,
            state=OverrideState.OVERRIDDEN,
            amount_override=2_000_000,
        ),
    )

    got = formula_breakdown(
        conn, USER_ID, _rule(conn, taxes_rule), 2026, 11, fx=formula_fx_of(conn, USER_ID)
    )

    assert got is not None
    assert got.terms[0].source_sum_minor == 2_000_000
    assert got.terms[0].amount_minor == 380_000
    assert got.total_minor == 380_000
    december = formula_breakdown(
        conn, USER_ID, _rule(conn, taxes_rule), 2026, 12, fx=formula_fx_of(conn, USER_ID)
    )
    assert december is not None
    assert december.terms[0].source_sum_minor == SALARY
    assert december.total_minor == 308_065


def test_fixed_rule_has_no_breakdown(
    conn: sqlite3.Connection,
    make_account: Callable[..., int],
    make_category: Callable[..., int],
    make_rule: Callable[..., int],
) -> None:
    _, _, _, salary_rule, _ = _scaffold(conn, make_account, make_category, make_rule)

    assert (
        formula_breakdown(
            conn, USER_ID, _rule(conn, salary_rule), 2026, 11, fx=formula_fx_of(conn, USER_ID)
        )
        is None
    )


def test_total_equals_compute_formula_amount_over_months_and_chain(
    conn: sqlite3.Connection,
    make_account: Callable[..., int],
    make_category: Callable[..., int],
    make_rule: Callable[..., int],
) -> None:
    acct, _, _, _, taxes_rule = _scaffold(conn, make_account, make_category, make_rule)
    taxes = _rule(conn, taxes_rule)
    net = make_category(name="Net buffer")
    # Chained: 50 % of Taxes (itself a formula) in the "Net buffer" category.
    chained = make_rule(
        account_id=acct,
        category_id=net,
        amount=1,
        start_date=NOV,
        amount_formula=AmountFormula(terms=(_term("+", 5000, taxes.category_id),)),
    )
    recurring_repo.upsert_override(
        conn,
        USER_ID,
        NewRecurringOverride(
            rule_id=taxes_rule,
            occurrence_date=date(2027, 1, 1),
            state=OverrideState.OVERRIDDEN,
            amount_override=99_999,
        ),
    )
    fx = formula_fx_of(conn, USER_ID)

    expected_chain = {(2026, 11): 154_032}
    for rule_id in (taxes_rule, chained):
        rule = _rule(conn, rule_id)
        assert rule.amount_formula is not None
        for year, month in ((2026, 11), (2026, 12), (2027, 1), (2027, 2)):
            got = formula_breakdown(conn, USER_ID, rule, year, month, fx=fx)
            assert got is not None
            assert got.total_minor == compute_formula_amount(
                conn,
                USER_ID,
                rule.amount_formula,
                year,
                month,
                fx=fx,
                target_ccy=fx.currency_of(rule.account_id),
                exclude_rule_id=rule.id,
            )
    chain_nov = formula_breakdown(conn, USER_ID, _rule(conn, chained), 2026, 11, fx=fx)
    assert chain_nov is not None
    assert chain_nov.terms[0].source_sum_minor == 308_065
    assert chain_nov.total_minor == expected_chain[(2026, 11)]
    chain_jan = formula_breakdown(conn, USER_ID, _rule(conn, chained), 2027, 1, fx=fx)
    assert chain_jan is not None
    assert chain_jan.terms[0].source_sum_minor == 99_999
    assert chain_jan.total_minor == 50_000
