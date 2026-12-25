"""Isolation cases for ``services.starter_categories`` (#772): no cross-user effect."""

from __future__ import annotations

import sqlite3

from budget_planner.services import categories, starter_categories
from tests.unit.services._isolation_registry import covers
from tests.unit.services.conftest import OTHER_ID, OWNER_ID, World

_NEW_USER_ID = 31


def _new_user(conn: sqlite3.Connection) -> None:
    conn.execute("INSERT INTO users (id, name) VALUES (?, 'fresh')", (_NEW_USER_ID,))


def _names(conn: sqlite3.Connection, user_id: int) -> list[str]:
    return sorted(c.name for c in categories.list_all(conn, user_id) if not c.is_system)


@covers("starter_categories.is_offered")
def _case_is_offered(conn: sqlite3.Connection, world: World) -> None:
    del world
    _new_user(conn)
    # the owner and the other user have own categories; the fresh user has none
    assert not starter_categories.is_offered(conn, OWNER_ID)
    assert not starter_categories.is_offered(conn, OTHER_ID)
    assert starter_categories.is_offered(conn, _NEW_USER_ID)
    starter_categories.create_selected(conn, _NEW_USER_ID, ["rent"], {})
    assert not starter_categories.is_offered(conn, _NEW_USER_ID)


@covers("starter_categories.create_selected")
def _case_create_selected(conn: sqlite3.Connection, world: World) -> None:
    del world
    _new_user(conn)
    owner_before = _names(conn, OWNER_ID)
    other_before = _names(conn, OTHER_ID)
    starter_categories.create_selected(conn, _NEW_USER_ID, ["salary", "rent"], {"rent": "Flat"})
    assert _names(conn, _NEW_USER_ID) == ["Flat", "Salary"]
    assert _names(conn, OWNER_ID) == owner_before
    assert _names(conn, OTHER_ID) == other_before
