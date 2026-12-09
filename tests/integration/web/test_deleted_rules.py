"""T-MT51: ended and deleted rules on Ledger > Recently deleted, and rule restore (#547)."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import date

import pytest
from fastapi.testclient import TestClient

from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction
from budget_planner.domain.recurring import NewRecurringRule, PatchRecurringRule, RecurringRule
from budget_planner.repositories import (
    accounts as accounts_repo,
    categories as categories_repo,
    recurring as recurring_repo,
)
from budget_planner.web import ledger_view
from tests.ui_map import _html, errors, ledger
from tests.ui_map.locator import Locator

USER_ID = 1
START = date(2025, 1, 5)


@pytest.fixture
def db(_migrated: Settings) -> Iterator[sqlite3.Connection]:
    conn = get_connection(_migrated)
    try:
        yield conn
    finally:
        conn.close()


def _rule(db: sqlite3.Connection, user: int, description: str, category: int, account: int) -> int:
    return recurring_repo.create_rule(
        db,
        user,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=START,
            category_id=category,
            account_id=account,
            default_amount=1000,
            default_description=description,
        ),
    ).id


def _world(db: sqlite3.Connection, user: int = USER_ID) -> tuple[int, int]:
    account = accounts_repo.create(db, user, NewAccount(name=f"Main {user}", currency="PLN"))
    cat = categories_repo.create(
        db, user, NewCategory(name=f"Gifts {user}", direction=Direction.EXPENSE)
    )
    return cat.id, account.id


def _other_user(db: sqlite3.Connection) -> int:
    db.execute("INSERT INTO users(id, name) VALUES (2, 'other')")
    db.commit()
    return 2


def _flat(html: str, loc: Locator) -> str:
    return " ".join(_html.text_of(html, loc).split())


def test_panel_lists_ended_and_deleted_rules_with_exact_text(
    client: TestClient, db: sqlite3.Connection
) -> None:
    cat, acc = _world(db)
    dated = _rule(db, USER_ID, "Old gym", cat, acc)
    recurring_repo.update_rule(
        db, USER_ID, dated, PatchRecurringRule(active=False, end_date=date(2025, 12, 31))
    )
    stopped = _rule(db, USER_ID, "Paused", cat, acc)
    recurring_repo.update_rule(db, USER_ID, stopped, PatchRecurringRule(active=False))
    gone = _rule(db, USER_ID, "Netflix", cat, acc)
    recurring_repo.soft_delete_rule(db, USER_ID, gone)
    live = _rule(db, USER_ID, "Rent", cat, acc)
    other = _other_user(db)
    ocat, oacc = _world(db, other)
    theirs = _rule(db, other, "Secret", ocat, oacc)
    recurring_repo.soft_delete_rule(db, other, theirs)

    page = client.get("/ledger/recently-deleted")
    assert page.status_code == 200
    ended = _flat(page.text, ledger.ended_rule_row(dated))
    assert ended == "ended 31 DEC 2025 Old gym Gifts 1"
    paused = _flat(page.text, ledger.ended_rule_row(stopped))
    assert paused == "stopped Paused Gifts 1"
    deleted = _flat(page.text, ledger.deleted_row("rule", gone))
    assert deleted.startswith("deleted ")
    assert deleted.endswith(" Netflix Gifts 1 restore")
    order = [f"deleted-rule-{gone}", f"ended-rule-{dated}", f"ended-rule-{stopped}"]
    assert order == sorted(order, key=page.text.index)
    assert not _html.exists(page.text, ledger.restore("rule", dated))
    assert _html.exists(page.text, ledger.restore("rule", gone))
    section = _flat(page.text, ledger.deleted_rules_section)
    assert section.startswith("Rules · 3 ")
    assert "Rent" not in section
    assert "Secret" not in section
    assert not _html.exists(page.text, ledger.deleted_row("rule", live))
    assert not _html.exists(page.text, ledger.deleted_row("rule", theirs))


def test_panel_rules_empty_state(client: TestClient, db: sqlite3.Connection) -> None:
    cat, acc = _world(db)
    _rule(db, USER_ID, "Rent", cat, acc)
    page = client.get("/ledger/recently-deleted/panel")
    assert _flat(page.text, ledger.deleted_rules_section) == "Rules · 0 No ended or deleted rules."


def test_rule_row_views_carry_status_word_and_date_text(db: sqlite3.Connection) -> None:
    cat, acc = _world(db)
    dated = _rule(db, USER_ID, "Old gym", cat, acc)
    recurring_repo.update_rule(
        db, USER_ID, dated, PatchRecurringRule(active=False, end_date=date(2025, 12, 31))
    )
    stopped = _rule(db, USER_ID, "Paused", cat, acc)
    recurring_repo.update_rule(db, USER_ID, stopped, PatchRecurringRule(active=False))
    gone = _rule(db, USER_ID, "Netflix", cat, acc)
    recurring_repo.soft_delete_rule(db, USER_ID, gone)

    def find(rule_id: int) -> RecurringRule:
        found = recurring_repo.find_rule(db, USER_ID, rule_id, include_deleted=True)
        assert found is not None
        return found

    ended_view = ledger_view.ended_rule_row(find(dated), None)
    assert (ended_view.status, ended_view.when) == ("ended", "31 DEC 2025")
    stopped_view = ledger_view.ended_rule_row(find(stopped), None)
    assert (stopped_view.status, stopped_view.when) == ("stopped", "")
    deleted_view = ledger_view.deleted_rule_row(find(gone), None, deleted_at="09 DEC 21:58")
    assert (deleted_view.status, deleted_view.when) == ("deleted", "09 DEC 21:58")


def test_restore_clears_deleted_at_audits_and_rule_returns_to_plan(
    client: TestClient, db: sqlite3.Connection
) -> None:
    cat, acc = _world(db)
    rule_id = _rule(db, USER_ID, "Netflix", cat, acc)
    before = recurring_repo.find_rule(db, USER_ID, rule_id)
    assert before is not None
    recurring_repo.soft_delete_rule(db, USER_ID, rule_id)
    assert "Netflix" not in _html.page_text(client.get("/plan/rules").text)

    r = client.post(f"/recurring/{rule_id}/restore", headers={"HX-Request": "true"})
    assert r.status_code == 200
    assert "ledger-stale" in r.headers["HX-Trigger"]
    assert "Rule restored" in r.headers["HX-Trigger"]
    after = recurring_repo.find_rule(db, USER_ID, rule_id)
    assert after is not None
    assert (after.deleted_at, after.next_due) == (None, before.next_due)
    ops = [
        row[0]
        for row in db.execute(
            "SELECT operation FROM audit_log WHERE entity_type = 'recurring_rule' "
            "AND entity_id = ? ORDER BY id",
            (rule_id,),
        )
    ]
    assert ops[-2:] == ["delete", "undelete"]
    assert "Netflix" in _html.page_text(client.get("/plan/rules").text)
    panel = client.get("/ledger/recently-deleted/panel")
    assert not _html.exists(panel.text, ledger.deleted_row("rule", rule_id))


def test_restore_of_a_live_rule_is_a_visible_not_found_error(
    client: TestClient, db: sqlite3.Connection
) -> None:
    cat, acc = _world(db)
    rule_id = _rule(db, USER_ID, "Netflix", cat, acc)
    r = client.post(f"/recurring/{rule_id}/restore")
    assert r.status_code == 404
    assert _html.text_of(r.text, errors.heading) == "Not found"
    hx = client.post(f"/recurring/{rule_id}/restore", headers={"HX-Request": "true"})
    assert hx.status_code == 404
    assert "Recurring rule not found" in _html.page_text(hx.text)


def test_restore_of_another_users_rule_is_404_and_changes_nothing(
    client: TestClient, db: sqlite3.Connection
) -> None:
    other = _other_user(db)
    cat, acc = _world(db, other)
    theirs = _rule(db, other, "Secret", cat, acc)
    recurring_repo.soft_delete_rule(db, other, theirs)
    r = client.post(f"/recurring/{theirs}/restore")
    assert r.status_code == 404
    still = recurring_repo.find_rule(db, other, theirs, include_deleted=True)
    assert still is not None
    assert still.deleted_at is not None
