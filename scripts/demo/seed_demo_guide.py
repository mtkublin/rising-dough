"""Give the demo user a finished guide (#331, same pattern as ``seed_demo_goals.py``).

Screenshots of ``data/demo.sqlite`` then show no guide card or welcome pop-up:
``guide_state`` is ``finished`` at version 1 with the welcome seen.

    uv run python scripts/demo/seed_demo_guide.py --db data/demo.sqlite

Refuses a file named ``budget.sqlite`` (the local dev DB, which may hold real data).
Idempotent: a user whose guide is already finished is left alone.
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path
from typing import Final

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.db.migrate import apply_migrations

PROD_BASENAME: Final = "budget.sqlite"
GUIDE_VERSION: Final = 1


def seed_guide(conn: sqlite3.Connection, user_id: int, stamp: str) -> bool:
    """Set the user's guide to finished at version 1; ``False`` when it already was."""
    row = conn.execute(
        "SELECT status, version FROM guide_state WHERE user_id = ?", (user_id,)
    ).fetchone()
    if row is not None and (row["status"], row["version"]) == ("finished", GUIDE_VERSION):
        return False
    conn.execute(
        "INSERT INTO guide_state"
        " (user_id, status, version, welcome_seen_at, started_at, finished_at, updated_at)"
        " VALUES (?, 'finished', ?, ?, ?, ?, ?)"
        " ON CONFLICT (user_id) DO UPDATE SET status = 'finished', version = excluded.version,"
        " welcome_seen_at = coalesce(guide_state.welcome_seen_at, excluded.welcome_seen_at),"
        " started_at = coalesce(guide_state.started_at, excluded.started_at),"
        " finished_at = excluded.finished_at, updated_at = excluded.updated_at",
        (user_id, GUIDE_VERSION, stamp, stamp, stamp, stamp),
    )
    conn.commit()
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Finish the guide for the demo user")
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
        changed = seed_guide(conn, user_id, clock.utc_now_iso())
    finally:
        conn.close()
    print("guide finished" if changed else "guide already finished")
    return 0


if __name__ == "__main__":
    sys.exit(main())
