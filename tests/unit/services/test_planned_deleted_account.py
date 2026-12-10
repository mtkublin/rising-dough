"""T-Q280 / ADR-0136: planned rows on soft-deleted accounts leave every derived number.

The ledger planned LIST still shows them (unchanged); undo of the account delete
restores every sum; the second user's rows never move the owner's figures.
"""

from __future__ import annotations

import datetime as dt
import sqlite3
from dataclasses import dataclass

import pytest

from budget_planner.config import Settings
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.enums import Cadence
from budget_planner.domain.money import format_figure
from budget_planner.domain.periods import UpcomingRange
from budget_planner.domain.planned import NewPlannedTransaction
from budget_planner.domain.recurring import NewRecurringRule
from budget_planner.repositories import (
    accounts as accounts_repo,
    planned as planned_repo,
    recurring as recurring_repo,
)
from budget_planner.services import (
    account_planned as account_planned_svc,
    budget as budget_svc,
    forecast_events,
    recurring as recurring_svc,
    upcoming_ledger,
)
from budget_planner.services.recurring_formula import DATES_ONLY, FormulaFx, formula_fx_for
from budget_planner.web import ledger_data
from budget_planner.web.ledger_types import LedgerFilters
from tests.unit.services.conftest import OTHER_ID, OWNER_ID, WORLD_TODAY, World

LIVE_PLANNED = 2_000
DEAD_PLANNED = 5_000
OTHER_PLANNED = 9_999
PLANNED_DAY = dt.date(2026, 11, 20)
MONTH_START = dt.date(2026, 11, 1)
MONTH_END = dt.date(2026, 12, 1)


@dataclass(frozen=True)
class Scene:
    world: World
    dead_account_id: int


@pytest.fixture
def scene(conn: sqlite3.Connection, world_with_two_users: World) -> Scene:
    w = world_with_two_users
    conn.execute("DELETE FROM planned_transactions")
    conn.execute("DELETE FROM recurring_rule_overrides")
    conn.execute("DELETE FROM recurring_rules")
    dead = accounts_repo.create(
        conn, OWNER_ID, NewAccount(name="dead", currency="PLN", opening_balance=0)
    )
    for user_id, owner, account_id, amount in (
        (OWNER_ID, w.owner, w.owner.account_id, LIVE_PLANNED),
        (OWNER_ID, w.owner, dead.id, DEAD_PLANNED),
        (OTHER_ID, w.other, w.other.account_id, OTHER_PLANNED),
    ):
        planned_repo.create(
            conn,
            user_id,
            NewPlannedTransaction(
                operation_date=PLANNED_DAY,
                category_id=owner.category_id,
                account_id=account_id,
                amount=amount,
            ),
        )
    return Scene(w, dead.id)


def _delete(conn: sqlite3.Connection, scene: Scene) -> None:
    accounts_repo.soft_delete(conn, OWNER_ID, scene.dead_account_id)


def _undo(conn: sqlite3.Connection, scene: Scene) -> None:
    accounts_repo.undelete(conn, OWNER_ID, scene.dead_account_id)


def _committed(conn: sqlite3.Connection, scene: Scene) -> int:
    by_cat = budget_svc.committed_by_category(
        conn, OWNER_ID, start=MONTH_START, end=MONTH_END, today=WORLD_TODAY, base_currency="PLN"
    )
    return by_cat.get(scene.world.owner.category_id, 0)


def _base_of_dead(conn: sqlite3.Connection, scene: Scene) -> int:
    base_of = budget_svc.planned_base_amounts(
        conn, OWNER_ID, today=WORLD_TODAY, base_currency="PLN"
    )
    return base_of(scene.dead_account_id, DEAD_PLANNED)


def _ledger(conn: sqlite3.Connection) -> dict[str, object]:
    return ledger_data.index_context(
        conn,
        OWNER_ID,
        settings=Settings(_env_file=None),
        view="upcoming",
        filters=LedgerFilters(),
        today=WORLD_TODAY,
        params={"all": "1", "type": "planned"},
    )


def _listed(ctx: dict[str, object]) -> list[str]:
    """The signed amounts of every listed Upcoming row, sorted."""
    groups = ctx["day_groups"]
    assert isinstance(groups, tuple)
    return sorted(r.amount_text for g in groups for r in g.rows)


def _fx(conn: sqlite3.Connection) -> FormulaFx:
    return formula_fx_for(conn, OWNER_ID, Settings(_env_file=None), WORLD_TODAY)


def _forecast_total(conn: sqlite3.Connection) -> int:
    events = forecast_events.collect_events(
        conn, OWNER_ID, WORLD_TODAY, dt.date(2026, 11, 30), _fx(conn)
    )
    return sum(ev.amount_minor for evs in events.values() for ev in evs)


def test_committed_by_category_hides_deleted_account_and_undo_restores(
    conn: sqlite3.Connection, scene: Scene
) -> None:
    assert _committed(conn, scene) == LIVE_PLANNED + DEAD_PLANNED
    _delete(conn, scene)
    assert _committed(conn, scene) == LIVE_PLANNED
    _undo(conn, scene)
    assert _committed(conn, scene) == LIVE_PLANNED + DEAD_PLANNED


def test_planned_base_amounts_never_see_a_deleted_accounts_row(
    conn: sqlite3.Connection, scene: Scene
) -> None:
    assert _base_of_dead(conn, scene) == DEAD_PLANNED
    _delete(conn, scene)
    items = recurring_svc.pending_occurrences(
        conn,
        OWNER_ID,
        fx=DATES_ONLY,
        start=MONTH_START,
        end=MONTH_END,
        today=WORLD_TODAY,
        include_overdue=False,
    )
    assert [(i.account_id, i.amount) for i in items] == [
        (scene.world.owner.account_id, LIVE_PLANNED)
    ]


def test_accounts_tab_planned_net_excludes_deleted_account(
    conn: sqlite3.Connection, scene: Scene
) -> None:
    window = account_planned_svc.resolve_window(conn, OWNER_ID, WORLD_TODAY)
    owner_acc = scene.world.owner.account_id
    before = account_planned_svc.planned_net_by_account(conn, OWNER_ID, window, _fx(conn))
    assert before == {owner_acc: -LIVE_PLANNED, scene.dead_account_id: -DEAD_PLANNED}
    _delete(conn, scene)
    assert account_planned_svc.planned_net_by_account(conn, OWNER_ID, window, _fx(conn)) == {
        owner_acc: -LIVE_PLANNED
    }
    hero = account_planned_svc.compute_accounts_planned(
        conn, OWNER_ID, WORLD_TODAY, Settings(_env_file=None)
    )
    assert hero.base_net_minor == -LIVE_PLANNED
    _undo(conn, scene)
    assert account_planned_svc.planned_net_by_account(conn, OWNER_ID, window, _fx(conn)) == before


def test_upcoming_list_keeps_a_deleted_accounts_row_and_undo_changes_nothing(
    conn: sqlite3.Connection, scene: Scene
) -> None:
    both = sorted(
        [
            format_figure(-LIVE_PLANNED, "PLN", plus=True),
            format_figure(-DEAD_PLANNED, "PLN", plus=True),
        ]
    )
    assert _listed(_ledger(conn)) == both
    _delete(conn, scene)
    assert _listed(_ledger(conn)) == both  # the list keeps the row (ADR-0136)
    _undo(conn, scene)
    assert _listed(_ledger(conn)) == both


def test_forecast_planned_events_exclude_deleted_account(
    conn: sqlite3.Connection, scene: Scene
) -> None:
    assert _forecast_total(conn) == -(LIVE_PLANNED + DEAD_PLANNED)
    _delete(conn, scene)
    assert _forecast_total(conn) == -LIVE_PLANNED
    _undo(conn, scene)
    assert _forecast_total(conn) == -(LIVE_PLANNED + DEAD_PLANNED)


def test_second_users_deleted_account_rows_are_absent_and_do_not_leak(
    conn: sqlite3.Connection, scene: Scene
) -> None:
    accounts_repo.soft_delete(conn, OTHER_ID, scene.world.other.account_id)
    _delete(conn, scene)
    assert _committed(conn, scene) == LIVE_PLANNED
    other = recurring_svc.pending_occurrences(
        conn,
        OTHER_ID,
        fx=DATES_ONLY,
        start=MONTH_START,
        end=MONTH_END,
        today=WORLD_TODAY,
        include_overdue=False,
    )
    assert other == ()
    assert _listed(_ledger(conn)) == sorted(
        [
            format_figure(-LIVE_PLANNED, "PLN", plus=True),
            format_figure(-DEAD_PLANNED, "PLN", plus=True),
        ]
    )


RULE_AMOUNT = 300
UPCOMING_NOV = UpcomingRange(kind="period", start=MONTH_START, end=MONTH_END)


def _upcoming(conn: sqlite3.Connection) -> upcoming_ledger.UpcomingView:
    return upcoming_ledger.build_upcoming(
        conn,
        OWNER_ID,
        fx=_fx(conn),
        range=UPCOMING_NOV,
        filters=upcoming_ledger.UpcomingFilters(),
        today=WORLD_TODAY,
    )


def test_upcoming_hero_excludes_deleted_account_planned_and_rule_but_list_keeps_rows(
    conn: sqlite3.Connection, scene: Scene
) -> None:
    """ADR-0136: hero totals and counts drop a soft-deleted account; the list keeps its rows."""
    recurring_repo.create_rule(
        conn,
        OWNER_ID,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=PLANNED_DAY,
            category_id=scene.world.owner.category_id,
            account_id=scene.dead_account_id,
            default_amount=RULE_AMOUNT,
        ),
    )
    hero = _upcoming(conn).hero
    assert (hero.out_base, hero.in_base, hero.net_base, hero.still_to_come_base) == (
        LIVE_PLANNED + DEAD_PLANNED + RULE_AMOUNT,
        0,
        -(LIVE_PLANNED + DEAD_PLANNED + RULE_AMOUNT),
        -(LIVE_PLANNED + DEAD_PLANNED + RULE_AMOUNT),
    )
    assert hero.counts.to_come == 3
    _delete(conn, scene)
    view = _upcoming(conn)
    hero = view.hero
    assert (hero.out_base, hero.in_base, hero.net_base, hero.still_to_come_base) == (
        LIVE_PLANNED,
        0,
        -LIVE_PLANNED,
        -LIVE_PLANNED,
    )
    assert hero.counts.to_come == 1
    listed = sorted(r.occurrence.amount for d in view.days for r in d.rows)
    assert listed == sorted([LIVE_PLANNED, DEAD_PLANNED, RULE_AMOUNT])
    _undo(conn, scene)
    assert _upcoming(conn).hero.counts.to_come == 3
