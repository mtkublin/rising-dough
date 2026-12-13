"""Card and badge read one evaluated starter state after a check-in (T-MT88, #685).

The check-in control response carries the Today card art out of band; the badge refetch follows
on ``starter-changed``. Both must show the same state for every transition, whether or not the
badge refetch (the milestone sync) ran first.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Direction
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    starter as starter_repo,
    transactions as transactions_repo,
)
from tests.contract.web_helpers_t_ut04e import HX
from tests.ui_map import _html, starter as ui
from tests.ui_map.locator import by_id

pytest_plugins = ["tests.contract.web_support_t_ut04e"]  # client, raw_client, anon_client, db

STARTER_ART = by_id("starter-art")


def _today() -> date:
    return clock.today(Settings(_env_file=None).display_timezone)


def _seed(db: sqlite3.Connection, *, entry_days_ago: int | None) -> None:
    acc = accounts_repo.create(db, 1, NewAccount(name="Cash", currency="PLN", opening_balance=0))
    cat = categories_repo.create(db, 1, NewCategory(name="Food", direction=Direction.EXPENSE))
    if entry_days_ago is not None:
        transactions_repo.create(
            db,
            1,
            NewTransaction(
                operation_date=_today() - timedelta(days=entry_days_ago),
                category_id=cat.id,
                account_id=acc.id,
                amount=1234,
            ),
        )
    db.commit()


def _card_state(html: str) -> str:
    return str(_html.resolve_one(html, STARTER_ART)["data-state"])


def _badge_state(client: TestClient) -> str:
    html = client.get("/starter/badge", headers=HX).text
    span = _html.resolve_one(html, ui.badge).find("span")
    assert span is not None
    return str(span["data-state"])


@pytest.mark.parametrize("entry_days_ago", [None, 0, 1, 20])
def test_card_equals_badge_after_check_in(
    client: TestClient, db: sqlite3.Connection, entry_days_ago: int | None
) -> None:
    _seed(db, entry_days_ago=entry_days_ago)
    posted = client.post("/starter/checkins", data={"day": _today().isoformat()}, headers=HX)
    assert posted.status_code == 200
    assert _html.count(posted.text, STARTER_ART) == 1
    assert _card_state(posted.text) == _badge_state(client)


@pytest.mark.parametrize("entry_days_ago", [None, 0, 1, 20])
def test_card_equals_badge_after_undo_and_refetch(
    client: TestClient, db: sqlite3.Connection, entry_days_ago: int | None
) -> None:
    _seed(db, entry_days_ago=entry_days_ago)
    day = _today().isoformat()
    client.post("/starter/checkins", data={"day": day}, headers=HX)
    undone = client.post(f"/starter/checkins/{day}/delete", headers=HX)
    refetched = client.get("/starter/checkins/control", headers=HX)
    badge = _badge_state(client)
    assert _card_state(undone.text) == badge
    assert _card_state(refetched.text) == badge


def _announced_at(db: sqlite3.Connection) -> dict[str, object]:
    return {m.milestone.value: m.announced_at for m in starter_repo.list_milestones(db, 1)}


def test_badge_announces_a_milestone_the_card_sync_persisted_exactly_once(
    client: TestClient, db: sqlite3.Connection
) -> None:
    client.get("/starter/badge", headers=HX)  # launch: nothing satisfied yet
    _seed(db, entry_days_ago=None)  # a new account: the card refetch syncs first_account
    client.post("/starter/checkins", data={"day": _today().isoformat()}, headers=HX)
    assert _announced_at(db)["first_account"] is None  # persisted by the card sync, not announced
    first = client.get("/starter/badge", headers=HX)
    message = json.loads(first.headers["HX-Trigger"])["toast"]["message"]
    assert "First account" in message
    after = _announced_at(db)
    assert after["first_account"] is not None
    second = client.get("/starter/badge", headers=HX)
    assert "HX-Trigger" not in second.headers
    assert _announced_at(db) == after
