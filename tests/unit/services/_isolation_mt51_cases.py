"""Isolation cases for the ended / recently deleted / restore rule functions (T-MT51)."""

from __future__ import annotations

import sqlite3

import pytest

from budget_planner.repositories import recurring as recurring_repo
from budget_planner.services import recurring_rules
from tests.unit.services._isolation_registry import covers
from tests.unit.services.conftest import OTHER_ID, OWNER_ID, Tombstones, World


def _tombstones(world: World) -> Tombstones:
    assert world.tombstones is not None
    return world.tombstones


@covers("recurring_rules.list_ended")
def _case_list_ended(conn: sqlite3.Connection, world: World) -> None:
    inactive = _tombstones(world).inactive_rule_id
    assert [r.id for r in recurring_rules.list_ended(conn, OWNER_ID)] == [inactive]
    assert recurring_rules.list_ended(conn, OTHER_ID) == []


@covers("recurring_rules.list_recently_deleted")
def _case_list_recently_deleted(conn: sqlite3.Connection, world: World) -> None:
    deleted = _tombstones(world).deleted_rule_id
    assert [r.id for r in recurring_rules.list_recently_deleted(conn, OWNER_ID)] == [deleted]
    assert recurring_rules.list_recently_deleted(conn, OTHER_ID) == []


@covers("recurring_rules.undelete_rule")
def _case_undelete_rule(conn: sqlite3.Connection, world: World) -> None:
    deleted = _tombstones(world).deleted_rule_id
    with pytest.raises(LookupError):
        recurring_rules.undelete_rule(conn, OTHER_ID, deleted)
    gone = recurring_repo.find_rule(conn, OWNER_ID, deleted, include_deleted=True)
    assert gone is not None
    assert gone.deleted_at is not None
    restored = recurring_rules.undelete_rule(conn, OWNER_ID, deleted)
    assert restored.deleted_at is None
    assert restored.next_due == gone.next_due
