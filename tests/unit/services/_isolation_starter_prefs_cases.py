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


@covers("preferences.welcome_pending")
def _case_welcome_pending(conn: sqlite3.Connection, world: World) -> None:
    del world
    preferences.acknowledge_welcome(conn, OWNER_ID)
    assert preferences.welcome_pending(conn, OWNER_ID) is False
    assert preferences.welcome_pending(conn, OTHER_ID) is True


@covers("preferences.welcome_marked")
def _case_welcome_marked(conn: sqlite3.Connection, world: World) -> None:
    del world
    preferences.acknowledge_welcome(conn, OWNER_ID)
    assert preferences.welcome_marked(conn, OWNER_ID) is True
    assert preferences.welcome_marked(conn, OTHER_ID) is False


@covers("preferences.acknowledge_welcome")
def _case_acknowledge_welcome(conn: sqlite3.Connection, world: World) -> None:
    del world
    preferences.acknowledge_welcome(conn, OTHER_ID)
    assert preferences.welcome_pending(conn, OWNER_ID) is True
    assert preferences.welcome_pending(conn, OTHER_ID) is False


@covers("preferences.hide_starter_from_welcome")
def _case_hide_starter_from_welcome(conn: sqlite3.Connection, world: World) -> None:
    del world
    preferences.hide_starter_from_welcome(conn, OWNER_ID)
    assert preferences.get_show_starter(conn, OWNER_ID) is False
    assert preferences.get_show_starter(conn, OTHER_ID) is True
    assert preferences.welcome_pending(conn, OTHER_ID) is True
