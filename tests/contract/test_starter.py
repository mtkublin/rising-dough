"""Starter check-in routes: status, HX-Trigger, DB rows, audit, 404/422/403 (T-GS15, S1.3).

Bodies are read only through ``tests.ui_map`` locators; the stored rows and audit log pin the
write effects. Another user's check-in on the same day is never touched.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.domain.starter import StarterState
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    starter as starter_repo,
    transactions as transactions_repo,
)
from budget_planner.services import preferences as preferences_svc, starter as starter_svc
from tests.contract.conftest import covers
from tests.contract.web_helpers_t_ut04b import OTHER_USER_ID, seed_other_user
from tests.contract.web_helpers_t_ut04e import HX, audit_ops
from tests.ui_map import _html, starter as starter_ui
from tests.ui_map.locator import by_id, role

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, raw_client, anon_client, db

CONTROL = by_id("starter-checkin")
OPEN_TODAY = role("button", "[ nothing to log today ]")
COVERED_TODAY = role("status", "✓ today's covered")
UNDO_TODAY = role("button", "Undo today's check-in")
STARTER_ART = by_id("starter-art")


@pytest.fixture(autouse=True)
def _awake(monkeypatch: pytest.MonkeyPatch) -> None:
    """No activity means dormant (no check-in controls, D-DORMANT): these tests need them."""
    real = starter_svc.view

    def awake(*args: object, **kwargs: object) -> starter_svc.StarterOverview:
        base = real(*args, **kwargs)  # type: ignore[arg-type]  # forwarded as received
        return starter_svc.StarterOverview(
            health=base.health,
            state=StarterState.BUBBLY,
            name=base.name,
            feeds=base.feeds,
            has_unseen_feed=base.has_unseen_feed,
        )

    monkeypatch.setattr(starter_svc, "view", awake)


def _today(settings: Settings) -> date:
    return clock.today_local(settings)


def _weekday(day: date) -> str:
    return day.strftime("%A").lower()


def _rows(db: sqlite3.Connection, user_id: int = 1) -> list[tuple[str, bool]]:
    rows = db.execute(
        "SELECT day, deleted_at IS NOT NULL FROM starter_checkins WHERE user_id = ? ORDER BY day",
        (user_id,),
    ).fetchall()
    return [(r[0], bool(r[1])) for r in rows]


def _triggers(response: object) -> dict[str, object]:
    raw = response.headers.get("HX-Trigger")  # type: ignore[attr-defined]  # httpx Response
    return json.loads(raw) if raw else {}


def _ledger_entry(db: sqlite3.Connection, day: date) -> None:
    acct = accounts_repo.create(
        db, 1, NewAccount(name="Cash", currency="PLN", opening_balance=0)
    ).id
    cat = categories_repo.create(db, 1, NewCategory(name="Food", direction=Direction.EXPENSE)).id
    transactions_repo.create(
        db, 1, NewTransaction(operation_date=day, category_id=cat, account_id=acct, amount=500)
    )
    db.commit()


@covers("POST /starter/checkins")
def test_check_in_today_stores_one_row_audits_it_and_shows_covered_with_undo(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    today = _today(_migrated)
    r = client.post("/starter/checkins", data={"day": today.isoformat()}, headers=HX)
    assert r.status_code == 200
    assert _triggers(r) == {"starter-changed": True}
    assert _html.exists(r.text, COVERED_TODAY)
    assert _html.exists(r.text, UNDO_TODAY)
    assert _html.resolve_one(r.text, UNDO_TODAY).has_attr("autofocus")
    assert not _html.exists(r.text, OPEN_TODAY)
    assert _rows(db) == [(today.isoformat(), False)]
    assert audit_ops(_migrated, "starter_checkin") == [("create", 1)]


@covers("POST /starter/checkins")
def test_check_in_that_feeds_marks_the_card_art_fed_and_one_that_does_not_leaves_it_plain(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    """A nothing-to-log day is a feed only with a real entry in the last 14 days (S1.3)."""
    today = _today(_migrated)
    plain = client.post("/starter/checkins", data={"day": today.isoformat()}, headers=HX)
    assert not _html.resolve_one(plain.text, STARTER_ART).has_attr("data-fed")
    client.post(f"/starter/checkins/{today.isoformat()}/delete", headers=HX)
    _ledger_entry(db, today - timedelta(days=1))
    fed = client.post("/starter/checkins", data={"day": today.isoformat()}, headers=HX)
    art = _html.resolve_one(fed.text, STARTER_ART)
    assert art.has_attr("data-fed")
    assert art["data-state"] == "bubbly"


@covers("POST /starter/checkins")
def test_repeat_check_in_is_idempotent_200_with_one_row_and_one_audit(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    today = _today(_migrated)
    first = client.post("/starter/checkins", data={"day": today.isoformat()}, headers=HX)
    second = client.post("/starter/checkins", data={"day": today.isoformat()}, headers=HX)
    assert (first.status_code, second.status_code) == (200, 200)
    assert _html.exists(second.text, COVERED_TODAY)
    assert _rows(db) == [(today.isoformat(), False)]
    assert audit_ops(_migrated, "starter_checkin") == [("create", 1)]


@covers("POST /starter/checkins")
def test_check_in_an_earlier_day_keeps_today_open_and_offers_undo_for_that_day(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    earlier = _today(_migrated) - timedelta(days=3)
    weekday = _weekday(earlier)
    r = client.post("/starter/checkins", data={"day": earlier.isoformat()}, headers=HX)
    assert r.status_code == 200
    assert _html.exists(r.text, OPEN_TODAY)
    assert _html.exists(r.text, role("status", f"✓ {weekday}'s covered"))
    undo = _html.resolve_one(r.text, role("button", f"Undo {weekday}'s check-in"))
    assert undo.has_attr("autofocus")
    assert _rows(db) == [(earlier.isoformat(), False)]


@covers("GET /starter/checkins/control")
def test_a_day_covered_by_a_ledger_entry_shows_covered_without_undo(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    _ledger_entry(db, _today(_migrated))
    r = client.get("/starter/checkins/control", headers=HX)
    assert r.status_code == 200
    assert _html.exists(r.text, COVERED_TODAY)
    assert not _html.exists(r.text, UNDO_TODAY)
    assert _rows(db) == []


@covers("POST /starter/checkins")
def test_check_in_in_the_future_is_422_and_writes_nothing(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    tomorrow = _today(_migrated) + timedelta(days=1)
    r = client.post("/starter/checkins", data={"day": tomorrow.isoformat()}, headers=HX)
    assert r.status_code == 422
    assert "starter-changed" not in r.headers.get("HX-Trigger", "")
    assert _rows(db) == []
    assert audit_ops(_migrated, "starter_checkin") == []


@covers("POST /starter/checkins")
def test_check_in_with_a_missing_or_malformed_day_is_422(
    client: TestClient, db: sqlite3.Connection
) -> None:
    missing = client.post("/starter/checkins", data={}, headers=HX)
    garbage = client.post("/starter/checkins", data={"day": "monday"}, headers=HX)
    assert (missing.status_code, garbage.status_code) == (422, 422)
    assert _rows(db) == []


@covers("POST /starter/checkins/{day}/delete")
def test_undo_soft_deletes_the_row_audits_it_and_shows_the_open_control(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    today = _today(_migrated)
    client.post("/starter/checkins", data={"day": today.isoformat()}, headers=HX)
    r = client.post(f"/starter/checkins/{today.isoformat()}/delete", headers=HX)
    assert r.status_code == 200
    assert _triggers(r) == {"starter-changed": True}
    assert _html.exists(r.text, OPEN_TODAY)
    assert _html.exists(
        r.text, role("button", f"nothing on {_weekday(today - timedelta(days=1))}?")
    )
    assert not _html.exists(r.text, COVERED_TODAY)
    assert _rows(db) == [(today.isoformat(), True)]
    assert audit_ops(_migrated, "starter_checkin") == [("create", 1), ("delete", 1)]


@covers("POST /starter/checkins/{day}/delete")
def test_undo_of_an_earlier_day_returns_to_the_open_line(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    earlier = _today(_migrated) - timedelta(days=2)
    client.post("/starter/checkins", data={"day": earlier.isoformat()}, headers=HX)
    r = client.post(f"/starter/checkins/{earlier.isoformat()}/delete", headers=HX)
    assert r.status_code == 200
    assert _html.exists(r.text, OPEN_TODAY)
    assert _rows(db) == [(earlier.isoformat(), True)]


@covers("POST /starter/checkins/{day}/delete")
def test_undo_of_a_ledger_covered_day_is_404_and_changes_nothing(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    today = _today(_migrated)
    _ledger_entry(db, today)
    r = client.post(f"/starter/checkins/{today.isoformat()}/delete", headers=HX)
    assert r.status_code == 404
    assert _triggers(r) == {"starter-changed": True}
    assert _rows(db) == []
    assert audit_ops(_migrated, "starter_checkin") == []
    other = client.post(f"/starter/checkins/{(today - timedelta(days=9)).isoformat()}/delete")
    assert other.status_code == 404


@covers("POST /starter/checkins/{day}/delete")
def test_undo_twice_is_404_the_second_time(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    today = _today(_migrated).isoformat()
    client.post("/starter/checkins", data={"day": today}, headers=HX)
    assert client.post(f"/starter/checkins/{today}/delete", headers=HX).status_code == 200
    assert client.post(f"/starter/checkins/{today}/delete", headers=HX).status_code == 404
    assert audit_ops(_migrated, "starter_checkin") == [("create", 1), ("delete", 1)]


@covers("POST /starter/checkins/{day}/delete")
def test_undo_with_a_malformed_day_is_422(client: TestClient) -> None:
    assert client.post("/starter/checkins/monday/delete", headers=HX).status_code == 422


@covers("POST /starter/checkins", "POST /starter/checkins/{day}/delete")
def test_another_users_check_in_on_the_same_day_is_untouched(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    today = _today(_migrated)
    seed_other_user(_migrated)
    starter_repo.insert_checkin(db, OTHER_USER_ID, today)
    db.commit()
    undo = client.post(f"/starter/checkins/{today.isoformat()}/delete", headers=HX)
    assert undo.status_code == 404
    client.post("/starter/checkins", data={"day": today.isoformat()}, headers=HX)
    client.post(f"/starter/checkins/{today.isoformat()}/delete", headers=HX)
    assert _rows(db, OTHER_USER_ID) == [(today.isoformat(), False)]
    assert _rows(db) == [(today.isoformat(), True)]


@covers("GET /starter/checkins/control")
def test_control_refetch_shows_the_open_line_for_a_new_user(client: TestClient) -> None:
    r = client.get("/starter/checkins/control", headers=HX)
    assert r.status_code == 200
    assert _html.exists(r.text, CONTROL)
    assert _html.exists(r.text, OPEN_TODAY)


@covers("POST /starter/checkins", "POST /starter/checkins/{day}/delete")
def test_posts_without_a_csrf_token_are_403_and_change_nothing(
    raw_client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    today = _today(_migrated).isoformat()
    assert raw_client.post("/starter/checkins", data={"day": today}).status_code == 403
    assert raw_client.post(f"/starter/checkins/{today}/delete").status_code == 403
    assert _rows(db) == []
    assert audit_ops(_migrated, "starter_checkin") == []


@covers("POST /starter/checkins/{day}/delete")
def test_stale_undo_404_makes_the_control_refetch_without_the_gone_check_in(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    earlier = _today(_migrated) - timedelta(days=2)
    client.post("/starter/checkins", data={"day": earlier.isoformat()}, headers=HX)
    client.post(f"/starter/checkins/{earlier.isoformat()}/delete", headers=HX)
    stale = client.post(f"/starter/checkins/{earlier.isoformat()}/delete", headers=HX)
    assert (stale.status_code, _triggers(stale)) == (404, {"starter-changed": True})
    refetched = client.get(f"/starter/checkins/control?acted={earlier.isoformat()}", headers=HX)
    assert _html.exists(refetched.text, OPEN_TODAY)
    assert not _html.exists(
        refetched.text, role("button", name=f"Undo {_weekday(earlier)}'s check-in")
    )


@covers("GET /starter")
def test_drawer_opens_into_the_modal_root_and_shows_the_renamed_starter(
    client: TestClient, db: sqlite3.Connection
) -> None:
    preferences_svc.set_starter_preferences(db, 1, show=True, name="Bob")
    db.commit()
    r = client.get("/starter", headers=HX)
    assert r.status_code == 200
    assert r.headers["HX-Retarget"] == "#modal-root"
    assert _triggers(r) == {}
    assert _html.resolve_one(r.text, starter_ui.drawer)["hx-trigger"] == "close"
    assert _html.resolve_one(r.text, starter_ui.drawer)["hx-get"] == "/starter/badge"
    assert _html.resolve_one(r.text, starter_ui.drawer)["aria-labelledby"] == "starter-drawer-name"
    assert _html.exists(r.text, starter_ui.state_line("bubbly", name="Bob"))
    assert _html.exists(r.text, role("heading", "Bob", level=2, exact=True))
    assert _html.exists(r.text, starter_ui.drawer_close)
    assert "Levi" not in _html.page_text(r.text)
