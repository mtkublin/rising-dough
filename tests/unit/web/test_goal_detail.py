"""Goal detail page ``/goals/{id}`` on the four handoff variants (T-GS06d, G1.6, G1.7).

Rendered through the app (service view, ``web.goal_views``, the templates and the SVG chart
together); bodies are read only through ``tests.ui_map``. The suite clock is pinned to
2026-11-21 so every date below is relative to that day.
"""

from __future__ import annotations

import sqlite3
from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from budget_planner.config import Settings
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.fx import NewFxRate
from budget_planner.domain.goals import GoalKind, NewGoalAllocation
from budget_planner.repositories import (
    accounts as accounts_repo,
    fx as fx_repo,
    goal_allocations,
)
from budget_planner.services import goals
from budget_planner.web import goal_charts
from tests.contract.web_helpers_t_ut04b import OTHER_USER_ID, seed_other_user
from tests.ui_map import _html, goals as ui
from tests.ui_map.locator import by_id, role

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, raw_client, anon_client, db

pytestmark = pytest.mark.usefixtures("pinned_default_clock")

USER = 1
TODAY = date(2026, 11, 21)
HELD_ROWS = role("row").inside(ui.held_in)
PILL = by_id("hero-label")
CHART = role("img", "Net worth by month", exact=False)
FIGURE = role("region", "net worth forecast")


class _Seed:
    """Ids of the seeded goals."""

    def __init__(self, **ids: int) -> None:
        self.ids = ids


def _goal(
    db: sqlite3.Connection,
    name: str,
    target: int,
    *,
    kind: GoalKind = GoalKind.ENVELOPE,
    deadline: date | None = None,
) -> int:
    return goals.create_goal(
        db,
        USER,
        kind=kind,
        name=name,
        target_amount=target,
        currency="PLN",
        deadline=deadline,
        color=None,
        note=None,
        today=TODAY,
    ).id


def _allocate(
    db: sqlite3.Connection, goal_id: int, account_id: int, day: date, amount: int
) -> None:
    goal_allocations.insert(
        db,
        USER,
        NewGoalAllocation(goal_id=goal_id, account_id=account_id, op_date=day, amount=amount),
    )


@pytest.fixture
def seeded(db: sqlite3.Connection) -> _Seed:
    """Vacation (2 accounts, reached), Emergency fund (no deadline), laptop (behind), net worth."""
    fx_repo.upsert_rate(
        db,
        NewFxRate(date=date(2026, 11, 20), from_ccy="EUR", to_ccy="PLN", rate=Decimal("4.30")),
    )
    mbank = accounts_repo.create(
        db, USER, NewAccount(name="mBank Savings", currency="PLN", opening_balance=2_000_000)
    ).id
    revolut = accounts_repo.create(
        db, USER, NewAccount(name="Revolut", currency="EUR", opening_balance=200_000)
    ).id
    vacation = _goal(db, "Vacation", 800_000, deadline=date(2027, 6, 30))
    for day, account, amount in (
        (date(2026, 6, 15), mbank, 200_000),
        (date(2026, 8, 1), mbank, 200_000),
        (date(2026, 9, 1), mbank, 150_000),
        (date(2026, 9, 20), mbank, -50_000),
        (date(2026, 10, 10), revolut, 60_000),
        (date(2026, 11, 14), revolut, 40_000),
    ):
        _allocate(db, vacation, account, day, amount)
    emergency = _goal(db, "Emergency fund", 2_000_000)
    _allocate(db, emergency, mbank, date(2026, 10, 15), 650_000)
    _allocate(db, emergency, mbank, date(2026, 11, 1), 600_000)
    laptop = _goal(db, "New laptop", 600_000, deadline=date(2027, 2, 28))
    _allocate(db, laptop, mbank, date(2026, 11, 14), 120_000)
    networth = _goal(
        db, "Net worth", 10_000_000, kind=GoalKind.NET_WORTH, deadline=date(2027, 5, 31)
    )
    db.commit()
    return _Seed(vacation=vacation, emergency=emergency, laptop=laptop, networth=networth)


def _page(client: TestClient, goal_id: int) -> str:
    r = client.get(f"/goals/{goal_id}")
    assert r.status_code == 200
    return r.text


def _cells(html: str) -> list[str]:
    return [" ".join(t.split()) for t in _html.texts(html, HELD_ROWS)]


def test_envelope_reached_shows_the_held_in_table_with_the_converted_row(
    client: TestClient, seeded: _Seed
) -> None:
    html = _page(client, seeded.ids["vacation"])
    assert _html.text_of(html, PILL).strip() == "Vacation · envelope"
    text = _html.page_text(html)
    assert "✓ reached" in text
    assert "9,300.00 PLN of 8,000.00 · 116% · by 30 jun 2027" in text
    assert "HELD IN · 2 ACCOUNTS" in text
    assert _cells(html) == [
        "ACCOUNT ALLOCATED IN PLN",
        "mBank Savings 5,000.00 PLN 5,000.00",
        "Revolut 1,000.00 EUR ≈ 4,300.00 at 4.30 today",
        "Total 9,300.00",
    ]
    assert "over target +1,300.00" in text


def test_history_is_newest_first_with_signed_amounts_and_the_base_equivalent(
    client: TestClient, seeded: _Seed
) -> None:
    html = _page(client, seeded.ids["vacation"])
    rows = [" ".join(t.split()) for t in _html.texts(html, ui.history_rows)]
    expected = [
        "14 NOV + allocate Revolut +400.00 EUR ≈ 1,720.00",
        "10 OCT + allocate Revolut +600.00 EUR ≈ 2,580.00",
        "20 SEP \N{MINUS SIGN} release mBank Savings \N{MINUS SIGN}500.00 PLN \N{MINUS SIGN}500.00",
        "01 SEP + allocate mBank Savings +1,500.00 PLN 1,500.00",
        "01 AUG + allocate mBank Savings +2,000.00 PLN 2,000.00",
        "15 JUN + allocate mBank Savings +2,000.00 PLN 2,000.00",
    ]
    assert len(rows) == len(expected)
    # each row ends with its popover menu text (title, sub, items); the row figures come first
    assert [row[: len(want)] for row, want in zip(rows, expected, strict=True)] == expected


def test_actions_follow_the_goal_kind(client: TestClient, seeded: _Seed) -> None:
    envelope = _page(client, seeded.ids["vacation"])
    assert _html.exists(envelope, ui.allocate)
    assert _html.exists(envelope, ui.release)
    networth = _page(client, seeded.ids["networth"])
    assert not _html.exists(networth, ui.allocate)
    assert _html.exists(networth, ui.edit)
    assert _html.exists(networth, ui.archive)


def test_no_deadline_envelope_words_the_estimate_from_the_recent_pace(
    client: TestClient, seeded: _Seed
) -> None:
    text = _html.page_text(_page(client, seeded.ids["emergency"]))
    assert "No deadline, so the date is an estimate from the last three months." in text
    assert "of 20,000.00 · 62% · no deadline" in text
    assert "recent pace ~4,166.67 a month" in text
    assert "estimate about jan 2027" in text
    assert "to go 7,500.00" in text


def test_behind_envelope_states_the_required_pace(client: TestClient, seeded: _Seed) -> None:
    text = _html.page_text(_page(client, seeded.ids["laptop"]))
    assert "◐ behind" in text
    assert "of 6,000.00 · 20% · by 28 feb 2027 · 3 months left" in text
    assert "Save about 1,475.76 a month to make it by 28 feb." in text
    assert "At ~400.00 a month it lands around november." in text
    assert "at your pace about nov 2027" in text
    assert "HELD IN · 1 ACCOUNT" in text


def test_net_worth_goal_draws_the_forecast_chart_with_a_target_line(
    client: TestClient, seeded: _Seed
) -> None:
    html = _page(client, seeded.ids["networth"])
    text = _html.page_text(html)
    assert "net-worth goal" in text
    assert "NET WORTH · NOV 2026 → MAY 2027" in text
    assert "now · forecast · target 100,000.00" in text
    assert "TARGET 100,000.00" in text
    assert "AT THE DEADLINE" in text
    assert _html.exists(html, role("img", "Net worth by month", exact=False))
    label = _html.resolve_one(html, role("img", "Net worth by month", exact=False))["aria-label"]
    assert label == (
        "Net worth by month. 28,600.00 now in November. Forecast reaches 28,600.00 by may 2027, "
        "71,400.00 below the 100,000.00 target."
    )
    region = _html.resolve_one(html, FIGURE)
    assert region.find("script") is None
    assert not [el for el in region.find_all(True) if el.has_attr("style")]


def test_another_users_goal_is_the_404_page(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    seed_other_user(_migrated)
    other = goals.create_goal(
        db,
        OTHER_USER_ID,
        kind=GoalKind.ENVELOPE,
        name="Secret goal",
        target_amount=100_000,
        currency="PLN",
        deadline=None,
        color=None,
        note=None,
        today=TODAY,
    )
    db.commit()
    r = client.get(f"/goals/{other.id}")
    assert r.status_code == 404
    assert "Secret goal" not in _html.page_text(r.text)


def test_chart_geometry_puts_the_target_line_at_the_top_and_bars_in_proportion() -> None:
    chart = goal_charts.goal_networth(
        [("NOV", 7_140_000), ("DEC", 8_000_000), ("JAN", 9_300_000)],
        10_000_000,
        "PLN",
        target_text="TARGET 100,000.00",
        note_text="note",
        aria_label="aria",
    )
    assert chart.target_y == "42.000"
    assert [(b.css, b.y, b.label) for b in chart.bars] == [
        ("rd-gchart__now", "104.348", "NOV"),
        ("rd-gchart__forecast", "85.600", "DEC"),
        ("rd-gchart__forecast rd-gchart__forecast--end", "57.260", "JAN"),
    ]
    assert chart.bars[0].height == "155.652"


def test_reached_sentence_counts_months_early_from_the_reached_date(
    client: TestClient, db: sqlite3.Connection, seeded: _Seed
) -> None:
    vacation = seeded.ids["vacation"]
    assert "Reached." in _html.page_text(_page(client, vacation))  # no reached date stored
    db.execute(
        "UPDATE goals SET first_reached_at = '2026-11-14T12:00:00Z' WHERE id = ?", (vacation,)
    )
    db.commit()
    text = _html.page_text(_page(client, vacation))
    assert "Reached, 7 months early." in text
    assert "reached 14 nov 2026" in text
    db.execute(
        "UPDATE goals SET first_reached_at = '2027-06-02T12:00:00Z' WHERE id = ?", (vacation,)
    )
    db.commit()
    assert "Reached on time." in _html.page_text(_page(client, vacation))
    db.execute(
        "UPDATE goals SET first_reached_at = '2027-09-02T12:00:00Z' WHERE id = ?", (vacation,)
    )
    db.commit()
    assert "Reached, 3 months after the deadline." in _html.page_text(_page(client, vacation))


def test_chart_bars_are_fixed_pills_with_a_base_cap() -> None:
    chart = goal_charts.goal_networth(
        [("NOV", 7_140_000), ("DEC", 8_000_000), ("JAN", 9_300_000)],
        10_000_000,
        "PLN",
        target_text="T",
        note_text="n",
        aria_label="a",
    )
    assert [(b.x, b.width, b.radius, b.cap_y, b.cap_height) for b in chart.bars] == [
        ("0.000", "48.000", "24.000", "248.000", "12.000"),
        ("60.000", "48.000", "24.000", "248.000", "12.000"),
        ("120.000", "48.000", "24.000", "248.000", "12.000"),
    ]
    assert chart.note_x == "118.000"


def test_allocation_history_is_one_landmark_not_two(client: TestClient, seeded: _Seed) -> None:
    """axe landmark-unique: the section and its scroll region both named "Allocation history"."""
    html = _page(client, seeded.ids["vacation"])
    assert _html.count(html, ui.history) == 1
    assert _html.count(html, ui.history_heading) == 1
