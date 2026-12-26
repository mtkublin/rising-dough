"""Guide steps 4, 8, 9 and 10: payment, bill, planned and the rules tour (#347, #775)."""

from __future__ import annotations

import sqlite3

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from tests.contract.conftest import covers

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db
pytestmark = pytest.mark.usefixtures("pinned_default_clock")  # 2026-11-21

HX_LEDGER = {"HX-Request": "true", "HX-Current-URL": "https://testserver/ledger"}
HX_UPCOMING = {"HX-Request": "true", "HX-Current-URL": "https://testserver/ledger?view=upcoming"}
HX_RULES = {"HX-Request": "true", "HX-Current-URL": "https://testserver/plan/rules"}
ENTRY_CANCELLED = "Closed without saving. Press new entry when you're ready."
PLANNED_CANCELLED = "Closed without saving. Press new entry when you're ready."
BILL_CANCELLED = "Closed without saving. Press new entry when you're ready."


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


def _lines(html: str) -> list[str]:
    return [li.get_text(" ", strip=True) for li in _soup(html).select(".rd-guide-pins li")]


def _pins(html: str) -> dict[str, str]:
    return {
        str(el["data-guide-pin"]): el.name for el in _soup(html).select("main [data-guide-pin]")
    }


def _account(db: sqlite3.Connection) -> int:
    return int(db.execute("SELECT id FROM accounts WHERE name = 'Checking'").fetchone()[0])


def _category(db: sqlite3.Connection, name: str) -> int:
    return int(db.execute("SELECT id FROM categories WHERE name = ?", (name,)).fetchone()[0])


def _seed(client: TestClient) -> None:
    assert client.post(
        "/accounts", data={"name": "Checking", "currency": "PLN", "opening_balance": "0.00"}
    ).is_success
    for name, direction in (("Salary", "income"), ("Groceries", "expense"), ("Rent", "expense")):
        assert client.post("/categories", data={"name": name, "direction": direction}).is_success


def _entry(db: sqlite3.Connection, **over: str | int) -> dict[str, str | int]:
    form: dict[str, str | int] = {
        "operation_date": "2026-11-21",
        "category_id": _category(db, "Groceries"),
        "account_id": _account(db),
        "amount": "86.40",
        "description": "Biedronka",
    }
    return {**form, **over}


def _rule(db: sqlite3.Connection, category: str, amount: str) -> dict[str, str | int]:
    return {
        "cadence": "monthly",
        "start_date": "2026-12-01",
        "category_id": _category(db, category),
        "account_id": _account(db),
        "default_amount": amount,
        "default_description": category,
    }


@covers("POST /transactions", "GET /guide/card")
def test_a_first_entry_ticks_step_7_and_the_done_card_lists_the_ledger_tour(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(client)
    _guide_on(db, "entry")
    assert _steps(db, 1, "entry") == []
    assert client.post("/transactions", data=_entry(db)).status_code == 200
    assert _steps(db, 1, "entry") == [("entry", "done", True)]
    assert [tuple(r) for r in db.execute("SELECT amount, description FROM transactions")] == [
        (8640, "Biedronka")
    ]

    card = client.get("/guide/card", headers=HX_LEDGER).text
    assert _text(card, '[data-testid="guide-fed"]') == "First entry · Levi is fed"
    assert _lines(card) == [
        "1 Actual and Upcoming. Actual is what happened. Upcoming is what's still to come; "
        "that's the next chapter.",
        "2 Your entry. It's in Actual. Edit or delete it from its \u22ee menu.",
        "3 The \u22ee menu. If you delete an entry, it waits 90 days in Recently deleted, where "
        "you can restore it.",
    ]


@covers("POST /planned", "GET /guide/card")
def test_a_planned_row_does_not_tick_step_7_but_ticks_step_8(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(client)
    _guide_on(db, "planned")
    posted = client.post(
        "/planned",
        data=_entry(
            db, operation_date="2026-11-28", amount="180.00", description="Birthday dinner"
        ),
    )
    assert posted.status_code == 200
    assert _steps(db, 1, "entry", "planned") == [("planned", "done", True)]
    rows = db.execute("SELECT amount, description FROM planned_transactions").fetchall()
    assert [tuple(r) for r in rows] == [(18000, "Birthday dinner")]

    card = client.get("/guide/card", headers=HX_UPCOMING).text
    assert _text(card, '[data-testid="guide-fed"]') == "Planned ahead · Levi is fed"
    assert _lines(card) == [
        "\u25cb promote it optional",
        "3 Promote. Due in 7 days. When it really happens, press it. You confirm the amount and "
        "date, and it becomes a happened entry. Promote is in the row\u2019s \u22ee menu.",
        "4 The \u22ee menu. Already logged the payment? Paid by existing links to it, so nothing "
        "counts twice. Edit and delete are here too.",
    ]


@covers("POST /transactions", "POST /planned")
def test_a_refused_save_keeps_steps_7_and_8_open(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(client)
    _guide_on(db, "entry")
    zero = client.post("/transactions", data=_entry(db, amount="0.00"))
    no_category = client.post("/transactions", data=_entry(db, category_id=""))
    zero_plan = client.post("/planned", data=_entry(db, amount="0.00"))
    assert [zero.status_code, no_category.status_code, zero_plan.status_code] == [422, 422, 422]
    assert _steps(db, 1, "entry", "planned") == []
    assert db.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] == 0
    assert db.execute("SELECT COUNT(*) FROM planned_transactions").fetchone()[0] == 0


@covers("POST /recurring", "GET /guide/card")
def test_an_expense_rule_ticks_the_bill_step_and_an_income_rule_does_not(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(client)
    _guide_on(db, "bill")
    assert client.post("/recurring", data=_rule(db, "Salary", "8500.00")).status_code == 200
    assert _steps(db, 1, "bill") == []
    assert client.post("/recurring", data=_rule(db, "Rent", "nope")).status_code == 422
    assert _steps(db, 1, "bill") == []

    assert client.post("/recurring", data=_rule(db, "Rent", "2400.00")).status_code == 200
    assert _steps(db, 1, "bill") == [("bill", "done", True)]
    card = client.get("/guide/card", headers=HX_UPCOMING).text
    assert _text(card, "#guide-card .rd-guide-card__body p") == (
        "Rent repeats monthly. It's due next on 1 dec, in a later period: step ahead in Upcoming "
        "to see it."
    )
    _guide_on(db, "rules")  # step 10 tours the rules the user just made
    card = client.get("/guide/card", headers=HX_RULES).text
    assert _lines(card) == [
        "1 Per month. What your rules add up to in a month. Quarterly and yearly ones are "
        "spread across the months.",
        "2 Next. Salary's next date. It stays in Upcoming until you promote it.",
        "3 \u0192 formula. A rule can take a percentage of other rules' amounts, like tax on "
        "your pay.",
        "4 The \u22ee menu. Edit or delete Rent. To skip one month or change one month's "
        "amount, pick view in upcoming.",
    ]  # #778: each point shows on its fact (a pay rule, a bill, two rules)
    nav = _soup(card).select(".rd-guide-card__nav button")
    assert [b.get_text(strip=True) for b in nav] == ["back", "skip", "next: Budget"]


@covers("POST /transactions")
def test_a_second_users_saves_tick_nothing_for_the_first(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(client)
    _guide_on(db, "entry")
    db.execute("INSERT INTO users (id, name) VALUES (2, 'other')")
    db.commit()
    client.post("/transactions", data=_entry(db))
    assert _steps(db, 2, "entry", "planned", "bill") == []
    assert _steps(db, 1, "entry") == [("entry", "done", True)]


@covers("GET /ledger")
@pytest.mark.parametrize(
    ("step", "path", "ring", "dialog", "cancelled"),
    [
        (
            "entry",
            "/ledger",
            "new-entry",
            "Type the amount as a plain number. An expense category means money out,",
            ENTRY_CANCELLED,
        ),
        (
            "planned",
            "/ledger?view=upcoming",
            "new-entry",
            "The due date is set a few days ahead; change it if you like.",
            PLANNED_CANCELLED,
        ),
        (
            "bill",
            "/ledger?view=upcoming",
            "new-entry",
            "Pick an expense category. Fixed value is the same amount each time;",
            BILL_CANCELLED,
        ),
    ],
)
def test_do_cards_ring_their_control_and_carry_dialog_and_cancelled_lines(
    client: TestClient,
    *,
    db: sqlite3.Connection,
    step: str,
    path: str,
    ring: str,
    dialog: str,
    cancelled: str,
) -> None:
    _seed(client)
    _guide_on(db, step)
    page = client.get(path).text
    card = _soup(page).select_one("#guide-card")
    assert card is not None
    assert card["data-guide-ring"] == ring
    assert _soup(page).select(f'[data-guide-target="{ring}"]') != []
    assert _text(page, "[data-guide-dialog-line]").startswith(dialog)
    assert _text(page, "[data-guide-cancelled]") == cancelled


@covers("GET /ledger")
def test_the_ledger_has_the_tour_slots_on_its_tab_row_and_menu(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(client)
    _guide_on(db, "entry")
    assert _pins(client.get("/ledger").text) == {"1": "a"}  # no row yet: no row or menu slot
    client.post("/transactions", data=_entry(db))
    client.post("/transactions", data=_entry(db, description="Second"))
    assert _pins(client.get("/ledger").text) == {"1": "a", "2": "span", "3": "button"}
    assert _pins(client.get("/ledger?view=upcoming").text) == {
        "1": "div",
        "6": "button",
    }  # upcoming's own


@covers("GET /plan/rules")
def test_the_rules_page_has_the_tour_slots_on_the_first_rule_only(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _seed(client)
    client.post("/recurring", data=_rule(db, "Rent", "2400.00"))
    client.post("/recurring", data=_rule(db, "Groceries", "100.00"))
    page = client.get("/plan/rules").text
    assert _pins(page) == {"1": "h1", "2": "span", "3": "button", "4": "button"}
    assert len(_soup(page).select('[data-guide-target="new-rule"]')) == 1
