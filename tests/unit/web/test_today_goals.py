"""Today goals slot: top goals, the set-aside line, the invite and no Levi (T-GS08, G1.9).

Bodies are read through ``tests.ui_map``; amounts and percents are the service values
(``goal_views``) for the same data. The handoff names resolve over the goals-starter pages.
"""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from budget_planner.config import Settings
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.goal_projection import ProjectionStatus
from budget_planner.domain.goals import Goal, GoalKind, NewGoalAllocation
from budget_planner.repositories import accounts, goal_allocations
from budget_planner.services import goal_views, goals
from tests.ui_map import _html, today
from tests.ui_map.locator import Locator, role
from tests.ui_map.mockup import today as mockup_today
from tests.ui_map.mockup_routes import GOALS_ROOT

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, db, settings
pytestmark = pytest.mark.usefixtures("pinned_default_clock")  # dates are relative to 2026-11-21

USER = 1
OTHER = 2
DAY = date(2026, 11, 21)  # the suite clock (tests/conftest.py DEFAULT_TEST_NOW)
_PAGES = GOALS_ROOT / "pages" / "today"


def _goal(
    conn: sqlite3.Connection,
    name: str,
    target: int,
    *,
    user_id: int = USER,
    kind: GoalKind = GoalKind.ENVELOPE,
    deadline: date | None = None,
) -> Goal:
    return goals.create_goal(
        conn,
        user_id,
        kind=kind,
        name=name,
        target_amount=target,
        currency="PLN",
        deadline=deadline,
        color=None,
        note=None,
        today=DAY,
    )


def _seed_sample(conn: sqlite3.Connection) -> None:
    """71,400.00 PLN net worth; 25,000.00 PLN set aside over three envelopes."""
    main = accounts.create(
        conn, USER, NewAccount(name="Main", currency="PLN", opening_balance=7_140_000)
    )
    held = (
        (
            _goal(conn, "Vacation", 800_000, deadline=DAY + timedelta(days=200)),
            930_000,
            DAY - timedelta(days=20),
        ),
        (_goal(conn, "Emergency fund", 2_000_000), 1_200_000, DAY - timedelta(days=60)),
        (_goal(conn, "New laptop", 600_000), 370_000, DAY - timedelta(days=10)),
    )
    _goal(
        conn,
        "100k net worth",
        10_000_000,
        kind=GoalKind.NET_WORTH,
        deadline=DAY + timedelta(days=365),
    )
    for goal, amount, day in held:
        goal_allocations.insert(
            conn,
            USER,
            NewGoalAllocation(goal_id=goal.id, account_id=main.id, op_date=day, amount=amount),
        )


def _today(client: TestClient) -> str:
    response = client.get("/today")
    assert response.status_code == 200
    assert _html.count(response.text, today.hero) == 1  # signed in: the Today page, not the login
    return response.text


def _row_text(body: str, name: str) -> str:
    return " ".join(_html.text_of(body, today.goal_row(name)).split())


def test_card_lists_top_three_with_service_values(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed_sample(db)
    body = _today(client)
    card = goal_views.today_goals(db, USER, DAY, Settings(_env_file=None))
    assert [v.goal.name for v in card.goals] == ["Vacation", "Emergency fund", "New laptop"]
    assert _html.count(body, today.goals_card) == 1
    assert _row_text(body, "Vacation") == "Vacation ██████████ 116% ✓ reached"
    for view in card.goals:
        assert f" {view.percent}% " in _row_text(body, view.goal.name)
    assert " ".join(_html.text_of(body, today.goals_all_link).split()) == "all 4 →"
    assert _html.count(body, today.goal_row("100k net worth")) == 0  # the fourth is off the card
    assert _html.count(body, today.invite_heading) == 0


def test_reached_status_carries_the_accent_class(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed_sample(db)
    body = _today(client)
    link = _html.resolve_one(body, today.goal_row("Vacation"))
    status = [s for s in link.find_all("span") if "reached" in s.get_text()]
    assert [s.get("class") for s in status] == [["rd-today-goals__status", "rd-now"]]
    other = _html.resolve_one(body, today.goal_row("Emergency fund"))
    assert all("rd-now" not in (s.get("class") or []) for s in other.find_all("span"))


def test_statuses_follow_the_service_verdicts(client: TestClient, db: sqlite3.Connection) -> None:
    _seed_sample(db)
    body = _today(client)
    card = goal_views.today_goals(db, USER, DAY, Settings(_env_file=None))
    words = {
        ProjectionStatus.REACHED: "✓ reached",
        ProjectionStatus.ON_TRACK: "● on track",
        ProjectionStatus.BEHIND: "◐ behind",
        ProjectionStatus.NO_RECENT_SAVING: "○ no recent saving",
    }
    for view in card.goals:
        if view.status is ProjectionStatus.ESTIMATE:
            assert view.eta is not None
            expected = f"→ {view.eta:%b}".lower() + f" {view.eta.year}"
        else:
            expected = words[view.status]
        assert _row_text(body, view.goal.name).endswith(f"{view.percent}% {expected}")
    assert _row_text(body, "Emergency fund") == "Emergency fund ██████ ░░░░ 60% → jan 2027"
    assert _row_text(body, "New laptop") == "New laptop ██████ ░░░░ 61% → jan 2027"
    # No deadline and a pace: the estimate month, not a verdict (laptop and emergency fund).
    assert {v.goal.name: v.status for v in card.goals}["Vacation"] is ProjectionStatus.REACHED


def test_net_worth_panel_shows_set_aside(client: TestClient, db: sqlite3.Connection) -> None:
    _seed_sample(db)
    card = goal_views.today_goals(db, USER, DAY, Settings(_env_file=None))
    assert card.set_aside_base == 2_500_000
    text = " ".join(_html.text_of(_today(client), today.set_aside).split())
    assert text == "25,000.00 set aside for goals"


def test_no_goals_shows_the_invite(client: TestClient) -> None:
    body = _today(client)
    assert _html.count(body, today.invite_heading) == 1
    link = _html.resolve_one(body, today.new_goal_link)
    assert link["href"] == "/goals/new"
    assert link["hx-get"] == "/goals/new"
    assert link["hx-target"] == "#modal-root"
    assert _html.count(body, today.goals_all_link) == 0
    assert _html.count(body, today.set_aside) == 0


@pytest.mark.parametrize("seeded", [False, True])
def test_levi_card_is_drawn_once_on_today(
    client: TestClient, db: sqlite3.Connection, seeded: bool
) -> None:
    # T-GS17 draws the Levi card; release one's "no Levi" rule no longer holds.
    if seeded:
        _seed_sample(db)
    body = _today(client)
    assert _html.count(body, role("heading", "Levi")) == 1


def test_other_users_goals_are_absent(client: TestClient, db: sqlite3.Connection) -> None:
    db.execute("INSERT INTO users(id, name) VALUES (?, 'other')", (OTHER,))
    _goal(db, "Secret boat", 100_000, user_id=OTHER)
    body = _today(client)
    assert _html.count(body, today.goal_row("Secret boat")) == 0
    assert _html.count(body, today.invite_heading) == 1


def _page(name: str) -> str:
    return (_PAGES / name).read_text(encoding="utf-8")


def test_handoff_names_resolve_on_the_goals_starter_pages() -> None:
    hidden = _page("today--starter-hidden.html")
    assert _html.count(hidden, mockup_today.goals_card) == 1
    assert " ".join(_html.text_of(hidden, mockup_today.goals_all_link).split()) == "all 4 →"
    for name in ("Emergency fund", "Vacation", "100k net worth"):
        loc: Locator = mockup_today.goal_row(name)
        assert _html.count(hidden, loc) == 1, name
    assert _html.count(_page("today--no-goals.html"), mockup_today.new_goal_link) == 1
