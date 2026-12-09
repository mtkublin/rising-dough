"""T-MT46 (F3.2, F3.8, F3.12): a day-of-month edit keeps the promoted month in Upcoming.

The pinned suite clock is sat 21 nov 2026. A monthly rule on the 5th has its November
occurrence promoted, then the day is edited to 12: November stays the promoted row (no
pending duplicate), December shows the 12th. A second user's rule never appears.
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
from budget_planner.domain.recurring import NewRecurringRule, PatchRecurringRule
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    recurring as recurring_repo,
)
from budget_planner.repositories._unaudited import set_next_due
from budget_planner.services import recurring as recurring_service
from tests.auth_support import seed_login_user
from tests.formula_fx_support import formula_fx_of
from tests.ui_map import _html, ledger

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("pinned_default_clock")]

USER_ID = 1
OTHER_USER_ID = 2
PAGE = "/ledger?view=upcoming&from=2026-11-01&to=2027-01-31"


@pytest.fixture
def db(_migrated: Settings) -> Iterator[sqlite3.Connection]:
    conn = get_connection(_migrated)
    try:
        yield conn
    finally:
        conn.close()


def _rule(db: sqlite3.Connection, user_id: int, description: str) -> int:
    acct = accounts_repo.create(db, user_id, NewAccount(name="Main", currency="PLN")).id
    cat = categories_repo.create(
        db, user_id, NewCategory(name="Rent", direction=Direction.EXPENSE)
    ).id
    rule = recurring_repo.create_rule(
        db,
        user_id,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=date(2026, 10, 5),
            category_id=cat,
            account_id=acct,
            default_amount=70000,
            default_description=description,
            day_of_month=5,
        ),
    )
    set_next_due(db, user_id, rule.id, next_due=date(2026, 11, 5), last_promoted_date=None)
    return rule.id


def _rows(client: TestClient, rule: int, *days: str) -> dict[str, str | None]:
    """``data-state`` of each wanted row, ``None`` when the row is absent."""
    html = client.get(PAGE).text
    out: dict[str, str | None] = {}
    for day in days:
        found = _html.resolve(html, ledger.upcoming_row(f"r-{rule}-{day}"))
        out[day] = str(found[0]["data-state"]) if found else None
    return out


def test_day_edit_keeps_promoted_month_and_moves_the_rest(
    client: TestClient, db: sqlite3.Connection
) -> None:
    seed_login_user(db, user_id=OTHER_USER_ID, email="two@example.test")
    mine = _rule(db, USER_ID, "Flat")
    theirs = _rule(db, OTHER_USER_ID, "Other flat")
    recurring_service.promote_recurring(
        db,
        USER_ID,
        mine,
        recurring_service.PromotionEdits(),
        fx=formula_fx_of(db, USER_ID),
        expected_due=date(2026, 11, 5),
    )

    recurring_service.update_rule(db, USER_ID, mine, PatchRecurringRule(day_of_month=12))

    assert _rows(client, mine, "2026-11-05", "2026-11-12", "2026-12-05", "2026-12-12") == {
        "2026-11-05": None,
        "2026-11-12": "promoted",
        "2026-12-05": None,
        "2026-12-12": "to_come",
    }
    assert _rows(client, theirs, "2026-11-12", "2026-12-12") == {
        "2026-11-12": None,
        "2026-12-12": None,
    }
