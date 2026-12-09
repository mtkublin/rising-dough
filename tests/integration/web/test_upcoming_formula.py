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
from budget_planner.domain.enums import Cadence, Direction, OverrideState
from budget_planner.domain.recurring import (
    AmountFormula,
    FormulaTerm,
    NewRecurringOverride,
    NewRecurringRule,
)
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    recurring as recurring_repo,
)
from tests.auth_support import seed_login_user
from tests.ui_map import _html
from tests.ui_map.locator import by_id, by_testid, role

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


def _fragment(client: TestClient, rule_id: int, day: str) -> str:
    r = client.get(f"/ledger/upcoming/formula/{rule_id}?occurrence_date={day}")
    assert r.status_code == 200
    return r.text


def test_formula_row_carries_the_expand_hook(client: TestClient, ids: dict[str, int]) -> None:
    html = client.get("/ledger?view=upcoming").text
    row = by_id(f"upcoming-r-{ids['taxes_rule']}-2026-11-25")
    button = _html.resolve_one(html, role("button", "Show formula and overrides").inside(row))
    assert button["hx-get"] == (
        f"/ledger/upcoming/formula/{ids['taxes_rule']}?occurrence_date=2026-11-25"
    )
    assert button["aria-expanded"] == "false"
    slot = by_id(f"formula-upcoming-r-{ids['taxes_rule']}-2026-11-25")
    assert button["aria-controls"] == _html.resolve_one(html, slot)["id"]
    # the plain Salary row is not a formula: it has no expand button
    salary_rows = [
        tr
        for tr in _html.resolve(html, by_id("upcoming-r-", prefix=True))
        if "2026-11-23" in tr["id"]
    ]
    assert len(salary_rows) == 1
    assert salary_rows[0].find("button", attrs={"data-js": "expand"}) is None


def test_derivation_of_nov_is_the_canvas_example(client: TestClient, ids: dict[str, int]) -> None:
    html = _fragment(client, ids["taxes_rule"], "2026-11-25")
    assert _html.text_of(html, by_testid("formula-derivation")) == CANVAS_NOV
    assert _html.text_of(html, by_testid("formula-override")) == "no override for nov"
    assert _html.page_text(html).startswith("FORMULA · NOV")
    link = _html.resolve_one(html, role("link", "open in rules"))
    assert link["href"] == f"/plan/rules?rule={ids['taxes_rule']}"


def test_derivation_says_overridden_and_counts_the_rule_overrides(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    recurring_repo.upsert_override(
        db,
        USER_ID,
        NewRecurringOverride(
            rule_id=ids["taxes_rule"],
            occurrence_date=date(2026, 12, 25),
            state=OverrideState.OVERRIDDEN,
            amount_override=300000,
        ),
    )
    dec = _fragment(client, ids["taxes_rule"], "2026-12-25")
    note = _html.resolve_one(dec, by_testid("formula-override"))
    assert note.get_text(strip=True) == "overridden for dec · 1 override on this rule"
    assert note["data-overridden"] == "true"
    # the formula's own figure is shown, not the override
    assert _html.text_of(dec, by_testid("formula-derivation")).endswith("= 3,080.65")
    nov = _fragment(client, ids["taxes_rule"], "2026-11-25")
    assert _html.text_of(nov, by_testid("formula-override")) == (
        "no override for nov · 1 override on this rule"
    )


def test_unknown_foreign_and_fixed_rules_answer_404_and_a_missing_date_422(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    seed_login_user(db, user_id=2, email="two@example.test")
    acc = accounts_repo.create(db, 2, NewAccount(name="Theirs", currency="PLN")).id
    cat = categories_repo.create(db, 2, NewCategory(name="Cat", direction=Direction.EXPENSE)).id
    theirs = recurring_repo.create_rule(
        db,
        2,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=date(2026, 11, 25),
            category_id=cat,
            account_id=acc,
            default_amount=1,
            amount_formula=AmountFormula(
                terms=(FormulaTerm(sign="+", coefficient_bps=1000, source_category_ids=(cat,)),)
            ),
        ),
    )
    assert (
        client.get(f"/ledger/upcoming/formula/{theirs.id}?occurrence_date=2026-11-25").status_code
        == 404
    )
    assert (
        client.get("/ledger/upcoming/formula/99999?occurrence_date=2026-11-25").status_code == 404
    )
    assert client.get(f"/ledger/upcoming/formula/{ids['taxes_rule']}").status_code == 422
