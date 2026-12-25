# ruff: noqa: F811  (pytest fixtures re-exported then used as parameters)
"""Contract: saving a planned entry opens Upcoming on the period that holds it (#773)."""

from __future__ import annotations

import json
from datetime import date

import pytest
from fastapi.testclient import TestClient

from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.domain.planned import NewPlannedTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    planned as planned_repo,
)
from tests.contract.conftest import covers
from tests.contract.ledger.conftest import seeded  # noqa: F401  (fixture re-exported)
from tests.contract.ledger.support import hx_events, scalar
from tests.contract.web_helpers_t_ut04b import OTHER_USER_ID, seed_other_user
from tests.integration.web.conftest import (  # noqa: F401  (fixtures re-exported)
    _migrated,
    client,
    session_cookie,
    settings,
)
from tests.ui_map import _html, ledger

pytestmark = pytest.mark.usefixtures("pinned_default_clock")  # today = 2026-11-21

Ids = dict[str, int]
FROM_UPCOMING = {"HX-Request": "true", "HX-Current-URL": "https://testserver/ledger?view=upcoming"}
HTMX = {"HX-Request": "true"}


def _form(seeded: Ids, day: str, description: str) -> dict[str, object]:
    return {
        "operation_date": day,
        "category_id": seeded["exp"],
        "account_id": seeded["acc"],
        "amount": "123.45",
        "description": description,
    }


def _saved_id(settings: Settings) -> int:
    return int(scalar(settings, "SELECT MAX(id) FROM planned_transactions"))


def _other_users_planned(settings: Settings) -> int:
    seed_other_user(settings)
    conn = get_connection(settings)
    try:
        acc = accounts_repo.create(conn, OTHER_USER_ID, NewAccount(name="Theirs", currency="PLN"))
        cat = categories_repo.create(
            conn, OTHER_USER_ID, NewCategory(name="Theirs", direction=Direction.EXPENSE)
        )
        pl = planned_repo.create(
            conn,
            OTHER_USER_ID,
            NewPlannedTransaction(
                operation_date=date(2026, 12, 6),
                category_id=cat.id,
                account_id=acc.id,
                amount=77700,
                description="foreign plan",
            ),
        )
        return pl.id
    finally:
        conn.close()


@covers("POST /planned")
def test_next_period_save_moves_upcoming_to_step_one(
    client: TestClient, seeded: Ids, _migrated: Settings
) -> None:
    foreign = _other_users_planned(_migrated)
    r = client.post(
        "/planned", data=_form(seeded, "2026-12-05", "next period"), headers=FROM_UPCOMING
    )
    new_id = _saved_id(_migrated)
    url = f"/ledger?view=upcoming&step=1&focus=p-{new_id}"
    # the swap targets main alone, so the toast root outside it survives
    assert json.loads(r.headers["HX-Location"]) == {
        "path": url,
        "target": "#main",
        "select": "#main",
        "swap": "outerHTML",
    }
    assert hx_events(r)["toast"]["action_url"] == url

    page = client.get(url, headers=HTMX)
    assert "\u2190 dec 01 dec \u2013 31 dec" in _html.text_of(page.text, ledger.range_bar)
    assert _html.exists(page.text, ledger.upcoming_row(f"p-{new_id}-2026-12-05"))
    rows = [(t, a) for t, a, _s, _b in ledger.upcoming_rows(page.text)]
    assert ("next period", "\u2212123.45 PLN") in rows
    assert all("foreign" not in title for title, _ in rows)
    focus = _html.resolve_one(page.text, ledger.upcoming_row(f"p-{new_id}-2026-12-05"))
    assert focus.get("data-focus-id") == f"p-{new_id}"
    assert not _html.exists(page.text, ledger.upcoming_row(f"p-{foreign}-2026-12-06"))


@covers("POST /planned")
def test_save_inside_the_shown_range_keeps_it(
    client: TestClient, seeded: Ids, _migrated: Settings
) -> None:
    r = client.post(
        "/planned", data=_form(seeded, "2026-11-25", "same period"), headers=FROM_UPCOMING
    )
    new_id = _saved_id(_migrated)
    assert "HX-Location" not in r.headers
    assert hx_events(r)["toast"]["action_url"] == f"/ledger?view=upcoming&focus=p-{new_id}"
    page = client.get("/ledger?view=upcoming", headers=HTMX)
    assert "\u2190 nov 01 nov \u2013 30 nov" in _html.text_of(page.text, ledger.range_bar)
    assert _html.exists(page.text, ledger.upcoming_row(f"p-{new_id}-2026-11-25"))


@covers("POST /planned")
def test_next_period_move_keeps_the_active_filters(
    client: TestClient, seeded: Ids, _migrated: Settings
) -> None:
    headers = {
        **FROM_UPCOMING,
        "HX-Current-URL": "https://testserver/ledger?view=upcoming&type=planned&from=2026-11-01&to=2026-11-30",
    }
    r = client.post("/planned", data=_form(seeded, "2026-12-05", "filtered"), headers=headers)
    new_id = _saved_id(_migrated)
    path = json.loads(r.headers["HX-Location"])["path"]
    assert path == f"/ledger?view=upcoming&step=1&type=planned&focus=p-{new_id}"
