"""Guide steps 13 to 15: the ripple tour, the goal step and the Today finish (#348, #775)."""

from __future__ import annotations

import sqlite3

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from budget_planner.config import Settings
from budget_planner.domain.goals import GoalKind, NewGoal
from budget_planner.repositories import goals as goals_repo
from budget_planner.services import preferences as preferences_svc
from tests.contract.conftest import covers
from tests.contract.web_helpers_t_ut04b import OTHER_USER_ID, seed_other_user

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db
pytestmark = pytest.mark.usefixtures("pinned_default_clock")  # 2026-11-21

HX_BUDGET = {"HX-Request": "true", "HX-Current-URL": "https://testserver/plan?tab=budget"}
HX_FORECAST = {"HX-Request": "true", "HX-Current-URL": "https://testserver/plan?tab=forecast"}
HX_GOALS = {"HX-Request": "true", "HX-Current-URL": "https://testserver/plan?tab=goals"}
HX_TODAY = {"HX-Request": "true", "HX-Current-URL": "https://testserver/today"}
GOAL_CANCELLED = "Closed without saving. Press new goal when you're ready."
# the v2 step cards (#778, wording v5)
SPENT_LINE = "1 Spent. Money spent this period in budgeted categories."
COMMITTED_LINE = (
    "2 Committed. Bills and planned items due this period, or overdue, that you haven't "
    "promoted. They lower what's left now."
)
LEFT_LINE = "3 Left. Budget minus spent and committed. Today splits it over the days left."
FORECAST_LINES = [
    "1 The projection assumes your bills and planned items happen, and every budget is spent "
    "in full.",
    "2 Each tooth runs from one pay to the next: spending pulls the line down, income lifts it.",
]
GOALS_LINE = "Goals. Your top three, and how far each one has come."
UPCOMING_LINE = (
    "Upcoming. Your pay, bills and planned items in the next 30 days. Switch to 7 days or all."
)
TODAY_LINES = [
    "1 Per day. What's left in your budget, split over the days until payday.",
    "2 The period bar. Where you are in this period.",
    "3 Can I afford it? Type an amount for your new per-day figure. It warns you if it would "
    "use money set aside for a goal.",
    "4 Levi. Fed when you log, set money aside and reconcile. Nothing to log today? Press "
    "nothing to log today and the day still counts.",
    f"5 {GOALS_LINE}",
    f"6 {UPCOMING_LINE}",
]


def _guide_on(db: sqlite3.Connection, step: str, user_id: int = 1) -> None:
    db.execute(
        "INSERT INTO guide_state (user_id, status, current_step, scope, version)"
        " VALUES (?, 'in_progress', ?, 'all', 1)"
        " ON CONFLICT (user_id) DO UPDATE SET"
        " status = 'in_progress', current_step = excluded.current_step",
        (user_id, step),
    )
    db.commit()


def _steps(db: sqlite3.Connection, user_id: int, *keys: str) -> list[tuple[str, str, bool]]:
    rows = db.execute(
        "SELECT step, status, done_at IS NOT NULL FROM guide_steps WHERE user_id = ? ORDER BY step",
        (user_id,),
    ).fetchall()
    return [(r[0], r[1], bool(r[2])) for r in rows if r[0] in keys]


def _soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "html.parser")


def _text(html: str, selector: str) -> str:
    found = _soup(html).select_one(selector)
    assert found is not None, selector
    return " ".join(found.get_text(" ", strip=True).split())


def _lines(html: str) -> list[str]:
    return [
        " ".join(li.get_text(" ", strip=True).split())
        for li in _soup(html).select(".rd-guide-pins li")
    ]


def _pins(html: str) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for el in _soup(html).select("main [data-guide-pin]"):
        found.setdefault(str(el["data-guide-pin"]), []).append(el.name)
    return found


def _labels(html: str) -> list[str]:
    return [b.get_text(strip=True) for b in _soup(html).select(".rd-guide-card__nav button")]


def _seed(client: TestClient) -> None:
    assert client.post(
        "/accounts",
        data={"name": "mBank Checking", "currency": "PLN", "opening_balance": "1000.00"},
    ).is_success


def _goal_form(**over: str) -> dict[str, str]:
    base = {
        "kind": "envelope",
        "name": "Emergency fund",
        "target_amount": "5000.00",
        "currency": "PLN",
        "deadline": "",
        "color": "",
        "note": "",
    }
    return base | over


@covers("GET /plan", "GET /guide/card")
def test_the_ripple_card_pins_spent_committed_left_and_has_no_next(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _guide_on(db, "ripple")
    body = client.get("/plan?tab=budget").text
    assert _pins(body) == {"1": ["span"], "2": ["span", "span"], "3": ["p"]}
    card = client.get("/guide/card", headers=HX_BUDGET).text
    assert _lines(card) == [SPENT_LINE, COMMITTED_LINE, LEFT_LINE]
    assert _labels(card) == ["back", "skip"]  # the forecast tab is the only way on
    assert 'data-guide-ring="tab:forecast"' in card
    assert 'data-guide-target="tab:forecast"' in body
    assert _steps(db, 1, "ripple") == []  # looking at the budget ticks nothing


@covers("GET /plan")
def test_the_budget_tour_keeps_its_own_slots_while_another_step_runs(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _guide_on(db, "budget")
    assert _pins(client.get("/plan?tab=budget").text) == {"1": ["button"]}  # the period picker


@covers("GET /plan", "GET /guide/card")
def test_opening_the_forecast_records_step_10_and_shows_the_forecast_tour(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _guide_on(db, "ripple")
    body = client.get("/plan?tab=forecast").text
    assert _steps(db, 1, "ripple") == [("ripple", "done", True)]
    assert _pins(body) == {"1": ["p"], "2": ["figure"]}
    card = client.get("/guide/card", headers=HX_FORECAST).text
    assert _lines(card) == FORECAST_LINES
    assert _labels(card) == ["back", "skip", "next: Goals"]
    assert _text(card, ".rd-guide-card__title") == "The ripple"


@covers("GET /plan")
def test_the_forecast_records_nothing_on_another_step_or_another_user(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    seed_other_user(_migrated)
    _guide_on(db, "entry")
    _guide_on(db, "ripple", user_id=OTHER_USER_ID)
    client.get("/plan?tab=forecast")
    assert _steps(db, 1, "ripple") == []
    assert _steps(db, OTHER_USER_ID, "ripple") == []


@covers("POST /goals", "POST /goals/{goal_id}/allocate", "GET /guide/card")
def test_the_first_goal_ticks_step_11_and_the_card_says_what_was_set_aside(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(client)
    _guide_on(db, "goal")
    card = client.get("/guide/card", headers=HX_GOALS).text
    assert _lines(card) == ["○ create a goal", "○ set money aside optional"]
    assert 'data-guide-ring="new-goal"' in card
    assert 'data-guide-target="new-goal"' in client.get("/plan?tab=goals").text
    assert _text(card, "[data-guide-cancelled]") == GOAL_CANCELLED

    assert client.post("/goals", data=_goal_form()).status_code == 200
    assert _steps(db, 1, "goal") == [("goal", "done", True)]
    goal_id = int(db.execute("SELECT id FROM goals").fetchone()[0])
    account = int(db.execute("SELECT id FROM accounts").fetchone()[0])
    assert client.post(
        f"/goals/{goal_id}/allocate",
        data={"account_id": str(account), "amount": "500.00", "op_date": "2026-11-21"},
    ).is_success

    card = client.get("/guide/card", headers=HX_GOALS).text
    assert _lines(card) == [
        "✓ create a goal Emergency fund",
        "✓ set money aside 500.00",
        "1 Emergency fund. How far you are toward 5,000.00 PLN. Open it for history and pace.",
        "2 Set aside. 500.00 so far. Release frees it again.",
    ]
    assert (
        "500.00 in mBank Checking is set aside for Emergency fund. Accounts shows it as set "
        "aside; the rest is free."
    ) in _text(card, ".rd-guide-card__body")
    assert _labels(card)[-1] == "next: Today"
    assert _text(card, '[data-testid="guide-fed"]') == (
        "Something to rise for · Set aside · Levi is fed"
    )


@covers("POST /goals")
def test_a_refused_goal_ticks_nothing_and_a_second_users_goal_does_not_count(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    _guide_on(db, "goal")
    seed_other_user(_migrated)
    goals_repo.insert_goal(
        db,
        OTHER_USER_ID,
        NewGoal(kind=GoalKind.ENVELOPE, name="Theirs", target_amount=10000, currency="PLN"),
    )
    db.commit()
    client.post("/goals", data=_goal_form(name="", target_amount="0"))
    assert db.execute("SELECT COUNT(*) FROM goals WHERE user_id = 1").fetchone()[0] == 0
    assert _steps(db, 1, "goal") == []
    assert _steps(db, OTHER_USER_ID, "goal") == []


@covers("GET /today", "GET /guide/card")
def test_the_today_tour_pins_six_slots_and_five_without_the_starter(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _guide_on(db, "today")
    slots = _pins(client.get("/today").text)
    assert sorted(slots) == ["1", "2", "3", "4", "5", "6"]
    # Levi, Goals and Upcoming pin their heading rows, not the whole tall section
    assert [slots[n] for n in ("4", "5", "6")] == [["div"], ["div"], ["div"]]
    card = client.get("/guide/card", headers=HX_TODAY).text
    assert _lines(card) == TODAY_LINES
    assert _labels(card) == ["back", "skip", "finish"]

    preferences_svc.set_starter_preferences(db, 1, show=False, name="Levi")
    db.commit()
    slots = _pins(client.get("/today").text)
    assert sorted(slots) == ["1", "2", "3", "4", "5"]
    assert [slots[n] for n in ("4", "5")] == [["div"], ["div"]]
    card = client.get("/guide/card", headers=HX_TODAY).text
    assert _lines(card) == [*TODAY_LINES[:3], f"4 {GOALS_LINE}", f"5 {UPCOMING_LINE}"]


@covers("POST /guide/finish", "GET /guide/card")
def test_finish_shows_the_summary_and_closes_the_run(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(client)
    client.post("/goals", data=_goal_form())
    _guide_on(db, "today")
    resp = client.post("/guide/finish", headers=HX_TODAY)
    assert resp.status_code == 200
    assert "guide-changed" in resp.headers["HX-Trigger"]
    row = db.execute(
        "SELECT status, current_step, version, finished_at IS NOT NULL FROM guide_state"
        " WHERE user_id = 1"
    ).fetchone()
    assert tuple(row) == ("finished", None, 2, 1)  # finishing stores GUIDE_VERSION 2
    # v2: no theme row, the theme and Levi's name are set in the welcome (#775)
    assert _lines(resp.text) == [
        "✓ mBank Checking accounts",
        "○ categories settings",
        "○ an entry, a transfer, your pay, a bill ledger",
        "○ a planned item ledger",
        "○ a budget plan",
        "✓ Emergency fund goals",
    ]
    assert _text(resp.text, ".rd-guide-card__title") == "You're set up."
    assert _text(resp.text, ".rd-guide-card__body > p") == (
        "From here on, log what you spend and check Today before you buy."
    )
    assert _text(resp.text, ".rd-guide-card__step") == "guide · done"
    assert [a.get_text() for a in _soup(resp.text).select(".rd-guide-card__actions a")] == ["done"]
    assert client.get("/guide/card", headers=HX_TODAY).status_code == 204  # no card once finished


@covers("POST /guide/finish")
def test_finish_without_the_starter_names_no_levi(
    client: TestClient, db: sqlite3.Connection
) -> None:
    preferences_svc.set_starter_preferences(db, 1, show=False, name="Levi")
    db.commit()
    _guide_on(db, "today")
    resp = client.post("/guide/finish", headers=HX_TODAY)
    assert _lines(resp.text)[0] == "○ your first account accounts"  # no theme row in v2
    assert "Levi" not in resp.text


@covers("POST /guide/finish")
def test_finish_names_the_account_created_first_not_the_alphabetical_one(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    _seed(client)  # mBank Checking, created first
    assert client.post(
        "/accounts", data={"name": "Cash", "currency": "PLN", "opening_balance": "0.00"}
    ).is_success
    seed_other_user(_migrated)
    db.execute(
        "INSERT INTO accounts(user_id, name, currency) VALUES (?, 'Aaa theirs', 'PLN')",
        (OTHER_USER_ID,),
    )
    db.commit()
    _guide_on(db, "today")
    resp = client.post("/guide/finish", headers=HX_TODAY)
    # Cash is the second account, counted in "and 1 more"; the other user's account is not
    assert "✓ mBank Checking and 1 more accounts" in _lines(resp.text)
    assert "Cash" not in resp.text
    assert "Aaa theirs" not in resp.text


@covers("GET /guide/card")
def test_the_account_step_already_done_line_names_the_account_created_first(
    db: sqlite3.Connection, client: TestClient
) -> None:
    for name, created in (
        ("mBank Checking", "2026-11-01 08:00:00"),
        ("Cash", "2026-11-02 08:00:00"),
    ):
        db.execute(
            "INSERT INTO accounts(user_id, name, currency, created_at) VALUES (1, ?, 'PLN', ?)",
            (name, created),
        )
    db.commit()
    _guide_on(db, "account")
    card = client.get("/guide/card", headers=HX_TODAY).text
    assert _text(card, ".rd-guide-card__body > p") == (
        "You already have mBank Checking. Add another, or go on."
    )


@covers("POST /guide/finish")
def test_finish_skips_a_deleted_older_account_and_reads_your_first_account_without_any(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(client)
    assert client.post(
        "/accounts", data={"name": "Cash", "currency": "PLN", "opening_balance": "0.00"}
    ).is_success
    db.execute("UPDATE accounts SET deleted_at = CURRENT_TIMESTAMP WHERE name = 'mBank Checking'")
    db.commit()
    _guide_on(db, "today")
    resp = client.post("/guide/finish", headers=HX_TODAY)
    assert "✓ Cash accounts" in _lines(resp.text)
    assert "mBank" not in resp.text
    db.execute("UPDATE accounts SET deleted_at = CURRENT_TIMESTAMP")
    db.execute("UPDATE guide_state SET status = 'in_progress', current_step = 'today'")
    db.commit()
    again = client.post("/guide/finish", headers=HX_TODAY)
    assert "○ your first account accounts" in _lines(again.text)
