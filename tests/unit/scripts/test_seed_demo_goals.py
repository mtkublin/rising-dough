"""seed_demo_goals: refuses production, idempotent (T-GS05c)."""

from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path

import pytest
from scripts.demo import seed_demo_goals as seeder

DEMO = Path(__file__).resolve().parents[3] / "data" / "demo.sqlite"


def _count(db: Path, where: str = "1=1") -> int:
    conn = sqlite3.connect(db)
    try:
        return int(conn.execute(f"SELECT count(*) FROM goals WHERE {where}").fetchone()[0])  # noqa: S608  # fixed test literals
    finally:
        conn.close()


def test_refuses_budget_sqlite(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    target = tmp_path / seeder.PROD_BASENAME
    shutil.copy(DEMO, target)
    before = target.read_bytes()
    assert seeder.main(["--db", str(target)]) == 2
    assert target.read_bytes() == before
    assert "refusing" in capsys.readouterr().err


def test_second_run_adds_nothing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    target = tmp_path / "copy.sqlite"
    shutil.copy(DEMO, target)
    # the tracked demo DB already carries the goals: start from a copy without them
    conn = sqlite3.connect(target)
    conn.execute("DELETE FROM goal_allocations")
    conn.execute("DELETE FROM goals")
    conn.commit()
    conn.close()
    assert seeder.main(["--db", str(target)]) == 0
    assert capsys.readouterr().out.strip() == "added 6 goals"
    assert _count(target) == 6
    assert _count(target, "archived_at IS NULL") == 4
    assert seeder.main(["--db", str(target)]) == 0
    assert capsys.readouterr().out.strip() == "added 0 goals"
    assert _count(target) == 6
