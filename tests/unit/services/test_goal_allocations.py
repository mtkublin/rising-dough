"""Goal allocation service: allocate, release, edit, delete, archive, stamp (T-GS04b, G1.3-G1.8)."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from datetime import date

import pytest

from budget_planner.domain.accounts import Account, NewAccount
from budget_planner.domain.errors import NotFoundError, ValidationError
from budget_planner.domain.goals import Goal, GoalKind
from budget_planner.repositories import accounts, goal_allocations, goals as goals_repo
from budget_planner.services import goal_allocations as svc, goals
from budget_planner.services.fx import BaseCurrency

_FX = BaseCurrency("PLN")
_NOW = date(2026, 12, 11)
USER = 1
OTHER = 2
TODAY = date(2026, 12, 11)
EARLIER = date(2026, 11, 14)


def _account(
    conn: sqlite3.Connection,
    name: str,
    opening: int,
    *,
    currency: str = "PLN",
    liability: bool = False,
    user_id: int = USER,
) -> Account:
    return accounts.create(
        conn,
        user_id,
        NewAccount(name=name, currency=currency, opening_balance=opening, is_liability=liability),
    )


def _goal(
    conn: sqlite3.Connection,
    name: str = "Vacation",
    *,
    kind: GoalKind = GoalKind.ENVELOPE,
    target: int = 800_000,
    user_id: int = USER,
) -> Goal:
    return goals.create_goal(
        conn,
        user_id,
        kind=kind,
        name=name,
        target_amount=target,
        currency="PLN",
        deadline=date(2027, 12, 11) if kind is GoalKind.NET_WORTH else None,
        color=None,
        note=None,
        today=TODAY,
    )


def _count(conn: sqlite3.Connection, table: str) -> int:
    return int(conn.execute(f"SELECT COUNT(*) AS n FROM {table}").fetchone()["n"])  # noqa: S608  # test literal


def _audit(conn: sqlite3.Connection, entity: str, entity_id: int) -> list[str]:
    rows = conn.execute(
        "SELECT operation FROM audit_log WHERE entity_type = ? AND entity_id = ? ORDER BY id",
        (entity, entity_id),
    ).fetchall()
    return [r["operation"] for r in rows]


def _rejected(conn: sqlite3.Connection, call: Callable[[], object]) -> dict[str, str]:
    before = (_count(conn, "goal_allocations"), _count(conn, "audit_log"))
    with pytest.raises(ValidationError) as err:
        call()
    assert (_count(conn, "goal_allocations"), _count(conn, "audit_log")) == before
    return err.value.fields


def test_allocate_stores_positive_row_and_audit(conn: sqlite3.Connection) -> None:
    acct, goal = _account(conn, "mBank Savings", 500_000), _goal(conn)
    row = svc.allocate(
        conn, USER, goal.id, acct.id, 300_000, op_date=EARLIER, settings=_FX, today=_NOW
    )
    assert (row.amount, row.op_date, row.goal_id, row.account_id) == (
        300_000,
        EARLIER,
        goal.id,
        acct.id,
    )
    assert _audit(conn, "goal_allocation", row.id) == ["create"]


def test_allocate_rejects_liability_account(conn: sqlite3.Connection) -> None:
    acct, goal = _account(conn, "Card", 500_000, liability=True), _goal(conn)
    fields = _rejected(
        conn,
        lambda: svc.allocate(
            conn, USER, goal.id, acct.id, 1, op_date=TODAY, settings=_FX, today=_NOW
        ),
    )
    assert set(fields) == {"account"}


def test_allocate_rejects_net_worth_goal(conn: sqlite3.Connection) -> None:
    acct = _account(conn, "ING", 500_000)
    goal = _goal(conn, kind=GoalKind.NET_WORTH)
    fields = _rejected(
        conn,
        lambda: svc.allocate(
            conn, USER, goal.id, acct.id, 1, op_date=TODAY, settings=_FX, today=_NOW
        ),
    )
    assert set(fields) == {"goal"}


def test_allocate_rejects_non_positive(conn: sqlite3.Connection) -> None:
    acct, goal = _account(conn, "ING", 500_000), _goal(conn)
    fields = _rejected(
        conn,
        lambda: svc.allocate(
            conn, USER, goal.id, acct.id, 0, op_date=TODAY, settings=_FX, today=_NOW
        ),
    )
    assert set(fields) == {"amount"}


def test_allocate_rejects_above_free_with_message(conn: sqlite3.Connection) -> None:
    revolut = _account(conn, "Revolut", 200_000, currency="EUR")
    other, goal = _goal(conn, "Bike"), _goal(conn)
    svc.allocate(conn, USER, other.id, revolut.id, 60_000, op_date=TODAY, settings=_FX, today=_NOW)
    fields = _rejected(
        conn,
        lambda: svc.allocate(
            conn, USER, goal.id, revolut.id, 140_001, op_date=TODAY, settings=_FX, today=_NOW
        ),
    )
    assert fields == {"amount": "Only 1,400.00 EUR is free in Revolut"}
    assert (
        svc.allocate(
            conn, USER, goal.id, revolut.id, 140_000, op_date=TODAY, settings=_FX, today=_NOW
        ).amount
        == 140_000
    )


def test_release_stores_negative_and_audit(conn: sqlite3.Connection) -> None:
    acct, goal = _account(conn, "mBank Savings", 800_000), _goal(conn)
    svc.allocate(conn, USER, goal.id, acct.id, 500_000, op_date=EARLIER, settings=_FX, today=_NOW)
    row = svc.release(
        conn, USER, goal.id, acct.id, 200_000, op_date=TODAY, settings=_FX, today=_NOW
    )
    assert row.amount == -200_000
    assert _audit(conn, "goal_allocation", row.id) == ["create"]
    assert goal_allocations.sums_by_goal_account(conn, USER) == {(goal.id, acct.id): 300_000}


def test_release_above_held_rejected_with_message(conn: sqlite3.Connection) -> None:
    acct, goal = _account(conn, "mBank Savings", 800_000), _goal(conn)
    svc.allocate(conn, USER, goal.id, acct.id, 500_000, op_date=EARLIER, settings=_FX, today=_NOW)
    fields = _rejected(
        conn,
        lambda: svc.release(
            conn, USER, goal.id, acct.id, 500_001, op_date=TODAY, settings=_FX, today=_NOW
        ),
    )
    assert fields == {"amount": "Only 5,000.00 PLN is held for Vacation in mBank Savings"}


def test_edit_counts_own_row_back_in(conn: sqlite3.Connection) -> None:
    revolut = _account(conn, "Revolut", 200_000, currency="EUR")
    bike, goal = _goal(conn, "Bike"), _goal(conn)
    svc.allocate(conn, USER, bike.id, revolut.id, 20_000, op_date=EARLIER, settings=_FX, today=_NOW)
    row = svc.allocate(
        conn, USER, goal.id, revolut.id, 40_000, op_date=EARLIER, settings=_FX, today=_NOW
    )
    fields = _rejected(
        conn,
        lambda: svc.edit_allocation(
            conn, USER, goal.id, row.id, amount=200_000, op_date=EARLIER, settings=_FX, today=_NOW
        ),
    )
    assert fields == {"amount": "Only 1,800.00 EUR is free in Revolut"}
    edited = svc.edit_allocation(
        conn, USER, goal.id, row.id, amount=180_000, op_date=TODAY, settings=_FX, today=_NOW
    )
    assert (edited.amount, edited.op_date, edited.account_id) == (180_000, TODAY, revolut.id)
    assert _audit(conn, "goal_allocation", row.id) == ["create", "update"]


def test_edit_release_keeps_kind_and_checks_held(conn: sqlite3.Connection) -> None:
    acct, goal = _account(conn, "mBank Savings", 800_000), _goal(conn)
    svc.allocate(conn, USER, goal.id, acct.id, 500_000, op_date=EARLIER, settings=_FX, today=_NOW)
    rel = svc.release(
        conn, USER, goal.id, acct.id, 100_000, op_date=EARLIER, settings=_FX, today=_NOW
    )
    fields = _rejected(
        conn,
        lambda: svc.edit_allocation(
            conn, USER, goal.id, rel.id, amount=500_001, op_date=TODAY, settings=_FX, today=_NOW
        ),
    )
    assert fields == {"amount": "Only 5,000.00 PLN is held for Vacation in mBank Savings"}
    edited = svc.edit_allocation(
        conn, USER, goal.id, rel.id, amount=500_000, op_date=TODAY, settings=_FX, today=_NOW
    )
    assert edited.amount == -500_000


def test_delete_allocation_soft_deletes_with_audit(conn: sqlite3.Connection) -> None:
    acct, goal = _account(conn, "ING", 100_000), _goal(conn)
    row = svc.allocate(conn, USER, goal.id, acct.id, 1_000, op_date=TODAY, settings=_FX, today=_NOW)
    svc.delete_allocation(conn, USER, goal.id, row.id, settings=_FX, today=_NOW)
    assert goal_allocations.list_for_goal(conn, USER, goal.id) == []
    assert _audit(conn, "goal_allocation", row.id) == ["create", "delete"]


def test_archive_releases_remainder_in_one_row(conn: sqlite3.Connection) -> None:
    acct, goal = _account(conn, "mBank Savings", 500_000), _goal(conn)
    svc.allocate(conn, USER, goal.id, acct.id, 150_000, op_date=EARLIER, settings=_FX, today=_NOW)
    svc.release(conn, USER, goal.id, acct.id, 30_000, op_date=EARLIER, settings=_FX, today=_NOW)
    before = _count(conn, "goal_allocations")
    archived = goals.archive_goal(conn, USER, goal.id, TODAY)
    assert archived.archived_at is not None
    last = goal_allocations.list_for_goal(conn, USER, goal.id)[-1]
    assert _count(conn, "goal_allocations") == before + 1
    assert (last.amount, last.op_date, last.account_id) == (-120_000, TODAY, acct.id)
    assert _audit(conn, "goal_allocation", last.id) == ["create"]
    assert _audit(conn, "goal", goal.id)[-1] == "update"
    assert goal_allocations.sums_by_goal_account(conn, USER) == {(goal.id, acct.id): 0}


def test_archive_without_money_writes_no_row(conn: sqlite3.Connection) -> None:
    goal = _goal(conn)
    goals.archive_goal(conn, USER, goal.id, TODAY)
    assert _count(conn, "goal_allocations") == 0


def test_archive_one_row_per_account(conn: sqlite3.Connection) -> None:
    a, b, goal = _account(conn, "A", 10_000), _account(conn, "B", 10_000), _goal(conn)
    svc.allocate(conn, USER, goal.id, a.id, 1_000, op_date=EARLIER, settings=_FX, today=_NOW)
    svc.allocate(conn, USER, goal.id, b.id, 2_000, op_date=EARLIER, settings=_FX, today=_NOW)
    goals.archive_goal(conn, USER, goal.id, TODAY)
    sums = goal_allocations.sums_by_goal_account(conn, USER)
    assert sums == {(goal.id, a.id): 0, (goal.id, b.id): 0}
    assert _count(conn, "goal_allocations") == 4


def test_archived_goal_rejects_allocate(conn: sqlite3.Connection) -> None:
    acct, goal = _account(conn, "ING", 10_000), _goal(conn)
    goals.archive_goal(conn, USER, goal.id, TODAY)
    fields = _rejected(
        conn,
        lambda: svc.allocate(
            conn, USER, goal.id, acct.id, 1, op_date=TODAY, settings=_FX, today=_NOW
        ),
    )
    assert set(fields) == {"goal"}


def test_first_reached_stamped_on_write_once_and_kept(conn: sqlite3.Connection) -> None:
    acct, goal = _account(conn, "ING", 100_000), _goal(conn, target=1_000)

    def stamp() -> object:
        stored = goals_repo.get_goal(conn, USER, goal.id)
        assert stored is not None
        return stored.first_reached_at

    svc.allocate(conn, USER, goal.id, acct.id, 999, op_date=EARLIER, settings=_FX, today=TODAY)
    assert stamp() is None
    svc.allocate(conn, USER, goal.id, acct.id, 1, op_date=EARLIER, settings=_FX, today=TODAY)
    first = stamp()
    assert first is not None
    svc.release(conn, USER, goal.id, acct.id, 500, op_date=TODAY, settings=_FX, today=TODAY)
    assert stamp() == first
    svc.allocate(conn, USER, goal.id, acct.id, 600, op_date=TODAY, settings=_FX, today=TODAY)
    assert stamp() == first
    assert _audit(conn, "goal", goal.id).count("update") == 1


def test_stamp_reached_if_needed_never_clears(conn: sqlite3.Connection) -> None:
    goal = _goal(conn, target=1_000)
    assert svc.stamp_reached_if_needed(conn, USER, goal, 999).first_reached_at is None
    first = svc.stamp_reached_if_needed(conn, USER, goal, 1_000)
    assert first.first_reached_at is not None
    assert (
        svc.stamp_reached_if_needed(conn, USER, first, 0).first_reached_at == first.first_reached_at
    )


def test_archive_keeps_first_reached(conn: sqlite3.Connection) -> None:
    goal = _goal(conn, target=1_000)
    stamped = svc.stamp_reached_if_needed(conn, USER, goal, 1_000)
    archived = goals.archive_goal(conn, USER, goal.id, TODAY)
    assert archived.first_reached_at == stamped.first_reached_at


@pytest.fixture
def two_users(conn: sqlite3.Connection) -> None:
    conn.execute("INSERT INTO users(id, name) VALUES (?, 'other')", (OTHER,))


@pytest.mark.usefixtures("two_users")
def test_cross_user_account_not_found_writes_nothing(conn: sqlite3.Connection) -> None:
    goal = _goal(conn)
    foreign = _account(conn, "Theirs", 100_000, user_id=OTHER)
    before = (_count(conn, "goal_allocations"), _count(conn, "audit_log"))
    with pytest.raises(NotFoundError):
        svc.allocate(
            conn, USER, goal.id, foreign.id, 1_000, op_date=TODAY, settings=_FX, today=_NOW
        )
    assert (_count(conn, "goal_allocations"), _count(conn, "audit_log")) == before


@pytest.mark.usefixtures("two_users")
def test_cross_user_goal_not_found(conn: sqlite3.Connection) -> None:
    theirs = _goal(conn, "Theirs", user_id=OTHER)
    mine = _account(conn, "Mine", 100_000)
    with pytest.raises(NotFoundError):
        svc.allocate(conn, USER, theirs.id, mine.id, 1_000, op_date=TODAY, settings=_FX, today=_NOW)
    with pytest.raises(NotFoundError):
        goals.archive_goal(conn, USER, theirs.id, TODAY)
    assert _count(conn, "goal_allocations") == 0


def test_preview_allocation_returns_the_result_line_values_and_writes_nothing(
    conn: sqlite3.Connection,
) -> None:
    acct, goal = _account(conn, "mBank Savings", 500_000), _goal(conn)
    svc.allocate(conn, USER, goal.id, acct.id, 100_000, op_date=EARLIER, settings=_FX, today=_NOW)
    before = (_count(conn, "goal_allocations"), _count(conn, "audit_log"))
    preview = svc.preview_allocation(
        conn, USER, goal.id, acct.id, 200_000, settings=_FX, today=_NOW
    )
    assert (
        preview.goal_name,
        preview.target,
        preview.account_name,
        preview.amount_goal_ccy,
        preview.progress_after,
        preview.reached_after,
        preview.free_after,
    ) == ("Vacation", 800_000, "mBank Savings", 200_000, 300_000, False, 200_000)
    assert (_count(conn, "goal_allocations"), _count(conn, "audit_log")) == before


def test_preview_allocation_flags_a_reaching_amount(conn: sqlite3.Connection) -> None:
    acct, goal = _account(conn, "mBank Savings", 900_000), _goal(conn)
    preview = svc.preview_allocation(
        conn, USER, goal.id, acct.id, 800_000, settings=_FX, today=_NOW
    )
    assert (preview.progress_after, preview.reached_after, preview.free_after) == (
        800_000,
        True,
        100_000,
    )


def test_owned_allocation_finds_the_row_and_hides_other_users(conn: sqlite3.Connection) -> None:
    acct, goal = _account(conn, "mBank Savings", 500_000), _goal(conn)
    row = svc.allocate(conn, USER, goal.id, acct.id, 100, op_date=EARLIER, settings=_FX, today=_NOW)
    assert svc.owned_allocation(conn, USER, row.id).amount == 100
    with pytest.raises(NotFoundError):
        svc.owned_allocation(conn, OTHER, row.id)


def test_edit_limit_counts_the_row_back_for_allocate_and_release(conn: sqlite3.Connection) -> None:
    acct, goal = _account(conn, "mBank Savings", 500_000), _goal(conn)
    given = svc.allocate(
        conn, USER, goal.id, acct.id, 300_000, op_date=EARLIER, settings=_FX, today=_NOW
    )
    assert svc.edit_limit(conn, USER, given) == 500_000
    freed = svc.release(
        conn, USER, goal.id, acct.id, 100_000, op_date=TODAY, settings=_FX, today=_NOW
    )
    assert svc.edit_limit(conn, USER, freed) == 300_000


def test_restore_allocation_brings_the_row_back_and_audits_undelete(
    conn: sqlite3.Connection,
) -> None:
    acct, goal = _account(conn, "mBank Savings", 500_000), _goal(conn)
    row = svc.allocate(
        conn, USER, goal.id, acct.id, 300_000, op_date=EARLIER, settings=_FX, today=_NOW
    )
    svc.delete_allocation(conn, USER, goal.id, row.id, settings=_FX, today=_NOW)
    restored = svc.restore_allocation(conn, USER, row.id, settings=_FX, today=_NOW)
    assert (restored.id, restored.amount, restored.deleted_at) == (row.id, 300_000, None)
    assert _audit(conn, "goal_allocation", row.id) == ["create", "delete", "undelete"]


def test_restore_allocation_rejects_when_free_balance_no_longer_covers_it(
    conn: sqlite3.Connection,
) -> None:
    acct, goal = _account(conn, "mBank Savings", 500_000), _goal(conn)
    first = svc.allocate(
        conn, USER, goal.id, acct.id, 400_000, op_date=EARLIER, settings=_FX, today=_NOW
    )
    svc.delete_allocation(conn, USER, goal.id, first.id, settings=_FX, today=_NOW)
    svc.allocate(conn, USER, goal.id, acct.id, 400_000, op_date=TODAY, settings=_FX, today=_NOW)
    fields = _rejected(
        conn, lambda: svc.restore_allocation(conn, USER, first.id, settings=_FX, today=_NOW)
    )
    assert fields == {"amount": "Only 1,000.00 PLN is free in mBank Savings"}
    assert _audit(conn, "goal_allocation", first.id) == ["create", "delete"]


def test_restore_allocation_of_a_live_row_is_not_found(conn: sqlite3.Connection) -> None:
    acct, goal = _account(conn, "mBank Savings", 500_000), _goal(conn)
    row = svc.allocate(conn, USER, goal.id, acct.id, 100, op_date=EARLIER, settings=_FX, today=_NOW)
    with pytest.raises(NotFoundError):
        svc.restore_allocation(conn, USER, row.id, settings=_FX, today=_NOW)
