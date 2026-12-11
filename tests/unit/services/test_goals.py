"""Goal CRUD service: validation, reorder, delete, bring back (T-GS04, G1.1, G1.2, G1.8)."""

from __future__ import annotations

import sqlite3
from datetime import date

import pytest

from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.errors import NotFoundError, ValidationError
from budget_planner.domain.goal_progress import free_balance
from budget_planner.domain.goals import Goal, GoalKind, NewGoalAllocation
from budget_planner.repositories import accounts, goal_allocations, goals as goals_repo
from budget_planner.services import goals

USER = 1
OTHER = 2
TODAY = date(2026, 12, 11)


@pytest.fixture
def two_users(conn: sqlite3.Connection) -> None:
    conn.execute("INSERT INTO users(id, name) VALUES (?, 'other')", (OTHER,))


def _create(
    conn: sqlite3.Connection,
    name: str = "Holiday",
    *,
    user_id: int = USER,
    kind: GoalKind = GoalKind.ENVELOPE,
    target: int = 100_000,
    deadline: date | None = None,
) -> Goal:
    return goals.create_goal(
        conn,
        user_id,
        kind=kind,
        name=name,
        target_amount=target,
        currency="PLN",
        deadline=deadline,
        color=None,
        note=None,
        today=TODAY,
    )


def _edit(conn: sqlite3.Connection, goal_id: int, **over: object) -> Goal:
    args: dict[str, object] = {
        "name": "Holiday",
        "target_amount": 100_000,
        "deadline": None,
        "color": None,
        "note": None,
        "today": TODAY,
    }
    args.update(over)
    return goals.edit_goal(conn, USER, goal_id, **args)  # type: ignore[arg-type]  # test kwargs


def _count(conn: sqlite3.Connection, table: str) -> int:
    row = conn.execute(f"SELECT COUNT(*) AS n FROM {table}").fetchone()  # noqa: S608  # test literal
    return int(row["n"])


def _audit(conn: sqlite3.Connection, entity: str, entity_id: int) -> list[str]:
    rows = conn.execute(
        "SELECT operation FROM audit_log WHERE entity_type = ? AND entity_id = ? ORDER BY id",
        (entity, entity_id),
    ).fetchall()
    return [r["operation"] for r in rows]


def _fail(conn: sqlite3.Connection, **over: object) -> dict[str, str]:
    before = (_count(conn, "goals"), _count(conn, "audit_log"))
    args: dict[str, object] = {
        "kind": GoalKind.ENVELOPE,
        "name": "Trip",
        "target_amount": 1,
        "currency": "PLN",
        "deadline": None,
        "color": None,
        "note": None,
        "today": TODAY,
    }
    args.update(over)
    with pytest.raises(ValidationError) as err:
        goals.create_goal(conn, USER, **args)  # type: ignore[arg-type]  # test kwargs
    assert (_count(conn, "goals"), _count(conn, "audit_log")) == before
    return err.value.fields


def test_create_stores_goal_at_end_of_order(conn: sqlite3.Connection) -> None:
    first = _create(conn, "A")
    second = _create(conn, "B", target=250_000)
    assert (first.sort_order, second.sort_order) == (0, 1)
    assert (second.name, second.target_amount, second.currency) == ("B", 250_000, "PLN")
    assert _audit(conn, "goal", second.id) == ["create"]


def test_create_rejects_empty_name(conn: sqlite3.Connection) -> None:
    assert set(_fail(conn, name="   ")) == {"name"}


def test_create_rejects_duplicate_live_name(conn: sqlite3.Connection) -> None:
    _create(conn, "Holiday")
    assert set(_fail(conn, name="holiday")) == {"name"}


def test_deleted_goal_name_can_be_reused(conn: sqlite3.Connection) -> None:
    old = _create(conn, "Holiday")
    goals.delete_goal(conn, USER, old.id)
    assert _create(conn, "Holiday").name == "Holiday"


@pytest.mark.parametrize("target", [0, -5])
def test_create_rejects_non_positive_target(conn: sqlite3.Connection, target: int) -> None:
    assert set(_fail(conn, target_amount=target)) == {"target_amount"}


def test_net_worth_requires_deadline(conn: sqlite3.Connection) -> None:
    assert set(_fail(conn, kind=GoalKind.NET_WORTH)) == {"deadline"}


def test_net_worth_deadline_capped_at_60_months(conn: sqlite3.Connection) -> None:
    assert set(_fail(conn, kind=GoalKind.NET_WORTH, deadline=date(2031, 12, 12))) == {"deadline"}
    ok = _create(conn, "NW", kind=GoalKind.NET_WORTH, deadline=date(2031, 12, 11))
    assert ok.deadline == date(2031, 12, 11)


def test_create_rejects_past_deadline(conn: sqlite3.Connection) -> None:
    assert set(_fail(conn, deadline=date(2026, 12, 10))) == {"deadline"}


def test_edit_updates_and_audits(conn: sqlite3.Connection) -> None:
    goal = _create(conn)
    edited = _edit(conn, goal.id, name="Trip", target_amount=5, note="n", color="blue")
    assert (edited.name, edited.target_amount, edited.note, edited.color) == (
        "Trip",
        5,
        "n",
        "blue",
    )
    assert (edited.kind, edited.currency) == (GoalKind.ENVELOPE, "PLN")
    assert _audit(conn, "goal", goal.id) == ["create", "update"]


@pytest.mark.parametrize(
    ("over", "field"),
    [({"kind": GoalKind.NET_WORTH}, "kind"), ({"currency": "EUR"}, "currency")],
)
def test_edit_rejects_kind_or_currency_change(
    conn: sqlite3.Connection, over: dict[str, object], field: str
) -> None:
    goal = _create(conn)
    with pytest.raises(ValidationError) as err:
        _edit(conn, goal.id, **over)
    assert set(err.value.fields) == {field}
    assert goals_repo.get_goal(conn, USER, goal.id) == goal
    assert _audit(conn, "goal", goal.id) == ["create"]


def test_edit_name_may_equal_own_name_but_not_another(conn: sqlite3.Connection) -> None:
    goal = _create(conn, "A")
    _create(conn, "B")
    assert _edit(conn, goal.id, name="A", target_amount=7).target_amount == 7
    with pytest.raises(ValidationError) as err:
        _edit(conn, goal.id, name="B")
    assert set(err.value.fields) == {"name"}


def test_edit_keeps_unchanged_past_deadline(conn: sqlite3.Connection) -> None:
    goal = _create(conn, deadline=date(2026, 12, 20))
    past = goals_repo.update_goal(conn, USER, goal.id, {"deadline": date(2026, 1, 1)})
    assert _edit(conn, past.id, deadline=date(2026, 1, 1), target_amount=9).target_amount == 9
    with pytest.raises(ValidationError) as err:
        _edit(conn, past.id, deadline=date(2026, 2, 1))
    assert set(err.value.fields) == {"deadline"}


@pytest.mark.usefixtures("two_users")
def test_edit_foreign_goal_not_found(conn: sqlite3.Connection) -> None:
    theirs = _create(conn, "Theirs", user_id=OTHER)
    with pytest.raises(NotFoundError):
        _edit(conn, theirs.id, name="Mine")
    assert goals_repo.get_goal(conn, OTHER, theirs.id) == theirs


def test_reorder_stores_positions_and_audits(conn: sqlite3.Connection) -> None:
    g1, g2, g3 = _create(conn, "A"), _create(conn, "B"), _create(conn, "C")
    goals.reorder_goals(conn, USER, [g3.id, g1.id, g2.id])
    order = {g.id: g.sort_order for g in goals_repo.list_goals(conn, USER)}
    assert order == {g3.id: 0, g1.id: 1, g2.id: 2}
    assert [_audit(conn, "goal", g.id) for g in (g1, g2, g3)] == [["create", "update"]] * 3


@pytest.mark.usefixtures("two_users")
def test_reorder_foreign_id_changes_nothing(conn: sqlite3.Connection) -> None:
    g1, g2 = _create(conn, "A"), _create(conn, "B")
    theirs = _create(conn, "T", user_id=OTHER)
    with pytest.raises(NotFoundError):
        goals.reorder_goals(conn, USER, [g2.id, g1.id, theirs.id])
    assert {g.id: g.sort_order for g in goals_repo.list_goals(conn, USER)} == {g1.id: 0, g2.id: 1}
    assert goals_repo.get_goal(conn, OTHER, theirs.id) == theirs
    assert _audit(conn, "goal", g1.id) == ["create"]


def test_delete_soft_deletes_goal_and_allocations(conn: sqlite3.Connection) -> None:
    acct = accounts.create(
        conn, USER, NewAccount(name="ING", currency="PLN", opening_balance=10_000)
    )
    goal = _create(conn)
    keep = _create(conn, "Keep")
    other_acct = accounts.create(
        conn, USER, NewAccount(name="PKO", currency="PLN", opening_balance=500)
    )
    a1 = goal_allocations.insert(
        conn,
        USER,
        NewGoalAllocation(goal_id=goal.id, account_id=acct.id, op_date=TODAY, amount=3_000),
    )
    a2 = goal_allocations.insert(
        conn,
        USER,
        NewGoalAllocation(goal_id=goal.id, account_id=acct.id, op_date=TODAY, amount=-500),
    )
    kept = goal_allocations.insert(
        conn,
        USER,
        NewGoalAllocation(goal_id=keep.id, account_id=other_acct.id, op_date=TODAY, amount=200),
    )
    sums = goal_allocations.sums_by_goal_account(conn, USER)
    assert free_balance(10_000, sums[(goal.id, acct.id)]) == 7_500

    goals.delete_goal(conn, USER, goal.id)

    assert goals_repo.get_goal(conn, USER, goal.id) is None
    assert goal_allocations.list_for_goal(conn, USER, goal.id) == []
    sums = goal_allocations.sums_by_goal_account(conn, USER)
    assert (goal.id, acct.id) not in sums
    assert free_balance(10_000, sum(v for (g, a), v in sums.items() if a == acct.id)) == 10_000
    assert sums == {(keep.id, other_acct.id): 200}
    assert _audit(conn, "goal", goal.id) == ["create", "delete"]
    assert _audit(conn, "goal_allocation", a1.id) == ["create", "delete"]
    assert _audit(conn, "goal_allocation", a2.id) == ["create", "delete"]
    assert _audit(conn, "goal_allocation", kept.id) == ["create"]


@pytest.mark.usefixtures("two_users")
def test_delete_foreign_goal_not_found(conn: sqlite3.Connection) -> None:
    theirs = _create(conn, "T", user_id=OTHER)
    with pytest.raises(NotFoundError):
        goals.delete_goal(conn, USER, theirs.id)
    assert goals_repo.get_goal(conn, OTHER, theirs.id) == theirs


def test_unarchive_goes_to_end_keeps_first_reached(conn: sqlite3.Connection) -> None:
    a, b = _create(conn, "A"), _create(conn, "B")
    goals_repo.stamp_first_reached(conn, USER, a.id)
    goals_repo.archive_goal(conn, USER, a.id)
    allocations_before = _count(conn, "goal_allocations")
    stamped = goals_repo.get_goal(conn, USER, a.id)
    assert stamped is not None
    back = goals.unarchive_goal(conn, USER, a.id)
    assert back.archived_at is None
    assert back.sort_order == b.sort_order + 1
    assert back.first_reached_at == stamped.first_reached_at is not None
    assert _count(conn, "goal_allocations") == allocations_before
    assert [g.id for g in goals_repo.list_goals(conn, USER)] == [b.id, a.id]


@pytest.mark.usefixtures("two_users")
def test_unarchive_foreign_goal_not_found(conn: sqlite3.Connection) -> None:
    theirs = _create(conn, "T", user_id=OTHER)
    goals_repo.archive_goal(conn, OTHER, theirs.id)
    with pytest.raises(NotFoundError):
        goals.unarchive_goal(conn, USER, theirs.id)
    still = goals_repo.get_goal(conn, OTHER, theirs.id)
    assert still is not None
    assert still.archived_at is not None
