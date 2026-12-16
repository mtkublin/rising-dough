"""Guide steps 5 and 6, salary then budget (#346, ADR-0192): rings, ticks, done cards, slots."""

from __future__ import annotations

import sqlite3

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from tests.contract.conftest import covers

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db
pytestmark = pytest.mark.usefixtures("pinned_default_clock")  # 2026-11-21

HX = {"HX-Request": "true", "HX-Current-URL": "https://testserver/ledger?view=upcoming"}
HX_BUDGET = {"HX-Request": "true", "HX-Current-URL": "https://testserver/plan?tab=budget"}
UPCOMING = "/ledger?view=upcoming"
BUDGET = "/plan?tab=budget"
OFFER = (
    "Salary repeats on the 7th, so it's in Upcoming now. Your periods still run by calendar "
    "month. Start them on payday instead? Then the first is 7 nov → 7 dec, 16 days left."
)
# no payday has landed yet, so the real period opens on the calendar month start (domain/periods)
SET = "Your periods now start on the 7th. The first is November: 1 nov \u2192 7 dec, 16 days left."
SALARY_CANCELLED = (
    "No salary yet. The dialog's closed, nothing was saved. Press [ new entry ] when you're ready."
)
BUDGET_CANCELLED = (
    "No budget yet. The dialog's closed, nothing was saved. Press set budget when you're ready."
)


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


@covers("POST /recurring", "GET /guide/card", "POST /guide/anchor")
def test_a_salary_rule_ticks_step_5_and_the_anchor_offer_then_names_the_real_window(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(client)
    _guide_on(db, "salary")
    assert _steps(db, 1, "salary") == []

    assert client.post("/recurring", data=_salary_rule(db)).status_code == 200
    assert _steps(db, 1, "salary") == [("salary", "done", True)]

    card = client.get("/guide/card", headers=HX).text
    assert _text(card, "#guide-card .rd-guide-card__body p") == OFFER
    assert _text(card, '[data-testid="guide-fed"]') == "On repeat · Levi's fed"
    soup = _soup(card)
    assert [b.get_text(strip=True) for b in soup.select(".rd-guide-card__offer button")] == [
        "use Salary to start your periods",
        "not now",
    ]
    assert [b.get_text(strip=True) for b in soup.select(".rd-guide-card__nav button")] == [
        "back",
        "skip",
        "next",
    ]
    hidden = soup.select_one(".rd-guide-card__offer input[name=category_id]")
    assert hidden is not None
    assert hidden["value"] == str(_id(db, "Salary"))

    posted = client.post("/guide/anchor", data={"category_id": hidden["value"]}, headers=HX)
    assert posted.status_code == 200
    assert _text(posted.text, "#guide-card .rd-guide-card__body p") == SET
    after = _soup(posted.text)
    assert after.select(".rd-guide-card__offer") == []
    assert [b.get_text(strip=True) for b in after.select(".rd-guide-card__nav button")] == [
        "back",
        "skip",
        "next",
    ]


@covers("POST /recurring")
def test_a_refused_rule_keeps_the_step_open(client: TestClient, db: sqlite3.Connection) -> None:
    _seed(client)
    _guide_on(db, "salary")
    refused = client.post("/recurring", data=_salary_rule(db, default_amount="nope"))
    assert refused.status_code == 422
    assert _steps(db, 1, "salary") == []


@covers("POST /recurring")
def test_a_second_users_salary_ticks_nothing_for_the_first(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(client)
    _guide_on(db, "salary")
    db.execute("INSERT INTO users (id, name) VALUES (2, 'other')")
    db.commit()
    assert _steps(db, 2, "salary") == []
    client.post("/recurring", data=_salary_rule(db))
    assert _steps(db, 2, "salary") == []
    assert _steps(db, 1, "salary") == [("salary", "done", True)]


@covers("GET /ledger")
def test_the_do_card_rings_new_entry_everywhere_and_has_its_dialog_and_cancelled_lines(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _guide_on(db, "salary")
    page = client.get(UPCOMING).text
    soup = _soup(page)
    card = soup.select_one("#guide-card")
    assert card is not None
    assert card["data-guide-ring"] == "new-entry"
    targets = soup.select('[data-guide-target="new-entry"]')
    assert [t.get_text(strip=True) for t in targets] == ["[ new entry ]", "+"]
    assert _text(page, "[data-guide-dialog-line]").startswith(
        "This is [ new entry ], the way anything gets in. It has three kinds: happened, planned "
        "and repeats. You'll use all three. Add your salary as a repeating income."
    )
    assert _text(page, "[data-guide-cancelled]") == SALARY_CANCELLED
    body = _text(page, "#guide-card .rd-guide-card__body p")
    assert body.startswith("Everything that moves money goes in through [ new entry ]. Press it")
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
    assert _text(card, "#guide-card .rd-guide-card__body").startswith("Your budget is set.")
    assert _text(card, '[data-testid="guide-fed"]') == "Budget set · Levi's fed"
    assert [li.get_text(" ", strip=True) for li in _soup(card).select(".rd-guide-pins li")] == [
        "1 The period is named after the month most of its days fall in.",
        "2 The bar has ten cells. \u2591 is what's left; it fills with \u2588 as you spend and "
        "\u2592 as payments are promised.",
        "3 Override lives in the row's \u22ee menu: change this month only, or the default from "
        "now on.",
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
    assert [" ".join(t.get_text().split()) for t in targets] == ["2 categories without a budget"]
    assert [
        el["data-guide-pin"] for el in soup.select("[data-guide-pin]:not(dialog [data-guide-pin])")
    ] == ["1"]  # the page's slots; the feedback dialog's are an overlay tour (#599)
    assert _text(page, "[data-guide-dialog-line]").startswith("New default is the monthly amount")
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
