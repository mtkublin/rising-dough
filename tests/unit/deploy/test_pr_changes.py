"""pr.yml classifier and gate verdict (ADR-0177 section 3, T-CS25)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

_PATH = Path(__file__).resolve().parents[3] / "scripts" / "ci" / "pr_changes.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("pr_changes", _PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = _load()

EVERYTHING = {
    "docs-only": False,
    "frontend": True,
    "image": True,
    "python": True,
    "terraform": True,
}


def test_docs_only() -> None:
    flags = M.classify(["docs/adr/0177-x.md", "README.md", "docs/reference/a.md"])
    assert flags == {
        "docs-only": True,
        "frontend": False,
        "image": False,
        "python": False,
        "terraform": False,
    }


def test_design_docs_are_frontend_not_docs_only() -> None:
    flags = M.classify(["docs/design/rising-dough-frontend/a.html"])
    assert flags == {
        "docs-only": False,
        "frontend": True,
        "image": False,
        "python": True,
        "terraform": False,
    }


def test_frontend_change() -> None:
    flags = M.classify(["src/budget_planner/web/templates/base.html"])
    assert flags == {
        "docs-only": False,
        "frontend": True,
        "image": True,
        "python": True,
        "terraform": False,
    }


def test_backend_change_in_tests_only() -> None:
    flags = M.classify(["tests/unit/test_x.py"])
    assert flags == {
        "docs-only": False,
        "frontend": False,
        "image": False,
        "python": True,
        "terraform": False,
    }


@pytest.mark.parametrize("path", ["Dockerfile", "uv.lock", "pyproject.toml", "migrations/0001.sql"])
def test_image_inputs(path: str) -> None:
    flags = M.classify([path])
    assert flags["image"] is True
    assert flags["docs-only"] is False


@pytest.mark.parametrize(
    "path", [".github/workflows/pr.yml", "justfile", "scripts/ci/pr_changes.py"]
)
def test_workflow_changes_run_everything(path: str) -> None:
    assert M.classify(["docs/a.md", path]) == EVERYTHING


def test_empty_diff_fails_closed() -> None:
    assert M.classify([]) == EVERYTHING


def test_unknown_path_is_not_docs_only() -> None:
    assert M.classify(["docs/a.md", "weird/file.bin"])["docs-only"] is False


def test_render() -> None:
    assert M.render({"docs-only": True, "python": False}) == "docs-only=true\npython=false\n"


def test_e2e_test_files_keeps_existing_test_modules_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "tests/e2e").mkdir(parents=True)
    for name in ("test_a.py", "ui_actions.py"):
        (tmp_path / "tests/e2e" / name).write_text("")
    monkeypatch.chdir(tmp_path)

    assert M.e2e_test_files(
        ["tests/e2e/test_a.py", "tests/e2e/test_gone.py", "tests/e2e/ui_actions.py", "src/x.py"]
    ) == ["tests/e2e/test_a.py"]
    assert M.e2e_test_files([]) == []


def _needs(**results: str) -> dict[str, dict[str, object]]:
    return {k: {"result": v, "outputs": {}} for k, v in results.items()}


def test_gate_passes_success_and_skipped() -> None:
    assert M.gate_failures(_needs(ci="success", e2e="skipped", changes="success")) == []


def test_gate_fails_on_failure_and_cancelled() -> None:
    assert M.gate_failures(_needs(ci="failure", e2e="cancelled", a11y="success")) == ["ci", "e2e"]


def test_gate_main_exit_codes(capsys: pytest.CaptureFixture[str]) -> None:
    ok = json.dumps(_needs(ci="success", e2e="skipped"))
    bad = json.dumps(_needs(ci="success", e2e="failure"))
    assert M.main(["gate", ok]) == 0
    assert M.main(["gate", bad]) == 1
    assert "e2e" in capsys.readouterr().err


def test_terraform_flag_for_terraform_paths_only() -> None:
    assert M.classify(["terraform/main.tf"])["terraform"] is True
    assert M.classify(["terraform/host/agent/bp_agent.py"])["terraform"] is True
    assert M.classify(["src/budget_planner/x.py", "tests/unit/test_x.py"])["terraform"] is False
    assert M.classify(["docs/a.md"])["terraform"] is False


def test_terraform_flag_true_for_workflow_and_action_paths() -> None:
    assert M.classify([".github/workflows/terraform-lint.yml"])["terraform"] is True
    assert M.classify([".github/actions/terraform-env/action.yml"])["terraform"] is True
