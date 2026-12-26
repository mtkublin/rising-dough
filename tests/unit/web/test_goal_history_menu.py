"""Allocation history row menu, edit dialog and delete flow (T-GS28, G1.3).

Rendered through the app (templates, routes, ``web.goal_allocation_edit`` and the services
together); bodies are read only through ``tests.ui_map``. The suite clock is pinned to 2026-11-21
and EUR/PLN is 4.30 from 2026-11-01.

Seed: Vacation (8,000.00 PLN) holds 5,000.00 from mBank Savings (PLN 10,000.00, id 1), released
1,000.00 of it on 20 SEP (id 2) and holds 400.00 EUR from Revolut (EUR 1,400.00, id 3). So
Vacation is at 5,720.00, mBank Savings has 6,000.00 free and Revolut 1,000.00 free.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from budget_planner.config import Settings
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.fx import NewFxRate
from budget_planner.domain.goals import GoalKind, NewGoalAllocation
from budget_planner.repositories import accounts as accounts_repo, fx as fx_repo, goal_allocations
from budget_planner.services import goals
from tests.contract.web_helpers_t_ut04b import OTHER_USER_ID, seed_other_user
from tests.contract.web_helpers_t_ut04e import HX, audit_ops
from tests.ui_map import _html
from tests.ui_map.locator import by_id, role

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, raw_client, anon_client, db

pytestmark = pytest.mark.usefixtures("pinned_default_clock")

USER = 1
TODAY = date(2026, 11, 21)
FORM = by_id("allocation-form")
AMOUNT = by_id("field-amount")
OP_DATE = by_id("field-op_date")
EVENT = by_id("field-event")
ACCOUNT = by_id("field-account")
RESULT = by_id("allocation-result")
QUICK = role("button", "use ", exact=False)
SAVE = role("button", "[ save changes ]", exact=True)
DIALOG_TITLE = by_id("dlg-goal-allocation-edit-title")

ALLOCATE_ROW, RELEASE_ROW, EUR_ROW = 1, 2, 3


class _Seed:
    def __init__(self, **ids: int) -> None:
        self.ids = ids

    def __getitem__(self, key: str) -> int:
        return self.ids[key]


def _insert(db: sqlite3.Connection, goal: int, account: int, when: date, amount: int) -> None:
    goal_allocations.insert(
        db,
        USER,
        NewGoalAllocation(goal_id=goal, account_id=account, op_date=when, amount=amount),
    )


@pytest.fixture
def seeded(db: sqlite3.Connection) -> _Seed:
    fx_repo.upsert_rate(
        db,
        NewFxRate(date=date(2026, 11, 1), from_ccy="EUR", to_ccy="PLN", rate=Decimal("4.30")),
    )
    mbank = accounts_repo.create(
        db, USER, NewAccount(name="mBank Savings", currency="PLN", opening_balance=1_000_000)
    ).id
    revolut = accounts_repo.create(
        db, USER, NewAccount(name="Revolut", currency="EUR", opening_balance=140_000)
    ).id
    vacation = goals.create_goal(
        db,
        USER,
        kind=GoalKind.ENVELOPE,
        name="Vacation",
        target_amount=800_000,
        currency="PLN",
        deadline=None,
        color=None,
        note=None,
        today=TODAY,
    ).id
    _insert(db, vacation, mbank, date(2026, 9, 1), 500_000)
    _insert(db, vacation, mbank, date(2026, 9, 20), -100_000)
    _insert(db, vacation, revolut, date(2026, 11, 14), 40_000)
    db.commit()
    return _Seed(mbank=mbank, revolut=revolut, vacation=vacation)


def _rows(db: sqlite3.Connection) -> list[tuple[int, int, str, bool]]:
    """``(id, amount, op_date, deleted)`` of every allocation event."""
    found = db.execute(
        "SELECT id, amount, op_date, deleted_at IS NOT NULL AS gone "
        "FROM goal_allocations ORDER BY id"
    )
    return [(r["id"], r["amount"], r["op_date"], bool(r["gone"])) for r in found]


def _edit(client: TestClient, row: int, amount: str, op_date: str = "2026-11-14"):  # type: ignore[no-untyped-def]  # httpx Response
    return client.post(
        f"/goals/allocations/{row}/edit", data={"amount": amount, "op_date": op_date}, headers=HX
    )


def _toast(response) -> dict[str, object]:  # type: ignore[no-untyped-def]  # httpx Response
    return json.loads(response.headers["HX-Trigger"])["toast"]  # type: ignore[no-any-return]


BASE_ROWS = [
    (1, 500_000, "2026-09-01", False),
    (2, -100_000, "2026-09-20", False),
    (3, 40_000, "2026-11-14", False),
]


def test_history_row_menu_offers_edit_delete_and_cancel(client: TestClient, seeded: _Seed) -> None:
    html = client.get(f"/goals/{seeded['vacation']}").text
    menu = by_id(f"goal-alloc-menu-{EUR_ROW}")
    items = _html.texts(html, role("menuitem").inside(menu))
    assert items == ["edit", "delete", "cancel"]
    edit = _html.resolve_one(html, role("menuitem", "edit", exact=True).inside(menu))
    assert edit.get("hx-get") == f"/goals/allocations/{EUR_ROW}/edit"
    delete = _html.resolve_one(html, role("menuitem", "delete", exact=True).inside(menu))
    assert delete.get("hx-post") == f"/goals/allocations/{EUR_ROW}/delete"
    assert "rd-menu__item--danger" in str(delete.get("class"))


def test_phone_menu_heading_names_the_amount_and_the_event(
    client: TestClient, seeded: _Seed
) -> None:
    html = client.get(f"/goals/{seeded['vacation']}").text
    for row, title in (
        (EUR_ROW, "+400.00 EUR \N{MIDDLE DOT} set aside"),
        (RELEASE_ROW, "\N{MINUS SIGN}1,000.00 PLN \N{MIDDLE DOT} release"),
    ):
        menu = _html.resolve_one(html, by_id(f"goal-alloc-menu-{row}"))
        heading = menu.select_one(".rd-menu__title")
        assert heading is not None
        assert heading.get_text(strip=True) == title


def test_retyping_after_a_422_saves_and_the_grouped_default_parses(
    client: TestClient, db: sqlite3.Connection, seeded: _Seed
) -> None:
    assert _edit(client, EUR_ROW, "2,000.00").status_code == 422
    assert _edit(client, EUR_ROW, "1,200.50").status_code == 200
    assert _rows(db)[2] == (3, 120_050, "2026-11-14", False)


def test_edit_dialog_shows_the_row_with_event_and_account_fixed(
    client: TestClient, seeded: _Seed
) -> None:
    r = client.get(f"/goals/allocations/{EUR_ROW}/edit", headers=HX)
    assert r.status_code == 200
    assert (
        _html.text_of(r.text, DIALOG_TITLE).strip()
        == "edit money set aside \N{MIDDLE DOT} Vacation"
    )
    assert _html.resolve_one(r.text, EVENT).get("value") == "+ set aside"
    assert _html.resolve_one(r.text, EVENT).has_attr("readonly")
    assert _html.resolve_one(r.text, ACCOUNT).get("value") == "Revolut"
    assert _html.resolve_one(r.text, AMOUNT).get("value") == "400.00"
    assert _html.resolve_one(r.text, OP_DATE).get("value") == "2026-11-14"
    # the row's own 400.00 is counted back into what is free
    assert "1,400.00 free with this row" in _html.page_text(r.text)
    assert "fixed" in _html.page_text(r.text)
    assert not _html.resolve_one(r.text, SAVE).has_attr("disabled")
    assert " ".join(_html.text_of(r.text, RESULT).split()) == (
        "\N{RIGHTWARDS ARROW} Vacation becomes \N{ALMOST EQUAL TO} 5,720.00 of 8,000.00 "
        "\N{MIDDLE DOT} 400.00 EUR \N{ALMOST EQUAL TO} 1,720.00 PLN at 4.30 today "
        "\N{MIDDLE DOT} Revolut free goes to 1,000.00 EUR"
    )


def test_release_row_dialog_words_the_account_and_the_held_aside(
    client: TestClient, seeded: _Seed
) -> None:
    r = client.get(f"/goals/allocations/{RELEASE_ROW}/edit", headers=HX)
    assert _html.resolve_one(r.text, EVENT).get("value") == "\N{MINUS SIGN} release"
    assert _html.resolve_one(r.text, AMOUNT).get("value") == "1,000.00"
    assert "back to account" in _html.page_text(r.text)
    assert "5,000.00 held with this row" in _html.page_text(r.text)


def test_live_line_replaces_the_row_with_the_typed_amount(
    client: TestClient, seeded: _Seed
) -> None:
    r = client.get(f"/goals/allocations/{EUR_ROW}/edit?amount=500.00", headers=HX)
    assert r.status_code == 200
    # 5,720.00 - 1,720.00 + 500.00 EUR (2,150.00 PLN) = 6,150.00; Revolut free 1,000.00 - 100.00
    assert " ".join(_html.page_text(r.text).split()) == (
        "\N{RIGHTWARDS ARROW} Vacation becomes \N{ALMOST EQUAL TO} 6,150.00 of 8,000.00 "
        "\N{MIDDLE DOT} 500.00 EUR \N{ALMOST EQUAL TO} 2,150.00 PLN at 4.30 today "
        "\N{MIDDLE DOT} Revolut free goes to 900.00 EUR"
        " \N{MIDDLE DOT} EUR"  # the out-of-band unit of the amount label
    )
    # nothing until the amount parses, and nothing above the limit (the form error says so)
    assert "becomes" not in _html.page_text(
        client.get(f"/goals/allocations/{EUR_ROW}/edit?amount=", headers=HX).text
    )
    assert "becomes" not in _html.page_text(
        client.get(f"/goals/allocations/{EUR_ROW}/edit?amount=1,400.01", headers=HX).text
    )


def test_edit_saves_amount_and_date_and_audits_the_update(
    client: TestClient, db: sqlite3.Connection, seeded: _Seed, _migrated: Settings
) -> None:
    r = _edit(client, EUR_ROW, "500.00", "2026-11-15")
    assert r.status_code == 200
    assert "today-stale" in r.headers["HX-Trigger"]
    assert _rows(db) == [*BASE_ROWS[:2], (3, 50_000, "2026-11-15", False)]
    assert audit_ops(_migrated, "goal_allocation")[-1] == ("update", EUR_ROW)
    # the detail page shows the new progress and the new row
    detail = _html.page_text(client.get(f"/goals/{seeded['vacation']}").text)
    assert "6,150.00" in detail
    assert "15 NOV + set aside Revolut +500.00 EUR \N{ALMOST EQUAL TO} 2,150.00" in " ".join(
        detail.split()
    )


def test_edit_above_free_is_422_with_the_account_currency_message_and_nothing_changes(
    client: TestClient, db: sqlite3.Connection, seeded: _Seed, _migrated: Settings
) -> None:
    audit_before = audit_ops(_migrated, "goal_allocation")
    r = _edit(client, EUR_ROW, "2,000.00")
    assert r.status_code == 422
    assert _html.error_lines(r.text) == {
        "field-amount-error": "\N{BLACK UP-POINTING TRIANGLE} Only 1,400.00 EUR is free in Revolut."
    }
    assert _html.resolve_one(r.text, QUICK).get_text(strip=True) == (
        "use 1,400.00 \N{MIDDLE DOT} all that is free"
    )
    assert _html.resolve_one(r.text, QUICK).get("hx-get") == (
        f"/goals/allocations/{EUR_ROW}/edit?use=1%2C400.00&op_date=2026-11-14"
    )
    assert not _html.resolve_one(r.text, SAVE).has_attr("disabled")
    assert _html.resolve_one(r.text, AMOUNT).get("value") == "2,000.00"
    assert _rows(db) == BASE_ROWS
    assert audit_ops(_migrated, "goal_allocation") == audit_before


def test_quick_fix_reopens_the_dialog_with_the_limit_and_it_saves(
    client: TestClient, db: sqlite3.Connection, seeded: _Seed
) -> None:
    r = client.get(
        f"/goals/allocations/{EUR_ROW}/edit?use=1%2C400.00&op_date=2026-11-14", headers=HX
    )
    assert _html.resolve_one(r.text, AMOUNT).get("value") == "1,400.00"
    assert not _html.resolve_one(r.text, SAVE).has_attr("disabled")
    assert _edit(client, EUR_ROW, "1,400.00").status_code == 200
    assert _rows(db)[2] == (3, 140_000, "2026-11-14", False)


def test_release_edit_above_held_is_422_and_within_held_saves_negative(
    client: TestClient, db: sqlite3.Connection, seeded: _Seed
) -> None:
    r = _edit(client, RELEASE_ROW, "5,000.01", "2026-09-20")
    assert r.status_code == 422
    assert _html.error_lines(r.text) == {
        "field-amount-error": (
            "\N{BLACK UP-POINTING TRIANGLE} Only 5,000.00 PLN is held for Vacation "
            "in mBank Savings."
        )
    }
    assert _rows(db) == BASE_ROWS
    assert _edit(client, RELEASE_ROW, "2,000.00", "2026-09-20").status_code == 200
    assert _rows(db)[1] == (2, -200_000, "2026-09-20", False)


def test_bad_amount_and_date_show_visible_errors_and_save_nothing(
    client: TestClient, db: sqlite3.Connection, seeded: _Seed
) -> None:
    r = client.post(
        f"/goals/allocations/{EUR_ROW}/edit",
        data={"amount": "abc", "op_date": "nope"},
        headers=HX,
    )
    assert r.status_code == 422
    assert set(_html.error_lines(r.text)) == {"field-amount-error", "field-op_date-error"}
    assert _rows(db) == BASE_ROWS


def test_delete_soft_deletes_the_row_toasts_with_undo_and_progress_updates(
    client: TestClient, db: sqlite3.Connection, seeded: _Seed, _migrated: Settings
) -> None:
    r = client.post(f"/goals/allocations/{RELEASE_ROW}/delete", headers=HX)
    assert r.status_code == 200
    toast = _toast(r)
    assert (
        toast["message"]
        == "Release deleted \N{MIDDLE DOT} \N{MINUS SIGN}1,000.00 PLN, mBank Savings."
    )
    assert toast["undo_url"] == f"/goals/allocations/{RELEASE_ROW}/restore"
    assert "today-stale" in r.headers["HX-Trigger"]
    assert _rows(db)[1] == (2, -100_000, "2026-09-20", True)
    assert audit_ops(_migrated, "goal_allocation")[-1] == ("delete", RELEASE_ROW)
    detail = " ".join(_html.page_text(client.get(f"/goals/{seeded['vacation']}").text).split())
    assert "6,720.00" in detail  # 5,720.00 + the released 1,000.00 is held again
    assert "20 SEP" not in detail


def test_undo_restores_the_row_and_the_progress(
    client: TestClient, db: sqlite3.Connection, seeded: _Seed, _migrated: Settings
) -> None:
    client.post(f"/goals/allocations/{RELEASE_ROW}/delete", headers=HX)
    r = client.post(f"/goals/allocations/{RELEASE_ROW}/restore", headers=HX)
    assert r.status_code == 204
    assert _rows(db) == BASE_ROWS
    assert audit_ops(_migrated, "goal_allocation")[-2:] == [
        ("delete", RELEASE_ROW),
        ("undelete", RELEASE_ROW),
    ]
    detail = " ".join(_html.page_text(client.get(f"/goals/{seeded['vacation']}").text).split())
    assert "5,720.00" in detail
    assert "20 SEP" in detail


def test_another_users_allocation_is_404_and_untouched(
    client: TestClient, db: sqlite3.Connection, seeded: _Seed, _migrated: Settings
) -> None:
    seed_other_user(_migrated)
    other_account = accounts_repo.create(
        db, OTHER_USER_ID, NewAccount(name="Theirs", currency="PLN", opening_balance=100_000)
    ).id
    other_goal = goals.create_goal(
        db,
        OTHER_USER_ID,
        kind=GoalKind.ENVELOPE,
        name="Theirs",
        target_amount=50_000,
        currency="PLN",
        deadline=None,
        color=None,
        note=None,
        today=TODAY,
    ).id
    goal_allocations.insert(
        db,
        OTHER_USER_ID,
        NewGoalAllocation(
            goal_id=other_goal, account_id=other_account, op_date=date(2026, 11, 1), amount=500
        ),
    )
    db.commit()
    foreign = 4
    assert client.get(f"/goals/allocations/{foreign}/edit", headers=HX).status_code == 404
    assert (
        client.get(f"/goals/allocations/{foreign}/edit?amount=1.00", headers=HX).status_code == 404
    )
    assert _edit(client, foreign, "9.00").status_code == 404
    assert client.post(f"/goals/allocations/{foreign}/delete", headers=HX).status_code == 404
    assert _rows(db)[3] == (4, 500, "2026-11-01", False)
