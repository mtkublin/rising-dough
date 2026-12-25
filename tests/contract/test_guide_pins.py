"""Guard G40: every catalogue tour's pins exist in the rendered page (ADR-0192 section 9, rule 2).

For each tour in `guide_copy.PAGE_TOURS` and `guide_copy_overlay.OVERLAY_TOURS` the page
(or dialog) is rendered for a seeded user, as admin and as member, and every pin's
`data-guide-pin` slot is looked up in the HTML. A moved or removed slot fails naming the tour id and
the pin number.
"""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from decimal import Decimal

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.domain import guide
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.budgets import NewBudgetDefault
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.fx import NewFxRate
from budget_planner.domain.goals import GoalKind, NewGoal
from budget_planner.domain.planned import NewPlannedTransaction
from budget_planner.domain.recurring import NewRecurringRule
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    budgets as budgets_repo,
    categories as categories_repo,
    fx as fx_repo,
    goals as goals_repo,
    planned as planned_repo,
    recurring as recurring_repo,
    transactions as transactions_repo,
)
from budget_planner.web import guide_copy as copy, guide_copy_overlay as overlay_copy
from tests.contract.conftest import covers
from tests.contract.ledger.support import USER_ID
from tests.contract.web_helpers_t_ut04b import seed_other_user

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, admin_client, db, _migrated

pytestmark = pytest.mark.usefixtures("pinned_default_clock")

# Slots that exist only with the data they describe. Each is named with its reason, so a pin that
# vanishes for any other reason still fails.
DATA_DEPENDENT: dict[str, dict[str, str]] = {
    "/settings?tab=fx": {"3": "the empty note draws only while no FX rate is cached"},
    "/accounts": {"3": "over shows only when goals hold more than the account has"},
    "/ledger?view=upcoming": {"5": "the tags slot needs a formula or an override row"},
    "/plan?tab=year": {"2": "the month cell editor needs a budgeted category row"},
    "/settings/feedback": {
        "2": "a report row needs a reporter marker and a feedback sink",
        "3": "the status of a report row, as the report slot",
    },
}


def _slots(body: str, *, dialog: str | None = None) -> set[str]:
    """The `data-guide-pin` values on the page, or inside the dialog with this id."""
    soup = BeautifulSoup(body, "html.parser")
    scope = soup.select_one(f"#{dialog}") if dialog else soup
    assert scope is not None, f"dialog #{dialog} missing from the response"
    return {
        str(el["data-guide-pin"])
        for el in scope.select("[data-guide-pin]")
        if dialog or el.find_parent("dialog") is None  # an overlay's slots are its own tour's
    }


def _pin_numbers(tour: copy.PageTourCopy) -> list[str]:
    if tour.pins:
        pins = tour.pins
    else:
        text = copy.STEP_COPY[tour.step]
        pins = (*text.pins, *text.done_pins)
    return [str(p.slot or p.number) for p in pins]


def _missing(
    tour_id: str, wanted: list[str], found: set[str], skip: dict[str, dict[str, str]]
) -> list[str]:
    """One line per absent pin, `tour <id> pin <n>`, so the failure names both."""
    return [
        f"tour {tour_id!r} pin {n}"
        for n in wanted
        if n not in found and n not in skip.get(tour_id, {})
    ]


@pytest.fixture
def seeded(db: sqlite3.Connection, _migrated: Settings) -> dict[str, int]:
    """One account, an expense and an income category, an entry, an overdue and a coming plan."""
    today = clock.today_local(_migrated)
    acc = accounts_repo.create(db, USER_ID, NewAccount(name="Main", currency="PLN"))
    exp = categories_repo.create(db, USER_ID, NewCategory(name="Own", direction=Direction.EXPENSE))
    inc = categories_repo.create(db, USER_ID, NewCategory(name="Pay", direction=Direction.INCOME))
    for text in ("gas", "bin"):
        made = transactions_repo.create(
            db,
            USER_ID,
            NewTransaction(
                operation_date=today,
                category_id=exp.id,
                account_id=acc.id,
                amount=777,
                description=text,
            ),
        )
    transactions_repo.soft_delete(db, USER_ID, made.id)  # a deleted entry for the deleted tour
    transactions_repo.create(  # money in the account, so a goal can hold some of it
        db,
        USER_ID,
        NewTransaction(
            operation_date=today,
            category_id=inc.id,
            account_id=acc.id,
            amount=100_000,
            description="salary",
        ),
    )
    plan_ids = [
        planned_repo.create(
            db,
            USER_ID,
            NewPlannedTransaction(
                operation_date=today + timedelta(days=days),
                category_id=exp.id,
                account_id=acc.id,
                amount=555,
                description=text,
            ),
        ).id
        for days, text in ((-2, "overdue"), (2, "coming"))
    ]
    categories_repo.create(db, USER_ID, NewCategory(name="Free", direction=Direction.EXPENSE))
    budgets_repo.set_default(db, USER_ID, NewBudgetDefault(category_id=exp.id, amount=90000))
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
    goal = goals_repo.insert_goal(
        db,
        USER_ID,
        NewGoal(kind=GoalKind.ENVELOPE, name="Trip", target_amount=100000, currency="PLN"),
    )
    archived = goals_repo.insert_goal(
        db,
        USER_ID,
        NewGoal(kind=GoalKind.ENVELOPE, name="Old", target_amount=100000, currency="PLN"),
    )
    db.execute("UPDATE goals SET archived_at = '2026-01-01 00:00:00' WHERE id = ?", (archived.id,))
    fx_repo.upsert_rate(  # a cached rate draws the FX tour's table (pins 1 and 2)
        db, NewFxRate(date=date(2026, 1, 5), from_ccy="EUR", to_ccy="PLN", rate=Decimal("4.25"))
    )
    seed_other_user(_migrated)  # a second user: the users tour's menu slot sits on their row
    db.commit()
    return {"acc": acc.id, "exp": exp.id, "inc": inc.id, "plan": plan_ids[1], "goal": goal.id}


def _url(tour_id: str, seeded: dict[str, int]) -> str:
    return tour_id.replace("{goal_id}", str(seeded["goal"]))


@pytest.mark.parametrize("role", ["member", "admin"])
@pytest.mark.parametrize("tour_id", sorted(copy.PAGE_TOURS))
@covers("GET /today")
def test_every_page_tour_pin_exists_on_its_page(
    request: pytest.FixtureRequest, seeded: dict[str, int], tour_id: str, role: str
) -> None:
    tour = copy.PAGE_TOURS[tour_id]
    client: TestClient = request.getfixturevalue("admin_client" if role == "admin" else "client")
    if tour_id == "/accounts":  # a goal holds money in the account: allocated and free show (pin 2)
        allocated = client.post(
            f"/goals/{seeded['goal']}/allocate",
            data={"account_id": str(seeded["acc"]), "amount": "5.00", "op_date": "2026-11-21"},
        )
        assert allocated.is_success, " ".join(allocated.text.split())[-900:]
    resp = client.get(_url(tour_id, seeded))
    if tour.admin_only and role == "member":
        assert resp.status_code in (403, 404), f"tour {tour_id!r}: a member must not get the page"
        return
    assert resp.status_code == 200, f"tour {tour_id!r}: GET {_url(tour_id, seeded)}"
    assert _missing(tour_id, _pin_numbers(tour), _slots(resp.text), DATA_DEPENDENT) == []


@covers("GET /settings")
def test_fx_tour_pins_follow_the_cached_rate(client: TestClient, seeded: dict[str, int]) -> None:
    """With one cached rate pins 1 and 2 draw and the empty note (pin 3 slot) does not."""
    found = _slots(client.get("/settings?tab=fx").text)
    assert {"1", "2"} <= found
    assert "3" not in found
    assert "4.25" in client.get("/settings?tab=fx").text


@pytest.mark.parametrize("overlay", [t.tour_id for t in guide.GUIDE_OVERLAYS])
@covers("GET /starter")
def test_every_overlay_tour_pin_exists_in_its_dialog(
    client: TestClient, seeded: dict[str, int], _migrated: Settings, overlay: str
) -> None:
    today = clock.today_local(_migrated)
    routes: dict[str, tuple[str, dict[str, str | int], str]] = {
        "starter-drawer": ("/starter", {}, "starter-drawer"),
        "paid-by": (
            "/ledger/upcoming/paid-by",
            {
                "planned_id": seeded["plan"],
                "occurrence_date": (today + timedelta(days=2)).isoformat(),
                "q": "nothing-matches-this",
            },
            "paid-by-dialog",
        ),
        "new-entry": ("/add", {"when": "happened", "dialog": "1"}, "new-entry-dialog"),
        "feedback": ("/today", {}, "feedback"),
    }
    path, params, dialog = routes[overlay]
    resp = client.get(path, params=params, headers={"HX-Request": "true"})
    assert resp.status_code == 200, f"overlay {overlay!r}: GET {path}"
    wanted = [str(p.number) for p in overlay_copy.OVERLAY_TOURS[overlay].pins]
    assert _missing(overlay, wanted, _slots(resp.text, dialog=dialog), DATA_DEPENDENT) == []


def test_the_missing_pin_line_names_the_tour_and_the_number() -> None:
    assert _missing("/today", ["1", "2", "3"], {"1", "3"}, {}) == ["tour '/today' pin 2"]
    assert _missing("/today", ["1", "2"], {"1"}, {"/today": {"2": "data"}}) == []
