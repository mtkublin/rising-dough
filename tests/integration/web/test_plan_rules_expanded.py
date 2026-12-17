"""Plan > Rules, expanded rule and row menu (T-LU21): history, add/remove, ?rule=, delete.

World: Rent 1,000.00 PLN monthly on the 5th from 2026-01-05, with a December 2026 override of
1,500.00 that was promoted (consumed) and then a March 2027 override of 1,200.00 added over
HTTP. A second user owns "Their rule" and must get 404 everywhere.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import date

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction, OverrideState
from budget_planner.domain.recurring import (
    AmountFormula,
    FormulaTerm,
    NewRecurringOverride,
    NewRecurringRule,
)
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    recurring as recurring_repo,
)
from budget_planner.services import recurring as recurring_service
from tests.auth_support import seed_login_user
from tests.formula_fx_support import formula_fx_of
from tests.ui_map import _html
from tests.ui_map.locator import by_id

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("pinned_default_clock")]

USER_ID = 1
OTHER_ID = 2
JAN = date(2026, 1, 5)
FIRST_DUE = date(2026, 12, 5)


@pytest.fixture
def db(_migrated: Settings) -> Iterator[sqlite3.Connection]:
    conn = get_connection(_migrated)
    try:
        yield conn
    finally:
        conn.close()


def _new_rule(db: sqlite3.Connection, user_id: int, desc: str, amount: int) -> int:
    acc = accounts_repo.create(db, user_id, NewAccount(name=f"Main {user_id}", currency="PLN")).id
    cat = categories_repo.create(
        db, user_id, NewCategory(name=f"Rent {user_id}", direction=Direction.EXPENSE)
    ).id
    return recurring_repo.create_rule(
        db,
        user_id,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=JAN,
            category_id=cat,
            account_id=acc,
            default_amount=amount,
            default_description=desc,
        ),
    ).id


@pytest.fixture
def world(db: sqlite3.Connection) -> dict[str, int]:
    rent = _new_rule(db, USER_ID, "Rent", 100_000)
    recurring_repo.upsert_override(
        db,
        USER_ID,
        NewRecurringOverride(
            rule_id=rent,
            occurrence_date=FIRST_DUE,
            state=OverrideState.OVERRIDDEN,
            amount_override=150_000,
            description_override=None,
            date_override=None,
        ),
    )
    recurring_service.promote_recurring(
        db,
        USER_ID,
        rent,
        recurring_service.PromotionEdits(),
        fx=formula_fx_of(db, USER_ID),
        expected_due=FIRST_DUE,
    )
    seed_login_user(db, user_id=OTHER_ID, email="two@example.test")
    theirs = _new_rule(db, OTHER_ID, "Their rule", 77_700)
    return {"rent": rent, "theirs": theirs}


def _history(page: str, rule_id: int) -> list[list[str]]:
    detail = _html.resolve_one(page, by_id(f"detail-rule-{rule_id}"))
    return [
        [s.get_text(" ", strip=True) for s in li.find_all("span", recursive=False)]
        for li in detail.find_all("li")
    ]


def _form_post(fragment: str) -> str | None:
    form = BeautifulSoup(fragment, "html.parser").find("form")
    assert form is not None
    return str(form.get("hx-post"))


def _add_march(client: TestClient, rule_id: int, amount: str = "1200.00") -> None:
    response = client.post(
        f"/recurring/{rule_id}/overrides", data={"year": "2027", "month": "3", "amount": amount}
    )
    assert response.status_code == 200


def test_history_lists_consumed_and_open_overrides_newest_first(
    client: TestClient, world: dict[str, int]
) -> None:
    rent = world["rent"]
    _add_march(client, rent)

    page = client.get("/plan/rules").text

    assert _history(page, rent) == [
        ["Mar 2027", "1,200.00 PLN", "+200.00"],
        ["Dec 2026", "1,500.00 PLN", "promoted", ""],
    ]
    detail = _html.resolve_one(page, by_id(f"detail-rule-{rent}"))
    assert detail.has_attr("hidden")
    assert [a["aria-label"] for a in detail.find_all("a", attrs={"aria-label": True})] == [
        "Remove override Mar 2027"
    ]
    settings = [t.get_text(" ", strip=True) for t in detail.find_all(["dt", "dd"])]
    assert settings == [
        "amount",
        "1,000.00 PLN · fixed",
        "cadence",
        "monthly · day 05",
        "start · stop",
        "05 jan 2026 · no end",
        "account",
        "Main 1",
    ]
    badge = _html.resolve_one(page, by_id(f"rule-{rent}")).find_all("td")[5]
    assert badge.get_text(" ", strip=True) == "\N{ANTICLOCKWISE OPEN CIRCLE ARROW} 2 overrides"


def test_remove_round_trip_keeps_the_consumed_override(
    client: TestClient, world: dict[str, int], db: sqlite3.Connection
) -> None:
    rent = world["rent"]
    _add_march(client, rent)

    dialog = client.get(f"/recurring/{rent}/overrides/new?occurrence_date=2027-03-05&remove=1").text
    assert _form_post(dialog) == f"/recurring/{rent}/overrides/2027-03-05/delete"
    removed = client.post(f"/recurring/{rent}/overrides/2027-03-05/delete")
    assert removed.status_code == 200

    page = client.get("/plan/rules").text
    assert _history(page, rent) == [["Dec 2026", "1,500.00 PLN", "promoted", ""]]


def test_bad_override_amount_is_a_visible_422(client: TestClient, world: dict[str, int]) -> None:
    response = client.post(
        f"/recurring/{world['rent']}/overrides",
        data={"year": "2027", "month": "3", "amount": "abc"},
    )

    assert response.status_code == 422
    assert list(_html.error_lines(response.text)) == ["field-amount-error"]


def test_rule_query_opens_the_rule_and_marks_it_for_scrolling(
    client: TestClient, world: dict[str, int]
) -> None:
    rent = world["rent"]

    page = client.get(f"/plan/rules?rule={rent}").text

    detail = _html.resolve_one(page, by_id(f"detail-rule-{rent}"))
    assert not detail.has_attr("hidden")
    row = _html.resolve_one(page, by_id(f"rule-{rent}"))
    assert row.has_attr("data-rule-focus")
    button = row.find("button", attrs={"aria-controls": f"detail-rule-{rent}"})
    assert button is not None
    assert button["aria-expanded"] == "true"
    closed = client.get("/plan/rules").text
    assert _html.resolve_one(closed, by_id(f"detail-rule-{rent}")).has_attr("hidden")


def test_rule_query_of_a_second_users_rule_is_404(
    client: TestClient, world: dict[str, int]
) -> None:
    assert client.get(f"/plan/rules?rule={world['theirs']}").status_code == 404
    assert client.get("/plan/rules?rule=99999").status_code == 404


def test_row_menu_has_edit_view_in_upcoming_and_delete(
    client: TestClient, world: dict[str, int]
) -> None:
    rent = world["rent"]

    page = client.get("/plan/rules").text

    menu = _html.resolve_one(page, by_id(f"menu-rule-{rent}"))
    items = [
        (a.get_text(strip=True), a.get("hx-get") or a.get("href"))
        for a in menu.find_all("a", attrs={"role": "menuitem"})
    ]
    assert items == [
        ("edit", f"/recurring/{rent}/edit"),
        (
            "view in upcoming \N{RIGHTWARDS ARROW}",
            "/ledger?view=upcoming&from=2027-01-01&to=2027-01-31",
        ),
        ("delete", f"/plan/rules/{rent}/delete"),
    ]


def test_delete_rule_soft_deletes_audits_and_drops_it_everywhere(
    client: TestClient, world: dict[str, int], db: sqlite3.Connection
) -> None:
    rent = world["rent"]
    dialog = client.get(f"/plan/rules/{rent}/delete").text
    assert _form_post(dialog) == f"/plan/rules/{rent}/delete"

    before = _html.page_text(client.get("/ledger?view=upcoming&all=1").text)
    assert "Rent" in before.replace("Rent 1", "")

    response = client.post(f"/plan/rules/{rent}/delete")

    assert response.status_code == 200
    assert "Rule Rent deleted" in _html.page_text(response.text)
    stored = db.execute(
        "SELECT deleted_at IS NOT NULL FROM recurring_rules WHERE id = ?", (rent,)
    ).fetchone()
    assert stored[0] == 1
    ops = [
        r[0]
        for r in db.execute(
            "SELECT operation FROM audit_log WHERE entity_type = 'recurring_rule' "
            "AND entity_id = ? ORDER BY id",
            (rent,),
        )
    ]
    assert ops[-1] == "delete"
    page = client.get("/plan/rules").text
    assert _html.resolve(page, by_id(f"rule-{rent}")) == []
    upcoming = client.get("/ledger?view=upcoming&all=1").text
    assert "Rent" not in _html.page_text(upcoming).replace("Rent 1", "")


def test_delete_of_a_second_users_rule_is_404_and_changes_nothing(
    client: TestClient, world: dict[str, int], db: sqlite3.Connection
) -> None:
    theirs = world["theirs"]

    assert client.get(f"/plan/rules/{theirs}/delete").status_code == 404
    assert client.post(f"/plan/rules/{theirs}/delete").status_code == 404
    stored = db.execute("SELECT deleted_at FROM recurring_rules WHERE id = ?", (theirs,)).fetchone()
    assert stored[0] is None


def test_htmx_refetch_ignores_a_deleted_open_rule_but_a_full_page_stays_404(
    client: TestClient, world: dict[str, int]
) -> None:
    rent = world["rent"]
    hero = by_id("rules-hero")
    before = _html.text_of(client.get(f"/plan/rules?rule={rent}").text, hero)
    assert "1,000.00" in before
    assert client.post(f"/plan/rules/{rent}/delete").status_code == 200

    refetch = client.get(f"/plan/rules?rule={rent}", headers={"HX-Request": "true"})

    assert refetch.status_code == 200
    assert _html.resolve(refetch.text, by_id(f"rule-{rent}")) == []
    assert "1,000.00" not in _html.text_of(refetch.text, hero)
    assert client.get(f"/plan/rules?rule={rent}").status_code == 404


def test_formula_rule_states_its_next_amount_in_the_description_line(
    client: TestClient, world: dict[str, int], db: sqlite3.Connection
) -> None:
    rent_cat = db.execute(
        "SELECT category_id FROM recurring_rules WHERE id = ?", (world["rent"],)
    ).fetchone()[0]
    pct = AmountFormula(
        terms=(FormulaTerm(sign="+", coefficient_bps=1000, source_category_ids=(rent_cat,)),)
    )
    rule = recurring_repo.create_rule(
        db,
        USER_ID,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=JAN,
            category_id=rent_cat,
            account_id=db.execute(
                "SELECT account_id FROM recurring_rules WHERE id = ?", (world["rent"],)
            ).fetchone()[0],
            default_amount=1,
            default_description="Tithe",
            amount_formula=pct,
        ),
    ).id

    page = client.get("/plan/rules").text

    detail = _html.resolve_one(page, by_id(f"detail-rule-{rule}"))
    note = detail.find("p", class_="rd-detail__note")
    assert note is not None
    assert note.get_text(" ", strip=True) == (
        "worked out per period from the recurring occurrences of these categories, "
        "overrides included \N{MIDDLE DOT} next: sat 05 dec \N{RIGHTWARDS ARROW} "
        "150.00 PLN"
    )
    assert detail.find("p", class_="rd-formula__next") is None


def test_saving_a_rule_on_the_rules_page_refreshes_the_hero_out_of_band(
    client: TestClient, db: sqlite3.Connection, world: dict[str, int]
) -> None:
    account = db.execute("SELECT id FROM accounts WHERE user_id = ?", (USER_ID,)).fetchone()[0]
    category = db.execute("SELECT id FROM categories WHERE name = ?", ("Rent 1",)).fetchone()[0]
    form = {
        "cadence": "monthly",
        "start_date": "2026-12-07",
        "category_id": category,
        "account_id": account,
        "default_amount": "250.00",
        "default_description": "Gym",
    }

    on_rules = client.post(
        "/recurring", data=form, headers={"HX-Request": "true", "HX-Current-URL": "/plan/rules"}
    )

    assert on_rules.status_code == 200
    hero = BeautifulSoup(on_rules.text, "html.parser").find(id="rules-hero")
    assert hero is not None
    assert hero.get("hx-swap-oob") == "outerHTML"
    text = " ".join(hero.get_text().split())
    assert "\N{MINUS SIGN}1,250.00" in text
    assert "2 rules" in text
    page_hero = _html.text_of(client.get("/plan/rules").text, by_id("rules-hero"))
    assert "\N{MINUS SIGN}1,250.00" in page_hero

    elsewhere = client.post(
        "/recurring", data=form, headers={"HX-Request": "true", "HX-Current-URL": "/today"}
    )
    assert elsewhere.status_code == 200
    assert BeautifulSoup(elsewhere.text, "html.parser").find(id="rules-hero") is None
