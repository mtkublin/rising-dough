"""Guide v5 placeholders, the rest (#811): steps 1-4, 9, 11, 12, 15 and the tours name the user's
own values, a fresh user keeps the placeholder-free lines, and another user's rows never show."""

from __future__ import annotations

import sqlite3
from datetime import date

import pytest

from budget_planner.domain import guide
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.budgets import NewBudgetDefault
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.planned import NewPlannedTransaction
from budget_planner.domain.recurring import NewRecurringRule
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    budgets as budgets_repo,
    categories as categories_repo,
    planned as planned_repo,
    recurring as recurring_repo,
    transactions as transactions_repo,
)
from budget_planner.services import guide_facts
from budget_planner.web.guide_card import GuideCard, GuideStarter
from budget_planner.web.guide_view import card_view, page_tour_card

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db
pytestmark = pytest.mark.usefixtures("pinned_default_clock")  # 2026-11-21

TODAY = date(2026, 11, 21)
LEVI = GuideStarter(show=True, name="Levi")
DASH = "\N{EN DASH}"


def _seed(
    db: sqlite3.Connection, user_id: int, *, tag: str, due: date = date(2026, 11, 28)
) -> None:
    """One user's account, categories, entry, planned item and pay rule; `tag` makes them theirs."""
    main = accounts_repo.create(
        db, user_id, NewAccount(name=f"Main {tag}", currency="PLN", opening_balance=424000)
    ).id
    income = categories_repo.create(
        db, user_id, NewCategory(name=f"Pay {tag}", direction=Direction.INCOME)
    )
    food = categories_repo.create(
        db, user_id, NewCategory(name=f"Food {tag}", direction=Direction.EXPENSE)
    )
    categories_repo.create(db, user_id, NewCategory(name=f"Fun {tag}", direction=Direction.EXPENSE))
    transactions_repo.create(
        db,
        user_id,
        NewTransaction(
            operation_date=TODAY,
            category_id=food.id,
            account_id=main,
            amount=1200,
            description=f"Coffee {tag}",
        ),
    )
    planned_repo.create(
        db,
        user_id,
        NewPlannedTransaction(
            operation_date=due,
            category_id=food.id,
            account_id=main,
            amount=18000,
            description=f"Dinner {tag}",
        ),
    )
    recurring_repo.create_rule(
        db,
        user_id,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=date(2026, 12, 5),
            category_id=income.id,
            account_id=main,
            default_amount=500000,
            default_description=f"Salary {tag}",
        ),
    )
    db.commit()


def _card(
    db: sqlite3.Connection,
    user_id: int,
    step: str,
    path: str,
    *,
    done: bool = True,
    ticked: tuple[str, ...] = (),
) -> GuideCard:
    steps = ((step, "done"),) if done else ()
    state = guide.GuideState("in_progress", step, None, steps)  # type: ignore[arg-type]  # literal
    facts = guide_facts.build(db, user_id, TODAY)
    card = card_view(state, facts, path, LEVI, currency="PLN", ticked=ticked)
    assert card is not None
    return card


def _tour(db: sqlite3.Connection, user_id: int, page: str) -> dict[str, str]:
    facts = guide_facts.build(db, user_id, TODAY)
    card = page_tour_card(page, LEVI, page, facts, "PLN")
    assert card is not None
    return {p.target: p.text for p in card.pins}


def _two_users(db: sqlite3.Connection) -> None:
    db.execute("INSERT INTO users (id, name) VALUES (2, 'other')")
    _seed(db, 2, tag="B")
    _seed(db, 1, tag="A")


def test_a_fresh_user_keeps_the_placeholder_free_lines(db: sqlite3.Connection) -> None:
    assert _card(db, 1, "account", "/accounts").body == (
        "Your first account is in. Its balance is your net worth for now."
    )
    assert _card(db, 1, "categories", "/settings?tab=categories").body == (
        "Your categories are in. The page has three groups:"
    )
    assert _card(db, 1, "entry", "/ledger").body == (
        "Your first entry is in, in Actual: Ledger's list of what happened."
    )
    assert _card(db, 1, "planned", "/ledger?view=upcoming").body == (
        "Your planned item is in Upcoming. Nothing has moved yet."
    )
    assert _card(db, 1, "one_month", "/plan?tab=budget", done=False).body.startswith(
        "Some periods differ. In a line's"
    )
    assert _tour(db, 1, "/plan?tab=year")["unbudgeted"] == "Expense categories without an amount."
    assert "anchor" in _tour(db, 1, "/settings?tab=categories")
    assert _tour(db, 1, "/settings?tab=categories")["anchor"].startswith("The paydays of one")


def test_steps_1_to_4_name_the_account_categories_and_entry(db: sqlite3.Connection) -> None:
    _two_users(db)
    assert _card(db, 1, "account", "/accounts").body == (
        "Main A is in, with 4,240.00 PLN. Have savings or cash too? Add them now; later you'll "
        "move money between two accounts."
    )
    assert _card(db, 1, "categories", "/settings?tab=categories").body == (
        "You have 1 income category and 2 expense categories. The page has three groups:"
    )
    assert _card(db, 1, "entry", "/ledger").body == (
        "Coffee A is in Actual, Ledger's list of what happened. "
        "Once you set a budget, it counts as spent."
    )
    tour = _card(db, 1, "accounts_tour", "/accounts", done=False)
    assert tour.body == "A few things to know on this page."
    assert next(p.text for p in tour.pins) == (
        "What Main A holds now: the amount you typed, changed by every entry since."
    )
    assert [p.text for p in tour.pins][-1] == ("Everything you own minus what you owe, in PLN.")


def test_a_budgeted_entry_category_drops_the_counts_as_spent_clause(db: sqlite3.Connection) -> None:
    _seed(db, 1, tag="A")
    food = next(c for c in categories_repo.list_all(db, 1) if c.name == "Food A")
    budgets_repo.set_default(db, 1, NewBudgetDefault(category_id=food.id, amount=45000))
    db.commit()
    assert _card(db, 1, "entry", "/ledger").body == (
        "Coffee A is in Actual, Ledger's list of what happened."
    )


def test_step_9_names_the_item_and_its_due_date_in_each_variant(db: sqlite3.Connection) -> None:
    _two_users(db)
    card = _card(db, 1, "planned", "/ledger?view=upcoming")
    assert card.body == "Dinner A is due 28 nov. Nothing has moved yet: it waits in Upcoming."
    assert card.pins[0].text == (
        "Due in 7 days. When it really happens, press it. You confirm the amount and date, and "
        "it becomes a happened entry."
    )
    assert "Dinner B" not in card.body
    promoted = _card(db, 1, "planned", "/ledger?view=upcoming", ticked=("promote",))
    assert (promoted.body, promoted.pins) == ("It's a happened entry now, in Actual.", ())


@pytest.mark.parametrize(
    ("due", "body", "point"),
    [
        (
            date(2026, 11, 21),
            "Dinner A is due today. Nothing has moved yet: it waits in Upcoming.",
            "Due today.",
        ),
        (
            date(2026, 11, 19),
            "Dinner A was due 19 nov. Nothing has moved yet: it waits in Upcoming, overdue.",
            "Overdue 2 days.",
        ),
        (
            date(2026, 12, 3),
            "Dinner A is due 3 dec, in a later period. Nothing has moved yet: "
            "step ahead in Upcoming to see it.",
            "",
        ),
    ],
)
def test_step_9_due_today_overdue_and_later_period(
    db: sqlite3.Connection, due: date, body: str, point: str
) -> None:
    _seed(db, 1, tag="A", due=due)
    card = _card(db, 1, "planned", "/ledger?view=upcoming")
    assert card.body == body
    if point:  # a later-period item lights no row: the points drop out (#813)
        assert card.pins[0].text.startswith(point)
    else:
        assert card.pins == ()


def test_steps_11_and_12_name_the_period_and_the_scope(db: sqlite3.Connection) -> None:
    _two_users(db)
    food = next(c for c in categories_repo.list_all(db, 1) if c.name == "Food A")
    budgets_repo.set_default(db, 1, NewBudgetDefault(category_id=food.id, amount=45000))
    db.commit()
    done = _card(db, 1, "budget", "/plan?tab=budget")
    texts = {p.target: p.text for p in done.pins}
    assert texts["period"] == f"November: 1 nov {DASH} 30 nov, a calendar month."
    assert texts["override"] == (
        "Edit budget changes the amount or its scope: every month, every november, or this "
        "month only."
    )
    body = _card(db, 1, "one_month", "/plan?tab=budget", done=False).body
    assert body == (
        "Open Food A's \N{VERTICAL ELLIPSIS} menu, pick edit budget, then a scope: every month "
        "(default), every november, or this month only. Every november covers november each year."
    )
    assert _tour(db, 1, "/plan?tab=year")["unbudgeted"] == "1 expense category without a budget."


def test_step_15_points_and_the_categories_tour_name_the_period_and_the_anchor(
    db: sqlite3.Connection,
) -> None:
    _two_users(db)
    today = {p.target: p.text for p in _card(db, 1, "today", "/today", done=False).pins}
    assert today["per-day"] == (
        "What's left in your budget, split over the days until the period ends: 10 days left."
    )
    assert today["period-bar"] == "Where you are in this period, from 1 nov to 30 nov."
    assert today["afford"] == "Type an amount for your new per-day figure."
    anchor = _tour(db, 1, "/settings?tab=categories")["anchor"]
    assert anchor == (
        "Not set: your periods are calendar months. Choose Pay A here to start them on payday."
    )
    assert "Pay B" not in anchor


def test_year_tour_drops_the_count_point_once_every_category_has_a_budget(
    db: sqlite3.Connection,
) -> None:
    _seed(db, 1, tag="A")
    for category in categories_repo.list_all(db, 1):
        if category.direction == Direction.EXPENSE:
            budgets_repo.set_default(db, 1, NewBudgetDefault(category_id=category.id, amount=100))
    db.commit()
    facts = guide_facts.build(db, 1, TODAY)
    card = page_tour_card("/plan?tab=year", LEVI, "/plan?tab=year", facts, "PLN")
    assert card is not None
    assert [p.target for p in card.pins] == ["year", "month", "marks"]  # no pager gap


def test_the_due_clause_comes_from_the_row_the_ring_lights(db: sqlite3.Connection) -> None:
    _seed(db, 1, tag="A", due=date(2026, 11, 15))  # overdue, in this period: the lit first row
    main = accounts_repo.create(
        db, 1, NewAccount(name="Second", currency="PLN", opening_balance=0)
    ).id
    food = next(c for c in categories_repo.list_all(db, 1) if c.name == "Food A")
    planned_repo.create(  # newer, in a later period
        db,
        1,
        NewPlannedTransaction(
            operation_date=date(2026, 12, 1),
            category_id=food.id,
            account_id=main,
            amount=500,
            description="Later",
        ),
    )
    db.commit()
    card = _card(db, 1, "planned", "/ledger?view=upcoming")
    assert card.body == (
        "Dinner A was due 15 nov. Nothing has moved yet: it waits in Upcoming, overdue."
    )
    assert card.pins[0].text.startswith("Overdue 6 days. When it really happens")


def test_a_later_period_item_alone_lights_nothing_so_its_points_drop(
    db: sqlite3.Connection,
) -> None:
    _seed(db, 1, tag="A", due=date(2026, 12, 3))
    assert _card(db, 1, "planned", "/ledger?view=upcoming").pins == ()


def test_accounts_page_tour_drops_lines_whose_fact_is_false_and_numbers_the_rest_1_to_4(
    db: sqlite3.Connection,
) -> None:
    """#812: the page tour drops the Over line like the step does, and renumbers."""
    _seed(db, 1, tag="A")
    facts = guide_facts.build(db, 1, TODAY)
    assert facts.over_allocated_accounts == 0
    card = page_tour_card("/accounts", LEVI, "/accounts", facts, "PLN")
    assert card is not None
    assert [(p.number, p.target) for p in card.pins] == [  # no goal: no set-aside, no over
        (1, "balance"),
        (2, "reconcile"),
        (3, "menu"),
        (4, "net-worth"),
    ]


def test_upcoming_type_line_has_the_phone_wording(db: sqlite3.Connection) -> None:
    _seed(db, 1, tag="A")
    facts = guide_facts.build(db, 1, TODAY)
    card = page_tour_card("/ledger?view=upcoming", LEVI, "/ledger?view=upcoming", facts, "PLN")
    assert card is not None
    pin = next(p for p in card.pins if p.target == "type")
    assert (pin.phone_lead, pin.phone_text) == ("Type", "is under filters.")
    assert pin.slot == 6
