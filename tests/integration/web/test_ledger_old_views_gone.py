"""T-LU22: the Ledger planned and recurring views are gone from ``src/`` (decisions D5, D9)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.integration

_SRC = Path(__file__).resolve().parents[3] / "src" / "budget_planner"
_OLD_VIEW = re.compile(r"view=(planned|recurring)\b")
_SUFFIXES = {".py", ".html", ".js", ".css", ".toml"}


def test_no_view_planned_or_recurring_string_left_in_src() -> None:
    hits = [
        f"{path.relative_to(_SRC)}:{n}"
        for path in sorted(_SRC.rglob("*"))
        if path.is_file() and path.suffix in _SUFFIXES
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if _OLD_VIEW.search(line)
    ]
    assert hits == []
