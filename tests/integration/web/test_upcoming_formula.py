"""T-LU18 (F3.12, ADR-0086): a formula row expands to the derivation of its period.

The frozen suite clock is sat 21 nov 2026. Salary is 16,213.97 a month from 23 nov; Taxes is
``19 % x Salary - 19 % x Bank fees`` from 25 nov, so for nov the canvas example holds: 3,080.65.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import date

import pytest
from fastapi.testclient import TestClient

from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.recurring import (
    AmountFormula,
    FormulaTerm,
    NewRecurringRule,
)
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    recurring as recurring_repo,
)
from tests.ui_map import _html
from tests.ui_map.locator import by_id

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("pinned_default_clock")]

USER_ID = 1
SALARY = 1_621_397  # 16,213.97
CANVAS_NOV = (
    "19 % \N{MULTIPLICATION SIGN} 16,213.97 Salary \N{MINUS SIGN} "
    "19 % \N{MULTIPLICATION SIGN} 0.00 Bank fees = 3,080.65"
)


@pytest.fixture
def db(_migrated: Settings) -> Iterator[sqlite3.Connection]:
    conn = get_connection(_migrated)
    try:
        yield conn
    finally:
        conn.close()


@pytest.fixture
def ids(db: sqlite3.Connection) -> dict[str, int]:
    main = accounts_repo.create(db, USER_ID, NewAccount(name="Main", currency="PLN")).id
    salary = categories_repo.create(
        db, USER_ID, NewCategory(name="Salary", direction=Direction.INCOME)
    ).id
    fees = categories_repo.create(
        db, USER_ID, NewCategory(name="Bank fees", direction=Direction.EXPENSE)
    ).id
    taxes = categories_repo.create(
        db, USER_ID, NewCategory(name="Taxes", direction=Direction.EXPENSE)
    ).id
    recurring_repo.create_rule(
        db,
        USER_ID,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=date(2026, 11, 23),
            category_id=salary,
            account_id=main,
            default_amount=SALARY,
            default_description="Salary",
        ),
    )
    rule = recurring_repo.create_rule(
        db,
        USER_ID,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=date(2026, 11, 25),
            category_id=taxes,
            account_id=main,
            default_amount=1,
            default_description="Taxes",
            amount_formula=AmountFormula(
                terms=(
                    FormulaTerm(sign="+", coefficient_bps=1900, source_category_ids=(salary,)),
                    FormulaTerm(sign="-", coefficient_bps=1900, source_category_ids=(fees,)),
                )
            ),
        ),
    )
    return {"main": main, "taxes_rule": rule.id}


def test_formula_row_has_the_tag_and_no_expand_button(
    client: TestClient, ids: dict[str, int]
) -> None:
    html = client.get("/ledger?view=upcoming").text
    row = _html.resolve_one(html, by_id(f"upcoming-r-{ids['taxes_rule']}-2026-11-25"))
    assert "\N{LATIN SMALL LETTER F WITH HOOK} formula" in row.get_text(" ", strip=True)
    assert row.find("button", attrs={"data-js": "expand"}) is None
    # the hidden detail row of the removed disclosure is gone too
    assert _html.resolve(html, by_id(f"formula-upcoming-r-{ids['taxes_rule']}-2026-11-25")) == []


def test_the_formula_derivation_route_is_gone(client: TestClient, ids: dict[str, int]) -> None:
    url = f"/ledger/upcoming/formula/{ids['taxes_rule']}?occurrence_date=2026-11-25"
    assert client.get(url).status_code == 404
