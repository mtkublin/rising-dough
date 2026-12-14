"""Seed the sample goals into a migrated DB (T-GS05c, #278).

One definition of the handoff's goals (``docs/design/goals-starter/``) used by
the visual seed (``tests/visual/handoff_seed.py``) and by this CLI for ``data/demo.sqlite``.
Every figure is written through the goal services; no total is typed here.

    uv run python scripts/demo/seed_demo_goals.py --db data/demo.sqlite

Refuses a file named ``budget.sqlite`` (the local dev DB, which may hold real data).
Idempotent: goals already present by name are left alone.
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Final

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.db.migrate import apply_migrations
from budget_planner.domain.goals import GoalKind
from budget_planner.repositories import accounts as accounts_repo, goals as goals_repo
from budget_planner.services import goal_allocations, goals as goals_service

PROD_BASENAME: Final = "budget.sqlite"
CURRENCY: Final = "PLN"


@dataclass(frozen=True, slots=True)
class GoalSpec:
    name: str
    kind: GoalKind
    target_minor: int
    deadline_in_days: int | None  # days after the seeding day, so it never lies in the past
    note: str | None
    allocations: tuple[tuple[str, int], ...] = ()  # (account name, minor units)
    archive: bool = False


GOALS: Final[tuple[GoalSpec, ...]] = (
    GoalSpec(
        "Emergency fund",
        GoalKind.ENVELOPE,
        2_000_000,
        None,
        "Six months of fixed costs",
        (("Savings", 1_000_000), ("Investments A", 450_000)),
    ),
    GoalSpec(
        "Vacation",
        GoalKind.ENVELOPE,
        800_000,
        200,
        None,
        (("Investments A", 930_000),),
    ),
    GoalSpec("100k net worth", GoalKind.NET_WORTH, 10_000_000, 170, None),
    GoalSpec(
        "New laptop",
        GoalKind.ENVELOPE,
        600_000,
        80,
        None,
        (("Investments C", 120_000),),
    ),
    GoalSpec(
        "Wedding gift",
        GoalKind.ENVELOPE,
        150_000,
        None,
        None,
        (("Savings", 150_000),),
        archive=True,
    ),
    GoalSpec(
        "Road bike",
        GoalKind.ENVELOPE,
        400_000,
        None,
        None,
        (("Investments D", 160_000),),
        archive=True,
    ),
)


def seed_goals(
    conn: sqlite3.Connection,
    user_id: int,
    accounts: Mapping[str, int],
    settings: Settings,
    today: date,
) -> int:
    """Create the missing sample goals with their allocations; return how many were added."""
    present = {g.name for g in goals_repo.list_goals(conn, user_id, include_archived=True)}
    added = 0
    for spec in GOALS:
        if spec.name in present:
            continue
        goal = goals_service.create_goal(
            conn,
            user_id,
            kind=spec.kind,
            name=spec.name,
            target_amount=spec.target_minor,
            currency=CURRENCY,
            deadline=None
            if spec.deadline_in_days is None
            else today + timedelta(days=spec.deadline_in_days),
            color=None,
            note=spec.note,
            today=today,
        )
        for account, amount in spec.allocations:
            goal_allocations.allocate(
                conn,
                user_id,
                goal.id,
                accounts[account],
                amount,
                op_date=today,
                settings=settings,
                today=today,
            )
        if spec.archive:
            goals_service.archive_goal(conn, user_id, goal.id, today)
        added += 1
    return added


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed the sample goals into a demo DB")
    parser.add_argument("--db", required=True, type=Path)
    args = parser.parse_args(argv)
    db: Path = args.db
    if db.name == PROD_BASENAME:
        print(f"refusing to touch {PROD_BASENAME} (production)", file=sys.stderr)
        return 2
    if not db.exists():
        print(f"{db} does not exist", file=sys.stderr)
        return 2
    settings = Settings(_env_file=None, database_url=f"sqlite:///{db.resolve().as_posix()}")
    conn = get_connection(settings)
    try:
        apply_migrations(conn)
        user_id = conn.execute("SELECT min(id) FROM users").fetchone()[0]
        accounts = {a.name: a.id for a in accounts_repo.list_all(conn, user_id)}
        added = seed_goals(conn, user_id, accounts, settings, clock.today_local(settings))
    finally:
        conn.close()
    print(f"added {added} goals")
    return 0


if __name__ == "__main__":
    sys.exit(main())
