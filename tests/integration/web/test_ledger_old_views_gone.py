"""T-LU22: the Ledger planned and recurring views are gone from ``src/`` (decisions D5, D9)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.ui_map import _html, errors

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


_RECURRING_LITERAL = re.compile(r"/recurring(?![-\w])")


def test_no_recurring_path_literal_outside_the_constant() -> None:
    """#434: RECURRING_PATH owns the prefix; templates read recurring_path, JS a data attribute."""
    hits = [
        f"{path.relative_to(_SRC)}:{n}"
        for path in sorted((_SRC / "web").rglob("*"))
        if path.is_file()
        and path.suffix in {".py", ".html", ".js"}
        and path.relative_to(_SRC).as_posix() != "web/paths.py"
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if _RECURRING_LITERAL.search(line)
    ]
    assert hits == []


@pytest.mark.parametrize("view", ["planned", "recurring"])
def test_retired_views_answer_422_naming_the_view(client: TestClient, view: str) -> None:
    """Retired pages (D5, F3.10): no redirect; the error page names the parameter."""
    r = client.get("/ledger", params={"view": view}, follow_redirects=False)
    assert r.status_code == 422
    assert "save that" in _html.text_of(r.text, errors.heading)
    assert "view" in _html.text_of(r.text, errors.main)
