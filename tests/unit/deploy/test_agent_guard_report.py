"""agent_guard subagent-stop checks each role agent's final report block (T-OR08, ADR-0178)."""

from __future__ import annotations

import importlib.util
import io
import json
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("agent_guard", ROOT / "scripts/ci/agent_guard.py")
assert _spec is not None and _spec.loader is not None
guard = importlib.util.module_from_spec(_spec)
sys.modules["agent_guard"] = guard
_spec.loader.exec_module(guard)

BLOCKS = {
    "implementer": (
        "STATUS: DONE\nBRANCH: wi/m/T-1\nSHA: abc123\nSTEPS:\n  1. do -> x rc=0\n"
        "CHECKS: x rc=0\nE2E: none\nSEARCHED/REUSED/NEW_HELPER: a; b; none\n"
        "ALLOWLISTS: none\nLEFT: none\nQUESTIONS: none\n"
    ),
    "reviewer": (
        "VERDICT: MERGE\nITEM: T-1  BRANCH: wi/m/T-1  SHA: abc\nCHECK_ITEM: rc=0; FAIL: none\n"
        "E2E: none\nAUDIT: n/a\nFINDINGS:\n  - none\nCHECKS: x rc=0\n"
    ),
    "tester": (
        "STATUS: GREEN\nWAVE: w1  BASE: a  HEAD: b\nRUNS: test-changed rc=0 (1/0/0)\n"
        "FAILURES:\n  - none\nLOCK: released\n"
    ),
    "visual-auditor": (
        "STATUS: CLEAN\nBRANCH: wi/m/T-1  SHA: abc\nROUTES: / x 1440\n"
        "DIAGNOSTICS: horizontalScroll=0\nSTEP_3B: ok\nFINDINGS:\n  - none\n"
        "RECORD: docs/audits/x.md\nLOCK: released\n"
    ),
    "scribe": (
        "STATUS: DONE\nBRANCH: wi/m/T-1\nSHA: abc\nSTEPS:\n  1. f: x -> ok\n"
        "CHECKS: git diff rc=0\nLEFT: none\nQUESTIONS: none\n"
    ),
    "explorer": "STATUS: DONE\nANSWERS:\n  Q1: yes (a:1)\nSEARCHED: q\nUNKNOWN: none\n",
}
ENUM_KEY = {r: ("VERDICT" if r == "reviewer" else "STATUS") for r in BLOCKS}


@pytest.fixture(autouse=True)
def _tmp_state(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))


def _payload(role: str | None, message: str, active: bool = False) -> dict[str, object]:
    return {
        "session_id": "s1",
        "agent_id": "a1",
        "agent_type": role,
        "last_assistant_message": f"work done\n{message}",
        "stop_hook_active": active,
    }


def _saved_path() -> Path:
    return Path(tempfile.gettempdir()) / "agent-guard/s1/report-a1.json"


@pytest.mark.parametrize("role", sorted(BLOCKS))
def test_valid_block_passes_and_is_saved(role: str) -> None:
    assert guard.run_subagent_stop(_payload(role, BLOCKS[role] + "short prose\n")) is None
    saved = json.loads(_saved_path().read_text())
    assert saved["role"] == role
    key = ENUM_KEY[role]
    expected = BLOCKS[role].split(f"{key}: ")[1].split("\n")[0]
    assert saved["fields"][key] == expected
    assert set(saved["fields"]) == set(guard.REPORT_SCHEMA[role]["keys"])


@pytest.mark.parametrize("role", sorted(BLOCKS))
def test_missing_key_blocks_with_template(role: str) -> None:
    key = guard.REPORT_SCHEMA[role]["keys"][-1]
    kept = [ln for ln in BLOCKS[role].splitlines() if not ln.startswith(f"{key}:")]
    out = guard.run_subagent_stop(_payload(role, "\n".join(kept)))
    assert out is not None and out["decision"] == "block"
    assert f"missing {key}" in out["reason"]
    assert guard.REPORT_SCHEMA[role]["keys"][0] + ":" in out["reason"]
    assert guard.run_subagent_stop(_payload(role, "\n".join(kept), active=True)) is None
    assert not _saved_path().exists()


@pytest.mark.parametrize("role", sorted(BLOCKS))
def test_bad_enum_blocks(role: str) -> None:
    key = ENUM_KEY[role]
    bad = BLOCKS[role].replace(f"{key}: ", f"{key}: MAYBE ", 1)
    out = guard.run_subagent_stop(_payload(role, bad))
    assert out is not None and f"bad {key}" in out["reason"]
    assert guard.run_subagent_stop(_payload(role, bad, active=True)) is None


@pytest.mark.parametrize("role", sorted(BLOCKS))
def test_enum_template_alternatives_block(role: str) -> None:
    key = ENUM_KEY[role]
    options = " | ".join(guard.REPORT_SCHEMA[role]["enums"][key])
    bad = BLOCKS[role].replace(f"{key}: ", f"{key}: {options} #", 1)
    assert guard.run_subagent_stop(_payload(role, bad)) is not None


def test_prose_over_15_lines_blocks() -> None:
    prose = "\n".join(f"line {i}" for i in range(16))
    out = guard.run_subagent_stop(_payload("implementer", BLOCKS["implementer"] + prose))
    assert out is not None and "15" in out["reason"]
    ok = "\n".join(f"line {i}" for i in range(15))
    assert guard.run_subagent_stop(_payload("implementer", BLOCKS["implementer"] + ok)) is None


def test_active_stop_logs_only_and_saves_nothing() -> None:
    assert guard.run_subagent_stop(_payload("scribe", "no block here", active=True)) is None
    assert not _saved_path().exists()


def test_non_role_agent_type_is_ignored() -> None:
    assert guard.run_subagent_stop(_payload("general-purpose", "nothing")) is None
    assert guard.run_subagent_stop(_payload(None, "nothing")) is None


def test_falls_back_to_transcript(tmp_path: Path) -> None:
    record = {
        "type": "assistant",
        "message": {"content": [{"type": "text", "text": BLOCKS["explorer"]}]},
    }
    transcript = tmp_path / "t.jsonl"
    transcript.write_text(json.dumps(record) + "\n")
    payload = _payload("explorer", "")
    del payload["last_assistant_message"]
    payload["agent_transcript_path"] = str(transcript)
    assert guard.run_subagent_stop(payload) is None
    assert json.loads(_saved_path().read_text())["role"] == "explorer"


def test_main_malformed_payload_fails_open(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for raw in ("{not json", "[]", ""):
        monkeypatch.setattr(sys, "stdin", io.StringIO(raw))
        assert guard.main(["agent_guard.py", "subagent-stop"]) == 0
    assert capsys.readouterr().out == ""


def test_main_prints_block_json(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(_payload("scribe", "nope"))))
    assert guard.main(["agent_guard.py", "subagent-stop"]) == 0
    assert json.loads(capsys.readouterr().out)["decision"] == "block"


def _agent_report(role: str) -> list[str]:
    text = (ROOT / f".claude/agents/{role}.md").read_text()
    return text.split("## Report", 1)[1].split("```")[1].splitlines()


def sync_problems(role: str, schema: dict[str, Any]) -> list[str]:
    """Differences between a role's schema and the key list in its agent file."""
    lines = _agent_report(role)
    file_keys: set[str] = set()
    for line in lines:
        if not line[:1].isspace():
            file_keys.update(re.findall(r"(?:^|  )([A-Z][A-Z_0-9/]*):", line))
    problems = []
    if file_keys != set(schema["keys"]):
        problems.append(f"keys differ: file {sorted(file_keys)} schema {sorted(schema['keys'])}")
    for key, values in schema["enums"].items():
        line = next((ln for ln in lines if ln.startswith(f"{key}:")), "")
        found = {v.strip() for v in line.split(":", 1)[1].split("|")} if line else set()
        if key not in schema["keys"] or found != set(values):
            problems.append(f"enum {key} differs")
    return problems


@pytest.mark.parametrize("role", sorted(BLOCKS))
def test_schema_matches_agent_file(role: str) -> None:
    assert sync_problems(role, guard.REPORT_SCHEMA[role]) == []


@pytest.mark.parametrize("role", sorted(BLOCKS))
def test_sync_check_detects_a_removed_key(role: str) -> None:
    schema = guard.REPORT_SCHEMA[role]
    for key in schema["keys"]:
        cut = {**schema, "keys": [k for k in schema["keys"] if k != key]}
        assert sync_problems(role, cut), f"{role}: dropping {key} went unnoticed"


def test_schema_roles_are_the_guard_roles() -> None:
    assert set(guard.REPORT_SCHEMA) == set(guard.ROLES)


def test_settings_wires_subagent_stop() -> None:
    hooks = json.loads((ROOT / ".claude/settings.json").read_text())["hooks"]["SubagentStop"]
    command = hooks[0]["hooks"][0]["command"]
    assert command.endswith('agent_guard.py" subagent-stop')
