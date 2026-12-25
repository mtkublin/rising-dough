"""Bakery shelf on Plan > Goals (T-GS19, G1.13): the real tab, routes and toast.

Bodies are read only through ``tests.ui_map`` locators. The suite clock is 2026-11-21.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.goals import GoalKind, NewGoal
from budget_planner.domain.shelf import loaf_shape
from budget_planner.repositories import accounts as accounts_repo, goals as goals_repo
from budget_planner.services import shelf as shelf_svc
from tests.contract.web_helpers_t_ut04b import OTHER_USER_ID, seed_other_user
from tests.contract.web_helpers_t_ut04e import HX
from tests.ui_map import _html
from tests.ui_map.locator import by_id, role

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, raw_client, anon_client, db
pytestmark = pytest.mark.usefixtures("pinned_default_clock")  # dates are relative to 2026-11-21

LOAVES = role("list", "Loaves", exact=True)
LOAF_BUTTONS = role("button").inside(LOAVES)
TITLE = by_id("shelf-h")
VACATION = role("button", "Vacation, reached 14 nov 2026", exact=True)
WEDDING = role("button", "Wedding gift, reached 02 sep 2026", exact=True)
BAKED = role("button", "Vacation, reached 21 nov 2026", exact=True)
NEW_CLASS = "rd-shelf__loaf--new"


def _goal(
    db: sqlite3.Connection,
    name: str,
    *,
    color: str | None = "orange",
    user_id: int = 1,
    target: int = 600_000,
    reached: str | None = None,
) -> int:
    goal = goals_repo.insert_goal(
        db,
        user_id,
        NewGoal(
            kind=GoalKind.ENVELOPE,
            name=name,
            target_amount=target,
            currency="PLN",
            deadline=None,
            color=color,
        ),
    )
    if reached:
        db.execute("UPDATE goals SET first_reached_at = ? WHERE id = ?", (reached, goal.id))
    db.commit()
    return goal.id


def _seed_shelf(db: sqlite3.Connection) -> dict[str, int]:
    ids = {
        "vacation": _goal(db, "Vacation", reached="2026-11-14T10:00:00Z"),
        "wedding": _goal(db, "Wedding gift", color="pink", reached="2026-09-02T08:00:00Z"),
        "gone": _goal(db, "Deleted trip", reached="2026-10-01T08:00:00Z"),
        "open": _goal(db, "New laptop"),
    }
    db.execute(
        "UPDATE goals SET archived_at = '2026-09-12T08:00:00Z' WHERE id = ?", (ids["wedding"],)
    )
    db.execute("UPDATE goals SET deleted_at = '2026-10-02T08:00:00Z' WHERE id = ?", (ids["gone"],))
    db.commit()
    return ids


def _buttons(html: str) -> list[str]:
    return [str(el.get("aria-label")) for el in _html.resolve(html, LOAF_BUTTONS)]


def _tab(client: TestClient) -> str:
    r = client.get("/plan?tab=goals")
    assert r.status_code == 200
    return r.text


def test_seed_shelf_has_two_loaves_with_their_dates_and_shapes(
    client: TestClient, db: sqlite3.Connection
) -> None:
    ids = _seed_shelf(db)
    html = _tab(client)
    assert _html.text_of(html, TITLE) == "Bakery shelf"
    assert "2 loaves" in _html.page_text(html)
    assert _buttons(html) == ["Vacation, reached 14 nov 2026", "Wedding gift, reached 02 sep 2026"]
    vacation = _html.resolve_one(html, VACATION)
    assert (vacation["data-shape"], vacation["data-goal-color"]) == (
        loaf_shape(ids["vacation"]),
        "orange",
    )
    assert _html.resolve_one(html, WEDDING)["data-goal-color"] == "pink"
    assert "Vacation · 14 nov 2026" in _html.page_text(html)
    assert "Wedding gift · 02 sep 2026" in _html.page_text(html)


def test_a_soft_deleted_reached_goal_has_no_loaf_and_an_archived_one_keeps_it(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed_shelf(db)
    labels = _buttons(_tab(client))
    assert not any(label.startswith("Deleted trip") for label in labels)
    assert any(label.startswith("Wedding gift") for label in labels)
    assert not any(label.startswith("New laptop") for label in labels)


def test_a_second_users_loaves_are_not_on_my_shelf(
    client: TestClient, db: sqlite3.Connection, settings: Settings
) -> None:
    seed_other_user(settings)
    _goal(db, "Foreign", user_id=OTHER_USER_ID, reached="2026-11-01T08:00:00Z")
    assert _buttons(_tab(client)) == []


def test_empty_shelf_copy(client: TestClient) -> None:
    html = _tab(client)
    assert _buttons(html) == []
    text = _html.page_text(html)
    assert "The shelf is ready. Reach a goal and its loaf comes out here." in text
    assert "nothing baked yet" in text
    assert "0 loaves" not in text


def test_22_loaves_go_on_two_shelves(client: TestClient, db: sqlite3.Connection) -> None:
    for n in range(22):
        _goal(db, f"Goal {n:02d}", reached=f"2026-11-{n + 1:02d}T08:00:00Z")
    html = _tab(client)
    assert len(_buttons(html)) == 22
    assert len(_html.resolve(html, LOAVES)) == 2
    assert "22 loaves" in _html.page_text(html)


def _account(db: sqlite3.Connection) -> int:
    account = accounts_repo.create(
        db, 1, NewAccount(name="Main", currency="PLN", opening_balance=2_000_000)
    )
    db.commit()
    return account.id


def _toast(response: Response) -> dict[str, str]:
    toast: dict[str, str] = json.loads(response.headers["HX-Trigger"])["toast"]
    return toast


def _triggers(response: Response) -> dict[str, object]:
    triggers: dict[str, object] = json.loads(response.headers["HX-Trigger"])
    return triggers


def _allocate(client: TestClient, goal_id: int, account_id: int, amount: str) -> Response:
    return client.post(
        f"/goals/{goal_id}/allocate",
        data={"account_id": str(account_id), "amount": amount, "op_date": "2026-11-20"},
        headers=HX,
    )


def _stamped(db: sqlite3.Connection, goal_id: int) -> str | None:
    row = db.execute("SELECT first_reached_at FROM goals WHERE id = ?", (goal_id,)).fetchone()
    return None if row[0] is None else str(row[0])


def test_first_reach_bakes_a_loaf_once_with_the_loaf_baked_toast(
    client: TestClient, db: sqlite3.Connection
) -> None:
    gid = _goal(db, "Vacation")
    acct = _account(db)

    below = _allocate(client, gid, acct, "5000.00")
    assert below.status_code == 200
    assert _triggers(below) == {"today-stale": True, "starter-changed": True}
    assert "Set aside 5,000.00 PLN for Vacation from Main" in _html.page_text(below.text)
    assert _buttons(_tab(client)) == []
    assert _stamped(db, gid) is None

    first = _allocate(client, gid, acct, "1000.00")
    assert _toast(first) == {
        "variant": "success",
        "message": "Vacation reached. Loaf baked.",
        "action_url": "/plan?tab=goals#shelf-h",
        "action_label": "see the shelf",
    }
    stamped = _stamped(db, gid)
    assert stamped is not None

    assert NEW_CLASS in _html.resolve_one(_tab(client), BAKED)["class"]

    again = _allocate(client, gid, acct, "100.00")
    assert _triggers(again) == {"today-stale": True, "starter-changed": True}
    assert "Set aside 100.00 PLN for Vacation from Main" in _html.page_text(again.text)
    assert _stamped(db, gid) == stamped

    later = datetime.fromisoformat(stamped.replace("Z", "+00:00")) + timedelta(minutes=5)
    with clock.frozen(later.astimezone(UTC)):
        settled = _html.resolve_one(_tab(client), BAKED)
    assert NEW_CLASS not in settled["class"]


def test_new_loaf_window_boundary_is_exact(db: sqlite3.Connection) -> None:
    now = datetime(2026, 12, 12, 12, 0, 0, tzinfo=UTC)
    for seconds in (9, 10, 11):
        at = (now - timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%SZ")
        _goal(db, f"Loaf {seconds}", reached=at)
    flags = {loaf.name: loaf.is_new for loaf in shelf_svc.shelf(db, 1, now=now, tz="Europe/Warsaw")}
    assert flags == {"Loaf 9": True, "Loaf 10": False, "Loaf 11": False}
