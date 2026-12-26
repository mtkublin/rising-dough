"""Guide v5 placeholders (#799): the cards name the user's own values, never another user's."""

from __future__ import annotations

import sqlite3
from datetime import date

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from budget_planner.domain import guide
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.budgets import NewBudgetDefault, NewBudgetOneOffOverride
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.recurring import NewRecurringRule
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    budgets as budgets_repo,
    categories as categories_repo,
    recurring as recurring_repo,
    transactions as transactions_repo,
)
from budget_planner.services import guide_facts
from budget_planner.web.guide_card import GuideCard, GuideStarter
from budget_planner.web.guide_view import card_view

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db
pytestmark = pytest.mark.usefixtures("pinned_default_clock")  # 2026-11-21

TODAY = date(2026, 11, 21)
LEVI = GuideStarter(show=True, name="Levi")
ARROW = "\N{SINGLE RIGHT-POINTING ANGLE QUOTATION MARK}"
BULLET = "\N{BULLET}"


def _seed(db: sqlite3.Connection, user_id: int, *, tag: str) -> None:
    """One user's accounts, pay, bill, transfer and budgets; `tag` makes the names theirs."""
    main = accounts_repo.create(
        db, user_id, NewAccount(name=f"Main {tag}", currency="PLN", opening_balance=0)
    ).id
    savings = accounts_repo.create(
        db, user_id, NewAccount(name=f"Savings {tag}", currency="PLN", opening_balance=0)
    ).id
    income = categories_repo.create(
        db, user_id, NewCategory(name=f"Pay {tag}", direction=Direction.INCOME)
    )
    food = categories_repo.create(
        db, user_id, NewCategory(name=f"Food {tag}", direction=Direction.EXPENSE)
    )
    transit = categories_repo.create(
        db,
        user_id,
        NewCategory(name=f"Transit {tag}", direction=Direction.TRANSIT, is_system=True),
    )
    for category, amount, note in ((income, 500000, f"Salary {tag}"), (food, 12000, "")):
        recurring_repo.create_rule(
            db,
            user_id,
            NewRecurringRule(
                cadence=Cadence.MONTHLY,
                start_date=date(2026, 12, 5),
                category_id=category.id,
                account_id=main,
                default_amount=amount,
                default_description=note,
            ),
        )
    transactions_repo.create(
        db,
        user_id,
        NewTransaction(
            operation_date=TODAY,
            category_id=transit.id,
            account_id=main,
            dest_account_id=savings,
            amount=123456,
        ),
    )
    budgets_repo.set_default(db, user_id, NewBudgetDefault(category_id=food.id, amount=45000))
    budgets_repo.set_one_off(
        db,
        user_id,
        NewBudgetOneOffOverride(category_id=food.id, year=2026, month=6, amount=30000),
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


def _two_users(db: sqlite3.Connection) -> None:
    db.execute("INSERT INTO users (id, name) VALUES (2, 'other')")
    _seed(db, 2, tag="B")
    _seed(db, 1, tag="A")


def test_a_fresh_user_keeps_the_placeholder_free_lines(db: sqlite3.Connection) -> None:
    transfer = _card(db, 1, "transfer", "/ledger")
    assert transfer.body == "Your transfer is in. Both balances changed; your budget didn't."
    assert _card(db, 1, "pay", "/ledger").body == "Your pay repeats. Its next date is in Upcoming."
    assert _card(db, 1, "budget", "/plan?tab=budget").body == "Your budget is set."
    assert _card(db, 1, "budget", "/plan?tab=budget", done=False).body == (
        "A budget is how much you plan to spend on a category each period. Press set budget on "
        "one of your expense categories. A rough guess is fine."
    )


def test_transfer_card_names_the_amount_and_both_accounts(db: sqlite3.Connection) -> None:
    _two_users(db)
    card = _card(db, 1, "transfer", "/ledger")
    assert card.body == (
        "1,234.56 PLN moved from Main A to Savings A. Both balances changed; your budget didn't."
    )
    assert [p.text for p in card.pins] == [
        "One row, from Main A to Savings A. It never counts as income or spending."
    ]
    assert "Main B" not in card.body and "Savings B" not in card.body


def test_pay_and_bill_cards_name_the_rule_cadence_and_next_date(db: sqlite3.Connection) -> None:
    _two_users(db)
    assert _card(db, 1, "pay", "/ledger").body == (
        "Salary A repeats monthly. Its next date, 5 dec, is in a later period: step ahead in "
        "Upcoming to see it."
    )
    assert _card(db, 1, "bill", "/ledger").body == (
        "Food A repeats monthly. It's due next on 5 dec, in a later period: step ahead in "
        "Upcoming to see it."
    )


def test_rules_card_starts_with_the_pay_and_names_both_rules(db: sqlite3.Connection) -> None:
    _two_users(db)
    card = _card(db, 1, "rules", "/plan/rules", done=False)
    assert card.body == "Everything that repeats lives here, starting with Salary A."
    texts = {p.target: p.text for p in card.pins}
    assert texts["next"] == "Salary A's next date. It stays in Upcoming until you promote it."
    assert texts["menu"].startswith("Edit or delete Food A. ")


def test_budget_cards_name_the_category_and_amount(db: sqlite3.Connection) -> None:
    _two_users(db)
    assert _card(db, 1, "budget", "/plan?tab=budget").body == "Food A has 450.00 PLN each period."
    assert _card(db, 1, "one_month", "/plan?tab=budget").body == (
        f"Food A has 300.00 PLN for june only. Plan {ARROW} Year marks it {BULLET}."
    )


def test_budget_body_rings_the_first_open_category(db: sqlite3.Connection) -> None:
    categories_repo.create(db, 1, NewCategory(name="Rent", direction=Direction.EXPENSE))
    categories_repo.create(db, 1, NewCategory(name="Apples", direction=Direction.EXPENSE))
    card = _card(db, 1, "budget", "/plan?tab=budget", done=False)
    assert card.body == (
        "A budget is how much you plan to spend on a category each period. Press set budget on "
        "Apples. A rough guess is fine."
    )


def test_promoted_planned_step_says_promoted(db: sqlite3.Connection) -> None:
    before = _card(db, 1, "planned", "/ledger?view=upcoming")
    assert before.body == "Your planned item is in Upcoming. Nothing has moved yet."
    after = _card(db, 1, "planned", "/ledger?view=upcoming", ticked=("promote",))
    assert after.body == "It's a happened entry now, in Actual."  # the ticked task says "promoted"
    assert after.pins == ()  # the row left Upcoming: nothing to light, no pager


def test_the_ripple_done_card_still_shows_spent_committed_and_left(db: sqlite3.Connection) -> None:
    card = _card(db, 1, "ripple", "/plan?tab=forecast")
    assert card.body == (
        "That's the ripple. On Budget, Spent, Committed and Left show what your entries did to "
        "this period. Next: a goal, if you're saving for one."
    )


def test_the_transfer_dialog_rings_the_kind_tab_and_the_category_field(
    client: TestClient, db: sqlite3.Connection
) -> None:
    for name in ("One", "Two"):
        accounts_repo.create(db, 1, NewAccount(name=name, currency="PLN", opening_balance=0))
    db.execute(
        "INSERT INTO guide_state (user_id, status, current_step, scope, version)"
        " VALUES (1, 'in_progress', 'transfer', 'all', 1)"
        " ON CONFLICT (user_id) DO UPDATE SET current_step = 'transfer', status = 'in_progress'"
    )
    db.commit()
    here = {"HX-Request": "true", "HX-Current-URL": "https://testserver/ledger"}
    card = BeautifulSoup(client.get("/guide/card", headers=here).text, "html.parser")
    shell = card.select_one("#guide-card")
    assert shell is not None
    assert shell["data-guide-dialog-ring"] == "kind-happened category-field"
    dialog = BeautifulSoup(
        client.get("/add?when=happened&dialog=1", headers={"HX-Request": "true"}).text,
        "html.parser",
    )
    assert [e["data-guide-target"] for e in dialog.select("[data-guide-target]")] == [
        "kind-happened",
        "kind-planned",
        "kind-repeats",
        "category-field",
    ]
