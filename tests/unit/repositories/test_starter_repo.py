"""Starter and budget-baseline repositories: audit, idempotence, soft delete (T-GS10b)."""

from __future__ import annotations

import sqlite3
import warnings
from datetime import UTC, date, datetime

import pytest

from budget_planner import clock
from budget_planner.domain.starter_types import Milestone, StarterStateRow
from budget_planner.repositories import budget_baselines, starter

USER_A = 1
USER_B = 2
_T1 = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
_T2 = datetime(2026, 12, 5, 9, 30, tzinfo=UTC)


def _audit(conn: sqlite3.Connection, entity: str) -> list[tuple[str, int, int]]:
    rows = conn.execute(
        "SELECT operation, entity_id, user_id FROM audit_log WHERE entity_type = ? ORDER BY id",
        (entity,),
    ).fetchall()
    return [(r["operation"], r["entity_id"], r["user_id"]) for r in rows]


@pytest.fixture
def two_users(conn: sqlite3.Connection) -> None:
    conn.execute("INSERT INTO users(id, name) VALUES (?, 'other')", (USER_B,))


def test_milestone_enum_has_the_fourteen_s15_values() -> None:
    assert [m.value for m in Milestone] == [
        "first_account",
        "first_category",
        "first_entry",
        "first_recurring_rule",
        "first_planned_payment",
        "first_budget",
        "first_reconciliation",
        "first_goal",
        "first_allocation",
        "first_passkey",
        "first_goal_reached",
        "first_period_within_budget",
        "first_no_spend_checkin",
        "four_healthy_weeks",
    ]


def test_insert_milestone_once_audits_and_is_idempotent(conn: sqlite3.Connection) -> None:
    created = starter.insert_milestone_once(conn, USER_A, Milestone.FIRST_GOAL, _T1, retro=True)
    assert created is not None
    assert (created.milestone, created.unlocked_at, created.retro, created.announced_at) == (
        Milestone.FIRST_GOAL,
        _T1,
        True,
        None,
    )
    assert starter.insert_milestone_once(conn, USER_A, Milestone.FIRST_GOAL, _T2) is None
    stored = starter.list_milestones(conn, USER_A)
    assert [(m.milestone, m.unlocked_at, m.retro) for m in stored] == [
        (Milestone.FIRST_GOAL, _T1, True)
    ]
    assert _audit(conn, "starter_milestone") == [("create", created.id, USER_A)]


def test_soft_deleted_milestone_still_blocks_a_duplicate(conn: sqlite3.Connection) -> None:
    created = starter.insert_milestone_once(conn, USER_A, Milestone.FIRST_ENTRY, _T1)
    assert created is not None
    conn.execute(
        "UPDATE starter_milestones SET deleted_at = ? WHERE id = ?", ("2026-12-02", created.id)
    )
    assert starter.list_milestones(conn, USER_A) == []
    assert starter.insert_milestone_once(conn, USER_A, Milestone.FIRST_ENTRY, _T2) is None
    assert conn.execute("SELECT COUNT(*) FROM starter_milestones").fetchone()[0] == 1


def test_list_milestones_orders_by_unlock_time(conn: sqlite3.Connection) -> None:
    starter.insert_milestone_once(conn, USER_A, Milestone.FIRST_GOAL, _T2)
    starter.insert_milestone_once(conn, USER_A, Milestone.FIRST_ACCOUNT, _T1)
    assert [m.milestone for m in starter.list_milestones(conn, USER_A)] == [
        Milestone.FIRST_ACCOUNT,
        Milestone.FIRST_GOAL,
    ]


def test_mark_announced_stamps_once_and_audits(conn: sqlite3.Connection) -> None:
    created = starter.insert_milestone_once(conn, USER_A, Milestone.FIRST_GOAL, _T1)
    assert created is not None
    done = starter.mark_announced(conn, USER_A, Milestone.FIRST_GOAL, _T2)
    assert done is not None
    assert done.announced_at == _T2
    assert starter.mark_announced(conn, USER_A, Milestone.FIRST_GOAL, _T1) is None
    assert starter.mark_announced(conn, USER_A, Milestone.FIRST_PASSKEY, _T1) is None
    assert starter.list_milestones(conn, USER_A)[0].announced_at == _T2
    assert _audit(conn, "starter_milestone") == [
        ("create", created.id, USER_A),
        ("update", created.id, USER_A),
    ]


def test_checkin_insert_list_undo_and_reinsert(conn: sqlite3.Connection) -> None:
    first = starter.insert_checkin(conn, USER_A, date(2026, 12, 10))
    again = starter.insert_checkin(conn, USER_A, date(2026, 12, 10))
    assert again == first
    starter.insert_checkin(conn, USER_A, date(2026, 12, 1))
    assert [c.day for c in starter.list_checkins(conn, USER_A, date(2026, 12, 5))] == [
        date(2026, 12, 10)
    ]
    assert [c.day for c in starter.list_checkins(conn, USER_A, date(2026, 12, 1))] == [
        date(2026, 12, 1),
        date(2026, 12, 10),
    ]
    assert starter.soft_delete_checkin(conn, USER_A, first.id) is True
    assert starter.soft_delete_checkin(conn, USER_A, first.id) is False
    assert [c.day for c in starter.list_checkins(conn, USER_A, date(2026, 12, 5))] == []
    redone = starter.insert_checkin(conn, USER_A, date(2026, 12, 10))
    assert redone.id != first.id
    assert [(op, eid) for op, eid, _ in _audit(conn, "starter_checkin")] == [
        ("create", first.id),
        ("create", first.id + 1),
        ("delete", first.id),
        ("create", redone.id),
    ]
    assert {uid for _, _, uid in _audit(conn, "starter_checkin")} == {USER_A}


def test_checkins_and_milestones_are_user_scoped(conn: sqlite3.Connection, two_users: None) -> None:
    mine = starter.insert_checkin(conn, USER_A, date(2026, 12, 10))
    theirs = starter.insert_checkin(conn, USER_B, date(2026, 12, 10))
    assert starter.soft_delete_checkin(conn, USER_A, theirs.id) is False
    assert [c.id for c in starter.list_checkins(conn, USER_A, date(2026, 12, 1))] == [mine.id]
    assert [c.id for c in starter.list_checkins(conn, USER_B, date(2026, 12, 1))] == [theirs.id]
    starter.insert_milestone_once(conn, USER_B, Milestone.FIRST_GOAL, _T1)
    assert starter.list_milestones(conn, USER_A) == []
    assert starter.mark_announced(conn, USER_A, Milestone.FIRST_GOAL, _T2) is None
    created = starter.insert_milestone_once(conn, USER_A, Milestone.FIRST_GOAL, _T2)
    assert created is not None
    assert created.unlocked_at == _T2


def test_state_upsert_keeps_unset_fields_and_is_per_user(
    conn: sqlite3.Connection, two_users: None
) -> None:
    assert starter.get_state(conn, USER_A) is None
    first = starter.upsert_state(conn, USER_A, launched_at=_T1)
    assert first == StarterStateRow(
        user_id=USER_A, launched_at=_T1, welcomed_at=None, last_seen_feed_at=None
    )
    second = starter.upsert_state(conn, USER_A, last_seen_feed_at=_T2)
    assert second == StarterStateRow(
        user_id=USER_A, launched_at=_T1, welcomed_at=None, last_seen_feed_at=_T2
    )
    assert starter.get_state(conn, USER_B) is None
    assert [(op, eid) for op, eid, _ in _audit(conn, "starter_state")] == [
        ("create", USER_A),
        ("update", USER_A),
    ]


def test_baseline_insert_once_is_write_once(
    conn: sqlite3.Connection, category_id: int, two_users: None
) -> None:
    first = budget_baselines.insert_once(conn, USER_A, 2026, 12, category_id, amount=50_000)
    assert first is not None
    assert (first.year, first.month, first.category_id, first.amount) == (
        2026,
        12,
        category_id,
        50_000,
    )
    assert budget_baselines.insert_once(conn, USER_A, 2026, 12, category_id, amount=70_000) is None
    stored = budget_baselines.get(conn, USER_A, 2026, 12, category_id)
    assert stored == first
    assert conn.execute("SELECT COUNT(*) FROM budget_period_baselines").fetchone()[0] == 1
    assert _audit(conn, "budget_period_baseline") == [("create", first.id, USER_A)]
    assert budget_baselines.get(conn, USER_A, 2026, 11, category_id) is None
    assert budget_baselines.get(conn, USER_B, 2026, 12, category_id) is None
    zero = budget_baselines.insert_once(conn, USER_A, 2027, 1, category_id, amount=0)
    assert zero is not None
    assert zero.amount == 0


def test_baseline_refuses_another_users_category(
    conn: sqlite3.Connection, category_id: int, two_users: None
) -> None:
    with pytest.raises(LookupError):
        budget_baselines.insert_once(conn, USER_B, 2026, 12, category_id, amount=100)
    assert conn.execute("SELECT COUNT(*) FROM budget_period_baselines").fetchone()[0] == 0


def test_stamps_follow_the_frozen_clock(conn: sqlite3.Connection) -> None:
    with clock.frozen(_T1):
        created = starter.insert_milestone_once(conn, USER_A, Milestone.FIRST_BUDGET, _T2)
    assert created is not None
    assert (created.created_at, created.updated_at) == (_T1, _T1)


def test_detection_reads_are_user_scoped_and_live_only(
    conn: sqlite3.Connection, two_users: None
) -> None:
    conn.execute(
        "INSERT INTO accounts(user_id, name, currency, created_at) VALUES "
        "(1, 'a', 'PLN', '2026-03-04T08:30:00.000Z'), (2, 'b', 'PLN', '2026-01-01T00:00:00.000Z')"
    )
    conn.execute(
        "INSERT INTO accounts(user_id, name, currency, created_at, deleted_at) VALUES "
        "(1, 'gone', 'PLN', '2026-02-01T00:00:00.000Z', '2026-02-02T00:00:00.000Z')"
    )
    firsts = starter.get_first_source_dates(conn, USER_A, "reconcile snapshot")
    assert firsts == {Milestone.FIRST_ACCOUNT: datetime(2026, 3, 4, 8, 30, tzinfo=UTC)}
    assert starter.list_ledger_days(conn, USER_A) == frozenset()
    assert starter.list_reconcile_rows(conn, USER_B, "reconcile snapshot") == []
    assert starter.list_allocation_rows(conn, USER_B) == []


def test_first_no_spend_milestone_binds_without_deprecation_warning(
    conn: sqlite3.Connection, two_users: None, account_id: int, category_id: int
) -> None:
    other_cat = conn.execute(
        "INSERT INTO categories(user_id, name, direction) VALUES (2, 'Food', 'expense')"
    ).lastrowid
    other_acc = conn.execute(
        "INSERT INTO accounts(user_id, name, currency) VALUES (2, 'b', 'PLN')"
    ).lastrowid
    # User B has a check-in with a real entry; user A has a bare check-in first.
    with clock.frozen(_T1):
        starter.insert_checkin(conn, USER_A, date(2026, 12, 10))
    with clock.frozen(_T2):
        starter.insert_checkin(conn, USER_B, date(2026, 12, 10))
    conn.execute(
        "INSERT INTO transactions(user_id, operation_date, category_id, account_id, amount) "
        "VALUES (2, '2026-12-09', ?, ?, 500)",
        (other_cat, other_acc),
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        bare = starter.get_first_source_dates(conn, USER_A, "reconcile snapshot")
        assert Milestone.FIRST_NO_SPEND_CHECKIN not in bare
        conn.execute(
            "INSERT INTO transactions(user_id, operation_date, category_id, account_id, amount) "
            "VALUES (1, '2026-12-05', ?, ?, 1200)",
            (category_id, account_id),
        )
        firsts = starter.get_first_source_dates(conn, USER_A, "reconcile snapshot")
        theirs = starter.get_first_source_dates(conn, USER_B, "reconcile snapshot")
    assert firsts[Milestone.FIRST_NO_SPEND_CHECKIN] == _T1
    assert theirs[Milestone.FIRST_NO_SPEND_CHECKIN] == _T2
