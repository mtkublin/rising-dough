"""Guide steps 6, 7 and 11: pay, anchor, budget (#346, #775, ADR-0192): rings, ticks, slots."""

from __future__ import annotations

import sqlite3

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from budget_planner.config import Settings
from tests.contract.conftest import covers
from tests.contract.web_helpers_t_ut04b import OTHER_USER_ID, audit_ops, seed_other_user

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db
pytestmark = pytest.mark.usefixtures("pinned_default_clock")  # 2026-11-21

HX = {"HX-Request": "true", "HX-Current-URL": "https://testserver/ledger?view=upcoming"}
HX_BUDGET = {"HX-Request": "true", "HX-Current-URL": "https://testserver/plan?tab=budget"}
UPCOMING = "/ledger?view=upcoming"
BUDGET = "/plan?tab=budget"
PAY_CANCELLED = "Closed without saving. Press new entry when you're ready."
PAY_DONE = (  # the rule note (#799); 7 dec is in a later period than the pinned 21 nov (#811)
    "Salary repeats monthly. Its next date, 7 dec, is in a later period: step ahead in Upcoming "
    "to see it."
)
# step 7 (#778, #777): the windows of the pay's income category, on the pinned 2026-11-21
ANCHOR_BODY = (
    "A period is how long a budget lasts. Payday is a date of Salary income. Start periods on "
    "payday, and this one would run from the 1st until your first payday: 1 nov \u2013 6 dec."
)
BUDGET_CANCELLED = "Closed without saving. Press set budget when you're ready."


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
    return " ".join(found.get_text().split())


def _seed(client: TestClient) -> None:
    assert client.post(
        "/accounts", data={"name": "Checking", "currency": "PLN", "opening_balance": "0.00"}
    ).is_success
    for name, direction in (("Salary", "income"), ("Groceries", "expense"), ("Rent", "expense")):
        assert client.post("/categories", data={"name": name, "direction": direction}).is_success


def _id(db: sqlite3.Connection, name: str) -> int:
    row = db.execute("SELECT id FROM categories WHERE name = ?", (name,)).fetchone()
    return int(row[0])


def _salary_rule(db: sqlite3.Connection, **over: str) -> dict[str, str | int]:
    account = db.execute("SELECT id FROM accounts WHERE name = 'Checking'").fetchone()[0]
    form: dict[str, str | int] = {
        "cadence": "monthly",
        "start_date": "2026-11-07",
        "category_id": _id(db, "Salary"),
        "account_id": account,
        "default_amount": "8500.00",
        "default_description": "Salary",
    }
    return {**form, **over}


@covers("POST /recurring", "GET /guide/card")
def test_a_pay_rule_ticks_step_6_and_its_done_card_carries_no_anchor_offer(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(client)
    _guide_on(db, "pay")
    assert client.post("/recurring", data=_salary_rule(db)).status_code == 200
    assert _steps(db, 1, "pay", "anchor") == [("pay", "done", True)]  # the anchor is step 7

    card = client.get("/guide/card", headers=HX).text
    assert _text(card, "#guide-card .rd-guide-card__body p") == PAY_DONE
    assert _text(card, '[data-testid="guide-fed"]') == "On repeat · Levi is fed"
    soup = _soup(card)
    assert soup.select(".rd-guide-card__offer") == []
    assert [b.get_text(strip=True) for b in soup.select(".rd-guide-card__nav button")] == [
        "back",
        "skip",
        "next",
    ]


def _anchor_rows(db: sqlite3.Connection) -> list[tuple[int, str, str]]:
    return [
        (int(r[0]), r[1], r[2])
        for r in db.execute(
            "SELECT user_id, key, value FROM user_preferences"
            " WHERE key = 'income_anchor_category_id' ORDER BY user_id"
        ).fetchall()
    ]


@covers("GET /guide/card", "POST /guide/anchor")
def test_start_on_payday_on_step_7_stores_the_anchor_audited_for_this_user_only(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    seed_other_user(_migrated)
    _seed(client)
    _guide_on(db, "pay")
    client.post("/recurring", data=_salary_rule(db))
    _guide_on(db, "anchor")
    _guide_on(db, "anchor", user_id=OTHER_USER_ID)

    card = client.get("/guide/card", headers=HX).text
    assert _text(card, "#guide-card .rd-guide-card__body p") == ANCHOR_BODY
    soup = _soup(card)
    assert [b.get_text(strip=True) for b in soup.select(".rd-guide-card__offer button")] == [
        "keep calendar months",
        "start on payday",
    ]
    hidden = soup.select_one(".rd-guide-card__offer input[name=category_id]")
    assert hidden is not None
    salary = _id(db, "Salary")
    assert hidden["value"] == str(salary)

    posted = client.post("/guide/anchor", data={"category_id": hidden["value"]}, headers=HX)
    assert posted.status_code == 200
    assert _anchor_rows(db) == [(1, "income_anchor_category_id", str(salary))]
    assert audit_ops(_migrated, "user_preference")[-1][0] == "create"
    owners = db.execute(
        "SELECT DISTINCT user_id FROM audit_log WHERE entity_type = 'user_preference'"
    ).fetchall()
    assert [int(r[0]) for r in owners] == [1]
    # the route sets the anchor and moves on like anchor-skip (#777): step 7 is done, the run is
    # on step 8, and the card stays on the page both steps share
    assert _steps(db, 1, "anchor") == [("anchor", "done", True)]
    state = db.execute("SELECT current_step FROM guide_state WHERE user_id = 1").fetchone()
    assert state[0] == "bill"
    assert _soup(posted.text).select(".rd-guide-card__offer") == []
    # the second user's run and preferences are untouched
    assert _steps(db, OTHER_USER_ID, "anchor") == []
    other = db.execute(
        "SELECT status, current_step FROM guide_state WHERE user_id = ?", (OTHER_USER_ID,)
    ).fetchone()
    assert tuple(other) == ("in_progress", "anchor")


@covers("POST /guide/anchor-skip")
def test_keeping_calendar_months_records_the_anchor_step_and_moves_to_the_bill(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(client)
    _guide_on(db, "anchor")
    moved = client.post("/guide/anchor-skip", headers=HX)
    assert moved.status_code == 200
    assert _steps(db, 1, "anchor") == [("anchor", "done", True)]
    state = db.execute("SELECT current_step FROM guide_state WHERE user_id = 1").fetchone()
    assert state[0] == "bill"
    anchor = "SELECT COUNT(*) FROM user_preferences WHERE key = 'income_anchor_category_id'"
    assert db.execute(anchor).fetchone()[0] == 0
    audited = db.execute(
        "SELECT user_id, operation FROM audit_log WHERE entity_type = 'guide_step' ORDER BY id"
    ).fetchall()
    assert [(int(r[0]), r[1]) for r in audited][-1:] == [(1, "create")]  # the calendar choice


@covers("POST /guide/anchor", "POST /guide/start")
def test_an_anchor_already_set_ticks_step_7_from_data(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(client)
    _guide_on(db, "pay")
    client.post("/recurring", data=_salary_rule(db))
    salary = str(_id(db, "Salary"))
    assert client.post("/guide/anchor", data={"category_id": salary}, headers=HX).is_success
    client.post("/guide/start", data={"scope": "4"}, headers=HX)
    assert _steps(db, 1, "pay", "anchor") == [("anchor", "done", True), ("pay", "done", True)]
    state = db.execute("SELECT current_step FROM guide_state WHERE user_id = 1").fetchone()
    assert state[0] == "bill"


@covers("POST /recurring")
def test_a_refused_rule_keeps_the_step_open(client: TestClient, db: sqlite3.Connection) -> None:
    _seed(client)
    _guide_on(db, "pay")
    refused = client.post("/recurring", data=_salary_rule(db, default_amount="nope"))
    assert refused.status_code == 422
    assert _steps(db, 1, "pay") == []


@covers("POST /recurring")
def test_a_second_users_pay_ticks_nothing_for_the_first(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(client)
    _guide_on(db, "pay")
    db.execute("INSERT INTO users (id, name) VALUES (2, 'other')")
    db.commit()
    assert _steps(db, 2, "pay") == []
    client.post("/recurring", data=_salary_rule(db))
    assert _steps(db, 2, "pay") == []
    assert _steps(db, 1, "pay") == [("pay", "done", True)]


@covers("GET /ledger")
def test_the_do_card_rings_new_entry_everywhere_and_has_its_dialog_and_cancelled_lines(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(client)
    _guide_on(db, "pay")
    page = client.get(UPCOMING).text
    soup = _soup(page)
    card = soup.select_one("#guide-card")
    assert card is not None
    assert card["data-guide-ring"] == "new-entry"
    targets = soup.select('[data-guide-target="new-entry"]')
    assert [t.get_text(strip=True) for t in targets] == ["[ new entry ]", "+"]
    assert card["data-guide-dialog-ring"] == "kind-repeats"
    assert _text(page, "[data-guide-dialog-line]").startswith(
        "Pick an income category, the amount, the start date and the cadence"
    )
    assert _text(page, "[data-guide-cancelled]") == PAY_CANCELLED
    body = _text(page, "#guide-card .rd-guide-card__body p")
    assert body.startswith("Now the money that comes in regularly. Press new entry")
    assert "top right" not in body


@covers("POST /budget/defaults/{category_id}", "GET /guide/card")
def test_saving_a_default_budget_ticks_step_6_with_the_fed_line(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(client)
    _guide_on(db, "budget")
    assert _steps(db, 1, "budget") == []
    saved = client.post(f"/budget/defaults/{_id(db, 'Groceries')}", data={"amount": "1200.00"})
    assert saved.status_code == 200
    assert _steps(db, 1, "budget") == [("budget", "done", True)]
    assert [tuple(r) for r in db.execute("SELECT amount FROM budget_defaults")] == [(120000,)]

    card = client.get("/guide/card", headers=HX_BUDGET).text
    assert _text(card, "#guide-card .rd-guide-card__body").startswith(
        "Groceries has 1,200.00 PLN each period."
    )
    assert _text(card, '[data-testid="guide-fed"]') == "Budget set · Levi is fed"
    assert [li.get_text(" ", strip=True) for li in _soup(card).select(".rd-guide-pins li")] == [
        "1 The period. November: 1 nov \u2013 30 nov, a calendar month.",
        "2 The bar. \u2588 is spent, \u2591 is the rest of the budget. Committed shows in the hero "
        "above and lowers what's left.",
        "3 The \u22ee menu. Edit budget changes the amount or its scope: every month, every "
        "november, or this month only.",
    ]


@covers("POST /budget/defaults/{category_id}")
def test_an_unparseable_amount_keeps_step_6_open(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(client)
    _guide_on(db, "budget")
    refused = client.post(f"/budget/defaults/{_id(db, 'Groceries')}", data={"amount": "nope"})
    assert refused.status_code == 422
    assert _steps(db, 1, "budget") == []
    assert db.execute("SELECT COUNT(*) FROM budget_defaults").fetchone()[0] == 0


@covers("POST /budget/defaults/{category_id}")
def test_a_second_users_budget_ticks_nothing_for_the_first(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(client)
    _guide_on(db, "budget")
    db.execute("INSERT INTO users (id, name) VALUES (2, 'other')")
    db.commit()
    client.post(f"/budget/defaults/{_id(db, 'Groceries')}", data={"amount": "1200.00"})
    assert _steps(db, 2, "budget") == []
    assert _steps(db, 1, "budget") == [("budget", "done", True)]


@covers("GET /plan")
def test_the_do_card_rings_the_first_open_category_and_has_its_slots_and_lines(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(client)
    _guide_on(db, "budget")
    page = client.get(BUDGET).text
    soup = _soup(page)
    groceries = _id(db, "Groceries")
    card = soup.select_one("#guide-card")
    assert card is not None
    assert card["data-guide-ring"] == f"budget:{groceries}"
    targets = soup.select(f'[data-guide-target="budget:{groceries}"]')
    assert [" ".join(t.get_text().split()) for t in targets] == [
        "set budget"
    ]  # the open list's row (#782)
    assert [
        el["data-guide-pin"] for el in soup.select("[data-guide-pin]:not(dialog [data-guide-pin])")
    ] == ["1"]  # the page's slots; the feedback dialog's are an overlay tour (#599)
    assert _text(page, "[data-guide-dialog-line]").startswith(
        "Keep every month (default) and save."
    )
    assert _text(page, "[data-guide-cancelled]") == BUDGET_CANCELLED


@covers("GET /plan")
def test_the_done_tour_has_slots_for_the_period_the_bar_and_the_status(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(client)
    _guide_on(db, "budget")
    client.post(f"/budget/defaults/{_id(db, 'Groceries')}", data={"amount": "1200.00"})
    soup = _soup(client.get(BUDGET).text)
    slots = {
        el["data-guide-pin"]: el.name
        for el in soup.select("[data-guide-pin]:not(dialog [data-guide-pin])")
    }
    assert slots == {"1": "button", "2": "span", "3": "button"}  # period, bar, row menu


@covers("POST /budget/rules/{category_id}/overrides")
def test_an_unparseable_override_amount_says_use_a_full_amount_and_keeps_step_6_open(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(client)
    _guide_on(db, "budget")
    refused = client.post(
        f"/budget/rules/{_id(db, 'Groceries')}/overrides",
        data={"tier": "default", "amount": "nope", "year": "2026", "month": "11"},
        headers=HX_BUDGET,
    )
    assert refused.status_code == 422
    assert _text(refused.text, "#field-amount-error") == "\u25b2 use a full amount, like 1,200.00"
    assert _steps(db, 1, "budget") == []
    assert db.execute("SELECT COUNT(*) FROM budget_defaults").fetchone()[0] == 0
