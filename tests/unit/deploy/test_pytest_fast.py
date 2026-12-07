"""pytest-fast hook is a no-op on wi/* branches (T-OR03, #203)."""

from __future__ import annotations

import importlib.util
import sys
from collections.abc import Sequence
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("pytest_fast", ROOT / "scripts/ci/pytest_fast.py")
assert _spec is not None and _spec.loader is not None
pytest_fast = importlib.util.module_from_spec(_spec)
sys.modules["pytest_fast"] = pytest_fast
_spec.loader.exec_module(pytest_fast)

JUST = ["just", "test-fast"]
EXPECTED_IDS = [
    "trailing-whitespace",
    "end-of-file-fixer",
    "check-yaml",
    "check-toml",
    "check-added-large-files",
    "check-merge-conflict",
    "mixed-line-ending",
    "ruff",
    "ruff-format",
    "mypy",
    "sqlfluff-lint",
    "sqlfluff-fix",
    "djlint-jinja",
    "bandit",
    "xenon",
    "detect-secrets",
    "pytest-fast",
    "lint-imports",
    "stylelint-rd",
    "css-bundle-check",
]


@pytest.mark.parametrize("branch", ["main", "orch-remediation", "feature/wi-x"])
def test_work_branches_run_just_test_fast(branch: str) -> None:
    assert pytest_fast.choose_command(branch) == JUST


@pytest.mark.parametrize("branch", ["wi/x/T-1", "wi/orch-remediation/T-OR03"])
def test_wi_branches_skip(branch: str) -> None:
    assert pytest_fast.choose_command(branch) is None


def test_main_on_wi_prints_one_line_and_returns_0(capsys: pytest.CaptureFixture[str]) -> None:
    calls: list[Sequence[str]] = []

    def runner(cmd: Sequence[str]) -> int:
        calls.append(cmd)
        return 9

    rc = pytest_fast.main(branch="wi/x/T-1", runner=runner)
    assert rc == 0
    assert calls == []
    assert capsys.readouterr().out == (
        "pytest-fast: skipped on wi/* branch wi/x/T-1 "
        "(ADR orchestrator-run-lifecycle §3; PR CI runs the suite)\n"
    )


def test_main_on_work_branch_runs_once_and_returns_rc() -> None:
    calls: list[Sequence[str]] = []

    def runner(cmd: Sequence[str]) -> int:
        calls.append(cmd)
        return 3

    assert pytest_fast.main(branch="main", runner=runner) == 3
    assert calls == [JUST]


def test_hook_points_at_script_and_others_unchanged() -> None:
    cfg = yaml.safe_load((ROOT / ".pre-commit-config.yaml").read_text())
    hooks = {h["id"]: h for repo in cfg["repos"] for h in repo["hooks"]}
    assert "scripts/ci/pytest_fast.py" in hooks["pytest-fast"]["entry"]
    assert list(hooks) == EXPECTED_IDS
    for hook_id, hook in hooks.items():
        if hook_id != "pytest-fast":
            assert "wi/" not in str(hook.get("entry", "")), hook_id
            assert "branch" not in str(hook.get("entry", "")), hook_id
