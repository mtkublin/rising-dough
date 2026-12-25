"""Accounts page: allocated, free and over-allocated per account (T-GS07, G1.5, G1.9).

Exact figures through ``accounts_data.hydrate`` and the rendered ``main`` block; the page
without any allocation is the page as before (no column, no notice, no hero sentence).
"""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import cast

import pytest

from budget_planner.config import Settings
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.goals import Goal, GoalKind, NewGoalAllocation
from budget_planner.repositories import accounts as accounts_repo, goal_allocations as alloc_repo
from budget_planner.services import goals
from budget_planner.web import accounts_data
from budget_planner.web.accounts_view import AccountRow, AccountsHero
from budget_planner.web.templating import build_jinja_env
from tests.ui_map import _html, accounts
from tests.ui_map.mockup import accounts as mockup_accounts
from tests.ui_map.mockup_routes import GOALS_ROOT

USER = 1
OTHER = 2
TODAY = date(2026, 12, 11)
SETTINGS = Settings(_env_file=None)
_PAGES = GOALS_ROOT / "pages" / "accounts"


def _goal(conn: sqlite3.Connection, name: str, user_id: int = USER) -> Goal:
    return goals.create_goal(
        conn,
        user_id,
        kind=GoalKind.ENVELOPE,
        name=name,
        target_amount=5_000_000,
        currency="PLN",
        deadline=None,
        color=None,
        note=None,
        today=TODAY,
    )


def _hold(conn: sqlite3.Connection, goal: Goal, account_id: int, amount: int) -> None:
    alloc_repo.insert(
        conn,
        goal.user_id,
        NewGoalAllocation(goal_id=goal.id, account_id=account_id, op_date=TODAY, amount=amount),
    )


def _account(
    conn: sqlite3.Connection,
    name: str,
    balance: int,
    *,
    currency: str = "PLN",
    liability: bool = False,
    limit: int | None = None,
    user_id: int = USER,
) -> int:
    return accounts_repo.create(
        conn,
        user_id,
        NewAccount(
            name=name,
            currency=currency,
            opening_balance=balance,
            is_liability=liability,
            credit_limit_minor=limit,
        ),
    ).id


def _page(conn: sqlite3.Connection) -> tuple[dict[str, object], str]:
    ctx = accounts_data.hydrate(conn, USER, SETTINGS)
    tmpl = build_jinja_env(SETTINGS).get_template("pages/accounts/index.html")
    return ctx, "".join(tmpl.blocks["main"](tmpl.new_context(ctx)))


@pytest.fixture
def seeded(conn: sqlite3.Connection) -> dict[str, int]:
    """Savings 25,000.00 holds 28,000.00 for three goals; Revolut 2,400.00 EUR holds 1,000.00."""
    conn.execute("INSERT INTO users(id, name) VALUES (?, 'other')", (OTHER,))
    ids = {
        "checking": _account(conn, "mBank Checking", 82_000),
        "savings": _account(conn, "mBank Savings", 2_500_000),
        "revolut": _account(conn, "Revolut", 240_000, currency="EUR"),
        "card": _account(conn, "Credit card", -245_574, liability=True, limit=1_497_737),
    }
    for name, amount in (("Trip", 1_000_000), ("Home", 1_300_000), ("Car", 500_000)):
        _hold(conn, _goal(conn, name), ids["savings"], amount)
    _hold(conn, _goal(conn, "Vacation"), ids["revolut"], 100_000)
    theirs = _account(conn, "Theirs", 5_000, user_id=OTHER)
    _hold(conn, _goal(conn, "Secret", OTHER), theirs, 4_000)
    return ids


def test_over_allocated_savings_row_and_notice(
    conn: sqlite3.Connection, seeded: dict[str, int]
) -> None:
    _, html = _page(conn)
    savings = accounts.aside_cell(seeded["savings"])
    assert _html.text_of(html, savings) == "▲ over by 3,000.00 28,000.00 set aside · 3 goals"
    assert _html.texts(html, accounts.goals_link) == ["3 goals"]
    assert _html.count(html, accounts.over_notice) == 1  # Revolut is not over
    notice = _html.text_of(html, accounts.over_notice)
    assert notice.startswith("▲ mBank Savings has 3,000.00 PLN more set aside than it holds.")


def test_release_from_goals_links_to_the_goals_tab_when_several_hold_it(
    conn: sqlite3.Connection, seeded: dict[str, int]
) -> None:
    _, html = _page(conn)
    assert _html.resolve_one(html, accounts.release_from_goals)["href"] == "/plan?tab=goals"


def test_release_from_goals_links_to_the_goal_when_one_holds_it(conn: sqlite3.Connection) -> None:
    acc = _account(conn, "Solo", 100_000)
    goal = _goal(conn, "Trip")
    _hold(conn, goal, acc, 150_000)
    _, html = _page(conn)
    assert _html.resolve_one(html, accounts.release_from_goals)["href"] == f"/goals/{goal.id}"
    assert _html.text_of(html, accounts.aside_cell(acc)) == (
        "▲ over by 500.00 1,500.00 set aside · Trip"
    )


def test_revolut_allocated_free_and_goal_name(
    conn: sqlite3.Connection, seeded: dict[str, int]
) -> None:
    _, html = _page(conn)
    cell = accounts.aside_cell(seeded["revolut"])
    assert _html.text_of(html, cell) == "1,000.00 set aside · 1,400.00 free Vacation"


def test_unallocated_asset_dash_and_liability_blank(
    conn: sqlite3.Connection, seeded: dict[str, int]
) -> None:
    _, html = _page(conn)
    assert _html.text_of(html, accounts.aside_cell(seeded["checking"])) == "—"
    assert _html.text_of(html, accounts.aside_cell(seeded["card"])) == ""
    assert "available 12,521.63 of 14,977.37" in _html.text_of(html, accounts.credit_utilisation)


def test_hero_gains_set_aside_and_column_heading(
    conn: sqlite3.Connection, seeded: dict[str, int]
) -> None:
    ctx, html = _page(conn)
    assert _html.exists(html, accounts.aside_column)
    # 28,000.00 PLN plus 1,000.00 EUR at the cached rate; the other user's 40.00 is absent
    hero = cast(AccountsHero, ctx["hero"])
    assert hero.set_aside_text is not None
    assert _html.text_of(html, accounts.hero_set_aside) == hero.set_aside_text
    assert hero.set_aside_text.startswith("set aside for goals 28,")


def test_free_when_not_over(conn: sqlite3.Connection) -> None:
    acc = _account(conn, "Savings", 3_000_000)
    for name, amount in (("A", 1_000_000), ("B", 700_000), ("C", 370_000)):
        _hold(conn, _goal(conn, name), acc, amount)
    ctx, html = _page(conn)
    assert _html.text_of(html, accounts.aside_cell(acc)) == (
        "20,700.00 set aside · 9,300.00 free 3 goals"
    )
    assert not _html.exists(html, accounts.over_notice)
    assert cast(AccountsHero, ctx["hero"]).set_aside_text == "set aside for goals 20,700.00"


def test_without_allocations_the_page_is_as_before(conn: sqlite3.Connection) -> None:
    first = _account(conn, "Main", 100_000)
    _account(conn, "Card", -5_000, liability=True, limit=100_000)
    ctx, html = _page(conn)
    assert not _html.exists(html, accounts.aside_column)
    assert not _html.exists(html, accounts.over_notice)
    assert not _html.exists(html, accounts.hero_set_aside)
    assert not _html.exists(html, accounts.aside_cell(first))
    assert "set aside" not in _html.page_text(html)
    assert all(row.aside is None for row in cast("list[AccountRow]", ctx["rows"]))


def test_other_users_allocations_do_not_show(
    conn: sqlite3.Connection, seeded: dict[str, int]
) -> None:
    ctx = accounts_data.hydrate(conn, OTHER, SETTINGS)
    [row] = cast("list[AccountRow]", ctx["rows"])
    assert row.name == "Theirs"
    assert row.aside is not None
    assert row.aside.allocated_text == "40.00"
    assert row.aside.free_text == "10.00"
    mine = accounts_data.hydrate(conn, USER, SETTINGS)
    assert "Theirs" not in [r.name for r in cast("list[AccountRow]", mine["rows"])]


@pytest.mark.parametrize(
    ("page", "names"),
    [
        ("accounts--over-allocated.html", ("over_notice", "release_from_goals", "goals_link")),
        ("accounts.html", ("goals_link",)),
    ],
)
def test_twins_resolve_on_the_goals_package_pages(page: str, names: tuple[str, ...]) -> None:
    html = (_PAGES / page).read_text(encoding="utf-8")
    for name in names:
        assert _html.count(html, getattr(mockup_accounts, name)) >= 1, name


def test_negative_asset_without_allocation_is_not_over_allocated(conn: sqlite3.Connection) -> None:
    held = _account(conn, "Held", 100_000)
    overdrawn = _account(conn, "Overdrawn", -66_011)
    _hold(conn, _goal(conn, "Trip"), held, 40_000)
    _, html = _page(conn)
    assert _html.text_of(html, accounts.aside_cell(overdrawn)) == "—"
    assert _html.text_of(html, accounts.aside_cell(held)) == "400.00 set aside · 600.00 free Trip"
    assert not _html.exists(html, accounts.over_notice)
