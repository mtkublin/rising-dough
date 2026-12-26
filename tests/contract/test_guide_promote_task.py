"""Step 9's optional `promote it` task ticks when the user really promotes a planned row (#805)."""

from __future__ import annotations

import sqlite3
from datetime import timedelta

from fastapi.testclient import TestClient

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.domain.planned import NewPlannedTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    planned as planned_repo,
)
from tests.contract.conftest import covers

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, anon_client, db


def _planned(db: sqlite3.Connection, settings: Settings) -> tuple[int, str]:
    acct = accounts_repo.create(
        db, 1, NewAccount(name="Main", currency="PLN", opening_balance=140_000)
    )
    cat = categories_repo.create(db, 1, NewCategory(name="Food", direction=Direction.EXPENSE))
    today = clock.today_local(settings)
    row = planned_repo.create(
        db,
        1,
        NewPlannedTransaction(
            operation_date=today + timedelta(days=5),
            category_id=cat.id,
            account_id=acct.id,
            amount=2500,
            description="planned",
        ),
    )
    db.commit()
    return row.id, today.isoformat()


def _guide(db: sqlite3.Connection, user_id: int, status: str) -> None:
    if not db.execute("SELECT 1 FROM users WHERE id = ?", (user_id,)).fetchone():
        db.execute(
            "INSERT INTO users (id, name, email, password_hash) VALUES (?, ?, ?, ?)",
            (user_id, f"u{user_id}", f"u{user_id}@example.test", "x"),
        )
    db.execute(
        "INSERT INTO guide_state (user_id, status, current_step, scope, version)"
        " VALUES (?, ?, 'planned', 'all', 1)"
        " ON CONFLICT (user_id) DO UPDATE SET status = excluded.status,"
        " current_step = excluded.current_step",
        (user_id, status),
    )
    db.commit()


def _ticks(db: sqlite3.Connection) -> list[tuple[int, str, str | None]]:
    rows = db.execute(
        "SELECT user_id, step, tasks_json FROM guide_steps"
        " WHERE tasks_json IS NOT NULL ORDER BY user_id, step"
    ).fetchall()
    return [(r[0], r[1], r[2]) for r in rows]


@covers("POST /planned/{planned_id}/promote")
def test_promote_ticks_the_task_for_the_caller_only(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    planned_id, today = _planned(db, _migrated)
    _guide(db, 1, "in_progress")
    _guide(db, 2, "in_progress")
    r = client.post(
        f"/planned/{planned_id}/promote",
        data={"operation_date": today, "amount": "25.00", "description": "p"},
    )
    assert r.status_code == 200
    assert _ticks(db) == [(1, "planned", '["promote"]')]


@covers("POST /planned/{planned_id}/promote")
def test_promote_records_nothing_while_the_guide_is_not_running(
    client: TestClient, db: sqlite3.Connection, _migrated: Settings
) -> None:
    planned_id, today = _planned(db, _migrated)
    _guide(db, 1, "paused")
    r = client.post(
        f"/planned/{planned_id}/promote",
        data={"operation_date": today, "amount": "25.00", "description": "p"},
    )
    assert r.status_code == 200
    assert _ticks(db) == []
