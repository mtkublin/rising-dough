# Guard docstrings and teaching messages are prose; long lines are intentional.
# ruff: noqa: E501
"""S1: the canonical-modules registry (``canonical_modules.toml``) is well-formed and honest.

* statuses: ``exists`` (resolves, zero banned copies left), ``exists-migrating`` (resolves, copies remain, needs a
  ``migration_task``), ``target`` (not extracted; needs ``interim`` and ``migration_task``). A row may be ``exists``
  only when no banned-copy violation (G6 ``banned-name``) is attributable to its concept (T-Q16: an agent flipped
  ``target`` to ``exists`` after creating the module and leaving four copies);
* every non-``target`` row imports and resolves its symbol; every row has a finding and an epic;
* ``CLAUDE.md`` keeps a "Reuse the owner of a concept" section naming the registry path and the register rule (the toml is the single list; no row-by-row table to cross-check).
"""

from __future__ import annotations

import ast
import importlib
import re
import tomllib
from pathlib import Path
from typing import Any

from tests.architecture._ratchet import REPO_ROOT, SRC_ROOT, Violation

REGISTRY = Path(__file__).resolve().parent / "canonical_modules.toml"
STATUSES = {"exists", "exists-migrating", "target"}
TASK_ID = re.compile(r"T-Q\d{3}")
REQUIRED = ("concept", "module", "symbol", "status", "finding", "epic", "search", "banned")


def load_registry(path: Path = REGISTRY) -> list[dict[str, Any]]:
    return list(tomllib.loads(path.read_text(encoding="utf-8"))["row"])


def row_problems(row: dict[str, Any]) -> list[str]:
    """Structural problems of one registry row."""
    name = row.get("concept", "?")
    status = row.get("status")
    problems = [f"{name}: missing {key}" for key in REQUIRED if key not in row]
    if status not in STATUSES:
        problems.append(f"{name}: status must be one of {sorted(STATUSES)}")
    if status in {"exists-migrating", "target"} and not TASK_ID.fullmatch(
        str(row.get("migration_task", ""))
    ):
        problems.append(f"{name}: status {status} needs migration_task = T-Q2xx")
    if status == "target" and not str(row.get("interim", "")).strip():
        problems.append(
            f'{name}: target row needs `interim` (the one public copy to call, or "none - extract via T-Q2xx")'
        )
    return problems


def copy_counts(
    registry: list[dict[str, Any]], violations: list[Violation]
) -> dict[str, list[str]]:
    """Banned-copy (G6 ``banned-name``) sites per registry concept, as ``path:line  def name``."""
    sites: dict[str, list[str]] = {str(r["concept"]): [] for r in registry}
    for v in violations:
        if v.rule != "banned-name":
            continue
        for concept, found in sites.items():
            if f"({concept})" in v.detail:
                found.append(f"{v.path}:{v.line}  {v.detail.split(' (')[0]}")
    return sites


def status_problems(registry: list[dict[str, Any]], counts: dict[str, list[str]]) -> list[str]:
    out: list[str] = []
    for row in registry:
        found = counts.get(str(row["concept"]), [])
        if row.get("status") == "exists" and found:
            listing = "\n".join(f"      {site}" for site in found)
            out.append(
                f"{row['concept']}: marked `exists` but {len(found)} banned cop(ies) remain:\n{listing}\n"
                '    Migrate every copy in the same change, or set status = "exists-migrating" with a migration_task.'
            )
        if row.get("status") == "exists-migrating" and not found:
            out.append(f'{row["concept"]}: no copies remain; set status = "exists".')
    return out


def _defines(path: Path, symbol: str) -> bool:
    """Whether ``path`` defines ``symbol`` at module level (parsed, never executed)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            if node.name == symbol:
                return True
        elif isinstance(node, ast.Assign):
            if any(isinstance(t, ast.Name) and t.id == symbol for t in node.targets):
                return True
        elif (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == symbol
        ):
            return True
    return False


def module_file(row: dict[str, Any]) -> Path:
    """The file of a row: ``scripts/...`` lives at the repo root, the rest under ``src/budget_planner``."""
    module = str(row["module"])
    return REPO_ROOT / module if module.startswith("scripts/") else SRC_ROOT / module


def resolve(row: dict[str, Any]) -> bool:
    if str(row["module"]).startswith("scripts/"):
        path = module_file(row)
        return path.is_file() and _defines(path, str(row["symbol"]))
    module = "budget_planner." + str(row["module"]).removesuffix(".py").replace("/", ".")
    return hasattr(importlib.import_module(module), str(row["symbol"]))


def test_registry_rows_are_well_formed() -> None:
    problems = [p for row in load_registry() for p in row_problems(row)]
    assert not problems, "\n".join(problems)


def test_resolvable_rows_resolve() -> None:
    unresolved = [
        r["concept"] for r in load_registry() if r["status"] != "target" and not resolve(r)
    ]
    assert not unresolved, (
        f"canonical_modules.toml rows not marked `target` do not resolve: {unresolved}. "
        "Fix the row or flip it back to `target` (ADR-0130 section 3)."
    )
    for row in load_registry():
        if row["status"] != "target":
            assert module_file(row).is_file(), row["concept"]


def test_target_row_that_now_exists_must_flip() -> None:
    stale = [
        r["concept"]
        for r in load_registry()
        if r["status"] == "target" and module_file(r).is_file() and resolve(r)
    ]
    assert not stale, (
        f"rows still `target` although module and symbol exist: {stale}. "
        'Set status = "exists" (zero copies) or "exists-migrating".'
    )


def test_exists_requires_zero_banned_copies() -> None:
    collect = importlib.import_module(
        "tests.architecture.test_banned_patterns"
    ).collect  # circular at top level

    registry = load_registry()
    problems = status_problems(registry, copy_counts(registry, collect()))
    assert not problems, "\n" + "\n".join(problems)


REGISTRY_POINTER_TERMS = (
    "tests/architecture/canonical_modules.toml",
    "Reuse the owner of a concept",
    "register",
)


def claude_md_pointer_problems(text: str) -> list[str]:
    return [t for t in REGISTRY_POINTER_TERMS if t not in text]


def test_claude_md_points_to_registry() -> None:
    text = (REPO_ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    missing = claude_md_pointer_problems(text)
    assert not missing, (
        f"CLAUDE.md must keep its 'Reuse the owner of a concept' section pointing at the registry "
        f"(search first, reuse, register); missing: {missing}"
    )


def test_registry_detects_malformed_row() -> None:
    assert row_problems({"concept": "x", "status": "maybe"})
    assert row_problems({"concept": "x", "status": "target", "interim": "none"})


def test_status_check_catches_premature_exists() -> None:
    row = {"concept": "Periods", "status": "exists"}
    fake = [Violation("services/budget.py", 1, "banned-name", "def _month_range (Periods)")]
    assert status_problems([row], copy_counts([row], fake))
    assert (
        "services/budget.py:1  def _month_range"
        in status_problems([row], copy_counts([row], fake))[0]
    )
    assert not status_problems([row], copy_counts([row], []))
    migrating = {"concept": "Periods", "status": "exists-migrating"}
    assert status_problems([migrating], copy_counts([migrating], []))


def test_scripts_module_resolves_by_parsing() -> None:
    ok = {"module": "scripts/ci/guide_catalogue.py", "symbol": "tour_lines"}
    assert resolve(ok)
    assert not resolve({**ok, "symbol": "no_such_symbol"})
    assert not resolve({**ok, "module": "scripts/ci/no_such_file.py"})
