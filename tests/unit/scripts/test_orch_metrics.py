"""Orchestrator run metrics (T-OR23): synthetic transcripts, exact values per metric."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
FIX = Path(__file__).parent / "fixtures" / "orch"
_spec = importlib.util.spec_from_file_location("orch_metrics", ROOT / "scripts/orch/metrics.py")
assert _spec is not None and _spec.loader is not None
mx = importlib.util.module_from_spec(_spec)
sys.modules["orch_metrics"] = mx
_spec.loader.exec_module(mx)


@pytest.fixture(scope="module")
def table() -> dict[str, tuple[str, str, str]]:
    rows = mx.compute_rows(mx.load_session(FIX, "sess"), mx.load_state(FIX / "state.json"))
    return {r.metric: (r.value, r.target, r.met) for r in rows}


def test_every_metric_present(table: dict[str, tuple[str, str, str]]) -> None:
    assert list(table) == [
        "Notifications per merged item",
        "Compactions",
        "Peak context (tokens)",
        "Post-compaction context (tokens)",
        "Brief bytes per item",
        "Review spawns per item",
        "Implementer PARTIAL rate",
        "Recovery-agent share",
        "Failed tool calls per agent (worst)",
        "Agents alive > 5 min after final report",
        "Local full suites by role agents",
        "Last merge to PR ready",
        "Operator status questions",
    ]


@pytest.mark.parametrize(
    ("metric", "expected"),
    [
        ("Notifications per merged item", ("1.5", "<= 6", "yes")),
        ("Compactions", ("1", "<= 1", "yes")),
        ("Peak context (tokens)", ("2000", "-", "-")),
        ("Post-compaction context (tokens)", ("600", "-", "-")),
        ("Brief bytes per item", ("70.5 (141 B / 2 items)", "-", "-")),
        ("Review spawns per item", ("1.0 (tier 1: 1, tier 2: 1)", "<= 0.6", "no")),
        ("Implementer PARTIAL rate", ("50% (1/2)", "<= 10%", "no")),
        ("Recovery-agent share", ("33% (2/6)", "-", "-")),
        ("Failed tool calls per agent (worst)", ("20.0% (a1: 1/5)", "<= 2%", "no")),
        ("Agents alive > 5 min after final report", ("1", "0", "no")),
        ("Local full suites by role agents", ("2", "0", "no")),
        ("Last merge to PR ready", ("45 min", "<= 120 min", "yes")),
        ("Operator status questions", ("1", "0", "no")),
    ],
)
def test_metric_value(
    table: dict[str, tuple[str, str, str]], metric: str, expected: tuple[str, str, str]
) -> None:
    assert table[metric] == expected


def test_render_markdown_table() -> None:
    rows = mx.compute_rows(mx.load_session(FIX, "sess"), mx.load_state(FIX / "state.json"))
    lines = mx.render(rows).splitlines()
    assert lines[0] == "| Metric | Value | Target | Met |"
    assert lines[1] == "|---|---|---|---|"
    assert lines[2] == "| Notifications per merged item | 1.5 | <= 6 | yes |"
    assert len(lines) == 2 + 13


def test_without_ledger_per_item_metrics_are_na() -> None:
    rows = {r.metric: r.value for r in mx.compute_rows(mx.load_session(FIX, "sess"), None)}
    assert rows["Notifications per merged item"] == "n/a"
    assert rows["Brief bytes per item"] == "n/a"
    assert rows["Review spawns per item"] == "n/a (2 spawns)"
    assert rows["Last merge to PR ready"] == "n/a"
    assert rows["Compactions"] == "1"


def test_status_question_ignores_notifications_and_long_text() -> None:
    records = [
        {
            "type": "user",
            "message": {"role": "user", "content": "<task-notification>status</task-notification>"},
        },
        {"type": "user", "message": {"role": "user", "content": "status? " + "x" * 600}},
        {"type": "user", "isMeta": True, "message": {"role": "user", "content": "status"}},
        {
            "type": "user",
            "message": {"role": "user", "content": [{"type": "text", "text": "Done?"}]},
        },
    ]
    assert mx.status_questions(records) == 1


def test_main_prints_table_and_writes_nothing(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    before = sorted(p.name for p in FIX.rglob("*"))
    rc = mx.main(["sess", "--projects-dir", str(FIX), "--state", str(FIX / "state.json")])
    out = capsys.readouterr().out
    assert rc == 0
    assert out.startswith("| Metric | Value | Target | Met |")
    assert sorted(p.name for p in FIX.rglob("*")) == before


def test_main_unknown_session_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    assert mx.main(["nope", "--projects-dir", str(FIX)]) == 2
    assert "not found" in capsys.readouterr().err
