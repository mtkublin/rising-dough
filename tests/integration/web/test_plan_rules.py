"""GET /plan/rules: tabs, hero figures, row order, filters (T-LU20, canvas PlanRules).

World (all PLN, start dates in 2025): Rent 1,200.00 and Gym 100.00 monthly on the 5th, Salary
5,000.00 income monthly on the 1st, Insurance 300.00 quarterly on the 15th, Domain 1,200.00
yearly on 10 March, and an ended Old gift. Per month that is out 1,500.00 (1,200 + 100 + 300 / 3
+ 1,200 / 12), in 5,000.00, net 3,500.00. A second user's "Their rule" must never show.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import date

import pytest
from fastapi.testclient import TestClient

from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.recurring import NewRecurringRule, PatchRecurringRule
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    recurring as recurring_repo,
)
from budget_planner.services import recurring as recurring_service
from tests.auth_support import seed_login_user
from tests.formula_fx_support import formula_fx_of
from tests.ui_map import _html, plan_budget, plan_rules

pytestmark = pytest.mark.integration

USER_ID = 1
OTHER_ID = 2
MINUS = "\N{MINUS SIGN}"


@pytest.fixture
def db(_migrated: Settings) -> Iterator[sqlite3.Connection]:
    conn = get_connection(_migrated)
    try:
        yield conn
    finally:
        conn.close()


def _rule(
    db: sqlite3.Connection, user_id: int, desc: str, cadence: Cadence, start: date, **ids: int
) -> int:
    """Create a rule; ``ids`` are ``cat``, ``acc`` and ``amount``."""
    return recurring_repo.create_rule(
        db,
        user_id,
        NewRecurringRule(
            cadence=cadence,
            start_date=start,
            category_id=ids["cat"],
            account_id=ids["acc"],
            default_amount=ids["amount"],
            default_description=desc,
        ),
    ).id


@pytest.fixture
def world(db: sqlite3.Connection) -> dict[str, int]:
    main = accounts_repo.create(db, USER_ID, NewAccount(name="Main", currency="PLN")).id
    card = accounts_repo.create(db, USER_ID, NewAccount(name="Card", currency="PLN")).id
    rent = categories_repo.create(
        db, USER_ID, NewCategory(name="Rent", direction=Direction.EXPENSE)
    ).id
    fun = categories_repo.create(
        db, USER_ID, NewCategory(name="Fun", direction=Direction.EXPENSE)
    ).id
    pay = categories_repo.create(
        db, USER_ID, NewCategory(name="Pay", direction=Direction.INCOME)
    ).id
    monthly, quarterly, yearly = Cadence.MONTHLY, Cadence.QUARTERLY, Cadence.YEARLY
    ids = {
        "Rent": _rule(
            db, USER_ID, "Rent", monthly, date(2025, 1, 5), cat=rent, acc=main, amount=120_000
        ),
        "Gym": _rule(
            db, USER_ID, "Gym", monthly, date(2025, 1, 5), cat=fun, acc=card, amount=10_000
        ),
        "Salary": _rule(
            db, USER_ID, "Salary", monthly, date(2025, 1, 1), cat=pay, acc=main, amount=500_000
        ),
        "Insurance": _rule(
            db,
            USER_ID,
            "Insurance",
            quarterly,
            date(2025, 1, 15),
            cat=rent,
            acc=main,
            amount=30_000,
        ),
        "Domain": _rule(
            db, USER_ID, "Domain", yearly, date(2025, 3, 10), cat=fun, acc=card, amount=120_000
        ),
    }
    ids["Old gift"] = _rule(
        db, USER_ID, "Old gift", monthly, date(2024, 1, 1), cat=fun, acc=main, amount=5_000
    )
    recurring_repo.update_rule(
        db,
        USER_ID,
        ids["Old gift"],
        PatchRecurringRule(end_date=date(2025, 12, 31), active=False),
    )
    seed_login_user(db, user_id=OTHER_ID, email="two@example.test")
    theirs_acc = accounts_repo.create(db, OTHER_ID, NewAccount(name="Theirs", currency="PLN")).id
    theirs_cat = categories_repo.create(
        db, OTHER_ID, NewCategory(name="Rent", direction=Direction.EXPENSE)
    ).id
    _rule(
        db,
        OTHER_ID,
        "Their rule",
        monthly,
        date(2025, 1, 2),
        cat=theirs_cat,
        acc=theirs_acc,
        amount=77_700,
    )
    return {**ids, "rent_cat": rent, "pay_cat": pay, "card": card, "main": main}


def _order(page: str) -> list[str]:
    return [str(r.get("id")) for r in _html.resolve(page, plan_rules.rule_rows)]


def _ids(world: dict[str, int], *names: str) -> list[str]:
    return [f"rule-{world[n]}" for n in names]


def test_tab_is_current_and_the_tab_set_is_complete(
    client: TestClient, world: dict[str, int]
) -> None:
    response = client.get("/plan/rules")

    assert response.status_code == 200
    page = response.text
    assert _html.texts(page, plan_rules.tab_links) == [
        "budget",
        "year",
        "rules",
        "forecast",
        "goals",
        "analytics",
    ]
    assert _html.resolve_one(page, plan_budget.tab("rules"))["aria-current"] == "page"
    assert _html.resolve_one(page, plan_budget.tab("rules"))["href"] == "/plan/rules"
    assert _html.resolve_one(client.get("/plan?tab=forecast").text, plan_budget.tab("rules"))


def test_plan_tab_rules_redirects_to_the_route(client: TestClient) -> None:
    response = client.get("/plan?tab=rules", follow_redirects=False)

    assert (response.status_code, response.headers["location"]) == (307, "/plan/rules")


def test_hero_shows_out_in_net_with_the_spread(client: TestClient, world: dict[str, int]) -> None:
    page = client.get("/plan/rules").text

    assert _html.text_of(page, plan_rules.heading) == "rules · per month"
    text = _html.text_of(page, plan_rules.hero)
    assert f"{MINUS}1,500.00" in text
    assert "PLN out" in text
    assert "in +5,000.00" in text
    assert "net +3,500.00" in text
    assert "5 rules" in text
    assert "quarterly and yearly rules spread per month" in text


def test_rows_by_cadence_sorted_by_day_then_id(client: TestClient, world: dict[str, int]) -> None:
    page = client.get("/plan/rules").text

    assert _html.texts(page, plan_rules.group_headers) == ["MONTHLY", "QUARTERLY", "YEARLY"]
    assert _order(page) == _ids(world, "Salary", "Rent", "Gym", "Insurance", "Domain")
    assert _html.texts(page, plan_rules.column_headers) == [
        "DAY",
        "DESCRIPTION · ACCOUNT",
        "CATEGORY",
        "AMOUNT",
        "NEXT",
        "OVERRIDES",
        "Actions",
    ]


def test_row_values(client: TestClient, world: dict[str, int]) -> None:
    page = client.get("/plan/rules").text

    rent = _html.resolve_one(page, plan_rules.row(world["Rent"]))
    cells = [c.get_text(" ", strip=True) for c in rent.find_all("td")]
    assert cells[:4] == ["05", "Rent Main", "Rent", f"{MINUS}1,200.00 PLN"]
    salary = _html.resolve_one(page, plan_rules.row(world["Salary"]))
    assert salary.find_all("td")[3].get_text(" ", strip=True) == "+5,000.00 PLN"
    domain = _html.resolve_one(page, plan_rules.row(world["Domain"]))
    assert domain.find_all("td")[0].get_text(strip=True) == "10 mar"


def test_order_is_stable_after_promoting_one_occurrence(
    client: TestClient, db: sqlite3.Connection, world: dict[str, int]
) -> None:
    before = _order(client.get("/plan/rules").text)
    rent = recurring_repo.find_rule(db, USER_ID, world["Rent"])
    assert rent is not None
    due = rent.next_due

    recurring_service.promote_recurring(
        db,
        USER_ID,
        world["Rent"],
        recurring_service.PromotionEdits(),
        fx=formula_fx_of(db, USER_ID),
        expected_due=due,
    )

    after_page = client.get("/plan/rules").text
    assert (
        _order(after_page) == before == _ids(world, "Salary", "Rent", "Gym", "Insurance", "Domain")
    )
    promoted = recurring_repo.find_rule(db, USER_ID, world["Rent"])
    assert promoted is not None
    assert promoted.next_due > due


def test_ended_rules_link_replaces_the_disclosure(
    client: TestClient, world: dict[str, int]
) -> None:
    page = client.get("/plan/rules").text

    link = _html.resolve_one(page, plan_rules.ended_rules_link)
    assert link["href"] == "/ledger/recently-deleted#deleted-rules"
    assert "ended rules ·" not in _html.page_text(page)
    assert "Old gift" not in _html.page_text(page)
    assert world["Old gift"] not in {int(i.removeprefix("rule-")) for i in _order(page)}


@pytest.mark.parametrize(
    ("query", "names"),
    [
        ("cadence=quarterly", ["Insurance"]),
        ("cadence=yearly", ["Domain"]),
        ("direction=income", ["Salary"]),
        ("q=gym", ["Gym"]),
        ("q=GYM", ["Gym"]),
        ("q=nothing-like-this", []),
    ],
)
def test_filters_keep_matching_rows_only(
    client: TestClient, world: dict[str, int], query: str, names: list[str]
) -> None:
    page = client.get(f"/plan/rules?{query}").text

    assert _order(page) == _ids(world, *names)


def test_category_and_account_query_parameters_are_honoured(
    client: TestClient, world: dict[str, int]
) -> None:
    by_category = client.get(f"/plan/rules?category_id={world['rent_cat']}").text
    by_account = client.get(f"/plan/rules?account_id={world['card']}").text

    assert _order(by_category) == _ids(world, "Rent", "Insurance")
    assert _order(by_account) == _ids(world, "Gym", "Domain")
    selected = _html.resolve_one(by_category, plan_rules.category_filter).find(
        "option", selected=True
    )
    assert selected is not None
    assert selected.get_text() == "Rent"


def test_hero_follows_the_filters(client: TestClient, world: dict[str, int]) -> None:
    text = _html.text_of(
        client.get(f"/plan/rules?category_id={world['rent_cat']}").text, plan_rules.hero
    )

    assert f"{MINUS}1,300.00" in text
    assert "in 0.00" in text
    assert "net " + MINUS + "1,300.00" in text
    assert "2 rules" in text


def test_second_users_rules_are_absent(client: TestClient, world: dict[str, int]) -> None:
    page = client.get("/plan/rules").text

    assert "Their rule" not in _html.page_text(page)
    assert "777.00" not in _html.page_text(page)
    other_cat = client.get("/plan/rules?category_id=999999").text
    assert _order(other_cat) == []


def test_no_matches_names_the_filters(client: TestClient, world: dict[str, int]) -> None:
    page = client.get("/plan/rules?cadence=yearly&q=gym").text

    text = _html.page_text(page)
    assert "Nothing matches these filters." in text
    assert "yearly · “gym”" in text


def test_empty_state_without_rules(client: TestClient) -> None:
    page = client.get("/plan/rules").text

    assert "No recurring rules." in _html.page_text(page)
    assert _order(page) == []
    link = _html.resolve_one(page, plan_rules.ended_rules_link)
    assert link["href"] == "/ledger/recently-deleted#deleted-rules"


@pytest.mark.parametrize("query", ["cadence=weekly", "direction=sideways", "account_id=abc"])
def test_bad_filter_values_are_rejected(client: TestClient, query: str) -> None:
    assert client.get(f"/plan/rules?{query}").status_code == 422


def test_rules_page_has_no_sort_footer_note(client: TestClient) -> None:
    page = client.get("/plan/rules").text

    assert "rows don" not in page
    assert "each cadence" not in page
