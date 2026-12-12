"""Isolation cases for the starter preferences (T-GS15d)."""

from __future__ import annotations

import sqlite3

from budget_planner.services import preferences
from tests.unit.services._isolation_registry import covers
from tests.unit.services.conftest import OTHER_ID, OWNER_ID, World


@covers("preferences.set_starter_preferences")
def _case_set_starter_preferences(conn: sqlite3.Connection, world: World) -> None:
    del world
    preferences.set_starter_preferences(conn, OWNER_ID, show=False, name="Mine")
    assert preferences.get_starter_name(conn, OTHER_ID) == "Levi"
    assert preferences.get_show_starter(conn, OTHER_ID) is True
    preferences.set_starter_preferences(conn, OTHER_ID, show=True, name="Theirs")
    assert preferences.get_starter_name(conn, OWNER_ID) == "Mine"
    assert preferences.get_show_starter(conn, OWNER_ID) is False


@covers("preferences.get_starter_name")
def _case_get_starter_name(conn: sqlite3.Connection, world: World) -> None:
    del world
    preferences.set_starter_preferences(conn, OWNER_ID, show=True, name="Mine")
    assert preferences.get_starter_name(conn, OWNER_ID) == "Mine"
    assert preferences.get_starter_name(conn, OTHER_ID) == "Levi"


@covers("preferences.get_show_starter")
def _case_get_show_starter(conn: sqlite3.Connection, world: World) -> None:
    del world
    preferences.set_starter_preferences(conn, OWNER_ID, show=False, name="Mine")
    assert preferences.get_show_starter(conn, OWNER_ID) is False
    assert preferences.get_show_starter(conn, OTHER_ID) is True
