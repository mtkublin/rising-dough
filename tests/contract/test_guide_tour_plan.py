"""Contract tests for the page tours of the Plan year, analytics and goals tabs and a goal's
detail page (#351, ADR-0192)."""

from __future__ import annotations

import sqlite3

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from budget_planner.config import Settings
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.domain.goals import GoalKind, NewGoal
from budget_planner.repositories import categories as categories_repo, goals as goals_repo
from tests.contract.conftest import covers
from tests.contract.web_helpers_t_ut04b import OTHER_USER_ID, seed_other_user
from tests.ui_map import _html
from tests.ui_map.locator import by_id, role

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db

HX = {"HX-Request": "true"}
CARD = by_id("guide-card")
TOUR_ROW = role("menuitem", "tour this page").inside(by_id("help-sheet"))
_TABLES = ("guide_state", "guide_steps", "audit_log", "goals")

YEAR = "/plan?tab=year"
ANALYTICS = "/plan?tab=analytics"
GOALS = "/plan?tab=goals"

YEAR_LINES = [
    "1 The year. Step to last year or next.",
    "2 A month. Click it to change that month's amount, like more for gifts in December.",
    "3 The marks. Plain is every month (default). ↻ is every month of that name. • is this "
    "month only.",
    "4 No budget yet. Expense categories without an amount.",
]
ANALYTICS_LINES = [
    "1 Range. month is the current period; year to date and 12 months follow calendar months.",
    "2 By category. What each category took, biggest first.",
    "3 In vs out. Income and spending, month by month. The current month is marked.",
    "4 Largest items. The single entries that moved the period most.",
]
GOALS_LINES = [
    "1 New goal. A target, an optional date, and the accounts that hold it.",
    "2 A goal. Open it for its history, pace and where the money sits.",
    "3 The \u22ee menu. Set aside moves money onto the goal from an account; release frees it. "
    "Edit, reorder, archive or delete here too.",
    "4 The shelf. One loaf for every goal you've reached. It stays when you archive the goal.",
    "5 Archived. Goals you put away; bring one back from its menu.",
]
DETAIL_LINES = [
    "1 How far. Set aside so far, against the target.",
    "2 Held in. Which accounts the money sits in. It stays there; the goal only earmarks it.",
    "3 Pace. What a month needs to hit the date, and how you're doing.",
    "4 History. Every time you set money aside or released it. Fix or delete one from its menu.",
    "5 Set aside, release, edit, archive. To delete a goal, use its \u22ee menu on Goals.",
]


def _snapshot(db: sqlite3.Connection) -> tuple[list[tuple[object, ...]], ...]:
    return tuple(
        [tuple(r) for r in db.execute(f"SELECT * FROM {t} ORDER BY 1, 2").fetchall()]  # noqa: S608  # fixed table names
        for t in _TABLES
    )


def _pins(body: str) -> dict[str, str]:
    """Slot number -> the element's tag name, for every `data-guide-pin` on the page."""
    soup = BeautifulSoup(body, "html.parser")
    return {
        str(el["data-guide-pin"]): el.name
        for el in soup.select("[data-guide-pin]")
        if el.find_parent("dialog") is None  # the overlays' slots are the overlay tours' (#599)
    }


def _lines(body: str) -> list[str]:
    soup = BeautifulSoup(body, "html.parser")
    return [" ".join(li.get_text(" ").split()) for li in soup.select("#guide-card ol li")]


def _goal(db: sqlite3.Connection, name: str, *, user_id: int = 1, archived: bool = False) -> int:
    goal = goals_repo.insert_goal(
        db,
        user_id,
        NewGoal(kind=GoalKind.ENVELOPE, name=name, target_amount=100000, currency="PLN"),
    )
    if archived:
        db.execute("UPDATE goals SET archived_at = '2026-01-01 00:00:00' WHERE id = ?", (goal.id,))
    db.commit()
    return goal.id


@pytest.mark.parametrize(
    ("page", "step", "title", "lines"),
    [
        (YEAR, "plan_year", "The whole year's budget", YEAR_LINES),
        (ANALYTICS, "plan_analytics", "Where it went", ANALYTICS_LINES),
        (GOALS, "plan_goals", "What you're saving for", GOALS_LINES),
        ("/goals/7", "goal_detail", "One goal up close", DETAIL_LINES),
    ],
)
@covers("GET /guide/tour")
def test_tour_card_has_the_exact_lines_and_writes_nothing(
    client: TestClient,
    db: sqlite3.Connection,
    *,
    page: str,
    step: str,
    title: str,
    lines: list[str],
) -> None:
    before = _snapshot(db)
    resp = client.get("/guide/tour", params={"page": page}, headers=HX)
    assert resp.status_code == 200
    assert _html.exists(resp.text, CARD)
    assert f'data-guide-step="{step}"' in resp.text
    assert title in _html.all_text(resp.text, CARD)
    assert _lines(resp.text) == lines
    assert f'href="{page}"' in resp.text  # the done link returns to the page itself
    assert _snapshot(db) == before


@covers("GET /guide/tour")
def test_goal_tour_needs_a_numeric_goal_id(client: TestClient) -> None:
    assert client.get("/guide/tour", params={"page": "/goals/new"}).status_code == 404
    assert client.get("/guide/tour", params={"page": "/goals/7/edit"}).status_code == 404
    assert client.get("/guide/tour", params={"page": "/plan?tab=other"}).status_code == 404


@covers("GET /plan")
def test_year_page_has_the_tour_row_and_its_slots(
    client: TestClient, db: sqlite3.Connection
) -> None:
    budgeted = categories_repo.create(
        db, 1, NewCategory(name="Eating out", direction=Direction.EXPENSE)
    )
    categories_repo.create(db, 1, NewCategory(name="Rent", direction=Direction.EXPENSE))
    db.commit()
    client.post(f"/budget/defaults/{budgeted.id}", data={"amount": "300"})
    body = client.get(YEAR).text
    assert _html.exists(body, TOUR_ROW)
    assert _pins(body) == {"1": "div", "2": "a", "3": "ul", "4": "details"}
    assert len(BeautifulSoup(body, "html.parser").select("a[data-guide-pin]")) == 1  # one cell


@covers("GET /plan")
def test_analytics_page_has_the_tour_row_and_its_slots(client: TestClient) -> None:
    body = client.get(ANALYTICS).text
    assert _html.exists(body, TOUR_ROW)
    assert _pins(body) == {"1": "div", "2": "section", "3": "section", "4": "section"}


@covers("GET /plan")
def test_goals_page_has_the_tour_row_and_its_slots(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _goal(db, "Vacation")
    _goal(db, "Laptop")
    _goal(db, "Old bike", archived=True)
    body = client.get(GOALS).text
    assert _html.exists(body, TOUR_ROW)
    assert _pins(body) == {
        "1": "a",
        "2": "a",
        "3": "button",
        "4": "section",
        "5": "details",
        "6": "span",
    }
    soup = BeautifulSoup(body, "html.parser")
    assert len(soup.select(".rd-goal-row__name[data-guide-pin]")) == 1  # the first goal only
    amounts = soup.select(".rd-goal-row__amount[data-guide-pin='6']")
    assert len(amounts) == 1  # not the second goal, not the archived one
    assert amounts[0].find_parent(class_="rd-goal-row") is not None
    assert len(soup.select("[data-guide-pin='6']")) == 1


@covers("GET /plan")
def test_goals_page_without_goals_pins_only_the_shelf(client: TestClient) -> None:
    assert _pins(client.get(GOALS).text) == {"4": "section"}


@covers("GET /goals/{goal_id}")
def test_goal_detail_has_the_tour_row_and_its_slots(
    client: TestClient, db: sqlite3.Connection
) -> None:
    goal_id = _goal(db, "Vacation")
    body = client.get(f"/goals/{goal_id}").text
    assert _html.exists(body, TOUR_ROW)
    assert _pins(body) == {"1": "p", "2": "div", "3": "p", "4": "section", "5": "div"}


@covers("GET /plan")
def test_another_users_goals_get_no_slot(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    seed_other_user(_migrated)
    _goal(db, "Theirs", user_id=OTHER_USER_ID)
    body = client.get(GOALS).text
    assert "Theirs" not in _html.page_text(body)
    assert "2" not in _pins(body)


def _done_href(body: str) -> str:
    link = BeautifulSoup(body, "html.parser").select_one("#guide-card a[href]")
    assert link is not None
    return str(link["href"])


@covers("GET /guide/tour", "GET /goals/{goal_id}")
def test_goal_detail_menu_row_and_done_link_use_the_real_page(
    client: TestClient, db: sqlite3.Connection
) -> None:
    goal_id = _goal(db, "Vacation")
    row = BeautifulSoup(client.get(f"/goals/{goal_id}").text, "html.parser").select_one(
        '#help-sheet [role="menuitem"][hx-get]'
    )
    assert row is not None
    assert row["hx-get"] == f"/guide/tour?page=/goals/{goal_id}"
    resp = client.get("/guide/tour", params={"page": f"/goals/{goal_id}"}, headers=HX)
    assert _done_href(resp.text) == f"/goals/{goal_id}"


@covers("GET /guide/tour")
def test_analytics_done_link_keeps_the_period(client: TestClient) -> None:
    page = "/plan?tab=analytics&year=2026&month=11"
    resp = client.get("/guide/tour", params={"page": page}, headers=HX)
    assert resp.status_code == 200
    assert _done_href(resp.text) == page


@pytest.mark.parametrize("page", ["//evil.example/plan?tab=year", "https://evil.example/today"])
@covers("GET /guide/tour")
def test_tour_page_must_be_a_same_site_path(client: TestClient, page: str) -> None:
    assert client.get("/guide/tour", params={"page": page}).status_code == 404
