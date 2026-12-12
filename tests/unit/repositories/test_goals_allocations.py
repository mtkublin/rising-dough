"""Goal and goal-allocation repositories: audit, soft delete, sums, A/B isolation (T-GS01b)."""

from __future__ import annotations

import sqlite3
from datetime import date

import pytest

from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.goals import GoalKind, NewGoal, NewGoalAllocation
from budget_planner.repositories import accounts, goal_allocations, goals

USER_A = 1
USER_B = 2


def _new_goal(name: str, sort_order: int = 0) -> NewGoal:
    return NewGoal(
        kind=GoalKind.ENVELOPE,
        name=name,
        target_amount=1_000_000,
        currency="PLN",
        sort_order=sort_order,
    )


def _audit(conn: sqlite3.Connection, entity: str, entity_id: int) -> list[tuple[str, int, int]]:
    rows = conn.execute(
        "SELECT operation, user_id, actor_user_id FROM audit_log "
        "WHERE entity_type = ? AND entity_id = ? ORDER BY id",
        (entity, entity_id),
    ).fetchall()
    return [(r["operation"], r["user_id"], r["actor_user_id"]) for r in rows]


def _stored(conn: sqlite3.Connection, table: str, row_id: int) -> sqlite3.Row:
    row: sqlite3.Row | None = conn.execute(
        f"SELECT * FROM {table} WHERE id = ?",  # noqa: S608  # test-only literal table
        (row_id,),
    ).fetchone()
    assert row is not None
    return row


@pytest.fixture
def two_users(conn: sqlite3.Connection) -> None:
    conn.execute("INSERT INTO users(id, name) VALUES (?, 'other')", (USER_B,))


@pytest.fixture
def acct_a(conn: sqlite3.Connection) -> int:
    return accounts.create(conn, USER_A, NewAccount(name="ING", currency="PLN")).id


def test_goal_crud_and_audit_rows(conn: sqlite3.Connection) -> None:
    goal = goals.insert_goal(conn, USER_A, _new_goal("Holiday"))
    assert (goal.name, goal.target_amount, goal.currency, goal.kind) == (
        "Holiday",
        1_000_000,
        "PLN",
        GoalKind.ENVELOPE,
    )
    assert _audit(conn, "goal", goal.id) == [("create", USER_A, USER_A)]

    updated = goals.update_goal(
        conn,
        USER_A,
        goal.id,
        {"name": "Trip", "target_amount": 2_000_000, "deadline": date(2027, 6, 1)},
    )
    assert (updated.name, updated.target_amount, updated.deadline) == (
        "Trip",
        2_000_000,
        date(2027, 6, 1),
    )
    assert _stored(conn, "goals", goal.id)["deadline"] == "2027-06-01"

    archived = goals.archive_goal(conn, USER_A, goal.id)
    assert archived.archived_at is not None
    stamped = goals.stamp_first_reached(conn, USER_A, goal.id)
    assert stamped.first_reached_at is not None
    again = goals.stamp_first_reached(conn, USER_A, goal.id)
    assert again.first_reached_at == stamped.first_reached_at

    goals.soft_delete_goal(conn, USER_A, goal.id)
    assert [op for op, _, _ in _audit(conn, "goal", goal.id)] == [
        "create",
        "update",
        "update",
        "update",
        "delete",
    ]
    assert all(
        owner == USER_A and actor == USER_A for _, owner, actor in _audit(conn, "goal", goal.id)
    )


def test_kind_and_currency_are_not_editable(conn: sqlite3.Connection) -> None:
    goal = goals.insert_goal(conn, USER_A, _new_goal("Fixed"))
    with pytest.raises(ValueError, match="not editable"):
        goals.update_goal(conn, USER_A, goal.id, {"currency": "EUR"})
    assert _stored(conn, "goals", goal.id)["currency"] == "PLN"


def test_lists_exclude_archived_and_soft_deleted(conn: sqlite3.Connection) -> None:
    first = goals.insert_goal(conn, USER_A, _new_goal("One", 1))
    second = goals.insert_goal(conn, USER_A, _new_goal("Two", 2))
    third = goals.insert_goal(conn, USER_A, _new_goal("Three", 3))
    goals.archive_goal(conn, USER_A, second.id)
    goals.soft_delete_goal(conn, USER_A, third.id)
    assert [g.id for g in goals.list_goals(conn, USER_A)] == [first.id]
    assert [g.id for g in goals.list_goals(conn, USER_A, include_archived=True)] == [
        first.id,
        second.id,
    ]
    assert goals.get_goal(conn, USER_A, third.id) is None


def test_set_sort_orders(conn: sqlite3.Connection) -> None:
    a = goals.insert_goal(conn, USER_A, _new_goal("A"))
    b = goals.insert_goal(conn, USER_A, _new_goal("B"))
    goals.set_sort_orders(conn, USER_A, [b.id, a.id])
    assert [g.id for g in goals.list_goals(conn, USER_A)] == [b.id, a.id]
    assert _stored(conn, "goals", b.id)["sort_order"] == 0
    assert _stored(conn, "goals", a.id)["sort_order"] == 1
    # One update audit row per reordered goal, including b whose value stayed 0.
    expected = [("create", USER_A, USER_A), ("update", USER_A, USER_A)]
    assert _audit(conn, "goal", a.id) == expected
    assert _audit(conn, "goal", b.id) == expected


def test_allocation_sums_and_audit(conn: sqlite3.Connection, acct_a: int) -> None:
    goal = goals.insert_goal(conn, USER_A, _new_goal("Fund"))
    plus = goal_allocations.insert(
        conn,
        USER_A,
        NewGoalAllocation(
            goal_id=goal.id, account_id=acct_a, op_date=date(2026, 1, 1), amount=500_000
        ),
    )
    minus = goal_allocations.insert(
        conn,
        USER_A,
        NewGoalAllocation(
            goal_id=goal.id, account_id=acct_a, op_date=date(2026, 2, 1), amount=-50_000
        ),
    )
    assert _audit(conn, "goal_allocation", plus.id) == [("create", USER_A, USER_A)]
    assert goal_allocations.sums_by_goal_account(conn, USER_A) == {(goal.id, acct_a): 450_000}
    assert [a.amount for a in goal_allocations.list_for_goal(conn, USER_A, goal.id)] == [
        500_000,
        -50_000,
    ]
    assert [a.id for a in goal_allocations.list_for_account(conn, USER_A, acct_a)] == [
        plus.id,
        minus.id,
    ]

    changed = goal_allocations.update(conn, USER_A, minus.id, amount=-100_000)
    assert changed.amount == -100_000
    assert _audit(conn, "goal_allocation", minus.id) == [
        ("create", USER_A, USER_A),
        ("update", USER_A, USER_A),
    ]
    assert goal_allocations.sums_by_goal_account(conn, USER_A) == {(goal.id, acct_a): 400_000}

    goal_allocations.soft_delete(conn, USER_A, plus.id)
    assert [op for op, _, _ in _audit(conn, "goal_allocation", plus.id)] == ["create", "delete"]
    assert goal_allocations.sums_by_goal_account(conn, USER_A) == {(goal.id, acct_a): -100_000}
    assert [a.id for a in goal_allocations.list_for_goal(conn, USER_A, goal.id)] == [minus.id]
    assert [a.id for a in goal_allocations.list_for_account(conn, USER_A, acct_a)] == [minus.id]


def test_goal_isolation(conn: sqlite3.Connection, two_users: None) -> None:
    mine = goals.insert_goal(conn, USER_A, _new_goal("Mine"))
    theirs = goals.insert_goal(conn, USER_B, _new_goal("Theirs"))
    assert [g.id for g in goals.list_goals(conn, USER_A, include_archived=True)] == [mine.id]
    assert goals.get_goal(conn, USER_A, theirs.id) is None
    assert goals.get_goal(conn, USER_A, theirs.id, include_deleted=True) is None

    with pytest.raises(LookupError):
        goals.update_goal(conn, USER_A, theirs.id, {"name": "hijack"})
    with pytest.raises(LookupError):
        goals.archive_goal(conn, USER_A, theirs.id)
    with pytest.raises(LookupError):
        goals.stamp_first_reached(conn, USER_A, theirs.id)
    with pytest.raises(LookupError):
        goals.set_sort_orders(conn, USER_A, [mine.id, theirs.id])
    goals.soft_delete_goal(conn, USER_A, theirs.id)

    row = _stored(conn, "goals", theirs.id)
    assert (row["name"], row["archived_at"], row["first_reached_at"], row["deleted_at"]) == (
        "Theirs",
        None,
        None,
        None,
    )
    assert row["sort_order"] == 0
    assert _audit(conn, "goal", theirs.id) == [("create", USER_B, USER_B)]
    # The failed reorder rolled back as a whole: user A's own goal is untouched too.
    assert _stored(conn, "goals", mine.id)["sort_order"] == 0
    assert _audit(conn, "goal", mine.id) == [("create", USER_A, USER_A)]


def test_allocation_isolation(conn: sqlite3.Connection, two_users: None, acct_a: int) -> None:
    acct_b = accounts.create(conn, USER_B, NewAccount(name="mBank", currency="PLN")).id
    goal_a = goals.insert_goal(conn, USER_A, _new_goal("Mine"))
    goal_b = goals.insert_goal(conn, USER_B, _new_goal("Theirs"))
    alloc_b = goal_allocations.insert(
        conn,
        USER_B,
        NewGoalAllocation(
            goal_id=goal_b.id, account_id=acct_b, op_date=date(2026, 1, 1), amount=700
        ),
    )

    assert goal_allocations.list_for_goal(conn, USER_A, goal_b.id) == []
    assert goal_allocations.list_for_account(conn, USER_A, acct_b) == []
    assert goal_allocations.sums_by_goal_account(conn, USER_A) == {}
    assert goal_allocations.sums_by_goal_account(conn, USER_B) == {(goal_b.id, acct_b): 700}

    with pytest.raises(LookupError):
        goal_allocations.update(conn, USER_A, alloc_b.id, amount=1)
    goal_allocations.soft_delete(conn, USER_A, alloc_b.id)
    row = _stored(conn, "goal_allocations", alloc_b.id)
    assert (row["amount"], row["deleted_at"]) == (700, None)
    assert _audit(conn, "goal_allocation", alloc_b.id) == [("create", USER_B, USER_B)]

    # Cross-user FK links are refused: B's goal or account cannot be used by A.
    before = conn.execute("SELECT COUNT(*) AS n FROM goal_allocations").fetchone()["n"]
    for goal_id, account_id in ((goal_b.id, acct_a), (goal_a.id, acct_b)):
        with pytest.raises(LookupError):
            goal_allocations.insert(
                conn,
                USER_A,
                NewGoalAllocation(
                    goal_id=goal_id, account_id=account_id, op_date=date(2026, 1, 1), amount=5
                ),
            )
    after = conn.execute("SELECT COUNT(*) AS n FROM goal_allocations").fetchone()["n"]
    assert after == before


def test_unarchive_goal_clears_archive_keeps_first_reached(conn: sqlite3.Connection) -> None:
    goal = goals.insert_goal(conn, USER_A, _new_goal("Holiday"))
    goals.stamp_first_reached(conn, USER_A, goal.id)
    goals.archive_goal(conn, USER_A, goal.id)
    back = goals.unarchive_goal(conn, USER_A, goal.id, 4)
    assert (back.archived_at, back.sort_order) == (None, 4)
    assert back.first_reached_at is not None
    assert _audit(conn, "goal", goal.id) == [
        ("create", USER_A, USER_A),
        ("update", USER_A, USER_A),
        ("update", USER_A, USER_A),
        ("update", USER_A, USER_A),
    ]
    with pytest.raises(LookupError):
        goals.unarchive_goal(conn, USER_B, goal.id, 0)


def test_restore_brings_back_a_deleted_row_with_an_undelete_audit(
    conn: sqlite3.Connection, acct_a: int
) -> None:
    goal = goals.insert_goal(conn, USER_A, _new_goal("Fund"))
    row = goal_allocations.insert(
        conn,
        USER_A,
        NewGoalAllocation(
            goal_id=goal.id, account_id=acct_a, op_date=date(2026, 1, 1), amount=500_000
        ),
    )
    with pytest.raises(LookupError):
        goal_allocations.restore(conn, USER_A, row.id)  # still live
    goal_allocations.soft_delete(conn, USER_A, row.id)
    restored = goal_allocations.restore(conn, USER_A, row.id)
    assert (restored.id, restored.deleted_at) == (row.id, None)
    assert [op for op, _, _ in _audit(conn, "goal_allocation", row.id)] == [
        "create",
        "delete",
        "undelete",
    ]
    assert goal_allocations.sums_by_goal_account(conn, USER_A) == {(goal.id, acct_a): 500_000}


def test_restore_of_another_users_row_is_a_lookup_error(
    conn: sqlite3.Connection, two_users: None, acct_a: int
) -> None:
    goal = goals.insert_goal(conn, USER_A, _new_goal("Fund"))
    row = goal_allocations.insert(
        conn,
        USER_A,
        NewGoalAllocation(goal_id=goal.id, account_id=acct_a, op_date=date(2026, 1, 1), amount=500),
    )
    goal_allocations.soft_delete(conn, USER_A, row.id)
    with pytest.raises(LookupError):
        goal_allocations.restore(conn, USER_B, row.id)
    assert goal_allocations.sums_by_goal_account(conn, USER_A) == {}


@pytest.mark.usefixtures("two_users")
def test_sums_with_goal_names_exact_values_and_isolation(
    conn: sqlite3.Connection, acct_a: int
) -> None:
    trip = goals.insert_goal(conn, USER_A, _new_goal("Trip"))
    gone = goals.insert_goal(conn, USER_A, _new_goal("Gone", sort_order=1))
    acct_b = accounts.create(conn, USER_B, NewAccount(name="Theirs", currency="PLN")).id
    theirs = goals.insert_goal(conn, USER_B, _new_goal("Secret"))

    def hold(user: int, goal_id: int, account_id: int, amount: int) -> None:
        goal_allocations.insert(
            conn,
            user,
            NewGoalAllocation(
                goal_id=goal_id, account_id=account_id, op_date=date(2026, 2, 1), amount=amount
            ),
        )

    hold(USER_A, trip.id, acct_a, 500_000)
    hold(USER_A, trip.id, acct_a, -50_000)
    hold(USER_A, gone.id, acct_a, 70_000)
    hold(USER_B, theirs.id, acct_b, 9_000)
    goals.soft_delete_goal(conn, USER_A, gone.id)

    rows = goal_allocations.sums_with_goal_names(conn, USER_A)

    assert sorted(rows) == sorted(
        [(trip.id, "Trip", acct_a, 450_000), (gone.id, None, acct_a, 70_000)]
    )
    assert goal_allocations.sums_with_goal_names(conn, USER_B) == [
        (theirs.id, "Secret", acct_b, 9_000)
    ]
