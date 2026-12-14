"""agent_guard with issue-number work ids (#703, T-MT91): both id forms pass the same rules.

Branches ``wi/<work>/703`` and ``wi/<work>/T-MT91``, subjects ``feat(#703): ...`` and
``feat(T-MT91): ...`` and report blocks naming either id are treated alike; the guard keys
nothing on the id form.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("agent_guard", ROOT / "scripts/ci/agent_guard.py")
assert _spec is not None and _spec.loader is not None
guard = importlib.util.module_from_spec(_spec)
sys.modules["agent_guard"] = guard
_spec.loader.exec_module(guard)

FRESH = guard.AgentState()
WT = "/repo/.claude/worktrees/agent-1"
IDS = [("#703", "703"), ("T-MT91", "T-MT91")]


@pytest.mark.parametrize(("item", "segment"), IDS)
def test_item_commands_pass_for_both_id_forms(item: str, segment: str) -> None:
    branch = f"wi/feat/starter-followups/{segment}"
    allowed = [
        f"git -C {WT} push -u origin {branch}",
        f"gh run list --workflow pr.yml --branch {branch} --limit 1",
        f'git -C {WT} commit -m "feat({item}): wait, sleep 60 is text"',
        f"git -C {WT} commit -F /tmp/scratch/{segment}/msg.txt",
        f"git -C {WT} branch -m {branch}",
        f"uv run --directory {WT} pytest tests/unit/scripts/test_orch_work_ids.py -q --no-cov",
    ]
    for command in allowed:
        assert guard.decide_pre("implementer", command, False, FRESH).reason is None, command
    assert guard.raw_run_control(f"gh workflow run pr.yml --ref {branch}") is None


@pytest.mark.parametrize(("item", "segment"), IDS)
def test_report_blocks_accept_both_id_forms(item: str, segment: str) -> None:
    branch = f"wi/m/{segment}"
    reviewer = (
        f"VERDICT: MERGE\nITEM: {item}  BRANCH: {branch}  SHA: abc\nCHECK_ITEM: rc=0; FAIL: none\n"
        "E2E: none\nAUDIT: n/a\nFINDINGS:\n  - none\nCHECKS: x rc=0\n"
    )
    fields, problems = guard.check_report("reviewer", reviewer)
    assert problems == []
    assert (fields["ITEM"], fields["BRANCH"]) == (item, branch)
    implementer = (
        f"STATUS: DONE\nBRANCH: {branch}\nSHA: abc123\nSTEPS:\n  1. do -> x rc=0\n"
        "CHECKS: x rc=0\nE2E: none\nSEARCHED/REUSED/NEW_HELPER: a; b; none\n"
        f"ALLOWLISTS: none\nLEFT: {item} follow-up none\nQUESTIONS: none\n"
    )
    fields, problems = guard.check_report("implementer", implementer)
    assert problems == []
    assert fields["BRANCH"] == branch


def test_heavy_runs_stay_denied_whatever_the_id() -> None:
    reason = guard.decide_pre("implementer", "just test  # for #703", False, FRESH).reason
    assert reason is not None
