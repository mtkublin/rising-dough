"""T-LU17 (F3.6, F3.12): Upcoming row actions: menus per state, skip and undo, promote, override.

The frozen suite clock is sat 21 nov 2026. The flat rule is monthly from 30 nov 2026 (700.00 PLN),
so its December occurrence (30 dec) is a future month; the gym is a planned item on 25 nov.
"""

from __future__ import annotations

import json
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
from budget_planner.domain.planned import NewPlannedTransaction
from budget_planner.domain.recurring import NewRecurringRule
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    planned as planned_repo,
    recurring as recurring_repo,
)
from budget_planner.services import planned as planned_service, recurring as recurring_service
from tests.ui_map import _html, edit_dialogs, ledger
from tests.ui_map.locator import by_id

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("pinned_default_clock")]

USER_ID = 1
PAGE = "/ledger?view=upcoming&from=2026-11-01&to=2027-01-31"
FLASH = by_id("flash-region")
_HTMX = {"HX-Request": "true"}
_FROM_LEDGER = {**_HTMX, "HX-Current-URL": "http://testserver/ledger?view=upcoming"}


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
    rent = categories_repo.create(
        db, USER_ID, NewCategory(name="Rent", direction=Direction.EXPENSE)
    ).id
    gym = planned_repo.create(
        db,
        USER_ID,
        NewPlannedTransaction(
            operation_date=date(2026, 11, 25),
            category_id=rent,
            account_id=main,
            amount=5000,
            description="Gym",
        ),
    ).id
    flat = recurring_repo.create_rule(
        db,
        USER_ID,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=date(2026, 11, 30),
            category_id=rent,
            account_id=main,
            default_amount=70000,
            default_description="Flat",
        ),
    ).id
    return {"main": main, "rent": rent, "gym": gym, "flat": flat}


def _menu(client: TestClient, key: str) -> dict[str, dict[str, str]]:
    """The labelled items of one row's menu with their action attributes."""
    items = ledger.menu_actions(client.get(PAGE).text, ledger.upcoming_row(key))
    wanted = ("hx-get", "hx-post", "href")
    return {
        label: {k: str(v) for k, v in tag.attrs.items() if k in wanted}
        for label, tag in items.items()
    }


def _overrides(db: sqlite3.Connection, rule: int) -> list[tuple[str, str]]:
    rows = db.execute(
        "SELECT occurrence_date, state FROM recurring_rule_overrides WHERE rule_id = ? "
        "ORDER BY occurrence_date",
        (rule,),
    ).fetchall()
    return [(r[0], r[1]) for r in rows]


def _next_due(db: sqlite3.Connection, rule: int) -> str:
    row = db.execute("SELECT next_due FROM recurring_rules WHERE id = ?", (rule,)).fetchone()
    return str(row[0])


def _state(client: TestClient, key: str) -> str:
    return str(_html.resolve_one(client.get(PAGE).text, ledger.upcoming_row(key))["data-state"])


def _link(path: str) -> dict[str, str]:
    return {"hx-get": path, "href": path}


def test_recurring_row_menu_not_promoted(client: TestClient, ids: dict[str, int]) -> None:
    flat = ids["flat"]
    q = "occurrence_date=2026-12-30"
    assert _menu(client, f"r-{flat}-2026-12-30") == {
        "promote": _link(f"/recurring/{flat}/promote?{q}"),
        "override this month": _link(f"/recurring/{flat}/overrides/new?{q}"),
        "skip this month": {"hx-post": f"/recurring/{flat}/skip?{q}"},
        "paid by existing…": _link(f"/ledger/upcoming/paid-by?rule_id={flat}&{q}"),
        "edit rule": _link(f"/recurring/{flat}/edit"),
        "open in rules →": {"href": f"/plan/rules?rule={flat}"},
        "cancel": {},
    }


def test_planned_row_menu_not_promoted_then_promoted(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    gym = ids["gym"]
    key = f"p-{gym}-2026-11-25"
    assert _menu(client, key) == {
        "promote": _link(f"/planned/{gym}/promote"),
        "edit": _link(f"/planned/{gym}/edit"),
        "paid by existing…": _link(
            f"/ledger/upcoming/paid-by?planned_id={gym}&occurrence_date=2026-11-25"
        ),
        "delete": {"hx-post": f"/planned/{gym}/delete"},
        "cancel": {},
    }
    txn = planned_service.promote_to_actual(db, USER_ID, gym, planned_service.PromotionEdits())
    assert _menu(client, key) == {
        "view transaction →": _link(f"/transactions/{txn.id}/edit"),
        "cancel": {},
    }


def test_skipped_row_menu_and_enabled_undo_link(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    flat = ids["flat"]
    recurring_service.skip_occurrence(db, USER_ID, flat, date(2026, 11, 30))
    key = f"r-{flat}-2026-11-30"
    q = "occurrence_date=2026-11-30"
    assert _menu(client, key) == {
        "undo skip": {"hx-post": f"/recurring/{flat}/undo-skip?{q}"},
        "edit rule": _link(f"/recurring/{flat}/edit"),
        "open in rules →": {"href": f"/plan/rules?rule={flat}"},
        "cancel": {},
    }
    row = _html.resolve_one(client.get(PAGE).text, ledger.upcoming_row(key))
    undo = row.find("button", string="undo")
    assert undo is not None
    assert undo.get("disabled") is None
    assert undo["hx-post"] == f"/recurring/{flat}/undo-skip?{q}"


def test_skip_a_future_month_then_undo(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    flat = ids["flat"]
    assert _next_due(db, flat) == "2026-11-30"
    r = client.post(f"/recurring/{flat}/skip?occurrence_date=2026-12-30", headers=_FROM_LEDGER)
    assert r.status_code == 204
    trig = json.loads(r.headers["HX-Trigger"])
    assert trig["ledger-stale"] is True
    toast = trig["toast"]
    assert toast["message"] == "Skipped December 30"
    assert toast["undo_url"] == f"/recurring/{flat}/undo-skip?occurrence_date=2026-12-30"
    assert _overrides(db, flat) == [("2026-12-30", OverrideState.SKIPPED.value)]
    assert _next_due(db, flat) == "2026-11-30"  # a later skip leaves the earlier due date
    assert _state(client, f"r-{flat}-2026-12-30") == "skipped"

    r = client.post(toast["undo_url"], headers=_FROM_LEDGER)
    assert r.status_code == 204
    assert json.loads(r.headers["HX-Trigger"])["toast"]["message"] == "Skip undone"
    assert _overrides(db, flat) == []
    assert _next_due(db, flat) == "2026-11-30"
    assert _state(client, f"r-{flat}-2026-12-30") == "to_come"


def test_skip_the_due_occurrence_moves_next_due_and_undo_rewinds(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    flat = ids["flat"]
    r = client.post(f"/recurring/{flat}/skip?occurrence_date=2026-11-30", headers=_FROM_LEDGER)
    assert r.status_code == 204
    assert _next_due(db, flat) == "2026-12-30"
    assert _overrides(db, flat) == [("2026-11-30", OverrideState.SKIPPED.value)]
    r = client.post(f"/recurring/{flat}/undo-skip?occurrence_date=2026-11-30", headers=_FROM_LEDGER)
    assert r.status_code == 204
    assert _next_due(db, flat) == "2026-11-30"
    assert _overrides(db, flat) == []


def test_skip_failures_show_a_flash_and_change_nothing(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    flat = ids["flat"]
    off = client.post(f"/recurring/{flat}/skip?occurrence_date=2026-12-31", headers=_FROM_LEDGER)
    assert off.status_code == 422
    assert "2026-12-31 is not an occurrence" in _html.text_of(off.text, FLASH)
    assert client.post(f"/recurring/{flat}/skip", headers=_FROM_LEDGER).status_code == 422
    not_skipped = client.post(
        f"/recurring/{flat}/undo-skip?occurrence_date=2026-12-30", headers=_FROM_LEDGER
    )
    assert not_skipped.status_code == 422
    assert "2026-12-30 is not skipped" in _html.text_of(not_skipped.text, FLASH)
    unknown = client.post("/recurring/9999/skip?occurrence_date=2026-12-30", headers=_FROM_LEDGER)
    assert unknown.status_code == 404
    assert _overrides(db, flat) == []
    assert _next_due(db, flat) == "2026-11-30"


def test_promote_from_a_row_refreshes_the_list(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    flat, gym = ids["flat"], ids["gym"]
    r = client.post(
        f"/planned/{gym}/promote",
        data={"operation_date": "2026-11-25", "amount": "50.00", "description": ""},
        headers=_FROM_LEDGER,
    )
    assert r.status_code == 200
    assert json.loads(r.headers["HX-Trigger"])["ledger-stale"] is True
    row = db.execute(
        "SELECT amount, description FROM transactions WHERE promoted_from_planned_id = ?", (gym,)
    ).fetchone()
    assert (row[0], row[1]) == (5000, "Gym")
    r = client.post(
        f"/recurring/{flat}/promote?occurrence_date=2026-11-30",
        data={"operation_date": "2026-11-30", "amount": "700.00", "description": ""},
        headers=_FROM_LEDGER,
    )
    assert r.status_code == 200
    assert json.loads(r.headers["HX-Trigger"])["ledger-stale"] is True
    assert _next_due(db, flat) == "2026-12-30"
    assert _state(client, f"p-{gym}-2026-11-25") == "promoted"
    assert _state(client, f"r-{flat}-2026-11-30") == "promoted"


def test_override_dialog_is_set_to_the_rows_month(client: TestClient, ids: dict[str, int]) -> None:
    flat = ids["flat"]
    dec = client.get(f"/recurring/{flat}/overrides/new?occurrence_date=2026-12-30", headers=_HTMX)
    nov = client.get(f"/recurring/{flat}/overrides/new?occurrence_date=2026-11-30", headers=_HTMX)
    assert dec.status_code == nov.status_code == 200
    group = edit_dialogs.month_group(edit_dialogs.occurrence_dialog("Flat"))
    assert "December 2026" in _html.text_of(dec.text, group)
    assert "November 2026" in _html.text_of(nov.text, group)


def test_another_users_rule_cannot_be_skipped_and_its_rows_are_absent(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    db.execute("INSERT INTO users(id, name) VALUES (2, 'other')")
    acc = accounts_repo.create(db, 2, NewAccount(name="Theirs", currency="PLN")).id
    cat = categories_repo.create(db, 2, NewCategory(name="Rent", direction=Direction.EXPENSE)).id
    theirs = recurring_repo.create_rule(
        db,
        2,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=date(2026, 11, 30),
            category_id=cat,
            account_id=acc,
            default_amount=1,
            default_description="Theirs",
        ),
    ).id
    db.commit()
    r = client.post(f"/recurring/{theirs}/skip?occurrence_date=2026-12-30", headers=_FROM_LEDGER)
    assert r.status_code == 404
    assert _overrides(db, theirs) == []
    assert not _html.exists(client.get(PAGE).text, ledger.upcoming_row(f"r-{theirs}-2026-12-30"))
    assert _html.exists(client.get(PAGE).text, ledger.upcoming_row(f"r-{ids['flat']}-2026-12-30"))
