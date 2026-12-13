"""`orch brief` (T-OR17): DoR gate, then the exact run header. gh and git are injected."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("orch_brief", ROOT / "scripts/orch/brief.py")
assert _spec is not None and _spec.loader is not None
br = importlib.util.module_from_spec(_spec)
sys.modules["orch_brief"] = br
_spec.loader.exec_module(br)

SHA = "a" * 40
TITLE = "T-OR17 Generate briefs from the issue"


def _run(argv: list[str], problems: list[str]) -> tuple[int, list[str], list[str]]:
    out: list[str] = []
    err: list[str] = []
    rc = br.main(
        argv,
        out=out.append,
        err=err.append,
        dor=lambda _n: problems,
        title=lambda _n: TITLE,
        rev=lambda ref: SHA if ref == "orch-remediation" else "",
        work_branch=lambda _run: "",
    )
    return rc, out, err


def test_dor_failure_exits_non_zero_without_a_header() -> None:
    rc, out, err = _run(["217", "--main", "orch-remediation"], ["missing field: owned_files"])
    assert rc == 1
    assert out == []
    assert err == ["orch brief: issue #217 fails the DoR", "  - missing field: owned_files"]


def test_passing_issue_prints_the_exact_header() -> None:
    rc, out, err = _run(["217", "--main", "orch-remediation"], [])
    assert (rc, err) == (0, [])
    assert out == [
        "Role: implementer. Your agent file has the standing rules; follow it.",
        "Item T-OR17: Generate briefs from the issue",
        "Task: T-OR17. Issue: #217 (`gh issue view 217`: goal, owned files and acceptance "
        "criteria are the spec).",
        f"MAIN=orch-remediation  BASE={SHA}  LOCK=/tmp/orch-remediation-heavy.lock "
        "(heavy: `uv run python scripts/ci/heavy.py run --plan orch-remediation -- <cmd>`)",
        "Branch name: wi/orch-remediation/T-OR17. Worktree: your isolation worktree.",
        "Autonomous run: never stop for confirmation except the prod-DB rule.",
        "Model: sonnet",
    ]


def test_base_model_role_and_ledger_main() -> None:
    out: list[str] = []
    rc = br.main(
        ["217", "--base", "b" * 40, "--model", "haiku", "--role", "scribe", "--run", "r1"],
        out=out.append,
        err=lambda _m: None,
        dor=lambda _n: [],
        title=lambda _n: TITLE,
        rev=lambda _ref: "x",
        work_branch=lambda run: "feat/x" if run == "r1" else "",
    )
    assert rc == 0
    assert out[0].startswith("Role: scribe.")
    assert out[3] == (
        f"MAIN=feat/x  BASE={'b' * 40}  LOCK=/tmp/orch-feat-x-heavy.lock "
        "(heavy: `uv run python scripts/ci/heavy.py run --plan orch-feat-x -- <cmd>`)"
    )
    assert out[-1] == "Model: haiku"


def test_no_main_anywhere_is_an_error() -> None:
    rc, out, err = _run(["217"], [])
    assert (rc, out) == (2, [])
    assert err == ["orch brief: no work branch: pass --main or --run (ledger work_branch)"]


def test_title_without_a_task_id_uses_the_issue_number() -> None:
    out: list[str] = []
    err: list[str] = []
    rc = br.main(
        ["703", "--main", "feat/x"],
        out=out.append,
        err=err.append,
        dor=lambda _n: [],
        title=lambda _n: "Issue numbers replace custom work ids",
        rev=lambda _ref: SHA,
        work_branch=lambda _run: "",
    )
    assert (rc, err) == (0, [])
    assert out[1:3] == [
        "Item #703: Issue numbers replace custom work ids",
        "Task: #703. Issue: #703 (`gh issue view 703`: goal, owned files and acceptance "
        "criteria are the spec).",
    ]
    assert out[4] == "Branch name: wi/feat/x/703. Worktree: your isolation worktree."


def test_work_id_keeps_a_legacy_t_id_title() -> None:
    assert br.work_id(703, "T-MT91 Issue numbers") == ("T-MT91", "Issue numbers")
    assert br.work_id(703, "Issue numbers") == ("#703", "Issue numbers")
    assert br.branch_segment("#703") == "703"
    assert br.branch_segment("T-MT91") == "T-MT91"


@pytest.mark.parametrize(("main", "plan"), [("orch-x", "orch-x"), ("a/b", "orch-a-b")])
def test_plan_name(main: str, plan: str) -> None:
    assert br.plan_name(main) == plan


def test_unknown_role_is_rejected() -> None:
    with pytest.raises(SystemExit):
        _run(["217", "--main", "m", "--role", "wizard"], [])


def _boom(_ref: str) -> str:
    raise RuntimeError("404")


def test_tip_sha_prefers_remote_then_falls_back_to_local() -> None:
    assert br.tip_sha("m", remote=lambda _r: "r" * 40, local=_boom) == "r" * 40
    assert br.tip_sha("m", remote=_boom, local=lambda _r: "l" * 40) == "l" * 40
    with pytest.raises(RuntimeError):
        br.tip_sha("m", remote=_boom, local=_boom)


def test_both_lookups_failing_exits_one_without_a_header() -> None:
    out: list[str] = []
    err: list[str] = []
    rc = br.main(
        ["217", "--main", "m"],
        out=out.append,
        err=err.append,
        dor=lambda _n: [],
        title=lambda _n: TITLE,
        rev=lambda ref: br.tip_sha(ref, remote=_boom, local=_boom),
        work_branch=lambda _run: "",
    )
    assert (rc, out) == (1, [])
    assert err == ["orch brief: 404"]
