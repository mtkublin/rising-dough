"""The starter category set: exact rows, audit, all-or-none, one user only (F1.6b, #772)."""

from __future__ import annotations

import sqlite3

import pytest

from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.domain.errors import ValidationError
from budget_planner.repositories import categories as categories_repo
from budget_planner.services import starter_categories as svc

USER_ID = 1
OTHER_USER_ID = 2
DEFAULT_PICKS = [row.key for row in svc.STARTER_SET if row.ticked]


def _own(conn: sqlite3.Connection, user_id: int) -> list[tuple[str, str, int]]:
    rows = conn.execute(
        "SELECT name, direction, is_system FROM categories "
        "WHERE user_id = ? AND is_system = 0 AND deleted_at IS NULL ORDER BY id",
        (user_id,),
    ).fetchall()
    return [(r["name"], r["direction"], r["is_system"]) for r in rows]


def _audit_creates(conn: sqlite3.Connection) -> int:
    row = conn.execute(
        "SELECT count(*) FROM audit_log WHERE entity_type = 'category' AND operation = 'create'"
    ).fetchone()
    return int(row[0])


def test_the_set_is_one_income_and_five_expenses_with_bills_unticked() -> None:
    assert [(r.name, r.direction.value, r.ticked) for r in svc.STARTER_SET] == [
        ("Salary", "income", True),
        ("Rent", "expense", True),
        ("Groceries", "expense", True),
        ("Eating out", "expense", True),
        ("Transport", "expense", True),
        ("Bills", "expense", False),
    ]


def test_ticked_rows_become_own_categories_with_one_audit_row_each(
    conn: sqlite3.Connection,
) -> None:
    conn.execute("INSERT INTO users (id, name) VALUES (?, 'other')", (OTHER_USER_ID,))
    before = _audit_creates(conn)
    created = svc.create_selected(conn, USER_ID, DEFAULT_PICKS, {})
    assert [c.name for c in created] == ["Salary", "Rent", "Groceries", "Eating out", "Transport"]
    assert _own(conn, USER_ID) == [
        ("Salary", "income", 0),
        ("Rent", "expense", 0),
        ("Groceries", "expense", 0),
        ("Eating out", "expense", 0),
        ("Transport", "expense", 0),
    ]
    assert _audit_creates(conn) - before == 5
    assert _own(conn, OTHER_USER_ID) == []


def test_edited_names_are_the_names_created(conn: sqlite3.Connection) -> None:
    svc.create_selected(conn, USER_ID, ["salary", "rent"], {"salary": "Wages", "rent": "Flat"})
    assert [(n, d) for n, d, _ in _own(conn, USER_ID)] == [("Wages", "income"), ("Flat", "expense")]


def test_nothing_ticked_is_a_field_error_and_writes_nothing(conn: sqlite3.Connection) -> None:
    with pytest.raises(ValidationError) as err:
        svc.create_selected(conn, USER_ID, [], {})
    assert err.value.fields == {"picks": svc.NONE_PICKED_MESSAGE}
    assert _own(conn, USER_ID) == []


def test_a_bad_name_rolls_the_whole_batch_back(conn: sqlite3.Connection) -> None:
    with pytest.raises(ValidationError) as err:
        svc.create_selected(conn, USER_ID, ["salary", "rent", "groceries"], {"groceries": "  "})
    assert list(err.value.fields) == ["name-groceries"]
    assert _own(conn, USER_ID) == []


def test_two_rows_renamed_alike_roll_back(conn: sqlite3.Connection) -> None:
    with pytest.raises(ValidationError) as err:
        svc.create_selected(conn, USER_ID, ["rent", "bills"], {"bills": "rent"})
    assert err.value.fields == {"name-bills": "A category with this name already exists"}
    assert _own(conn, USER_ID) == []


def test_not_offered_once_an_own_category_exists(conn: sqlite3.Connection) -> None:
    assert svc.is_offered(conn, USER_ID)
    categories_repo.create(conn, USER_ID, NewCategory(name="Pets", direction=Direction.EXPENSE))
    assert not svc.is_offered(conn, USER_ID)
    with pytest.raises(svc.StarterNotOfferedError):
        svc.create_selected(conn, USER_ID, DEFAULT_PICKS, {})
    assert _own(conn, USER_ID) == [("Pets", "expense", 0)]


def test_a_second_submit_creates_no_duplicates(conn: sqlite3.Connection) -> None:
    svc.create_selected(conn, USER_ID, DEFAULT_PICKS, {})
    with pytest.raises(svc.StarterNotOfferedError):
        svc.create_selected(conn, USER_ID, DEFAULT_PICKS, {})
    assert len(_own(conn, USER_ID)) == 5
