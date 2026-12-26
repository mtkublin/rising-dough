"""Welcome dialog marker: owner, read, acknowledge and hide (T-GS17b, S1.6, D-WELCOME).

The marker is the ``starter_welcomed`` user preference; ``starter_state.welcomed_at`` keeps its S1.6
meaning (launch, feeds the +10 welcome) and is never touched. Stored rows and the audit log pin the
writes; a second user's rows are never changed.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime

import pytest

from budget_planner.config import Settings
from budget_planner.repositories import starter as starter_repo
from budget_planner.services import preferences as preferences_svc
from tests.contract.web_helpers_t_ut04b import OTHER_USER_ID, seed_other_user

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # db, _migrated

LAUNCH = datetime(2026, 6, 1, 8, 0, tzinfo=UTC)


def _marker(db: sqlite3.Connection, user_id: int = 1) -> str | None:
    row = db.execute(
        "SELECT value FROM user_preferences WHERE user_id = ? AND key = 'starter_welcomed'",
        (user_id,),
    ).fetchone()
    return None if row is None else row[0]


def _welcomed_at(db: sqlite3.Connection) -> str:
    row = db.execute("SELECT welcomed_at FROM starter_state WHERE user_id = 1").fetchone()
    return str(row[0])


@pytest.fixture
def launched(db: sqlite3.Connection) -> str:
    starter_repo.upsert_state(db, 1, launched_at=LAUNCH, welcomed_at=LAUNCH)
    db.commit()
    return _welcomed_at(db)


def test_welcome_marked_follows_the_marker_per_user(
    db: sqlite3.Connection, _migrated: Settings
) -> None:
    seed_other_user(_migrated)
    assert preferences_svc.welcome_marked(db, 1) is False

    preferences_svc.acknowledge_welcome(db, 1)

    assert preferences_svc.welcome_marked(db, 1) is True
    assert preferences_svc.welcome_marked(db, OTHER_USER_ID) is False  # a second user is unaffected
    assert preferences_svc.get_show_starter(db, 1) is True
