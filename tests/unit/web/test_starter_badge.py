"""The header starter badge on every full page: hidden, never on an error page (T-GS18).

Bodies are read through ``tests.ui_map``. D-BADGE: a full-page render syncs no milestone, stamps
no ``announced_at`` and shows no toast; only the HTMX refetch announces. It may store the badge
snapshot (#721).
"""

from __future__ import annotations

import json
import sqlite3

import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.domain.starter import StarterState
from budget_planner.domain.starter_types import Milestone
from budget_planner.services import preferences as preferences_svc, starter as starter_svc
from budget_planner.web import starter_view
from tests.ui_map import _html, starter as ui

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db, settings

FULL_PAGES = ("/today", "/ledger", "/plan", "/accounts", "/settings")


def _label(body: str) -> str:
    return str(_html.resolve_one(body, ui.badge)["aria-label"])


def _toast_message(client: TestClient, announce: tuple[Milestone, ...]) -> str:
    scope = {"type": "http", "method": "GET", "headers": [], "app": client.app, "path": "/"}
    badge = starter_svc.BadgeView(
        shown=True, state=StarterState.DORMANT, name="Levi", fed=False, announce=announce
    )
    response = starter_view.badge_response(Request(scope), badge)
    return str(json.loads(response.headers["HX-Trigger"])["toast"]["message"])


def test_one_milestone_toast_keeps_the_full_sentence(client: TestClient) -> None:
    message = _toast_message(client, (Milestone.FIRST_RECONCILIATION,))
    assert message == "Balanced. First reconciliation, Levi's fed."


def test_several_milestones_name_the_first_and_count_the_rest(client: TestClient) -> None:
    message = _toast_message(
        client,
        (Milestone.FIRST_ACCOUNT, Milestone.FIRST_RECONCILIATION, Milestone.FIRST_NO_SPEND_CHECKIN),
    )
    assert message == "Jar on the counter. First account, Levi's fed. +2 more"


def _row_counts(db: sqlite3.Connection) -> dict[str, int]:
    tables = [
        r[0]
        for r in db.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        )
    ]
    return {t: db.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] for t in tables}  # noqa: S608  # table names read from sqlite_master, no user input


@pytest.mark.parametrize("path", FULL_PAGES)
def test_every_full_page_carries_the_badge_with_the_state_from_the_service(
    client: TestClient, db: sqlite3.Connection, settings: Settings, path: str
) -> None:
    overview = starter_svc.overview(db, 1, clock.utc_now(), settings)
    assert overview is not None
    response = client.get(path)
    assert response.status_code == 200
    assert _html.count(response.text, ui.badge) == 1
    assert _label(response.text) == f"Levi is {overview.state.value}. Open starter"


def _grown(before: dict[str, int], after: dict[str, int]) -> dict[str, int]:
    return {t: after[t] - n for t, n in before.items() if after[t] != n}


# #721: a page without the request's overview stores the badge snapshot (one row, audited);
# /today builds the overview itself and reads the badge from it.
_SNAPSHOT_WRITE = {"starter_badge_snapshots": 1, "audit_log": 1}
_FIRST_RENDER_WRITES = {path: {} if path == "/today" else _SNAPSHOT_WRITE for path in FULL_PAGES}


@pytest.mark.parametrize("path", FULL_PAGES)
def test_a_full_page_render_writes_only_the_badge_snapshot(
    client: TestClient, db: sqlite3.Connection, path: str
) -> None:
    before = _row_counts(db)
    assert client.get(path).status_code == 200
    first = _row_counts(db)
    assert client.get(path).status_code == 200
    assert _grown(before, first) == _FIRST_RENDER_WRITES[path]
    assert _row_counts(db) == first  # a warm render writes nothing
    assert first["starter_milestones"] == 0  # the HTMX refetch syncs, never a page
    audit = db.execute(
        "SELECT entity_type, operation, user_id FROM audit_log ORDER BY id DESC LIMIT 1"
    ).fetchone()
    if path != "/today":
        assert tuple(audit) == ("starter_badge_snapshot", "create", 1)


def test_a_rename_reaches_the_badge_label(client: TestClient, db: sqlite3.Connection) -> None:
    preferences_svc.set_starter_preferences(db, 1, show=True, name="Bob")
    db.commit()
    body = client.get("/ledger").text
    assert _label(body).startswith("Bob is ")
    assert _label(body).endswith(". Open starter")


@pytest.mark.parametrize("path", FULL_PAGES)
def test_hidden_starter_leaves_no_badge(
    client: TestClient, db: sqlite3.Connection, path: str
) -> None:
    preferences_svc.set_starter_preferences(db, 1, show=False, name="Levi")
    db.commit()
    body = client.get(path).text
    assert _html.count(body, ui.badge) == 0
    assert (
        _html.count(body, ui.badge_slot) == 1
    )  # still listening: showing it again needs no reload


def test_error_page_has_no_badge(client: TestClient) -> None:
    response = client.get("/no-such-page", headers={"accept": "text/html"})
    assert response.status_code == 404
    assert _html.count(response.text, ui.badge) == 0


def test_signed_out_page_has_no_badge(anon_client: TestClient) -> None:
    response = anon_client.get("/auth/login")
    assert response.status_code == 200
    assert _html.count(response.text, ui.badge) == 0


def test_badge_links_to_a_full_page_drawer_without_javascript(client: TestClient) -> None:
    body = client.get("/today").text
    assert _html.resolve_one(body, ui.badge)["href"] == "/starter"
    drawer = client.get("/starter")  # no HX-Request: the full page, not the bare fragment
    assert drawer.status_code == 200
    assert _html.count(drawer.text, ui.drawer) == 1
    assert _html.count(drawer.text, ui.badge) == 1
