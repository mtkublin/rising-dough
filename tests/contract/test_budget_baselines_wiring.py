"""Budget baseline wiring on the default and year-grid POSTs (T-GS12, requirements S1.4)."""

from __future__ import annotations

import sqlite3

from fastapi.testclient import TestClient

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.repositories import budget_baselines as baselines_repo
from budget_planner.services.pay_periods import fiscal_month_for
from tests.contract.test_plan_support import USER_ID

pytest_plugins = ("tests.contract.test_plan_support",)


def _rows(db: sqlite3.Connection) -> list[tuple[int, int, int, int]]:
    cur = db.execute("SELECT user_id, year, month, amount FROM budget_period_baselines ORDER BY id")
    return [(r[0], r[1], r[2], r[3]) for r in cur.fetchall()]


def test_default_post_stores_previous_amount_once(
    client: TestClient, db: sqlite3.Connection, settings: Settings, cat_id: int
) -> None:
    year, month = fiscal_month_for(db, USER_ID, clock.today_local(settings))
    path = f"/budget/defaults/{cat_id}"
    assert client.post(path, data={"amount": "5"}).status_code == 200
    first = baselines_repo.get(db, USER_ID, year, month, cat_id)
    assert first is not None
    assert first.amount == 0
    db.execute("DELETE FROM budget_period_baselines")
    db.commit()
    assert client.post(path, data={"amount": "7"}).status_code == 200
    assert _rows(db) == [(USER_ID, year, month, 500)]
    assert client.post(path, data={"amount": "9"}).status_code == 200
    assert _rows(db) == [(USER_ID, year, month, 500)]


def test_one_off_post_for_a_far_future_month_stores_nothing(
    client: TestClient, db: sqlite3.Connection, settings: Settings, cat_id: int
) -> None:
    year = clock.today_local(settings).year + 1
    r = client.post(f"/budget/one-off/{cat_id}/{year}/6", data={"amount": "5"})
    assert r.status_code in (200, 422)
    assert _rows(db) == []
