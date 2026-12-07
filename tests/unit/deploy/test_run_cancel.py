"""run-cancel refuses to cancel during terraform apply/teardown steps (T-OR12, #212)."""

from __future__ import annotations

import importlib.util
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
FIX = Path(__file__).parent / "fixtures" / "run_cancel"
_spec = importlib.util.spec_from_file_location("run_cancel", ROOT / "scripts/ci/run_cancel.py")
assert _spec is not None and _spec.loader is not None
rc = importlib.util.module_from_spec(_spec)
sys.modules["run_cancel"] = rc
_spec.loader.exec_module(rc)

Runner = Callable[[Sequence[str]], str]


def _runner(fixture: str | None, calls: list[list[str]]) -> Runner:
    def run(argv: Sequence[str]) -> str:
        calls.append(list(argv))
        if argv[:3] == ["gh", "run", "view"]:
            if fixture is None:
                raise rc.CommandError("HTTP 502")
            return (FIX / f"{fixture}.json").read_text()
        return ""

    return run


def _go(
    fixture: str | None, capsys: pytest.CaptureFixture[str]
) -> tuple[int, str, list[list[str]]]:
    calls: list[list[str]] = []
    code = rc.main(["123"], runner=_runner(fixture, calls))
    return code, capsys.readouterr().out.strip(), calls


def _cancelled(calls: list[list[str]]) -> bool:
    return ["gh", "run", "cancel", "123"] in calls


def test_mid_apply_is_refused(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, calls = _go("mid_apply", capsys)
    assert code == 1
    assert out == (
        "REFUSED: run 123 job 'terraform apply (drill)' "
        "step 'terraform apply (drill)' is in progress"
    )
    assert not _cancelled(calls)


def test_apply_upgrade_is_refused(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, calls = _go("apply_upgrade", capsys)
    assert code == 1 and out.startswith("REFUSED: ") and "apply-upgrade" in out
    assert not _cancelled(calls)


def test_between_steps_is_cancelled(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, calls = _go("between_steps", capsys)
    assert (code, out) == (0, "CANCELLED: 123")
    assert _cancelled(calls)


def test_hung_ssh_step_is_cancelled(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, calls = _go("hung_ssh", capsys)
    assert (code, out) == (0, "CANCELLED: 123")
    assert _cancelled(calls)


def test_teardown_is_refused(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, calls = _go("teardown", capsys)
    assert code == 1 and out.startswith("REFUSED: ") and "Teardown drill stack" in out
    assert not _cancelled(calls)


def test_gh_error_is_refused(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, calls = _go(None, capsys)
    assert code == 1 and out == "REFUSED: cannot decide: HTTP 502"
    assert not _cancelled(calls)


def test_cancel_failure_is_refused(capsys: pytest.CaptureFixture[str]) -> None:
    def run(argv: Sequence[str]) -> str:
        if argv[:3] == ["gh", "run", "view"]:
            return (FIX / "hung_ssh.json").read_text()
        raise rc.CommandError("already completed")

    assert rc.main(["123"], runner=run) == 1
    assert capsys.readouterr().out.strip() == "REFUSED: cancel failed: already completed"


def test_in_progress_job_without_steps_is_refused(capsys: pytest.CaptureFixture[str]) -> None:
    def run(argv: Sequence[str]) -> str:
        if argv[:3] == ["gh", "run", "view"]:
            return '{"jobs": [{"name": "drill (gate)", "status": "in_progress", "steps": []}]}'
        raise AssertionError("must not cancel")

    assert rc.main(["123"], runner=run) == 1
    assert capsys.readouterr().out.strip().startswith("REFUSED: run 123 job 'drill (gate)'")


def test_destroy_step_is_refused(capsys: pytest.CaptureFixture[str]) -> None:
    def run(argv: Sequence[str]) -> str:
        if argv[:3] == ["gh", "run", "view"]:
            steps = '[{"name": "Terraform destroy", "status": "in_progress"}]'
            return '{"jobs": [{"name": "d", "status": "in_progress", "steps": ' + steps + "}]}"
        raise AssertionError("must not cancel")

    assert rc.main(["123"], runner=run) == 1
