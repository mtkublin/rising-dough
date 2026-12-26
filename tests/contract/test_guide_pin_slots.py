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


def _line_slots(body: str) -> list[tuple[str, str]]:
    """(label, `data-guide-slot`) of each point line in the card."""
    soup = BeautifulSoup(body, "html.parser")
    out: list[tuple[str, str]] = []
    for li in soup.select("#guide-card ol.rd-guide-pins li"):
        pin = li.select_one(".rd-guide-pin")
        assert pin is not None
        out.append((pin.get_text(strip=True), str(li.get("data-guide-slot"))))
    return out


@covers("GET /accounts")
def test_each_card_line_carries_the_slot_key_the_page_pin_uses(
    client: TestClient, db: sqlite3.Connection
) -> None:
    accounts_repo.create(db, USER_ID, NewAccount(name="Main", currency="PLN"))
    db.execute(
        "INSERT INTO guide_state (user_id, status, current_step, scope, version)"
        " VALUES (?, 'in_progress', 'accounts_tour', 'all', 1)"
        " ON CONFLICT (user_id) DO UPDATE SET status = 'in_progress',"
        " current_step = 'accounts_tour'",
        (USER_ID,),
    )
    db.commit()
    want = [str(p.slot or p.number) for p in copy.STEP_COPY["accounts_tour"].pins]
    seen = []
    for with_goal in (False, True):  # a goal adds points: the labels shift, the slots do not
        if with_goal:
            goals_repo.insert_goal(
                db,
                USER_ID,
                NewGoal(kind=GoalKind.ENVELOPE, name="Trip", target_amount=100000, currency="PLN"),
            )
            db.commit()
        got = [slot for _, slot in _line_slots(client.get("/accounts").text)]
        assert got, with_goal
        assert got == [w for w in want if w in got], (with_goal, got, want)
        seen.append(got)
    assert seen[0] == seen[1] == ["1", "4", "5", "6"]  # labels 1..4, slots keep their keys


def _start_step(db: sqlite3.Connection, step: str) -> None:
    db.execute(
        "INSERT INTO guide_state (user_id, status, current_step, scope, version)"
        " VALUES (?, 'in_progress', ?, 'all', 1)"
        " ON CONFLICT (user_id) DO UPDATE SET status = 'in_progress', current_step = ?",
        (USER_ID, step, step),
    )
    db.execute(  # the card shows its done points once the step row is done
        "INSERT INTO guide_steps (user_id, step, status, done_at) VALUES (?, ?, 'done', ?)",
        (USER_ID, step, clock.utc_now().isoformat()),
    )
    db.commit()


@covers("GET /ledger")
def test_the_ledger_transfer_line_carries_slot_4(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    today = clock.today_local(_migrated)
    acc = accounts_repo.create(db, USER_ID, NewAccount(name="Main", currency="PLN"))
    dest = accounts_repo.create(db, USER_ID, NewAccount(name="Savings", currency="PLN"))
    move = categories_repo.create(
        db, USER_ID, NewCategory(name="Move", direction=Direction.TRANSIT)
    )
    transactions_repo.create(
        db,
        USER_ID,
        NewTransaction(
            operation_date=today,
            category_id=move.id,
            account_id=acc.id,
            dest_account_id=dest.id,
            amount=2222,
            description="transfer",
        ),
    )
    _start_step(db, "transfer")
    body = client.get("/ledger").text
    lines = _line_slots(body)
    assert ("1", "4") in lines, lines


@covers("GET /plan")
def test_the_goal_lines_carry_slots_2_and_6(client: TestClient, db: sqlite3.Connection) -> None:
    goals_repo.insert_goal(
        db,
        USER_ID,
        NewGoal(kind=GoalKind.ENVELOPE, name="Trip", target_amount=100000, currency="PLN"),
    )
    _start_step(db, "goal")
    body = client.get("/plan?tab=goals").text
    lines = _line_slots(body)
    assert ("1", "2") in lines, lines


@covers("GET /today")
def test_a_done_step_card_off_its_own_page_carries_no_pins(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    acc = accounts_repo.create(db, USER_ID, NewAccount(name="Main", currency="PLN"))
    dest = accounts_repo.create(db, USER_ID, NewAccount(name="Savings", currency="PLN"))
    move = categories_repo.create(
        db, USER_ID, NewCategory(name="Move", direction=Direction.TRANSIT)
    )
    transactions_repo.create(
        db,
        USER_ID,
        NewTransaction(
            operation_date=clock.today_local(_migrated),
            category_id=move.id,
            account_id=acc.id,
            dest_account_id=dest.id,
            amount=2222,
            description="transfer",
        ),
    )
    _start_step(db, "transfer")
    assert _line_slots(client.get("/ledger").text) == [("1", "4")]  # on its page: rung
    today = BeautifulSoup(client.get("/today").text, "html.parser")
    assert today.select_one("#guide-card .rd-guide-card") is not None
    assert today.select("#guide-card [data-guide-slot]") == []


@covers("GET /today")
def test_the_done_planned_step_card_on_today_carries_no_pins(
    client: TestClient, db: sqlite3.Connection
) -> None:
    """Step 9 (planned, on the upcoming ledger view) shown on Today rings nothing."""
    _start_step(db, "planned")
    today = BeautifulSoup(client.get("/today").text, "html.parser")
    assert today.select_one("#guide-card .rd-guide-card") is not None
    assert today.select("#guide-card [data-guide-slot]") == []
