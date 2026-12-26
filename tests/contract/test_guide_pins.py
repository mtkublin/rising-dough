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
from budget_planner.domain.budgets import NewBudgetDefault, NewBudgetRecurringOverride
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.fx import NewFxRate
from budget_planner.domain.goals import GoalKind, NewGoal, NewGoalAllocation
from budget_planner.domain.planned import NewPlannedTransaction
from budget_planner.domain.recurring import NewRecurringRule
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    budgets as budgets_repo,
    categories as categories_repo,
    fx as fx_repo,
    goal_allocations as allocations_repo,
    goals as goals_repo,
    planned as planned_repo,
    recurring as recurring_repo,
    transactions as transactions_repo,
)
from budget_planner.services import guide_facts, preferences as preferences_svc
from budget_planner.web import (
    guide_copy as copy,
    guide_copy_overlay as overlay_copy,
    guide_copy_steps as steps_copy,
)
from budget_planner.web.guide_card import GuideStarter
from budget_planner.web.guide_view import PIN_NEEDS, card_view
from tests.contract.conftest import covers
from tests.contract.ledger.support import USER_ID
from tests.contract.web_helpers_t_ut04b import OTHER_USER_ID, seed_other_user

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


# --- a fresh user at every step of the catalogue (#786) --------------------------------------
# The seeded-user render above stays for the page tours. Here each step is rendered for a user
# who has only the data the EARLIER steps create (the card of a step waiting), or those plus the
# step's own (its done card), and the card's pins are held against the page: every pin the card
# lists lights a slot the page draws, in the card's order, and every dropped pin is absent.

STARTER = GuideStarter(show=True, name="Levi")


def _seed_step(db: sqlite3.Connection, key: str, today: date, uid: int = USER_ID) -> None:
    """The data one step makes a user create, and nothing else."""
    cats = {c.direction: c for c in categories_repo.list_all(db, uid)}
    accs = accounts_repo.list_all(db, uid)
    first_acc = accs[0].id if accs else 0
    expense = next(
        (
            c
            for c in categories_repo.list_all(db, uid)
            if c.direction == Direction.EXPENSE and not c.is_system
        ),
        None,
    )
    income = next(
        (
            c
            for c in categories_repo.list_all(db, uid)
            if c.direction == Direction.INCOME and not c.is_system
        ),
        None,
    )
    del cats
    if key == "account":
        accounts_repo.create(db, uid, NewAccount(name="Main", currency="PLN"))
        accounts_repo.create(db, uid, NewAccount(name="Savings", currency="PLN"))
    elif key == "categories":
        categories_repo.create(db, uid, NewCategory(name="Own", direction=Direction.EXPENSE))
        categories_repo.create(db, uid, NewCategory(name="Pay", direction=Direction.INCOME))
    elif key == "entry":
        assert expense is not None
        transactions_repo.create(
            db,
            uid,
            NewTransaction(
                operation_date=today,
                category_id=expense.id,
                account_id=first_acc,
                amount=777,
                description="gas",
            ),
        )
    elif key == "transfer":
        transit = next(
            c for c in categories_repo.list_all(db, uid) if c.direction == Direction.TRANSIT
        )
        transactions_repo.create(
            db,
            uid,
            NewTransaction(
                operation_date=today,
                category_id=transit.id,
                account_id=first_acc,
                amount=500,
                description="move",
            ),
        )
    elif key in ("pay", "bill"):
        way = income if key == "pay" else expense
        assert way is not None
        recurring_repo.create_rule(
            db,
            uid,
            NewRecurringRule(
                cadence=Cadence.MONTHLY,
                start_date=today - timedelta(days=40),
                category_id=way.id,
                account_id=first_acc,
                default_amount=50_000,
                default_description=key,
                day_of_month=10,
            ),
        )
    elif key == "anchor":
        assert income is not None
        preferences_svc.set_income_anchor_category_id(db, uid, income.id)
    elif key == "planned":
        assert expense is not None
        planned_repo.create(
            db,
            uid,
            NewPlannedTransaction(
                operation_date=today + timedelta(days=2),
                category_id=expense.id,
                account_id=first_acc,
                amount=555,
                description="coming",
            ),
        )
    elif key == "budget":
        assert expense is not None
        budgets_repo.set_default(db, uid, NewBudgetDefault(category_id=expense.id, amount=90000))
    elif key == "one_month":
        assert expense is not None
        budgets_repo.set_recurring(
            db,
            uid,
            NewBudgetRecurringOverride(category_id=expense.id, month=today.month, amount=70000),
        )
    elif key == "goal":
        goal = goals_repo.insert_goal(
            db,
            uid,
            NewGoal(kind=GoalKind.ENVELOPE, name="Trip", target_amount=100000, currency="PLN"),
        )
        transactions_repo.create(  # money in the account, so the goal can hold some of it
            db,
            uid,
            NewTransaction(
                operation_date=today,
                category_id=(income.id if income else 0),
                account_id=first_acc,
                amount=100_000,
                description="salary",
            ),
        )
        allocations_repo.insert(
            db,
            uid,
            NewGoalAllocation(goal_id=goal.id, account_id=first_acc, op_date=today, amount=5_000),
        )


def _fresh_cases() -> list[tuple[str, bool]]:
    return [(k, done) for k in guide.STEP_KEYS for done in (False, True)]


def _expected(pins: tuple[copy.PinCopy, ...], facts: guide.GuideFacts) -> list[copy.PinCopy]:
    return [p for p in pins if (not p.needs or PIN_NEEDS[p.needs](facts))]


@pytest.mark.parametrize(("key", "done"), _fresh_cases())
@covers("GET /today")
def test_fresh_user_step_pins_render_on_the_steps_page(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings, key: str, done: bool
) -> None:
    """Only the data earlier steps create: the card's pins keep their slot numbers and the page
    draws each one; the pins the facts drop are not on the card."""
    today = clock.today_local(_migrated)
    seed_other_user(_migrated)
    _seed_step(db, "account", today, OTHER_USER_ID)  # a second user's rows must not count
    _seed_step(db, "categories", today, OTHER_USER_ID)
    for earlier in guide.STEP_KEYS[: guide.STEP_KEYS.index(key) + (1 if done else 0)]:
        _seed_step(db, earlier, today)
    db.commit()
    facts = guide_facts.build(db, USER_ID, today)
    mine = list(accounts_repo.list_all(db, USER_ID))
    assert facts.accounts == len(mine)  # the other user's account is not counted
    step = next(s for s in guide.STEPS if s.key == key)
    state = guide.GuideState("in_progress", key, None, ((key, "done"),) if done else ())
    card = card_view(state, facts, step.route, STARTER, currency="PLN")
    assert card is not None, f"step {key!r}: no card"
    text = copy.STEP_COPY[key]
    listed = text.done_pins if done else text.pins
    kept = _expected(listed, facts)
    if card.variant in ("do", "tour", "done") and key != "anchor":
        first = kept[0].number if kept else 0
        assert [(p.number, p.slot) for p in card.pins] == [
            (first + i, p.slot or p.number) for i, p in enumerate(kept)
        ], f"step {key!r} ({'done' if done else 'open'}): card pins"
    dropped = {str(p.slot or p.number) for p in listed if p not in kept}
    on_card = {str(p.slot) for p in card.pins}
    assert not dropped & on_card, f"step {key!r}: dropped pin on the card"
    pages = [step.route, *steps_copy.EXTRA_PATHS.get(key, ())]
    found: set[str] = set()
    for page in pages:
        resp = client.get(page)
        assert resp.status_code == 200, f"step {key!r}: GET {page}"
        found |= _slots(resp.text)
    missing = [f"step {key!r} pin {s}" for s in sorted(on_card) if s not in found]
    assert missing == []


def test_the_row_menu_lines_carry_the_phone_wording() -> None:
    """#812, D12: Reconcile and Promote are in the row menu below 48rem; the line says so."""
    accounts = {p.target: p for p in copy.STEP_COPY["accounts_tour"].pins}["reconcile"]
    upcoming = {p.target: p for p in copy.PAGE_TOURS["/ledger?view=upcoming"].pins}["promote"]
    assert (accounts.phone_lead, accounts.phone_text) == (
        "Reconcile",
        "is in the account\u2019s \u22ee menu.",
    )
    assert (upcoming.phone_lead, upcoming.phone_text) == (
        "Promote",
        "is in the row\u2019s \u22ee menu.",
    )
