"""Milestone pre-work sweep (T-MT64). Pure functions, no gh."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location(
    "prework_sweep", ROOT / "scripts/issues/prework_sweep.py"
)
assert _spec is not None and _spec.loader is not None
ps = importlib.util.module_from_spec(_spec)
sys.modules["prework_sweep"] = ps
_spec.loader.exec_module(ps)

EXISTING = frozenset({"src/budget_planner/domain/money.py", "docs/design/README.md"})


def _exists(path: str) -> bool:
    return path in EXISTING


OWNER = ps.Issue(
    10,
    "### Why\n\nx\n\n### Owned files\n\n- `src/budget_planner/domain/goals.py`\n"
    "- `docs/design/goals-starter/static/**`\n\n### Docs impact\n\nnone\n",
    (),
)


def _lines(issues: list[object], not_planned: frozenset[int] = frozenset()) -> list[str]:
    return [f.line() for f in ps.sweep(issues, _exists, not_planned)]


def test_path_owned_by_another_task_is_a_planned_new_file() -> None:
    user = ps.Issue(11, "Uses `domain/goals.py` and `static/css/shelf.css`.", ())
    assert _lines([OWNER, user]) == []


def test_existing_path_under_a_search_prefix_is_not_reported() -> None:
    user = ps.Issue(11, "Format via `domain/money.py`; see `design/README.md`.", ())
    assert _lines([user]) == []


def test_missing_unowned_file_is_reported() -> None:
    user = ps.Issue(12, "Port from `data/scripts/build_demo_db.py`.", ())
    assert _lines([user]) == ["#12 missing-path: data/scripts/build_demo_db.py"]


def test_branch_names_and_attribute_refs_are_not_files() -> None:
    user = ps.Issue(12, "Branch `feat/goals`, call `services/fx.converter_for`.", ())
    assert _lines([user]) == []


def test_doubled_segment_is_reported_even_when_owned() -> None:
    user = ps.Issue(13, "Handoff `docs/design/goals-starter/pages/pages/goals/list.html`.", ())
    assert _lines([user]) == [
        "#13 doubled-segment: docs/design/goals-starter/pages/pages/goals/list.html"
    ]


def test_operator_phrases_and_stop_labels() -> None:
    user = ps.Issue(
        14,
        "- [ ] Copy wording agreed in the PR\n- [ ] refs exported by the operator\n",
        ("needs-design", "area:goals"),
    )
    assert _lines([user]) == [
        "#14 label: needs-design",
        "#14 operator-step: agreed in the PR",
        "#14 operator-step: exported by the operator",
    ]


def test_blocker_closed_as_not_planned_is_stale() -> None:
    user = ps.Issue(15, "- Blocked by #286 (T-GS09b)\n- Blocked by #164\n", ())
    assert _lines([user], frozenset({286})) == ["#15 stale-blocker: #286 closed as not planned"]
