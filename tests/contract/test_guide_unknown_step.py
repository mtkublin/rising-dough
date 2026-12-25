"""A stored step key the catalogue lacks resumes at a surviving step (#764, #775, ADR-0192)."""

from __future__ import annotations

import sqlite3

import pytest
from fastapi.testclient import TestClient

from budget_planner import clock
from budget_planner.domain import guide
from budget_planner.services import guide as guide_svc
from tests.contract.conftest import covers
from tests.ui_map import _html
from tests.ui_map.locator import by_id, role

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db

SHEET = by_id("help-sheet")
CARD = by_id("guide-card")


def _set_step(db: sqlite3.Connection, status: str, key: str) -> None:
    guide_svc.start(db, 1, clock.utc_now(), scope=None)
    db.execute(
        "UPDATE guide_state SET status = ?, current_step = ? WHERE user_id = 1", (status, key)
    )
    db.commit()


@covers("GET /today", "GET /ledger", "GET /settings")
@pytest.mark.parametrize("status", ["in_progress", "paused"])
@pytest.mark.parametrize("path", ["/today", "/ledger", "/settings?tab=prefs"])
def test_pages_render_with_an_unknown_stored_step(
    client: TestClient, db: sqlite3.Connection, status: str, path: str
) -> None:
    _set_step(db, status, "gone")
    resp = client.get(path)
    assert resp.status_code == 200
    rows = [t.strip() for t in _html.texts(resp.text, role("menuitem").inside(SHEET))]
    assert f"resume the guide · step 1 of {len(guide.STEPS)}" in rows
    if status == "in_progress":
        assert _html.count(resp.text, CARD) == 1
    stored = db.execute("SELECT current_step FROM guide_state WHERE user_id = 1").fetchone()
    # v2 (#775): the first read migrates a key the catalogue lacks onto the first open step,
    # once, in one transaction (the stored-key migration); before #775 the row stayed as stored
    assert stored["current_step"] == "account"
