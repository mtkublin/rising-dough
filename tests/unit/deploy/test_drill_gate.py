"""drill-gate: refuses unsafe drill dispatches (T-OR11, #211). Recorded gh JSON, no dispatch."""

from __future__ import annotations

import importlib.util
import sys
from collections.abc import Sequence
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
FIX = Path(__file__).parent / "fixtures" / "drill_gate"
PRG = Path(__file__).parent / "fixtures" / "pr_green"
sys.path.insert(0, str(ROOT / "scripts" / "ci"))
_spec = importlib.util.spec_from_file_location("drill_gate", ROOT / "scripts/ci/drill_gate.py")
assert _spec is not None and _spec.loader is not None
drill_gate = importlib.util.module_from_spec(_spec)
sys.modules["drill_gate"] = drill_gate
_spec.loader.exec_module(drill_gate)

HEAD = "01234567" * 5
OTHER = "fedcba98" * 5
WORKFLOWS = ["drill.yml", "restore-drill.yml"]
EXPECTED = "gh workflow run drill.yml --ref payday-fixes -f mode=explore"


class FakeRunner:
    def __init__(
        self,
        runs: dict[str, str] | None = None,
        tip: str = HEAD,
        checks: str = "all_green.json",
        base_checks: str | None = None,
    ) -> None:
        self.runs = runs or {}
        self.tip = tip
        self.checks = checks
        self.base_checks = base_checks or checks
        self.calls: list[list[str]] = []

    def __call__(self, argv: Sequence[str]) -> str:
        a = list(argv)
        self.calls.append(a)
        if a[:3] == ["gh", "run", "list"]:
            return (FIX / self.runs.get(a[4], "runs_idle.json")).read_text()
        if a[:3] == ["gh", "pr", "view"]:
            return (FIX / "pr_view.json").read_text()
        if a[:2] == ["git", "rev-parse"]:
            return self.tip + "\n"
        if a[:3] == ["gh", "workflow", "run"]:
            return ""
        if a[:2] == ["gh", "api"]:
            return self._api(a[-1])
        raise AssertionError(f"unexpected call {a}")

    def _api(self, path: str) -> str:
        files = {
            "/pulls/": FIX / "pull.json",
            "/compare/": FIX / "compare.json",
            "/rules/branches/": PRG / "rules.json",
            "/check-runs": PRG / (self.base_checks if "/aaaaaaaa" in path else self.checks),
        }
        for needle, file in files.items():
            if needle in path:
                return file.read_text()
        if "/protection/" in path:
            raise drill_gate.CommandError("404 not protected (recorded)")
        raise AssertionError(f"unexpected api call {path}")

    def dispatches(self) -> list[list[str]]:
        return [c for c in self.calls if c[:3] == ["gh", "workflow", "run"]]


def _run(
    runner: FakeRunner, capsys: pytest.CaptureFixture[str], *flags: str
) -> tuple[int, list[str]]:
    code = drill_gate.main(["7", "--repo", "o/r", *flags], runner=runner, workflows=WORKFLOWS)
    return code, capsys.readouterr().out.splitlines()


@pytest.mark.parametrize(
    ("fixture", "status"),
    [("runs_queued.json", "queued"), ("runs_in_progress.json", "in_progress")],
)
def test_refuses_when_drill_group_busy(
    capsys: pytest.CaptureFixture[str], fixture: str, status: str
) -> None:
    runner = FakeRunner(runs={"restore-drill.yml": fixture})
    code, out = _run(runner, capsys, "--yes")
    assert code == 1
    assert len(out) == 1
    assert out[0].startswith("REFUSED: drill group busy: restore-drill.yml run ")
    assert out[0].endswith(f"is {status}")
    assert runner.dispatches() == []


def test_completed_runs_do_not_block(capsys: pytest.CaptureFixture[str]) -> None:
    code, _ = _run(FakeRunner(runs={"drill.yml": "runs_done.json"}), capsys)
    assert code == 0


def test_refuses_head_not_tip(capsys: pytest.CaptureFixture[str]) -> None:
    runner = FakeRunner(tip=OTHER)
    code, out = _run(runner, capsys, "--yes")
    assert code == 1
    assert out == ["REFUSED: PR head 01234567 != origin/payday-fixes tip fedcba98"]
    assert runner.dispatches() == []


@pytest.mark.parametrize(
    ("checks", "word"), [("required_red.json", "FAIL"), ("pending.json", "PENDING")]
)
def test_refuses_when_not_green(capsys: pytest.CaptureFixture[str], checks: str, word: str) -> None:
    runner = FakeRunner(checks=checks)
    code, out = _run(runner, capsys, "--yes")
    assert code == 1
    assert out == [f"REFUSED: PR-GREEN: {word} 01234567"]
    assert runner.dispatches() == []


def test_pass_prints_exact_command_without_dispatch(capsys: pytest.CaptureFixture[str]) -> None:
    runner = FakeRunner()
    code, out = _run(runner, capsys)
    assert code == 0
    assert out == [EXPECTED]
    assert runner.dispatches() == []


def test_yes_dispatches_exactly_once(capsys: pytest.CaptureFixture[str]) -> None:
    runner = FakeRunner()
    code, out = _run(runner, capsys, "--yes")
    assert code == 0
    assert runner.dispatches() == [EXPECTED.split()]
    assert out == [f"DISPATCHED: {EXPECTED}"]


def test_drill_workflows_come_from_the_concurrency_group() -> None:
    found = drill_gate.drill_workflows()
    assert {"drill.yml", "restore-drill.yml", "drill-sweeper.yml"} <= set(found)
    assert "drill-gate-skip.yml" not in found


@pytest.mark.parametrize(
    "body",
    [
        "concurrency:\n  group: drill\n",
        'concurrency:\n  group: "drill"\n',
        "concurrency:\n  group: 'drill'\n",
        "concurrency:\n  group: drill-${{ github.run_id }}\n",
        "concurrency: {group: drill}\n",
        "concurrency: drill\n",
        "jobs:\n  a:\n    concurrency:\n      group: drill\n",
        "concurrency: [unreadable\n",
    ],
)
def test_drill_group_detection_fails_closed(tmp_path: Path, body: str) -> None:
    (tmp_path / "x.yml").write_text(f"name: x\non: push\n{body}")
    assert drill_gate.drill_workflows(tmp_path) == ["x.yml"]


@pytest.mark.parametrize(
    "body",
    ["", "concurrency:\n  group: ${{ github.workflow }}-${{ github.ref }}\n"],
)
def test_other_groups_are_not_drill(tmp_path: Path, body: str) -> None:
    (tmp_path / "y.yml").write_text(f"name: y\non: push\n{body}")
    assert drill_gate.drill_workflows(tmp_path) == []


def test_refuses_retired_gate_mode_without_any_call(capsys: pytest.CaptureFixture[str]) -> None:
    runner = FakeRunner()
    code, out = _run(runner, capsys, "--mode", "gate", "--yes")
    assert code == 1
    assert out == [
        "REFUSED: mode=gate is not dispatchable: the PR drill gate is retired "
        "(ADR-0177); only mode=explore or mode=upgrade"
    ]
    assert runner.calls == []


def test_force_replace_is_upgrade_only(capsys: pytest.CaptureFixture[str]) -> None:
    runner = FakeRunner()
    code, out = _run(runner, capsys, "--force-replace")
    assert code == 1
    assert out == ["REFUSED: --force-replace is upgrade only"]
    assert runner.calls == []


def test_dispatch_command_upgrade_force_replace() -> None:
    base = ["gh", "workflow", "run", "drill.yml", "--ref", "b", "-f", "mode=upgrade"]
    assert drill_gate.dispatch_command("b", "upgrade", True) == [*base, "-f", "force_replace=true"]
    assert drill_gate.dispatch_command("b", "upgrade") == base


WAIVED = "waived: e2e / webkit: WebKit flake tracked in #999"


def test_waived_advisory_failure_prints_command_without_yes(
    capsys: pytest.CaptureFixture[str],
) -> None:
    runner = FakeRunner(checks="advisory_red.json", base_checks="advisory_red.json")
    code, out = _run(runner, capsys, "--waivers", str(PRG / "waiver_reason.toml"))
    assert code == 0
    assert out == [WAIVED, EXPECTED]
    assert runner.dispatches() == []


def test_waived_advisory_failure_dispatches_with_yes(capsys: pytest.CaptureFixture[str]) -> None:
    runner = FakeRunner(checks="advisory_red.json", base_checks="advisory_red.json")
    code, out = _run(runner, capsys, "--yes", "--waivers", str(PRG / "waiver_reason.toml"))
    assert code == 0
    assert runner.dispatches() == [EXPECTED.split()]
    assert out == [WAIVED, f"DISPATCHED: {EXPECTED}"]


def test_unwaived_advisory_failure_is_refused(capsys: pytest.CaptureFixture[str]) -> None:
    runner = FakeRunner(checks="advisory_red.json")
    code, out = _run(runner, capsys, "--yes")
    assert code == 1
    assert out == ["REFUSED: PR-GREEN: FAIL 01234567"]
    assert runner.dispatches() == []


def test_waiver_without_reason_is_refused(capsys: pytest.CaptureFixture[str]) -> None:
    runner = FakeRunner(checks="advisory_red.json")
    code, out = _run(runner, capsys, "--yes", "--waivers", str(PRG / "waiver_no_reason.toml"))
    assert code == 1
    assert out == [
        "REFUSED: PR-GREEN: FAIL 01234567",
        "advisory failed: e2e / webkit (failure)",
        "invalid waiver (no reason): e2e / webkit",
    ]
    assert runner.dispatches() == []


def test_advisory_regressed_since_base_is_refused_despite_waiver(
    capsys: pytest.CaptureFixture[str],
) -> None:
    runner = FakeRunner(checks="advisory_red.json", base_checks="all_green.json")
    code, out = _run(runner, capsys, "--yes", "--waivers", str(PRG / "waiver_reason.toml"))
    assert code == 1
    assert out == [
        "REFUSED: PR-GREEN: FAIL 01234567",
        "regressed since base: e2e / webkit",
    ]
    assert runner.dispatches() == []
