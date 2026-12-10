"""T-LU16 (F3.12f, F3.12h): Upcoming filter bar, no-match state, empty state and export menu.

Frozen suite clock: sat 21 nov 2026, no income anchor, so the range is the calendar month.
Each filter is asserted on the rows listed (present and absent) and a second user's rows
never show.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import date
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient

from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction, OverrideState
from budget_planner.domain.planned import NewPlannedTransaction
from budget_planner.domain.recurring import NewRecurringOverride, NewRecurringRule
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    planned as planned_repo,
    recurring as recurring_repo,
)
from tests.auth_support import seed_login_user
from tests.ui_map import _html, ledger
from tests.ui_map.locator import by_id

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("pinned_default_clock")]

USER_ID = 1
OTHER_ID = 2
NOV = "view=upcoming"
FLAT = "Flat \u21bb override"  # the overridden occurrence carries its tag in the title


@pytest.fixture
def db(_migrated: Settings) -> Iterator[sqlite3.Connection]:
    conn = get_connection(_migrated)
    try:
        yield conn
    finally:
        conn.close()


def _planned(
    db: sqlite3.Connection, user: int, *, day: date, cat: int, acct: int, amount: int, text: str
) -> None:
    planned_repo.create(
        db,
        user,
        NewPlannedTransaction(
            operation_date=day, category_id=cat, account_id=acct, amount=amount, description=text
        ),
    )


@pytest.fixture
def ids(db: sqlite3.Connection) -> dict[str, int]:
    """Nov: overdue Insurance (Main, Rent), Tax refund (Main, Refund, income) today, Gym (Savings,
    Rent) 25th, rule Flat (Main, Rent) on the 30th with an overridden amount. User 2: Theirs."""
    main = accounts_repo.create(db, USER_ID, NewAccount(name="Main", currency="PLN")).id
    savings = accounts_repo.create(db, USER_ID, NewAccount(name="Savings", currency="PLN")).id
    rent = categories_repo.create(
        db, USER_ID, NewCategory(name="Rent", direction=Direction.EXPENSE)
    ).id
    pay = categories_repo.create(
        db, USER_ID, NewCategory(name="Refund", direction=Direction.INCOME)
    ).id
    _planned(
        db, USER_ID, day=date(2026, 11, 18), cat=rent, acct=main, amount=41200, text="Insurance"
    )
    _planned(
        db, USER_ID, day=date(2026, 11, 21), cat=pay, acct=main, amount=112045, text="Tax refund"
    )
    _planned(db, USER_ID, day=date(2026, 11, 25), cat=rent, acct=savings, amount=5000, text="Gym")
    flat = recurring_repo.create_rule(
        db,
        USER_ID,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=date(2026, 11, 30),
            category_id=rent,
            account_id=main,
            default_amount=70000,
            default_description="Flat",
        ),
    ).id
    recurring_repo.upsert_override(
        db,
        USER_ID,
        NewRecurringOverride(
            rule_id=flat,
            occurrence_date=date(2026, 11, 30),
            state=OverrideState.OVERRIDDEN,
            amount_override=65000,
        ),
    )
    seed_login_user(db, user_id=OTHER_ID, email="two@example.test")
    theirs = accounts_repo.create(db, OTHER_ID, NewAccount(name="Theirs", currency="PLN")).id
    their_cat = categories_repo.create(
        db, OTHER_ID, NewCategory(name="Rent", direction=Direction.EXPENSE)
    ).id
    _planned(
        db,
        OTHER_ID,
        day=date(2026, 11, 22),
        cat=their_cat,
        acct=theirs,
        amount=999,
        text="Theirs only",
    )
    return {"main": main, "savings": savings, "rent": rent, "pay": pay, "flat": flat}


def _titles(client: TestClient, query: str = "") -> list[str]:
    html = client.get(f"/ledger?{NOV}{query}").text
    return [r[0] for r in ledger.upcoming_rows(html)]


def test_filter_bar_lists_the_five_fields_with_the_users_options(
    client: TestClient, ids: dict[str, int]
) -> None:
    html = client.get(f"/ledger?{NOV}").text
    assert ledger.option_labels(html, ledger.filter_type) == [
        "all types",
        "planned",
        "recurring",
        "recurring · overridden only",
    ]
    cats = ledger.option_labels(html, ledger.filter_category)
    assert cats[0] == "all categories"
    assert {"Refund", "Rent"} <= set(cats)  # the user's own, with the system ones
    assert ledger.option_labels(html, ledger.filter_account) == [
        "all accounts",
        "Main",
        "Savings",
    ]
    assert ledger.option_labels(html, ledger.filter_direction) == [
        "any direction",
        "expense",
        "income",
    ]
    assert _html.exists(html, ledger.filter_search)
    assert _titles(client) == ["Insurance", "Tax refund", "Gym", FLAT]


def test_filter_by_type(client: TestClient, ids: dict[str, int]) -> None:
    assert _titles(client, "&type=planned") == ["Insurance", "Tax refund", "Gym"]
    assert _titles(client, "&type=recurring") == [FLAT]
    assert _titles(client, "&type=recurring_overridden") == [FLAT]
    html = client.get(f"/ledger?{NOV}&type=planned").text
    assert ledger.selected_option(html, ledger.filter_type) == "planned"


def test_filter_by_category(client: TestClient, ids: dict[str, int]) -> None:
    assert _titles(client, f"&category_id={ids['pay']}") == ["Tax refund"]
    assert _titles(client, f"&category_id={ids['rent']}") == ["Insurance", "Gym", FLAT]
    html = client.get(f"/ledger?{NOV}&category_id={ids['pay']}").text
    assert ledger.selected_option(html, ledger.filter_category) == str(ids["pay"])


def test_filter_by_account(client: TestClient, ids: dict[str, int]) -> None:
    assert _titles(client, f"&account_id={ids['savings']}") == ["Gym"]
    assert _titles(client, f"&account_id={ids['main']}") == ["Insurance", "Tax refund", FLAT]
    html = client.get(f"/ledger?{NOV}&account_id={ids['savings']}").text
    assert ledger.selected_option(html, ledger.filter_account) == str(ids["savings"])


def test_filter_by_direction(client: TestClient, ids: dict[str, int]) -> None:
    assert _titles(client, "&direction=income") == ["Tax refund"]
    assert _titles(client, "&direction=expense") == ["Insurance", "Gym", FLAT]
    html = client.get(f"/ledger?{NOV}&direction=income").text
    assert ledger.selected_option(html, ledger.filter_direction) == "income"


def test_filter_by_search_and_the_other_users_rows_never_show(
    client: TestClient, ids: dict[str, int]
) -> None:
    assert _titles(client, "&q=gym") == ["Gym"]
    assert _titles(client, "&q=theirs") == []
    html = client.get(f"/ledger?{NOV}&q=gym").text
    assert _html.resolve_one(html, ledger.filter_search)["value"] == "gym"
    assert "Theirs only" not in client.get(f"/ledger?{NOV}").text


def test_the_form_swaps_the_table_and_keeps_the_range(
    client: TestClient, ids: dict[str, int]
) -> None:
    html = client.get(f"/ledger?{NOV}&from=2026-11-01&to=2026-11-30&type=planned").text
    form = _html.resolve_one(html, ledger.filters_form)
    assert form["hx-get"] == "/ledger/table"
    assert form["hx-target"] == "#ledger-table"
    hidden = ledger.hidden_inputs(html, ledger.filters_form)
    assert hidden == {"view": "upcoming", "from": "2026-11-01", "to": "2026-11-30"}
    # the swapped fragment carries the range bar again, with the filters in its links
    frag = client.get(f"/ledger/table?{NOV}&from=2026-11-01&to=2026-11-30&type=planned").text
    assert _html.exists(frag, ledger.range_bar)
    assert "type=planned" in str(_html.resolve_one(frag, ledger.range_picker))
    cleared = client.get(f"/ledger?{NOV}&all=1&q=gym").text
    assert ledger.hidden_inputs(cleared, ledger.filters_form) == {"view": "upcoming", "all": "1"}


def test_filter_change_pushes_the_page_url_with_range_and_filters(
    client: TestClient, ids: dict[str, int]
) -> None:
    r = client.get(
        f"/ledger/table?{NOV}&from=2026-11-01&to=2026-11-30&type=planned&q=&category_id=",
        headers={"HX-Trigger": "ledger-filters", "HX-Request": "true"},
    )
    pushed = r.headers["HX-Push-Url"]
    assert urlsplit(pushed).path == "/ledger"
    assert parse_qs(urlsplit(pushed).query) == {
        "view": ["upcoming"],
        "from": ["2026-11-01"],
        "to": ["2026-11-30"],
        "type": ["planned"],
    }


def test_no_match_with_a_next_date_offers_search_all_and_the_date(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    _planned(
        db,
        USER_ID,
        day=date(2027, 1, 15),
        cat=ids["rent"],
        acct=ids["main"],
        amount=90000,
        text="Car insurance",
    )
    html = client.get(f"/ledger?{NOV}&q=car+insurance").text
    assert not _html.exists(html, ledger.empty_state)
    assert _html.text_of(html, ledger.no_match) == (
        "No matches for “car insurance” in nov · 01 nov \u2013 30 nov. "
        "search all → next: fri 15 jan 2027"
    )
    link = _html.resolve_one(html, ledger.search_all)
    assert parse_qs(urlsplit(str(link["href"])).query) == {
        "view": ["upcoming"],
        "all": ["1"],
        "q": ["car insurance"],
    }
    assert _html.text_of(html, ledger.next_match) == "next: fri 15 jan 2027"
    # the page shows the next match when the search is widened
    assert _titles(client, "&all=1&q=car+insurance") == ["Car insurance"]


def test_no_match_without_a_next_date_shows_no_next_text(
    client: TestClient, ids: dict[str, int]
) -> None:
    html = client.get(f"/ledger?{NOV}&q=nothing+like+it").text
    assert _html.text_of(html, ledger.no_match) == (
        "No matches for “nothing like it” in nov · 01 nov \u2013 30 nov. search all →"
    )
    assert not _html.exists(html, ledger.next_match)
    assert _html.exists(html, ledger.search_all)


def test_no_match_on_the_cleared_range_has_no_search_all(
    client: TestClient, ids: dict[str, int]
) -> None:
    html = client.get(f"/ledger?{NOV}&all=1&q=nothing+like+it").text
    assert _html.exists(html, ledger.no_match)
    assert not _html.exists(html, ledger.search_all)


def test_no_match_for_a_non_search_filter(client: TestClient, ids: dict[str, int]) -> None:
    html = client.get(f"/ledger?{NOV}&type=recurring&direction=income").text
    assert _html.text_of(html, ledger.no_match).startswith(
        "No matches for these filters in nov · 01 nov \u2013 30 nov."
    )


def test_empty_range_without_filters_keeps_the_empty_state(
    client: TestClient, ids: dict[str, int]
) -> None:
    html = client.get(f"/ledger?{NOV}&from=2026-02-01&to=2026-02-28").text
    assert _html.exists(html, ledger.empty_state)
    assert not _html.exists(html, ledger.no_match)


def test_the_type_filter_footer_names_what_it_hides(
    client: TestClient, ids: dict[str, int]
) -> None:
    html = client.get(f"/ledger?{NOV}&all=1&type=planned").text
    assert "3 planned items · recurring hidden by the type filter" in _html.text_of(
        html, ledger.upcoming_footer
    )


def test_export_menu_links_carry_the_range_and_filters(
    client: TestClient, ids: dict[str, int]
) -> None:
    query = f"from=2026-11-01&to=2026-11-30&type=planned&category_id={ids['rent']}&q=gym"
    hrefs = ledger.export_hrefs(client.get(f"/ledger?{NOV}&{query}").text)
    assert set(hrefs) == {"export as csv", "export as parquet"}
    for label, fmt in (("export as csv", "csv"), ("export as parquet", "parquet")):
        parts = urlsplit(hrefs[label])
        assert parts.path == "/upcoming/export"
        assert parse_qs(parts.query) == {
            "from": ["2026-11-01"],
            "to": ["2026-11-30"],
            "type": ["planned"],
            "category_id": [str(ids["rent"])],
            "q": ["gym"],
            "format": [fmt],
        }
    # the table swap refreshes the menu out of band with the new filters
    frag = client.get(f"/ledger/table?{NOV}&type=recurring").text
    assert parse_qs(urlsplit(ledger.export_hrefs(frag)["export as csv"]).query) == {
        "type": ["recurring"],
        "format": ["csv"],
    }
    assert by_id("ledger-export") is not None
