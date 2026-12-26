"""Contract tests for the help-menu guide rows and the page tour (#342, ADR-0192)."""

from __future__ import annotations

import sqlite3

import pytest
from fastapi.testclient import TestClient

from tests.contract.conftest import covers
from tests.ui_map import _html
from tests.ui_map.locator import by_id, role

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db

HX = {"HX-Request": "true"}
MENU = by_id("help-menu")  # hidden until opened: read its text by id
SHEET = by_id("help-sheet")  # the phone sheet holds the same rows, visible to role locators
SHORTCUTS = by_id("shortcuts")
TOUR_ROW = role("menuitem", "tour this page").inside(SHEET)
CARD = by_id("guide-card")
_TABLES = ("guide_state", "guide_steps", "audit_log")


def _snapshot(db: sqlite3.Connection) -> tuple[list[tuple[object, ...]], ...]:
    return tuple(
        [tuple(r) for r in db.execute(f"SELECT * FROM {t} ORDER BY 1, 2").fetchall()]  # noqa: S608  # fixed table names
        for t in _TABLES
    )


def _rows(body: str) -> list[str]:
    return [t.strip() for t in _html.texts(body, role("menuitem").inside(SHEET))]


@covers("GET /today")
def test_menu_rows_before_the_guide_start_with_tour_then_take_then_shortcuts(
    client: TestClient,
) -> None:
    rows = _rows(client.get("/today").text)
    assert rows[:3] == ["tour this page", "take the guide", "keyboard shortcuts ?"]


@covers("GET /dev/shell")
def test_tour_row_is_hidden_on_a_page_without_a_tour(client: TestClient) -> None:
    body = client.get("/dev/shell").text
    assert not _html.exists(body, TOUR_ROW)
    assert _rows(body)[:2] == ["take the guide", "keyboard shortcuts ?"]


@pytest.mark.parametrize(
    "route",
    [
        "/today",
        "/ledger",
        "/plan/rules",
        "/plan?tab=budget",
        "/plan?tab=forecast",
        "/accounts",
        "/settings?tab=categories",
    ],
)
@covers("GET /today", "GET /ledger", "GET /plan", "GET /accounts", "GET /settings")
def test_tour_row_shows_on_every_tour_page(client: TestClient, route: str) -> None:
    assert _html.exists(client.get(route).text, TOUR_ROW)


@pytest.mark.parametrize("route", ["/ledger?view=upcoming", "/ledger/recently-deleted"])
@covers("GET /ledger", "GET /ledger/recently-deleted")
def test_tour_row_shows_on_the_ledger_upcoming_and_deleted_pages(
    client: TestClient, route: str
) -> None:
    assert _html.exists(client.get(route).text, TOUR_ROW)


@covers("GET /today")
def test_shortcuts_sheet_carries_the_same_rows(client: TestClient) -> None:
    sheet = _html.all_text(client.get("/today").text, SHORTCUTS)
    assert "tour this page" in sheet
    assert "take the guide" in sheet


@covers("GET /today", "POST /guide/resume")
def test_take_label_counts_the_step_and_a_running_guide_resumes(
    client: TestClient, db: sqlite3.Connection
) -> None:
    client.post("/guide/start", data={"scope": "all"}, follow_redirects=False)
    body = client.get("/today").text
    assert _rows(body)[1] == "resume the guide · step 1 of 15"
    assert 'action="/guide/resume"' in body
    client.post("/guide/pause", headers=HX)
    assert _rows(client.get("/today").text)[1] == "resume the guide · step 1 of 15"
    resp = client.post("/guide/resume", follow_redirects=False)
    assert resp.headers["location"] == "/accounts"  # step 1's page
    row = db.execute("SELECT status FROM guide_state WHERE user_id = 1").fetchone()
    assert row["status"] == "in_progress"


@covers("GET /today")
def test_a_stopped_guide_starts_again_with_a_plain_label(client: TestClient) -> None:
    client.post("/guide/start", data={"scope": "all"}, follow_redirects=False)
    client.post("/guide/stop", headers=HX)
    body = client.get("/today").text
    assert _rows(body)[1] == "take the guide"
    assert 'action="/guide/start"' in body


@covers("GET /guide/tour")
def test_tour_renders_the_numbered_lines_and_writes_nothing(
    client: TestClient, db: sqlite3.Connection
) -> None:
    before = _snapshot(db)
    resp = client.get("/guide/tour?page=/accounts", headers=HX)
    assert resp.status_code == 200
    assert _html.exists(resp.text, CARD)
    assert 'data-guide-step="accounts_tour"' in resp.text
    card = _html.all_text(resp.text, CARD)
    assert "Set aside · free." not in card  # no goal holds money here: the line is dropped
    assert "Net worth." in card
    assert "pause" not in card
    assert _snapshot(db) == before


@pytest.mark.parametrize(
    ("page", "step"),
    [
        ("/today", "today"),
        ("/ledger", "entry"),
        ("/plan/rules", "rules"),  # the rules tour replays the v2 step 10
        ("/plan?tab=budget", "budget"),
        ("/plan?tab=forecast", "ripple"),
        ("/settings?tab=categories", "categories"),
    ],
)
@covers("GET /guide/tour")
def test_tour_answers_for_each_step_tour_page(
    client: TestClient, db: sqlite3.Connection, page: str, step: str
) -> None:
    before = _snapshot(db)
    resp = client.get("/guide/tour", params={"page": page})
    assert resp.status_code == 200
    assert f'data-guide-step="{step}"' in resp.text
    assert _snapshot(db) == before


@covers("GET /guide/tour")
def test_tour_for_a_page_without_one_is_404(client: TestClient) -> None:
    assert client.get("/guide/tour", params={"page": "/settings?tab=other"}).status_code == 404
    assert client.get("/guide/tour").status_code == 404


@covers("GET /guide/tour")
def test_tour_leaves_a_running_guide_and_another_user_untouched(
    client: TestClient, db: sqlite3.Connection
) -> None:
    db.execute(
        "INSERT INTO users (id, name, email, password_hash) VALUES (2, 'o', 'o@example.test', 'x')"
    )
    db.execute(
        "INSERT INTO guide_state (user_id, status, current_step, scope, version)"
        " VALUES (2, 'in_progress', 'account', 'all', 1)"
    )
    db.commit()
    client.post("/guide/start", data={"scope": "all"}, follow_redirects=False)
    before = _snapshot(db)
    assert client.get("/guide/tour", params={"page": "/today"}).status_code == 200
    assert _snapshot(db) == before
    other = db.execute("SELECT status, current_step FROM guide_state WHERE user_id = 2").fetchone()
    assert (other["status"], other["current_step"]) == ("in_progress", "account")
