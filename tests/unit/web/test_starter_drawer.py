"""The starter drawer: setup milestones, achievements and feeds, in order (T-GS18b).

Bodies are read through ``tests.ui_map``; the unlock days are stored rows, the order is the
service's (setup and achievements follow the milestone enum, ongoing feeds first, then events
newest first). A second user's milestones never show.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, date, datetime

import pytest
from fastapi.testclient import TestClient

from budget_planner.config import Settings
from budget_planner.domain.starter import StarterState
from budget_planner.domain.starter_types import Milestone
from budget_planner.repositories import starter as starter_repo
from budget_planner.services import starter as starter_service
from budget_planner.services.starter import DrawerFeed, DrawerView
from budget_planner.web.starter_view import drawer_page
from tests.contract.web_helpers_t_ut04b import OTHER_USER_ID, seed_other_user
from tests.contract.web_helpers_t_ut04e import HX
from tests.ui_map import _html, starter as ui

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, db, _migrated

# the milestone unlock of this user: UTC noon, so the local (Warsaw) day is the same
UNLOCKED = {
    Milestone.FIRST_ACCOUNT: datetime(2026, 3, 4, 12, 0, tzinfo=UTC),
    Milestone.FIRST_ENTRY: datetime(2026, 3, 9, 12, 0, tzinfo=UTC),
    Milestone.FIRST_NO_SPEND_CHECKIN: datetime(2026, 6, 4, 12, 0, tzinfo=UTC),
}

SETUP_ROWS = [  # milestone enum order
    "○ Jar on the counter · first account TO TRY",
    "○ Own flavour · first own category TO TRY",
    "○ First entry · first ledger entry TO TRY",
    "○ On repeat · first recurring payment TO TRY",
    "○ Planned ahead · first planned payment TO TRY",
    "○ Budget set · first budget TO TRY",
    "○ Balanced · first reconciliation TO TRY",
    "○ Something to rise for · first goal TO TRY",
    "○ Set aside · first allocation TO TRY",
    "○ Lid locked · add a passkey in security TO TRY",
]


def _open_drawer(client: TestClient) -> str:
    response = client.get("/starter", headers=HX)
    assert response.status_code == 200
    return response.text


def _seed(db: sqlite3.Connection, user_id: int) -> None:
    for milestone, at in UNLOCKED.items():
        assert starter_repo.insert_milestone_once(db, user_id, milestone, at) is not None
    db.commit()


def test_setup_and_achievements_list_every_milestone_with_unlock_dates(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(db, 1)
    body = _open_drawer(client)
    setup = _html.texts(body, ui.rows(ui.setup_list))
    assert setup == [
        "✓ Jar on the counter · first account 04 MAR",
        SETUP_ROWS[1],
        "✓ First entry · first ledger entry 09 MAR",
        *SETUP_ROWS[3:],
    ]
    assert _html.texts(body, ui.rows(ui.achievements_list)) == [
        "○ First loaf · first goal reached TO TRY",
        "○ Within budget · first period within budget TO TRY",
        "✓ Nothing to log · first no-spend check-in 04 JUN",
        "○ Four good weeks · four healthy weeks in a row TO TRY",
    ]
    captions = _html.page_text(body)
    assert "GETTING SET UP · 2 OF 10" in captions
    assert "MILESTONES · 1 OF 4" in captions


def test_feeds_put_ongoing_first_then_the_newest_event(
    client: TestClient, db: sqlite3.Connection
) -> None:
    body = _open_drawer(client)
    assert _html.texts(body, ui.rows(ui.feeds_list)) == [
        "+ Nothing overdue ongoing",
        "+ Meet Levi. today",
    ]


def test_drawer_without_feeds_keeps_the_heading_and_offers_the_new_entry_dialog(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    empty = DrawerView(state=StarterState.DORMANT, name="Bob", feeds=(), setup=(), achievements=())
    monkeypatch.setattr(starter_service, "drawer", lambda *_a, **_k: empty)
    body = _open_drawer(client)
    assert "RECENT FEEDS" in _html.page_text(body)
    assert "Nothing fed lately." in _html.page_text(body)
    assert _html.count(body, ui.feeds_list) == 0
    link = _html.resolve_one(body, ui.feeds_empty_link)
    assert link["href"] == "/add?when=happened&dialog=1"
    assert link["hx-target"] == "#modal-root"


def test_drawer_with_feeds_has_no_empty_line(client: TestClient) -> None:
    body = _open_drawer(client)
    assert _html.count(body, ui.feeds_list) == 1
    assert _html.count(body, ui.feeds_empty_link) == 0
    assert "Nothing fed lately." not in _html.page_text(body)


def test_another_users_milestones_are_absent(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    seed_other_user(_migrated)
    _seed(db, OTHER_USER_ID)
    body = _open_drawer(client)
    assert _html.texts(body, ui.rows(ui.setup_list)) == SETUP_ROWS
    assert "04 MAR" not in _html.page_text(body)


def test_feed_rows_keep_the_service_order_with_relative_days() -> None:
    view = DrawerView(
        state=StarterState.RISING,
        name="Bob",
        feeds=(
            DrawerFeed("accounts_in_sync", None, None),
            DrawerFeed("nothing_overdue", None, None),
            DrawerFeed("checkin", date(2026, 11, 20), 0),
            DrawerFeed("reconcile", date(2026, 11, 19), 1),
            DrawerFeed("goal_reached", date(2026, 11, 16), 4),
        ),
        setup=(),
        achievements=(),
    )
    page = drawer_page(view)
    assert [(f.text, f.when) for f in page.feeds] == [
        ("All accounts in sync", "ongoing"),
        ("Nothing overdue", "ongoing"),
        ("Checked in", "today"),
        ("Reconciled, balanced", "yesterday"),
        ("Goal reached. Loaf baked.", "16 nov"),
    ]
    assert page.line == "Rising nicely."
