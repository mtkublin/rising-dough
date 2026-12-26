"""Guide v5 rows deferred by #811 (#813): the step 8 bill point lights the bill's Upcoming row,
the Accounts Net worth point names the converted net worth, and step 9 drops the points that
light nothing when its item is in a later period. Another user's rows never show."""

from __future__ import annotations

import sqlite3
from datetime import date
from decimal import Decimal

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from budget_planner.domain import guide
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.fx import NewFxRate
from budget_planner.domain.planned import NewPlannedTransaction
from budget_planner.domain.recurring import NewRecurringRule
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    fx as fx_repo,
    planned as planned_repo,
    recurring as recurring_repo,
)
from budget_planner.services import guide_facts
from budget_planner.web.guide_card import GuideCard, GuideStarter
from budget_planner.web.guide_view import card_view, page_tour_card
from tests.contract.conftest import covers
from tests.ui_map import _html, ledger as ledger_map

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db
pytestmark = pytest.mark.usefixtures("pinned_default_clock")  # 2026-11-21

TODAY = date(2026, 11, 21)
LEVI = GuideStarter(show=True, name="Levi")
BILL_POINT = "Due 25 nov. Once its category has a budget, it counts as committed."


def _user_two(db: sqlite3.Connection) -> None:
    db.execute("INSERT INTO users (id, name) VALUES (2, 'other')")


def _bill(db: sqlite3.Connection, user_id: int, *, start: date, tag: str = "") -> int:
    account = accounts_repo.create(
        db, user_id, NewAccount(name=f"Main{tag}", currency="PLN", opening_balance=100000)
    ).id
    rent = categories_repo.create(
        db, user_id, NewCategory(name=f"Rent{tag}", direction=Direction.EXPENSE)
    )
    rule = recurring_repo.create_rule(
        db,
        user_id,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=start,
            category_id=rent.id,
            account_id=account,
            default_amount=250000,
            default_description=f"Rent{tag}",
        ),
    )
    db.commit()
    return rule.id


def _guide_on(db: sqlite3.Connection, step: str) -> None:
    db.execute(
        "INSERT INTO guide_state (user_id, status, current_step, scope, version)"
        " VALUES (1, 'in_progress', ?, 'all', 1)"
        " ON CONFLICT (user_id) DO UPDATE SET status = 'in_progress',"
        " current_step = excluded.current_step",
        (step,),
    )
    db.commit()


def _done_card(db: sqlite3.Connection, step: str, path: str) -> GuideCard:
    state = guide.GuideState("in_progress", step, None, ((step, "done"),))
    facts = guide_facts.build(db, 1, TODAY)
    card = card_view(state, facts, path, LEVI, currency="PLN")
    assert card is not None
    return card


@covers("GET /ledger")
def test_the_bill_point_reads_the_due_date_and_lights_slot_7(db: sqlite3.Connection) -> None:
    _bill(db, 1, start=date(2026, 11, 25))
    card = _done_card(db, "bill", "/ledger?view=upcoming")
    assert [(p.number, p.lead, p.text, p.slot) for p in card.pins] == [
        (1, "Your bill.", BILL_POINT, 7)
    ]


def test_the_bill_point_is_dropped_when_the_bill_is_in_a_later_period(
    db: sqlite3.Connection,
) -> None:
    _bill(db, 1, start=date(2026, 12, 5))
    assert _done_card(db, "bill", "/ledger?view=upcoming").pins == ()


@covers("GET /ledger")
def test_upcoming_carries_slot_7_on_the_bills_row_only(
    client: TestClient, db: sqlite3.Connection
) -> None:
    rule = _bill(db, 1, start=date(2026, 11, 25))
    _user_two(db)
    _bill(db, 2, start=date(2026, 11, 26), tag="B")
    _guide_on(db, "bill")
    page = client.get("/ledger?view=upcoming").text
    soup = BeautifulSoup(page, "html.parser")
    assert len(soup.select('[data-guide-pin="7"]')) == 1  # one hole, user 2's bill is not listed
    rows = _html.resolve(page, ledger_map.recurring_row(rule))
    assert [r.get("id") for r in rows] == [f"upcoming-r-{rule}-2026-11-25"]
    assert rows[0].get("data-guide-pin") == "7"  # on the row itself, not a cell (display: contents)


@covers("GET /ledger")
def test_upcoming_has_no_slot_7_while_the_guide_is_elsewhere(
    client: TestClient, db: sqlite3.Connection
) -> None:
    _bill(db, 1, start=date(2026, 11, 25))
    _guide_on(db, "planned")
    page = client.get("/ledger?view=upcoming").text
    assert BeautifulSoup(page, "html.parser").select('[data-guide-pin="7"]') == []


def _planned(db: sqlite3.Connection, due: date) -> None:
    account = accounts_repo.create(db, 1, NewAccount(name="Main", currency="PLN")).id
    food = categories_repo.create(db, 1, NewCategory(name="Food", direction=Direction.EXPENSE))
    planned_repo.create(
        db,
        1,
        NewPlannedTransaction(
            operation_date=due,
            category_id=food.id,
            account_id=account,
            amount=18000,
            description="Dinner",
        ),
    )
    db.commit()


def test_step_9_with_an_item_in_this_period_keeps_both_points(db: sqlite3.Connection) -> None:
    _planned(db, date(2026, 11, 28))
    card = _done_card(db, "planned", "/ledger?view=upcoming")
    assert [(p.number, p.target, p.slot) for p in card.pins] == [(3, "promote", 3), (4, "menu", 4)]
    assert card.body == ("Dinner is due 28 nov. Nothing has moved yet: it waits in Upcoming.")


def test_step_9_with_only_a_later_period_item_drops_the_points_that_light_nothing(
    db: sqlite3.Connection,
) -> None:
    _planned(db, date(2026, 12, 3))
    card = _done_card(db, "planned", "/ledger?view=upcoming")
    assert card.pins == ()  # the pager counts the points shown: none
    assert card.body == (
        "Dinner is due 3 dec, in a later period. Nothing has moved yet: step ahead in "
        "Upcoming to see it."
    )


def _two_currencies(db: sqlite3.Connection, user_id: int, *, eur: int, pln: int) -> None:
    accounts_repo.create(db, user_id, NewAccount(name="Main", currency="PLN", opening_balance=pln))
    accounts_repo.create(db, user_id, NewAccount(name="Euro", currency="EUR", opening_balance=eur))
    db.commit()


def _net_worth_point(db: sqlite3.Connection) -> str:
    facts = guide_facts.build(db, 1, TODAY, base_currency="PLN")
    card = page_tour_card("/accounts", LEVI, "/accounts", facts, "PLN")
    assert card is not None
    return {p.target: p.text for p in card.pins}["net-worth"]


def test_the_net_worth_point_converts_foreign_accounts_through_the_cached_rate(
    db: sqlite3.Connection,
) -> None:
    fx_repo.upsert_rate(
        db, NewFxRate(date=date(2026, 11, 20), from_ccy="EUR", to_ccy="PLN", rate=Decimal("4.30"))
    )
    _two_currencies(db, 1, eur=10000, pln=424000)  # 100.00 EUR x 4.30 + 4,240.00 PLN
    _user_two(db)
    accounts_repo.create(db, 2, NewAccount(name="Theirs", currency="PLN", opening_balance=99999900))
    db.commit()
    assert _net_worth_point(db) == (
        "Everything you own minus what you owe. Your net worth is 4,670.00 PLN, with other "
        "currencies converted to PLN."
    )
    assert guide_facts.build(db, 2, TODAY, base_currency="PLN").net_worth == guide.NetWorthFact(
        999999_00, "PLN", False
    )


def test_the_net_worth_point_of_a_single_currency_does_not_say_converted(
    db: sqlite3.Connection,
) -> None:
    accounts_repo.create(db, 1, NewAccount(name="Main", currency="PLN", opening_balance=424000))
    db.commit()
    assert _net_worth_point(db) == (
        "Everything you own minus what you owe. Your net worth is 4,240.00 PLN."
    )


def test_the_net_worth_point_keeps_its_plain_line_without_a_cached_rate(
    db: sqlite3.Connection,
) -> None:
    _two_currencies(db, 1, eur=10000, pln=424000)  # no EUR rate cached
    assert _net_worth_point(db) == "Everything you own minus what you owe, in PLN."


def test_facts_without_a_base_currency_read_no_net_worth(db: sqlite3.Connection) -> None:
    accounts_repo.create(db, 1, NewAccount(name="Main", currency="PLN", opening_balance=424000))
    db.commit()
    assert guide_facts.build(db, 1, TODAY).net_worth is None
