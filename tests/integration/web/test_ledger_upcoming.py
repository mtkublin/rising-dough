"""T-LU15 (F3.12a-g, D5): Ledger > Upcoming page: tabs, range bar, day groups, row states, hero.

The frozen suite clock is sat 21 nov 2026 and no income anchor is set, so the pay period is the
calendar month. Amounts, nets and states are asserted exactly and also against the service
(``build_upcoming``), so the page cannot drift from the numbers the export and Today read.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import date

import pytest
from bs4 import Tag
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
from budget_planner.services import (
    planned as planned_service,
    recurring as recurring_service,
    recurring_formula,
    upcoming_ledger,
    upcoming_range,
)
from tests.auth_support import seed_login_user
from tests.ui_map import _html, ledger
from tests.ui_map.locator import by_id

pytestmark = pytest.mark.integration

USER_ID = 1
TODAY = date(2026, 11, 21)


@pytest.fixture
def db(_migrated: Settings) -> Iterator[sqlite3.Connection]:
    conn = get_connection(_migrated)
    try:
        yield conn
    finally:
        conn.close()


@pytest.fixture
def ids(db: sqlite3.Connection) -> dict[str, int]:
    """Nov: overdue insurance, today's refund, gym, flat on the 30th. Dec: car, flat (override)."""
    main = accounts_repo.create(db, USER_ID, NewAccount(name="Main", currency="PLN")).id
    rent = categories_repo.create(
        db, USER_ID, NewCategory(name="Rent", direction=Direction.EXPENSE)
    ).id
    pay = categories_repo.create(
        db, USER_ID, NewCategory(name="Refund", direction=Direction.INCOME)
    ).id
    out: dict[str, int] = {"main": main, "rent": rent, "pay": pay}
    for key, cat, day, amount, text in (
        ("late", rent, date(2026, 11, 18), 41200, "Annual insurance"),
        ("refund", pay, TODAY, 112045, "Tax refund"),
        ("gym", rent, date(2026, 11, 25), 5000, "Gym"),
        ("car", rent, date(2026, 12, 10), 223980, "Car"),
    ):
        out[key] = planned_repo.create(
            db,
            USER_ID,
            NewPlannedTransaction(
                operation_date=day,
                category_id=cat,
                account_id=main,
                amount=amount,
                description=text,
            ),
        ).id
    out["flat"] = recurring_repo.create_rule(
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
            rule_id=out["flat"],
            occurrence_date=date(2026, 12, 30),
            state=OverrideState.OVERRIDDEN,
            amount_override=65000,
        ),
    )
    return out


def _part(hero: Tag, name: str) -> str:
    """Text of one part of the hero (label, figure, unit, note)."""
    el = hero.find(class_=f"rd-hero__{name}")
    assert el is not None
    return el.get_text(strip=True)


def test_old_views_answer_422(client: TestClient) -> None:
    for old in ("planned", "recurring"):
        r = client.get(f"/ledger?view={old}")
        assert r.status_code == 422, old
        assert client.get(f"/ledger/table?view={old}").status_code == 422


def test_this_period_groups_amounts_and_states(client: TestClient, ids: dict[str, int]) -> None:
    html = client.get("/ledger?view=upcoming").text
    assert ledger.upcoming_heads(html) == [
        "OVERDUE · 1 NET \u2212412.00",
        "TODAY · SAT 21 NOV NET +1,120.45",
        "WED 25 NOV NET \u221250.00",
        "MON 30 NOV NET \u2212700.00",
    ]
    assert ledger.upcoming_rows(html) == [
        (
            "Annual insurance",
            "\u2212412.00 PLN",
            "▲ overdue 3 days",
            "Main · planned · due wed 18 nov · ▲ overdue 3 days",
        ),
        ("Tax refund", "+1,120.45 PLN", "● due today", "Main · planned · ● due today"),
        ("Gym", "\u221250.00 PLN", "in 4 days", "Main · planned · in 4 days"),
        (
            "Flat",
            "\u2212700.00 PLN",
            "in 9 days",
            "Main · repeats monthly · in 9 days",
        ),
    ]
    assert _html.exists(html, ledger.upcoming_row(f"p-{ids['late']}-2026-11-18"))
    assert "rd-up-day--today" in str(_html.resolve_one(html, ledger.upcoming_table))


def test_this_period_hero_tabs_and_range_bar(client: TestClient, ids: dict[str, int]) -> None:
    html = client.get("/ledger?view=upcoming").text
    hero = _html.resolve_one(html, ledger.schedule_hero)
    assert _part(hero, "label") == ("upcoming · nov · 01 nov \u2013 30 nov")
    assert _part(hero, "figure") == "\u221241.55"
    assert _part(hero, "unit") == "PLN net"
    assert _part(hero, "note") == (
        "in +1,120.45 · out \u22121,162.00 · still to come +370.45 "
        "· 4 items · 1 overdue · 1 due today"
    )
    tabs = [
        a.get_text(strip=True) for a in _html.resolve_one(html, by_id("ledger-tabs")).find_all("a")
    ]
    assert tabs == ["actual 0", "upcoming 4"]
    bar = " ".join(_html.resolve_one(html, ledger.range_bar).get_text(" ").split())
    assert "nov 01 nov \u2013 30 nov" in bar
    assert not _html.exists(html, ledger.this_period)  # already on the current period
    assert _html.resolve_one(html, ledger.next_period)["href"] == "/ledger?view=upcoming&step=1"
    assert _html.resolve_one(html, ledger.prev_period)["href"] == "/ledger?view=upcoming&step=-1"
    assert "4 items · period ends mon 30 nov" in _html.text_of(html, ledger.upcoming_footer)
    assert "dec · 01 dec \u2013 31 dec →" in _html.text_of(html, ledger.upcoming_footer)


def test_hero_and_rows_equal_the_service(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    fx = recurring_formula.formula_fx_for(db, USER_ID, Settings(), TODAY)
    view = upcoming_ledger.build_upcoming(
        db,
        USER_ID,
        fx=fx,
        range=upcoming_range.current(db, USER_ID, TODAY),
        filters=upcoming_ledger.UpcomingFilters(),
        today=TODAY,
    )
    assert view.hero.net_base == -4155
    assert view.hero.in_base == 112045
    assert view.hero.out_base == 116200
    assert view.hero.still_to_come_base == 37045
    html = client.get("/ledger?view=upcoming").text
    amounts = [r[1] for r in ledger.upcoming_rows(html)]
    expected = [
        f"{'+' if r.occurrence.direction is Direction.INCOME else chr(0x2212)}"
        f"{r.occurrence.amount // 100:,}.{r.occurrence.amount % 100:02d} PLN"
        for r in (*view.overdue, *(row for d in view.days for row in d.rows))
    ]
    assert amounts == expected


def test_next_period_shows_the_override_and_a_way_back(
    client: TestClient, ids: dict[str, int]
) -> None:
    html = client.get("/ledger?view=upcoming&step=1").text
    assert ledger.upcoming_heads(html) == [
        "THU 10 DEC NET \u22122,239.80",
        "WED 30 DEC NET \u2212650.00",
    ]
    rows = ledger.upcoming_rows(html)
    assert [(t, a, s) for t, a, s, _ in rows] == [
        ("Car", "\u22122,239.80 PLN", "in 19 days"),
        ("Flat ↻ override", "\u2212650.00 PLN", "in 39 days"),
    ]
    assert _html.resolve_one(html, ledger.this_period)["href"] == "/ledger?view=upcoming"
    assert _html.resolve_one(html, ledger.next_period)["href"] == "/ledger?view=upcoming&step=2"
    assert _html.resolve_one(html, ledger.prev_period)["href"] == "/ledger?view=upcoming"
    hero = _html.resolve_one(html, ledger.schedule_hero)
    assert _part(hero, "figure") == "\u22122,889.80"
    # no overdue group: the range does not hold today
    assert not any(h.startswith("OVERDUE") for h in ledger.upcoming_heads(html))


def test_all_clears_the_range_and_disables_the_arrows(
    client: TestClient, ids: dict[str, int]
) -> None:
    html = client.get("/ledger?view=upcoming&all=1&type=planned").text
    assert [r[0] for r in ledger.upcoming_rows(html)] == [
        "Annual insurance",
        "Tax refund",
        "Gym",
        "Car",
    ]
    assert not _html.exists(html, ledger.next_period)  # disabled: a button, not a link
    assert not _html.exists(html, ledger.prev_period)
    bar = _html.resolve_one(html, ledger.range_bar)
    assert [b["aria-label"] for b in bar.find_all("button", disabled=True)] == [
        "Previous period",
        "Next period",
    ]
    assert (
        _html.resolve_one(html, ledger.this_period)["href"] == "/ledger?view=upcoming&type=planned"
    )
    hero = _html.resolve_one(html, ledger.schedule_hero)
    assert _part(hero, "label") == ("upcoming · all · until 21 nov 2027")
    assert _part(hero, "figure") == "\u22121,581.35"


def test_custom_range_and_a_second_users_rows_absent(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    seed_login_user(db, user_id=2, email="two@example.test")
    other_acc = accounts_repo.create(db, 2, NewAccount(name="Theirs", currency="PLN")).id
    other_cat = categories_repo.create(
        db, 2, NewCategory(name="Secret", direction=Direction.EXPENSE)
    ).id
    planned_repo.create(
        db,
        2,
        NewPlannedTransaction(
            operation_date=date(2026, 11, 26),
            category_id=other_cat,
            account_id=other_acc,
            amount=999,
            description="Not yours",
        ),
    )
    html = client.get("/ledger?view=upcoming&from=2026-11-24&to=2026-11-26").text
    assert [r[0] for r in ledger.upcoming_rows(html)] == ["Gym"]
    bar = " ".join(_html.resolve_one(html, ledger.range_bar).get_text(" ").split())
    assert "24 nov \u2013 26 nov" in bar
    assert _html.resolve_one(html, ledger.next_period)["href"] == (
        "/ledger?view=upcoming&from=2026-11-24&to=2026-11-26&step=1"
    )
    assert _html.exists(html, ledger.this_period)


def test_empty_period_offers_a_new_entry_and_show_all(
    client: TestClient, ids: dict[str, int]
) -> None:
    html = client.get("/ledger?view=upcoming&from=2027-03-01&to=2027-03-02&type=planned").text
    assert ledger.upcoming_rows(html) == []
    assert "Nothing planned or repeating in 01 mar \u2013 02 mar." in _html.page_text(html)
    assert _html.exists(html, by_id("rd-up-range-pick"))


def test_bad_range_params_are_422(client: TestClient) -> None:
    assert client.get("/ledger?view=upcoming&from=2026-11-24").status_code == 422
    assert client.get("/ledger?view=upcoming&from=2026-11-26&to=2026-11-24").status_code == 422


def test_table_fragment_refreshes_hero_and_tabs(client: TestClient, ids: dict[str, int]) -> None:
    r = client.get("/ledger/table?view=upcoming&step=1", headers={"HX-Request": "true"})
    assert r.status_code == 200
    assert [x[0] for x in ledger.upcoming_rows(r.text)] == ["Car", "Flat ↻ override"]
    region = _html.resolve_one(r.text, ledger.table_container)
    assert region["hx-get"] == "/ledger/table?view=upcoming&step=1"
    assert _html.resolve_one(r.text, ledger.schedule_hero)["hx-swap-oob"] == "true"
    assert _html.resolve_one(r.text, by_id("ledger-tabs"))["hx-swap-oob"] == "true"


def test_promoted_row_is_muted_with_a_view_link_and_skipped_row_has_undo(
    client: TestClient, db: sqlite3.Connection, ids: dict[str, int]
) -> None:
    txn = planned_service.promote_to_actual(
        db, USER_ID, ids["gym"], planned_service.PromotionEdits()
    )
    recurring_service.skip_occurrence(db, USER_ID, ids["flat"], date(2026, 11, 30))
    html = client.get("/ledger?view=upcoming").text
    gym = _html.resolve_one(html, ledger.upcoming_row(f"p-{ids['gym']}-2026-11-25"))
    assert "rd-up-row--done" in gym["class"]
    assert gym["data-state"] == "promoted"
    link = gym.find("a", href=True)
    assert link is not None
    assert link.get_text(strip=True) == "view"
    assert link["href"] == f"/transactions/{txn.id}/edit"
    assert not gym.find(class_="rd-up-promote")
    flat = _html.resolve_one(html, ledger.upcoming_row(f"r-{ids['flat']}-2026-11-30"))
    assert "rd-up-row--skipped" in flat["class"]
    assert flat["data-state"] == "skipped"
    assert flat.find("button", string="undo") is not None
    status = {r[0]: r[2] for r in ledger.upcoming_rows(html)}
    assert status["Gym"] == "\u2713 promoted \u00b7 view"
    assert status["Flat"] == "\u2013 skipped \u00b7 undo"
    # a skipped row stays out of the hero totals: only the refund and the overdue bill are left
    hero = _html.resolve_one(html, ledger.schedule_hero)
    assert _part(hero, "note") == (
        "in +1,120.45 · out \u2212462.00 · still to come +1,120.45 · 4 items "
        "· 1 promoted · 1 overdue · 1 due today · 1 skipped"
    )


def test_row_menu_opens_the_existing_dialogs(client: TestClient, ids: dict[str, int]) -> None:
    html = client.get("/ledger?view=upcoming").text
    gym = ledger.upcoming_row(f"p-{ids['gym']}-2026-11-25")
    actions = ledger.menu_actions(html, gym)
    assert {k: v.get("hx-get") for k, v in actions.items()} == {
        "edit": f"/planned/{ids['gym']}/edit",
        "cancel": None,
    }
    flat = ledger.upcoming_row(f"r-{ids['flat']}-2026-11-30")
    actions = ledger.menu_actions(html, flat)
    assert {k: v.get("hx-get") for k, v in actions.items()} == {
        "edit rule": f"/recurring/{ids['flat']}/edit",
        "cancel": None,
    }
