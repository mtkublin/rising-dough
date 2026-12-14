"""Starter badge and drawer routes: data-fed, data-state, milestone toast once, hidden, isolation.

Bodies are read only through ``tests.ui_map`` locators; stored ``announced_at`` and
``last_seen_feed_at`` pin the write effects. Another user's data never reaches the caller's
drawer or badge (T-GS15b, S1.8, S1.9).
"""

from __future__ import annotations

import json
import sqlite3

from bs4 import Tag
from fastapi.testclient import TestClient
from httpx2 import Response

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.goals import GoalKind, NewGoal
from budget_planner.repositories import (
    accounts as accounts_repo,
    goals as goals_repo,
    starter as starter_repo,
)
from budget_planner.services import preferences as preferences_svc
from budget_planner.web.ledger_view import short_date
from tests.contract.conftest import covers
from tests.contract.web_helpers_t_ut04b import OTHER_USER_ID, seed_other_user
from tests.contract.web_helpers_t_ut04e import HX
from tests.ui_map import _html, starter as ui

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, raw_client, anon_client, db

LINK = {
    "action_url": "/starter",
    "action_label": "milestones",
    "action_target": "#modal-root",
}
TOAST_BALANCED = "Balanced. First reconciliation, Levi's fed."
TOAST_FIRST_ACCOUNT = "Jar on the counter. First account, Levi's fed."


def _span(html: str) -> Tag:
    found = _html.resolve_one(html, ui.badge).find("span")
    assert isinstance(found, Tag)
    return found


def _add_account(db: sqlite3.Connection, user_id: int = 1) -> None:
    accounts_repo.create(db, user_id, NewAccount(name="Cash", currency="PLN", opening_balance=0))
    db.commit()


def _announced(db: sqlite3.Connection, user_id: int = 1) -> dict[str, bool]:
    return {
        m.milestone.value: m.announced_at is not None
        for m in starter_repo.list_milestones(db, user_id)
    }


def _toast_sans_icon(response: Response, state: str | None) -> dict[str, object]:
    """Triggers minus ``icon_html``, which must be the current state's badge art (T-MT89)."""
    triggers = _triggers(response)
    toast = dict(triggers["toast"])  # type: ignore[call-overload] # JSON object by contract
    icon = str(toast.pop("icon_html"))
    badge_state = _span(response.text)["data-state"]
    assert f'data-state="{badge_state}"' in icon
    assert state is None or badge_state == state
    assert "rd-starter--badge" in icon
    assert "<svg" in icon
    return {**triggers, "toast": toast}


def _triggers(response: Response) -> dict[str, object]:
    raw = response.headers.get("HX-Trigger")
    return json.loads(raw) if raw else {}


def _assert_empty_listening_slot(response: Response) -> None:
    """Hidden: no badge and no accessible name, but the slot still hears ``starter-changed``."""
    assert _html.count(response.text, ui.badge) == 0
    slot = _html.resolve_one(response.text, ui.badge_slot)
    assert slot.get_text(strip=True) == ""
    assert slot["hx-get"] == "/starter/badge"
    assert slot["hx-trigger"] == "starter-changed from:body"
    assert slot.has_attr("hidden")
    assert not slot.has_attr("aria-label")


def _hide(db: sqlite3.Connection) -> None:
    preferences_svc.set_starter_preferences(db, 1, show=False, name="Levi")
    db.commit()


@covers("GET /starter/badge")
def test_first_badge_launches_silently_and_shows_the_welcome_feed_as_fed(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _add_account(db)
    r = client.get("/starter/badge", headers=HX)
    assert r.status_code == 200
    span = _span(r.text)
    assert span.has_attr("data-fed")
    assert span["data-state"] == "sleepy"  # the welcome feed alone wakes Levi to sleepy
    assert _html.resolve_one(r.text, ui.badge)["aria-label"] == "Levi is sleepy. Open starter"
    assert _triggers(r) == {}  # retroactive unlocks never toast (S1.6)
    assert _announced(db) == {"first_account": True}


@covers("GET /starter/badge")
def test_badge_with_an_unseen_reached_goal_is_rising_and_fed(
    client: TestClient, db: sqlite3.Connection
) -> None:
    client.get("/starter/badge", headers=HX)  # launch on an empty account
    goal = goals_repo.insert_goal(
        db, 1, NewGoal(kind=GoalKind.ENVELOPE, name="Laptop", target_amount=1000, currency="PLN")
    )
    goals_repo.stamp_first_reached(db, 1, goal.id)  # first reach: 40 pts (GOAL_FIRST_POINTS)
    db.commit()
    r = client.get("/starter/badge", headers=HX)
    span = _span(r.text)
    assert span["data-state"] == "rising"  # welcome 10 + goal 40 + first goal 10 >= 58
    assert span.has_attr("data-fed")
    assert _html.resolve_one(r.text, ui.badge)["aria-label"] == "Levi is rising. Open starter"


@covers("GET /starter/badge")
def test_new_milestone_toasts_once_and_stamps_announced_at(
    client: TestClient, db: sqlite3.Connection
) -> None:
    client.get("/starter/badge", headers=HX)  # launch: nothing satisfied yet
    assert _announced(db) == {}
    _add_account(db)
    first = client.get("/starter/badge", headers=HX)
    assert _toast_sans_icon(first, None) == {
        "toast": {"variant": "success", "message": TOAST_FIRST_ACCOUNT, **LINK}
    }
    assert _html.count(first.text, ui.toast) == 0  # no oob markup: app-toast.js builds and arms it
    assert _announced(db) == {"first_account": True}
    second = client.get("/starter/badge", headers=HX)
    assert _triggers(second) == {}
    assert _announced(db) == {"first_account": True}


@covers("GET /starter/badge", "POST /accounts/{account_id}/reconcile")
def test_first_reconciliation_toasts_once_and_a_second_does_not(
    client: TestClient, db: sqlite3.Connection
) -> None:
    client.get("/starter/badge", headers=HX)  # launch
    acct = accounts_repo.create(db, 1, NewAccount(name="Cash", currency="PLN", opening_balance=0))
    db.commit()
    client.get("/starter/badge", headers=HX)  # announces the account milestone
    assert client.post(
        f"/accounts/{acct.id}/reconcile", data={"actual_balance": "10.00"}
    ).is_success
    first = client.get("/starter/badge", headers=HX)
    assert _toast_sans_icon(first, None) == {
        "toast": {"variant": "success", "message": TOAST_BALANCED, **LINK}
    }
    assert _announced(db)["first_reconciliation"] is True
    assert client.post(
        f"/accounts/{acct.id}/reconcile", data={"actual_balance": "20.00"}
    ).is_success
    assert _triggers(client.get("/starter/badge", headers=HX)) == {}


@covers("GET /starter/badge", "POST /starter/checkins")
def test_routine_check_in_feeds_the_badge_without_a_toast(
    client: TestClient, _migrated: Settings
) -> None:
    client.get("/starter/badge", headers=HX)
    day = clock.today_local(_migrated).isoformat()
    assert client.post("/starter/checkins", data={"day": day}, headers=HX).is_success
    r = client.get("/starter/badge", headers=HX)
    assert _span(r.text).has_attr("data-fed")
    assert "toast" not in _triggers(r)


@covers("GET /starter/badge", "GET /starter")
def test_opening_the_drawer_clears_data_fed(client: TestClient, db: sqlite3.Connection) -> None:
    assert _span(client.get("/starter/badge", headers=HX).text).has_attr("data-fed")
    drawer = client.get("/starter", headers=HX)
    assert drawer.status_code == 200
    state = starter_repo.get_state(db, 1)
    assert state is not None and state.last_seen_feed_at is not None
    assert not _span(client.get("/starter/badge", headers=HX).text).has_attr("data-fed")


@covers("GET /starter/badge", "GET /starter")
def test_hidden_starter_badge_is_an_empty_200_without_toast_and_drawer_is_404(
    client: TestClient, db: sqlite3.Connection
) -> None:
    client.get("/starter/badge", headers=HX)
    _hide(db)
    _add_account(db)
    badge = client.get("/starter/badge", headers=HX)
    assert badge.status_code == 200  # not 204: htmx must swap the old badge away
    _assert_empty_listening_slot(badge)
    assert "HX-Trigger" not in badge.headers
    assert _announced(db) == {"first_account": False}  # synced, never announced while hidden
    assert client.get("/starter", headers=HX).status_code == 404
    assert client.get("/starter").status_code == 404


@covers("GET /starter")
def test_drawer_lists_milestones_with_unlock_dates_and_to_try_rows(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    client.get("/starter/badge", headers=HX)
    _add_account(db)
    client.get("/starter/badge", headers=HX)
    r = client.get("/starter", headers=HX)
    assert r.status_code == 200
    assert (
        "HX-Trigger" not in r.headers
    )  # the closing drawer refetches the badge (hx-trigger=close)
    assert (r.headers["HX-Retarget"], r.headers["HX-Reswap"]) == ("#modal-root", "innerHTML")
    root = _html.resolve_one(r.text, ui.drawer).parent
    assert root is not None and root.name == "div"  # dialog.js needs a wrapper, not a root dialog
    setup = _html.texts(r.text, ui.rows(ui.setup_list))
    assert len(setup) == 10
    today = short_date(clock.today_local(_migrated))
    assert setup[0] == f"✓ Jar on the counter · first account {today}"
    assert setup[1] == "○ Own flavour · first own category TO TRY"
    assert setup[9] == "○ Lid locked · add a passkey in security TO TRY"
    assert _html.texts(r.text, ui.rows(ui.achievements_list)) == [
        "○ First loaf · first goal reached TO TRY",
        "○ Within budget · first period within budget TO TRY",
        "○ Nothing to log · first no-spend check-in TO TRY",
        "○ Four good weeks · four healthy weeks in a row TO TRY",
    ]
    assert "GETTING SET UP · 1 OF 10" in _html.page_text(r.text)
    assert "MILESTONES · 0 OF 4" in _html.page_text(r.text)
    feeds = _html.texts(r.text, ui.rows(ui.feeds_list))
    assert feeds[-1] == "+ Meet Levi. today"


@covers("GET /starter", "GET /starter/badge")
def test_other_users_data_never_reaches_the_drawer_or_the_badge(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    seed_other_user(_migrated)
    _add_account(db, OTHER_USER_ID)
    client.get("/starter/badge", headers=HX)
    badge = client.get("/starter/badge", headers=HX)
    assert _triggers(badge) == {}
    drawer = client.get("/starter", headers=HX)
    setup = _html.texts(drawer.text, ui.rows(ui.setup_list))
    assert setup[0] == "○ Jar on the counter · first account TO TRY"
    assert all(row.startswith("○") for row in setup)
    assert _announced(db, 1) == {}
    assert (
        starter_repo.get_state(db, OTHER_USER_ID) is None
    )  # the caller's request never launched B


STARTER_PREFS = "/settings/preferences/starter"


@covers("GET /starter/badge", "POST /settings/preferences/starter")
def test_switching_the_starter_off_empties_the_badge_refetch_and_the_page(
    client: TestClient, db: sqlite3.Connection
) -> None:
    assert _html.count(client.get("/today").text, ui.badge) == 1
    saved = client.post(STARTER_PREFS, data={"starter_name": "Levi"}, headers=HX)  # box unchecked
    assert saved.status_code == 200
    refetch = client.get("/starter/badge", headers=HX)
    assert refetch.status_code == 200
    _assert_empty_listening_slot(refetch)
    assert _html.count(client.get("/today").text, ui.badge) == 0


@covers("GET /starter/badge", "POST /settings/preferences/starter")
def test_renaming_the_starter_to_bob_renames_the_badge_label(client: TestClient) -> None:
    saved = client.post(
        STARTER_PREFS, data={"show_starter": "on", "starter_name": "Bob"}, headers=HX
    )
    assert saved.status_code == 200
    refetch = client.get("/starter/badge", headers=HX)
    label = str(_html.resolve_one(refetch.text, ui.badge)["aria-label"])
    assert label.startswith("Bob is ")
    assert label.endswith(". Open starter")


@covers("POST /settings/preferences/starter")
def test_starter_save_sends_the_toast_and_starter_changed_together(client: TestClient) -> None:
    saved = client.post(
        STARTER_PREFS, data={"show_starter": "on", "starter_name": "Bob"}, headers=HX
    )
    assert saved.status_code == 200
    triggers = _triggers(saved)
    assert triggers["starter-changed"] is True
    assert triggers["toast"] == {"variant": "success", "message": "Starter saved"}
