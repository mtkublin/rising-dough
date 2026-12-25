"""Each step-card point lights its own page slot, and that slot exists on the page (#778).

The label number is 1..k in what shows; the slot is the page's `data-guide-pin` and never moves:
the transfer amount is 4 on the ledger, the goal name 2 and its set-aside amount 6 on the goals
tab, the formula toggle 3 and the row menu 4 on the rules page.
"""

from __future__ import annotations

import sqlite3
from datetime import timedelta

from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.goals import GoalKind, NewGoal
from budget_planner.domain.recurring import NewRecurringRule
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    goals as goals_repo,
    recurring as recurring_repo,
    transactions as transactions_repo,
)
from budget_planner.web import guide_copy as copy
from tests.contract.conftest import covers
from tests.contract.ledger.support import USER_ID

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, db, _migrated


def _slot_text(body: str, slot: int) -> list[str]:
    """The text of each element carrying `data-guide-pin=<slot>` outside dialogs."""
    soup = BeautifulSoup(body, "html.parser")
    return [
        " ".join(el.get_text().split())
        for el in soup.select(f'[data-guide-pin="{slot}"]')
        if el.find_parent("dialog") is None
    ]


def _slots(step: str, *, done: bool) -> dict[str, int]:
    text = copy.STEP_COPY[step]
    pins = text.done_pins if done else text.pins
    return {p.target: p.slot or p.number for p in pins}


@covers("GET /ledger")
def test_the_transfer_point_is_slot_4_on_the_transfer_amount(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    today = clock.today_local(_migrated)
    acc = accounts_repo.create(db, USER_ID, NewAccount(name="Main", currency="PLN"))
    move = categories_repo.create(
        db, USER_ID, NewCategory(name="Move", direction=Direction.TRANSIT)
    )
    for days, amount in ((3, 1111), (1, 2222)):  # the newest carries the point
        transactions_repo.create(
            db,
            USER_ID,
            NewTransaction(
                operation_date=today - timedelta(days=days),
                category_id=move.id,
                account_id=acc.id,
                amount=amount,
                description="transfer",
            ),
        )
    db.commit()
    assert _slots("transfer", done=True) == {"transfer": 4}
    found = _slot_text(client.get("/ledger").text, 4)
    assert len(found) == 1
    assert found[0] == "\u21c4 22.22 PLN"


@covers("GET /plan")
def test_the_goal_points_are_slots_2_and_6_on_the_goal_row(
    client: TestClient, db: sqlite3.Connection
) -> None:
    goals_repo.insert_goal(
        db,
        USER_ID,
        NewGoal(kind=GoalKind.ENVELOPE, name="Trip", target_amount=100000, currency="PLN"),
    )
    db.commit()
    assert _slots("goal", done=True) == {"goal": 2, "set-aside": 6}
    body = client.get("/plan?tab=goals").text
    assert len(_slot_text(body, 2)) == 1
    amount = _slot_text(body, 6)
    assert len(amount) == 1
    assert amount[0].startswith("0.00 / 1")


@covers("GET /plan/rules")
def test_the_rules_points_are_slots_3_and_4_on_the_rule_row(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    today = clock.today_local(_migrated)
    acc = accounts_repo.create(db, USER_ID, NewAccount(name="Main", currency="PLN"))
    exp = categories_repo.create(db, USER_ID, NewCategory(name="Own", direction=Direction.EXPENSE))
    recurring_repo.create_rule(
        db,
        USER_ID,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=today - timedelta(days=40),
            category_id=exp.id,
            account_id=acc.id,
            default_amount=50_000,
            default_description="rent",
        ),
    )
    db.commit()
    assert {k: v for k, v in _slots("rules", done=False).items() if k in ("formula", "menu")} == {
        "formula": 3,
        "menu": 4,
    }
    body = client.get("/plan/rules").text
    assert len(_slot_text(body, 3)) >= 1
    assert len(_slot_text(body, 4)) >= 1
