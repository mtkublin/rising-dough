"""Mark the newest release notes as seen for the demo user (#712, pattern ``seed_demo_guide.py``).

Screenshots of ``data/demo.sqlite`` then show no "What's new" banner:
``whats_new_state.seen_version`` is the newest ``[[release]] version`` in
``src/budget_planner/release_notes.toml``.

    uv run python scripts/demo/seed_demo_whats_new.py --db data/demo.sqlite

Refuses a file named ``budget.sqlite`` (the local dev DB, which may hold real data).
Idempotent: a user already at the newest version is left alone.
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
import tomllib
from pathlib import Path
from typing import Final

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.db.migrate import apply_migrations

PROD_BASENAME: Final = "budget.sqlite"
NOTES_FILE: Final = (
    Path(__file__).resolve().parents[2] / "src" / "budget_planner" / "release_notes.toml"
)


def newest_version(notes: Path) -> str:
    """The newest ``[[release]] version`` (by numeric X.Y.Z order) in the notes file."""
    data = tomllib.loads(notes.read_text(encoding="utf-8"))
    versions = [str(r["version"]) for r in data.get("release", [])]
    if not versions:
        raise ValueError(f"no [[release]] entries in {notes}")
    return max(versions, key=lambda v: tuple(int(p) for p in v.split(".")))


def seed_whats_new(conn: sqlite3.Connection, user_id: int, version: str, stamp: str) -> bool:
    """Set the user's seen version; ``False`` when it already was ``version``."""
    row = conn.execute(
        "SELECT seen_version FROM whats_new_state WHERE user_id = ?", (user_id,)
    ).fetchone()
    if row is not None and row["seen_version"] == version:
        return False
    conn.execute(
        "INSERT INTO whats_new_state (user_id, seen_version, seen_at, created_at, updated_at)"
        " VALUES (?, ?, ?, ?, ?)"
        " ON CONFLICT (user_id) DO UPDATE SET seen_version = excluded.seen_version,"
        " seen_at = excluded.seen_at, updated_at = excluded.updated_at",
        (user_id, version, stamp, stamp, stamp),
    )
    conn.commit()
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Mark the newest notes seen for the demo user")
    parser.add_argument("--db", required=True, type=Path)
    parser.add_argument("--notes", type=Path, default=NOTES_FILE, help="release notes TOML")
    args = parser.parse_args(argv)
    db: Path = args.db
    if db.name == PROD_BASENAME:
        print(f"refusing to touch {PROD_BASENAME} (production)", file=sys.stderr)
        return 2
    if not db.exists():
        print(f"{db} does not exist", file=sys.stderr)
        return 2
    notes: Path = args.notes
    if not notes.exists():
        print(f"{notes} is missing (it lands with #711)", file=sys.stderr)
        return 2
    version = newest_version(notes)
    settings = Settings(_env_file=None, database_url=f"sqlite:///{db.resolve().as_posix()}")
    conn = get_connection(settings)
    try:
        apply_migrations(conn)
        user_id = conn.execute("SELECT min(id) FROM users").fetchone()[0]
        changed = seed_whats_new(conn, user_id, version, clock.utc_now_iso())
    finally:
        conn.close()
    print(f"whats new seen {version}" if changed else f"whats new already at {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
