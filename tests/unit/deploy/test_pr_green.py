"""pr-green: the only definition of green for a sha (T-OR10, #210). Recorded gh JSON, no network."""

from __future__ import annotations

import importlib.util
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
FIX = Path(__file__).parent / "fixtures" / "pr_green"
_spec = importlib.util.spec_from_file_location("pr_green", ROOT / "scripts/ci/pr_green.py")
assert _spec is not None and _spec.loader is not None
pr_green = importlib.util.module_from_spec(_spec)
sys.modules["pr_green"] = pr_green
_spec.loader.exec_module(pr_green)

SHA = "01234567" + "89abcdef" * 4
BASE = "fedcba98" + "76543210" * 4
REQUIRED = ["pr-gate"]


def _runs(name: str) -> list[dict[str, object]]:
    runs: list[dict[str, object]] = pr_green.parse_check_runs((FIX / name).read_text())
    return runs


def _waivers(name: str) -> Any:
    return pr_green.load_waivers(FIX / name)


def _decide(
    head: str,
    waivers: str | None = None,
    base: str | None = None,
) -> Any:
    return pr_green.decide(
        SHA,
        _runs(head),
        REQUIRED,
        _waivers(waivers) if waivers else pr_green.Waivers({}, ()),
        _runs(base) if base else None,
    )


def test_all_green_passes() -> None:
    v = _decide("all_green.json")
    assert v.exit_code == 0
    assert v.lines == ["PR-GREEN: PASS 01234567"]


def test_one_pending_is_pending_and_names_it() -> None:
    v = _decide("pending.json")
    assert v.exit_code == 1
    assert v.lines == ["PR-GREEN: PENDING 01234567", "pending: e2e / webkit"]


def test_required_red_fails() -> None:
    v = _decide("required_red.json")
    assert v.exit_code == 1
    assert v.lines == ["PR-GREEN: FAIL 01234567", "required failed: pr-gate (failure)"]


def test_advisory_red_unwaived_fails() -> None:
    v = _decide("advisory_red.json")
    assert v.exit_code == 1
    assert v.lines == ["PR-GREEN: FAIL 01234567", "advisory failed: e2e / webkit (failure)"]


def test_advisory_red_waived_with_reason_passes() -> None:
    v = _decide("advisory_red.json", waivers="waiver_reason.toml")
    assert v.exit_code == 0
    assert v.lines == [
        "PR-GREEN: PASS 01234567",
        "waived: e2e / webkit: WebKit flake tracked in #999",
    ]


def test_waiver_without_reason_is_invalid_and_does_not_waive() -> None:
    waivers = _waivers("waiver_no_reason.toml")
    assert waivers.invalid == ("e2e / webkit",)
    v = _decide("advisory_red.json", waivers="waiver_no_reason.toml")
    assert v.exit_code == 1
    assert v.lines == [
        "PR-GREEN: FAIL 01234567",
        "advisory failed: e2e / webkit (failure)",
        "invalid waiver (no reason): e2e / webkit",
    ]


def test_advisory_regressed_fails_even_with_reasonless_waiver() -> None:
    v = _decide("advisory_red.json", waivers="waiver_no_reason.toml", base="all_green.json")
    assert v.exit_code == 1
    assert "regressed since base: e2e / webkit" in v.lines


def test_advisory_regressed_fails_without_any_waiver() -> None:
    v = _decide("advisory_red.json", base="all_green.json")
    assert v.lines[0] == "PR-GREEN: FAIL 01234567"
    assert "regressed since base: e2e / webkit" in v.lines


def test_advisory_red_on_base_too_is_not_a_regression() -> None:
    v = _decide("advisory_red.json", waivers="waiver_reason.toml", base="advisory_red.json")
    assert v.exit_code == 0


def test_missing_required_check_is_pending() -> None:
    v = pr_green.decide(
        SHA, _runs("all_green.json"), ["pr-gate", "release"], pr_green.Waivers({}, ()), None
    )
    assert v.lines == ["PR-GREEN: PENDING 01234567", "pending: release (no run yet)"]


def test_latest_rerun_wins() -> None:
    rerun = {"id": 9, "name": "pr-gate", "status": "completed", "conclusion": "success"}
    runs = [*_runs("required_red.json"), rerun]
    v = pr_green.decide(SHA, runs, REQUIRED, pr_green.Waivers({}, ()), None)
    assert v.exit_code == 0


def test_output_is_at_most_ten_lines() -> None:
    runs = [
        {"id": i, "name": f"check-{i}", "status": "completed", "conclusion": "failure"}
        for i in range(30)
    ]
    v = pr_green.decide(SHA, runs, [], pr_green.Waivers({}, ()), None)
    assert len(v.lines) == 10
    assert v.lines[0] == "PR-GREEN: FAIL 01234567"
    assert v.lines[-1] == "+22 more"


def test_required_checks_read_from_rulesets() -> None:
    assert pr_green.required_from_rules((FIX / "rules.json").read_text()) == ["pr-gate"]


def _fake_runner(calls: list[Sequence[str]]) -> Callable[[Sequence[str]], str]:
    def run(args: Sequence[str]) -> str:
        calls.append(tuple(args))
        path = args[-1]
        if f"commits/{SHA}/check-runs" in path:
            return (FIX / "advisory_red.json").read_text()
        if f"commits/{BASE}/check-runs" in path:
            return (FIX / "all_green.json").read_text()
        if "/rules/branches/" in path:
            return (FIX / "rules.json").read_text()
        raise pr_green.GhError(path)

    return run


def test_main_end_to_end_with_injected_runner(capsys: pytest.CaptureFixture[str]) -> None:
    calls: list[Sequence[str]] = []
    rc = pr_green.main(
        [SHA, "--repo", "o/r", "--base", BASE, "--waivers", str(FIX / "waiver_reason.toml")],
        runner=_fake_runner(calls),
    )
    out = capsys.readouterr().out.splitlines()
    assert rc == 1
    assert out[0] == "PR-GREEN: FAIL 01234567"
    assert "regressed since base: e2e / webkit" in out


def test_main_required_override_skips_rules_lookup(capsys: pytest.CaptureFixture[str]) -> None:
    calls: list[Sequence[str]] = []
    rc = pr_green.main(
        [
            SHA,
            "--repo",
            "o/r",
            "--required",
            "pr-gate",
            "--waivers",
            str(FIX / "waiver_reason.toml"),
        ],
        runner=_fake_runner(calls),
    )
    assert rc == 0
    assert capsys.readouterr().out.splitlines()[0] == "PR-GREEN: PASS 01234567"
    assert not any("/rules/" in c[-1] for c in calls)
