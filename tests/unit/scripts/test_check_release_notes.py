"""PR check: new or changed tours are named in the next release's notes (G44)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

from budget_planner.domain import release_notes as rn

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location(
    "check_release_notes", ROOT / "scripts/ci/check_release_notes.py"
)
assert _spec is not None and _spec.loader is not None
mod = importlib.util.module_from_spec(_spec)
sys.modules["check_release_notes"] = mod
_spec.loader.exec_module(mod)

LINE = "page|/goals|goals_tour|0|1:a:0,2:b:0"
NOTES = """
[[release]]
version = "3.10.1"
[[release.entry]]
title = "Old"
body = "Old body"
tours = ["/old"]

[[release]]
version = "3.11.0"
[[release.entry]]
title = "New"
body = "New body"
tours = ["/goals"]
"""
LATEST = (3, 10, 1)


def _verdict(base: dict[str, str], head: dict[str, str]) -> tuple[bool, str]:
    result: tuple[bool, str] = mod.verdict(base, head, rn.parse(NOTES), LATEST)
    return result


def test_added_tour_named_passes() -> None:
    ok, _ = _verdict({}, {"/goals": LINE})
    assert ok


def test_added_tour_missing_fails_naming_id_and_file() -> None:
    ok, msg = _verdict({}, {"/goals": LINE, "/budget": "page|/budget|x|0|"})
    assert not ok
    assert "  /budget" in msg
    assert "  /goals" not in msg
    assert "src/budget_planner/release_notes.toml" in msg


def test_changed_tour_named_only_in_released_version_fails() -> None:
    ok, msg = _verdict({"/old": "a"}, {"/old": "b"})
    assert not ok
    assert "  /old" in msg


def test_no_catalogue_change_passes() -> None:
    assert not mod.touches_catalogue(["README.md", "src/budget_planner/web/guide_copy_x.py"])
    assert mod.touches_catalogue(["src/budget_planner/web/guide_copy_overlay.py"])
    ok, _ = _verdict({"/goals": LINE}, {"/goals": LINE})
    assert ok


def test_wording_only_change_passes() -> None:
    """Wording is not in the per-tour line, so the lines are equal and nothing is changed."""
    assert mod.changed_tours({"/goals": LINE}, {"/goals": LINE}) == []


def test_removed_tour_is_ignored() -> None:
    ok, _ = _verdict({"/gone": "x", "/goals": LINE}, {"/goals": LINE})
    assert ok


def test_latest_tag_is_semver_max() -> None:
    assert mod.latest_tag(["v3.9.0", "v3.10.1", "v3.8.1", "junk"], rn.parse_app_version) == LATEST
    assert mod.latest_tag([], rn.parse_app_version) is None
