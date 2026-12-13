"""Issue-number work ids (#703, T-MT91): one ledger holds T- and #-keyed items.

A run that started with T-ids (run 381) keeps working after the switch: status counts, item
moves, decisions, metrics and the watcher's branch lookup read both forms.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
NOW = datetime(2026, 12, 13, 18, 0, 0, tzinfo=UTC)


def _load(name: str, rel: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


ids = _load("orch_ids_test", "scripts/orch/ids.py")
lg = _load("orch_ledger", "scripts/orch/ledger.py")
mx = _load("orch_metrics", "scripts/orch/metrics.py")
wt = _load("orch_watch", "scripts/orch/watch.py")

LEGACY = {  # the shape of a live pre-#703 ledger (run 381): T-keyed items only
    "charter": ["csp-headers"],
    "decisions": ["legacy decision"],
    "items": [
        {"id": "T-MT89", "issue": 683, "branch": None, "sha": "a" * 40, "stage": "merged",
         "agent_id": "ag1", "verdict": "MERGE", "tier": "0",
         "merged_at": "2026-12-13T10:00:00+00:00"},
        {"id": "T-MT91", "issue": 703, "branch": None, "sha": None, "stage": "queued",
         "agent_id": None, "verdict": None, "tier": None, "merged_at": None},
    ],
    "phase": "items",
    "questions": [],
    "work_branch": "feat/starter-followups",
}  # fmt: skip


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("ORCH_RUN", raising=False)
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    state = tmp_path / ".cache/budget-orch/381/state.json"
    state.parent.mkdir(parents=True)
    state.write_text(json.dumps(LEGACY))
    return tmp_path


def _orch(*argv: str) -> tuple[int, list[str]]:
    out: list[str] = []
    rc: int = lg.main(
        ["--run", "381", *argv], out=out.append, now=NOW, gh=lambda _s: [], worktrees=lambda: []
    )
    return rc, out


def _items(home: Path) -> dict[str, dict[str, Any]]:
    raw = json.loads((home / ".cache/budget-orch/381/state.json").read_text())
    return {i["id"]: i for i in raw["items"]}


@pytest.mark.parametrize(
    ("raw", "key", "segment", "number"),
    [
        ("703", "#703", "703", 703),
        ("#703", "#703", "703", 703),
        ("T-MT91", "T-MT91", "T-MT91", None),
        ("T-MT98-baselines", "T-MT98-baselines", "T-MT98-baselines", None),  # run 381 merge id
        ("MERGEMAIN", "MERGEMAIN", "MERGEMAIN", None),  # older bookkeeping id
    ],
)
def test_id_forms(raw: str, key: str, segment: str, number: int | None) -> None:
    assert ids.item_key(raw) == key
    assert ids.branch_segment(key) == segment
    assert ids.issue_number(key) == number
    assert ids.item_branch("feat/x", key) == f"wi/feat/x/{segment}"


@pytest.mark.parametrize(
    "bad", ["", "#", "#0", "0703", "#7a", "7a", "-x", "T-MT#91", "wi/x/703", "T-MT 91"]
)
def test_malformed_ids_are_rejected(bad: str) -> None:
    with pytest.raises(ValueError, match="bad work id"):
        ids.item_key(bad)


def test_subject_forms() -> None:
    keys = ("T-MT91", "#703")
    assert ids.subject_ok("feat(T-MT91): x", keys)
    assert ids.subject_ok("feat(#703)!: x", keys)
    assert ids.subject_ok("docs(#703, ADR-0156): x", keys)
    assert not ids.subject_ok("feat(#7030): x", keys)
    assert not ids.subject_ok("feat(703): x", keys)
    assert not ids.subject_ok("feat(#703):x", keys)
    assert not ids.subject_ok("wip(#703): x", keys)


def test_mixed_ledger_status_moves_decisions_and_metrics(home: Path) -> None:
    assert _orch("item", "add", "704")[0] == 0  # issue taken from the id
    assert _orch("item", "add", "#705", "--branch", "wi/feat/starter-followups/705")[0] == 0
    assert _orch("status", "--line") == (
        0,
        ["merged=1 in-flight=0 queued=3 blocked=0 questions=0"],
    )
    assert _orch("item", "move", "T-MT91", "in-flight", "--agent", "ag2")[0] == 0
    assert _orch("item", "move", "#704", "in-flight")[0] == 0
    assert _orch("item", "move", "705", "merged", "--tier", "1")[0] == 0
    assert _orch("decision", "add", "#704 and T-MT91 dispatched together")[0] == 0
    assert _orch("status", "--line") == (
        0,
        ["merged=2 in-flight=2 queued=0 blocked=0 questions=0"],
    )
    items = _items(home)
    assert list(items) == ["T-MT89", "T-MT91", "#704", "#705"]
    assert (items["T-MT91"]["stage"], items["T-MT91"]["agent_id"], items["T-MT91"]["issue"]) == (
        "in-flight",
        "ag2",
        703,
    )
    assert (items["#704"]["issue"], items["#704"]["stage"]) == (704, "in-flight")
    assert items["#705"] == {
        "id": "#705",
        "issue": 705,
        "branch": "wi/feat/starter-followups/705",
        "sha": None,
        "stage": "merged",
        "agent_id": None,
        "verdict": None,
        "tier": "1",
        "merged_at": "2026-12-13T18:00:00+00:00",
    }
    state = json.loads((home / ".cache/budget-orch/381/state.json").read_text())
    assert state["decisions"] == ["legacy decision", "#704 and T-MT91 dispatched together"]

    loaded = mx.load_state(home / ".cache/budget-orch/381/state.json")
    assert [(i.id, i.stage, i.tier) for i in loaded] == [
        ("T-MT89", "merged", "0"),
        ("T-MT91", "in-flight", None),
        ("#704", "in-flight", None),
        ("#705", "merged", "1"),
    ]
    rows = {r.metric: r.value for r in mx.compute_rows(mx.Session(main=(), subagents=()), loaded)}
    assert rows["Brief bytes per item"] == "0.0 (0 B / 2 items)"


def test_a_t_keyed_item_moves_by_its_issue_number(home: Path) -> None:
    assert _orch("item", "move", "703", "review", "--verdict", "MERGE")[0] == 0
    assert (_items(home)["T-MT91"]["stage"], _items(home)["T-MT91"]["verdict"]) == (
        "review",
        "MERGE",
    )
    assert "#703" not in _items(home)


def test_add_rejects_duplicates_mismatch_and_a_t_id_without_issue(
    home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _orch("item", "add", "T-MT99")[0] == 1
    assert _orch("item", "add", "704", "--issue", "705")[0] == 1
    assert _orch("item", "add", "704")[0] == 0
    assert _orch("item", "add", "#704")[0] == 1
    assert _orch("item", "move", "#999", "merged")[0] == 1
    assert capsys.readouterr().err.splitlines() == [
        "orch: item T-MT99: a T-id needs --issue <n>",
        "orch: item #704: --issue 705 differs from the id",
        "orch: item #704 exists",
        "orch: unknown item #999",
    ]
    assert list(_items(home)) == ["T-MT89", "T-MT91", "#704"]


def test_watch_finds_both_branch_forms(monkeypatch: pytest.MonkeyPatch) -> None:
    porcelain = (
        "worktree /wt/a\nbranch refs/heads/wi/feat/x/T-MT91\n\n"
        "worktree /wt/b\nbranch refs/heads/wi/feat/x/704\n"
    )
    tips = {"/wt/a": "aaa 100", "/wt/b": "bbb 200"}

    def git_out(*args: str) -> str:
        return porcelain if args[0] == "worktree" else tips[args[1]]

    monkeypatch.setattr(wt, "_git_out", git_out)
    assert wt.ledger_agents(["T-MT91", "#704", "#705"], "feat/x") == {
        "T-MT91": ("aaa", 100.0),
        "#704": ("bbb", 200.0),
    }
