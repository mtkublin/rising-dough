"""PR check: page templates carry their guide impact (T-UG32)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location(
    "check_guide_impact", ROOT / "scripts/ci/check_guide_impact.py"
)
assert _spec is not None and _spec.loader is not None
mod = importlib.util.module_from_spec(_spec)
sys.modules["check_guide_impact"] = mod
_spec.loader.exec_module(mod)

PAGE = "src/budget_planner/web/templates/pages/goals/list.html"
OTHER = "src/budget_planner/web/templates/partials/nav.html"


def test_catalogue_change_passes() -> None:
    for cat in mod.CATALOGUE:
        ok, _ = mod.verdict([PAGE, cat], ["", ""])
        assert ok


def test_trailer_passes_with_each_dash() -> None:
    for dash in ("—", "-"):
        body = f"text\n\nGuide-Impact: none {dash} copy fix, no step moves"
        assert mod.verdict([PAGE], [body, ""]) == (
            True,
            "1 page template(s) changed, Guide-Impact: none given",
        )
    assert mod.verdict([PAGE], ["", "fix\n\nGuide-Impact: none - typo"])[0]


def test_neither_fails_naming_templates() -> None:
    ok, msg = mod.verdict([PAGE, "src/budget_planner/web/templates/pages/a.html"], ["", ""])
    assert not ok
    assert PAGE in msg
    assert "pages/a.html" in msg


def test_trailer_without_reason_fails() -> None:
    assert not mod.verdict([PAGE], ["Guide-Impact: none - ", ""])[0]
    assert not mod.verdict([PAGE], ["Guide-Impact: none", ""])[0]


def test_diff_without_page_templates_passes() -> None:
    assert mod.verdict([OTHER, "src/budget_planner/web/guide_copy_x.py"], ["", ""]) == (
        True,
        "no page template changed",
    )
