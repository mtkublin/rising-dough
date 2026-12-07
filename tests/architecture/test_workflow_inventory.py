"""G34: the workflow README inventory matches the workflows and composite actions on disk.

Every ``.github/workflows/*.yml`` must be named (backticked) in column 2 of a row under
``## Inventory``; every ``.github/actions/<name>/`` in column 1 of a row under
``## Composite actions``. A listed name with no file fails too (T-CS30, ADR-0117).
"""

from __future__ import annotations

import re
from pathlib import Path

from tests.architecture._ratchet import REPO_ROOT

README = REPO_ROOT / ".github" / "workflows" / "README.md"
WORKFLOWS_SECTION = "Inventory"
ACTIONS_SECTION = "Composite actions"
_TICKED = re.compile(r"`([^`]+)`")


def _rows(text: str, section: str) -> list[list[str]]:
    """Cells of every table row under ``## <section>``, header and separator rows excluded."""
    rows: list[list[str]] = []
    inside = False
    for line in text.splitlines():
        if line.startswith("## "):
            inside = line[3:].strip() == section
            continue
        if not inside or not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if set("".join(cells)) <= set("-: "):
            continue
        rows.append(cells)
    return rows[1:]  # first row is the header


def listed_workflows(text: str) -> set[str]:
    names: set[str] = set()
    for cells in _rows(text, WORKFLOWS_SECTION):
        names.update(n for n in _TICKED.findall(cells[1]) if n.endswith(".yml"))
    return names


def listed_actions(text: str) -> set[str]:
    names: set[str] = set()
    for cells in _rows(text, ACTIONS_SECTION):
        names.update(_TICKED.findall(cells[0]))
    return names


def disk_workflows(root: Path) -> set[str]:
    return {p.name for p in (root / "workflows").glob("*.yml")}


def disk_actions(root: Path) -> set[str]:
    actions = root / "actions"
    return {p.name for p in actions.iterdir() if p.is_dir()} if actions.is_dir() else set()


def problems(root: Path, text: str) -> list[str]:
    found: list[str] = []
    for label, disk, listed in (
        ("workflow", disk_workflows(root), listed_workflows(text)),
        ("composite action", disk_actions(root), listed_actions(text)),
    ):
        found += [f"{label} not in README inventory: {n}" for n in sorted(disk - listed)]
        found += [f"README lists a {label} that does not exist: {n}" for n in sorted(listed - disk)]
    return found


_FIXTURE_README = """\
# Workflows

## Inventory

| Capability | Workflow | Entry point | Used by | Verdict |
|---|---|---|---|---|
| Build | `build.yml` | call | release | keep |
| Gone | `old.yml` and `build.yml` | dispatch | none | remove |

## Composite actions

| Action | Purpose | Used by |
|---|---|---|
| `ssh` | ssh | `build.yml` |
| `ghost` | none | none |

## Verdicts

| ignored | `stray.yml` |
"""


def _tree(tmp_path: Path, workflows: list[str], actions: list[str]) -> Path:
    root = tmp_path / "gh"
    (root / "workflows").mkdir(parents=True)
    for name in workflows:
        (root / "workflows" / name).write_text("name: x\n")
    for name in actions:
        (root / "actions" / name).mkdir(parents=True)
    return root


def test_parser_reads_only_the_named_sections() -> None:
    assert listed_workflows(_FIXTURE_README) == {"build.yml", "old.yml"}
    assert listed_actions(_FIXTURE_README) == {"ssh", "ghost"}


def test_unlisted_and_missing_names_are_reported_exactly(tmp_path: Path) -> None:
    root = _tree(tmp_path, ["build.yml", "new.yml"], ["ssh", "extra"])
    assert problems(root, _FIXTURE_README) == [
        "workflow not in README inventory: new.yml",
        "README lists a workflow that does not exist: old.yml",
        "composite action not in README inventory: extra",
        "README lists a composite action that does not exist: ghost",
    ]


def test_matching_inventory_has_no_problems(tmp_path: Path) -> None:
    root = _tree(tmp_path, ["build.yml", "old.yml"], ["ssh", "ghost"])
    assert problems(root, _FIXTURE_README) == []


def test_workflow_readme_inventory_matches_disk() -> None:
    found = problems(README.parent.parent, README.read_text())
    assert found == [], "\n".join(found)
