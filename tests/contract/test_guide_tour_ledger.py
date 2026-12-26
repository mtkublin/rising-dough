"""Contract tests for the Ledger page tours: planned and recently deleted (#350, ADR-0192)."""

from __future__ import annotations

import sqlite3
from datetime import timedelta

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.planned import NewPlannedTransaction
from budget_planner.domain.recurring import AmountFormula, FormulaTerm, NewRecurringRule
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    planned as planned_repo,
    recurring as recurring_repo,
)
from tests.contract.conftest import covers
from tests.contract.ledger.support import USER_ID
from tests.ui_map import _html
from tests.ui_map.locator import by_id, role

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, db, _migrated

pytestmark = pytest.mark.usefixtures("pinned_default_clock")

UPCOMING = "/ledger?view=upcoming"
DELETED = "/ledger/recently-deleted"
CARD = by_id("guide-card")
TOUR_ROW = role("menuitem", "tour this page").inside(by_id("help-sheet"))
_TABLES = ("guide_state", "guide_steps", "audit_log")

UPCOMING_LINES = [
    "1 The period. Step through periods, or open the picker to pick a range or show all.",
    "2 Overdue. Stays on top until you promote it, link it with paid by existing, skip it "
    "(a rule's date) or delete it (a planned item).",
    "3 Promote. Turns a row into a happened entry. The due date and amount are filled in; "
    "change them if needed. Promote is in the row\u2019s \u22ee menu.",
    "4 The \u22ee menu. Paid by existing links an entry you already logged. Override this month "
    "changes the amount; skip this month drops it.",
    "5 Tags. ƒ: the amount comes from a formula. ↻: this date has an override.",
    "6 Type. Filter to planned items, rules, or overridden dates. Type is under filters.",
]
DELETED_LINES = [
    "1 90 days. After that, it leaves this list and can't be restored.",
    "2 Deleted. When you deleted each one.",
    "3 Restore. Puts it back where it was.",
]


def _snapshot(db: sqlite3.Connection) -> tuple[list[tuple[object, ...]], ...]:
    return tuple(
        [tuple(r) for r in db.execute(f"SELECT * FROM {t} ORDER BY 1, 2").fetchall()]  # noqa: S608  # fixed table names
        for t in _TABLES
    )


def _pins(body: str) -> dict[str, str]:
    """Slot number -> the element's tag name, for every `data-guide-pin` on the page."""
    soup = BeautifulSoup(body, "html.parser")
    return {
        str(el["data-guide-pin"]): el.name
        for el in soup.select("[data-guide-pin]")
        if el.find_parent("dialog") is None  # the overlays' slots are the overlay tours' (#599)
    }


def _lines(body: str) -> list[str]:
    soup = BeautifulSoup(body, "html.parser")
    return [" ".join(li.get_text(" ").split()) for li in soup.select("#guide-card ol li")]


@pytest.fixture
def seeded(db: sqlite3.Connection) -> dict[str, int]:
    """The signed-in user's account and expense category."""
    acc = accounts_repo.create(db, USER_ID, NewAccount(name="Main", currency="PLN"))
    cat = categories_repo.create(db, USER_ID, NewCategory(name="Own", direction=Direction.EXPENSE))
    return {"acc": acc.id, "exp": cat.id}


def _plan(settings: Settings, seeded: dict[str, int], *, user: int, text: str, days: int) -> int:
    conn = get_connection(settings)
    try:
        return planned_repo.create(
            conn,
            user,
            NewPlannedTransaction(
                operation_date=clock.today_local(settings) + timedelta(days=days),
                category_id=seeded["exp"],
                account_id=seeded["acc"],
                amount=777,
                description=text,
            ),
        ).id
    finally:
        conn.close()


@pytest.mark.parametrize(
    ("page", "step", "title", "lines"),
    [
        (UPCOMING, "ledger_upcoming", "What's still to come", UPCOMING_LINES),
        (DELETED, "ledger_deleted", "Deleted, not gone", DELETED_LINES),
    ],
)
@covers("GET /guide/tour")
def test_tour_card_has_the_exact_lines_and_writes_nothing(
    client: TestClient,
    db: sqlite3.Connection,
    *,
    page: str,
    step: str,
    title: str,
    lines: list[str],
) -> None:
    before = _snapshot(db)
    resp = client.get("/guide/tour", params={"page": page}, headers={"HX-Request": "true"})
    assert resp.status_code == 200
    assert _html.exists(resp.text, CARD)
    assert f'data-guide-step="{step}"' in resp.text
    assert title in _html.all_text(resp.text, CARD)
    assert _lines(resp.text) == lines
    assert _snapshot(db) == before


@covers("GET /ledger")
def test_upcoming_page_has_the_tour_row_and_its_slots(
    client: TestClient, seeded: dict[str, int], _migrated: Settings
) -> None:
    _plan(_migrated, seeded, user=USER_ID, text="overdue one", days=-2)
    body = client.get(UPCOMING).text
    assert _html.exists(body, TOUR_ROW)
    # no formula or override row: the tag slot (5) is absent, every other slot is on one element
    assert _pins(body) == {"1": "div", "2": "tr", "3": "span", "4": "button", "6": "button"}


@covers("GET /ledger")
def test_a_formula_row_carries_slot_5_once(
    client: TestClient, db: sqlite3.Connection, seeded: dict[str, int], _migrated: Settings
) -> None:
    salary = categories_repo.create(
        db, USER_ID, NewCategory(name="Pay", direction=Direction.INCOME)
    )
    start = clock.today_local(_migrated) + timedelta(days=2)
    for text, formula in (("pay", None), ("tax a", True), ("tax b", True)):
        recurring_repo.create_rule(
            db,
            USER_ID,
            NewRecurringRule(
                cadence=Cadence.MONTHLY,
                start_date=start,
                category_id=salary.id if formula is None else seeded["exp"],
                account_id=seeded["acc"],
                default_amount=1000,
                default_description=text,
                amount_formula=None
                if formula is None
                else AmountFormula(
                    terms=(
                        FormulaTerm(
                            sign="+", coefficient_bps=2300, source_category_ids=(salary.id,)
                        ),
                    )
                ),
            ),
        )
    body = client.get(f"{UPCOMING}&all=1").text
    soup = BeautifulSoup(body, "html.parser")
    tagged = soup.select('[data-guide-pin="5"]')
    assert [el.name for el in tagged] == ["span"]
    assert "formula" in tagged[0].get_text()
    assert len(soup.select(".rd-up-title-tags")) > 1  # several tagged rows, one slot
    assert [el.name for el in soup.select('main [data-guide-pin="3"]')] == [
        "a",
        "span",
    ]  # promote, and the menu slot for phones; not the dialogs'


@covers("GET /ledger/recently-deleted")
def test_deleted_page_has_the_tour_row_and_its_slots(
    client: TestClient, seeded: dict[str, int], _migrated: Settings
) -> None:
    gone = _plan(_migrated, seeded, user=USER_ID, text="gone one", days=3)
    assert client.post(f"/planned/{gone}/delete").status_code == 200
    body = client.get(DELETED).text
    assert _html.exists(body, TOUR_ROW)
    assert _pins(body) == {"1": "p", "2": "td", "3": "button"}


@covers("GET /ledger/recently-deleted")
def test_deleted_page_without_rows_pins_only_the_note(client: TestClient) -> None:
    assert _pins(client.get(DELETED).text) == {"1": "p"}


@covers("GET /ledger")
def test_another_users_rows_get_no_slot(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    db.execute(
        "INSERT INTO users (id, name, email, password_hash) VALUES (2, 'o', 'o@example.test', 'x')"
    )
    db.commit()
    acc = accounts_repo.create(db, 2, NewAccount(name="Theirs", currency="PLN"))
    cat = categories_repo.create(db, 2, NewCategory(name="Own", direction=Direction.EXPENSE))
    planned_repo.create(
        db,
        2,
        NewPlannedTransaction(
            operation_date=clock.today_local(_migrated) - timedelta(days=2),
            category_id=cat.id,
            account_id=acc.id,
            amount=777,
            description="theirs",
        ),
    )
    body = client.get(UPCOMING).text
    assert "theirs" not in _html.page_text(body)
    assert _pins(body) == {"1": "div", "6": "button"}


@covers("GET /guide/tour")
def test_unknown_ledger_view_has_no_tour(client: TestClient) -> None:
    assert client.get("/guide/tour", params={"page": "/ledger?view=other"}).status_code == 404
    assert client.get("/guide/tour", params={"page": "/ledger/export"}).status_code == 404
