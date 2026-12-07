"""agent_guard leftovers of the #200 run (T-OR25): fail-closed dispatch, gh alias, python sleep,
and the Python 3.9 floor of the hook scripts."""

from __future__ import annotations

import ast
import importlib.util
import json
import shutil
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("agent_guard", ROOT / "scripts/ci/agent_guard.py")
assert _spec is not None and _spec.loader is not None
guard = importlib.util.module_from_spec(_spec)
sys.modules["agent_guard"] = guard
_spec.loader.exec_module(guard)

FRESH = guard.AgentState()


def _deny(command: str, background: bool = False) -> str | None:
    reason: str | None = guard.decide_pre("implementer", command, background, FRESH).reason
    return reason


def test_unreadable_workflows_deny_dispatch(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken() -> frozenset[str]:
        raise UnicodeDecodeError("utf-8", b"\xff", 0, 1, "bad byte")

    monkeypatch.setattr(guard, "allowed_workflows", broken)
    assert guard.raw_run_control("gh workflow run pr.yml") == guard.DISPATCH_REASON

    def missing() -> frozenset[str]:
        raise OSError("no workflows dir")

    monkeypatch.setattr(guard, "allowed_workflows", missing)
    assert guard.raw_run_control("gh workflow run pr.yml") == guard.DISPATCH_REASON


def test_readable_workflows_still_allow_pr_dispatch() -> None:
    assert guard.raw_run_control("gh workflow run e2e.yml --ref wi/x/T-1") is None
    assert guard.raw_run_control("gh workflow run drill.yml") == guard.DISPATCH_REASON


@pytest.mark.parametrize(
    "command",
    [
        "gh alias set rw 'run watch'",
        "gh alias import aliases.yml",
        "gh -R o/r alias set x 'pr view'",
        "FOO=1 gh alias set x y",
        "bash -c 'gh alias set x y'",
        "gh rw 123",
        "gh frobnicate",
    ],
)
def test_gh_alias_and_unknown_commands_are_denied(command: str) -> None:
    reason = _deny(command)
    assert reason is not None
    assert "`gh run view <id> --json conclusion,headSha`" in reason
    assert guard.decide_pre(None, command, False, FRESH).reason is None  # role agents only


@pytest.mark.parametrize(
    "command",
    [
        "gh pr view 1",
        "gh run view 5 --json conclusion,headSha",
        "gh alias list",
        "gh --version",
        "gh -R o/r issue view 458",
        "echo gh frobnicate",
        "git commit -m 'gh rw'",
    ],
)
def test_gh_lookalikes_pass(command: str) -> None:
    assert _deny(command) is None


@pytest.mark.parametrize(
    "command",
    [
        'python -c "import time; time.sleep(120)"',
        "python3 -c 'import time\ntime.sleep(60)'",
        'uv run python -c "import time; time.sleep(300)"',
        "python3 -c \"import subprocess; subprocess.run(['sleep', '1']); "
        "import os; os.system('sleep 90')\"",
        "python3 -c \"import subprocess; subprocess.run('sleep 600', shell=True)\"",
    ],
)
def test_python_sleep_is_a_foreground_wait(command: str) -> None:
    assert _deny(command) == guard.WAIT_REASON
    assert _deny(command, background=True) is None


@pytest.mark.parametrize(
    "command",
    [
        'python -c "print(1)"',
        'python3 -c "import time; time.sleep(1)"',
        'uv run python -c "import time; time.sleep(59)"',
        "python3 -c \"import os; os.system('sleep 5')\"",
        'python3 -c "import time; time.sleep(0.5)"',
    ],
)
def test_python_lookalikes_pass(command: str) -> None:
    assert _deny(command) is None


HOOK_SCRIPTS = [
    "scripts/ci/agent_guard.py",
    "scripts/ci/drill_gate.py",
    "scripts/orch/watch.py",
    "scripts/orch/ledger.py",
]


@pytest.mark.parametrize("rel", HOOK_SCRIPTS)
def test_hook_scripts_parse_and_import_on_python_39(rel: str) -> None:
    tree = ast.parse((ROOT / rel).read_text(), feature_version=(3, 9))
    for node in tree.body:
        if isinstance(node, ast.Import):
            assert "tomllib" not in [a.name for a in node.names], rel
        if isinstance(node, ast.ImportFrom):
            assert node.module != "tomllib", rel
            assert "UTC" not in [a.name for a in node.names], rel
            assert node.module != "yaml", rel
        if isinstance(node, ast.Import):
            assert "yaml" not in [a.name for a in node.names], rel


@pytest.mark.parametrize(
    "code",
    [
        "from time import sleep; sleep(90)",
        "import time as t; t.sleep(60)",
        "import time; time.sleep(1e3)",
        "import time; time.sleep(120.0)",
        "import time; time.sleep(60*5)",
        "import asyncio; asyncio.run(asyncio.sleep(300))",
    ],
)
def test_python_sleep_spellings_are_waits(code: str) -> None:
    assert _deny(f'python3 -c "{code}"') == guard.WAIT_REASON


@pytest.mark.parametrize(
    "code",
    ["from time import sleep; sleep(5)", "import time as t; t.sleep(59.9)", "x = 60 * 5"],
)
def test_python_short_sleep_spellings_pass(code: str) -> None:
    assert _deny(f'python3 -c "{code}"') is None


# pr_green.py is not in HOOK_SCRIPTS: drill_gate loads it in a try block; an ImportError (no
# tomllib on 3.9) leaves pr_green None and the gate refuses
# (test_drill_gate_refuses_without_pr_green).
_HOOK_FILES = [ROOT / rel for rel in HOOK_SCRIPTS]


@pytest.mark.parametrize("path", _HOOK_FILES, ids=lambda p: p.name)
def test_no_runtime_310_constructs(path: Path) -> None:
    for node in ast.walk(ast.parse(path.read_text(), feature_version=(3, 9))):
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") in {
            "isinstance",
            "issubclass",
        }:
            second = node.args[1] if len(node.args) > 1 else None
            assert not (isinstance(second, ast.BinOp) and isinstance(second.op, ast.BitOr)), (
                f"{path.name}:{node.lineno} `X | Y` in isinstance fails on 3.9"
            )
        assert type(node).__name__ != "Match", f"{path.name}: match statement"


def _python39() -> str | None:
    for candidate in ("/usr/bin/python3", shutil.which("python3.9") or ""):
        if not candidate or not Path(candidate).exists():
            continue
        out = subprocess.run(  # noqa: S603 - fixed interpreter probe
            [candidate, "-c", "import sys;print(sys.version_info[:2] == (3, 9))"],
            capture_output=True,
            text=True,
            check=False,
        ).stdout.strip()
        if out == "True":
            return candidate
    return None


def test_pre_tool_denies_under_python_39(tmp_path: Path) -> None:
    python39 = _python39()
    if python39 is None:
        pytest.skip("no Python 3.9 interpreter")
    payload = {
        "agent_type": "implementer",
        "tool_name": "Bash",
        "tool_input": {"command": "gh w 1"},
        "session_id": "py39",
        "agent_id": "py39",
        "cwd": str(tmp_path),
    }
    proc = subprocess.run(  # noqa: S603 - fixed interpreter and repo script
        [python39, str(ROOT / "scripts/ci/agent_guard.py"), "pre-tool"],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=False,
        env={"PATH": "/usr/bin:/bin", "TMPDIR": str(tmp_path), "CLAUDE_PROJECT_DIR": str(ROOT)},
    )
    out = json.loads(proc.stdout)
    assert out["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert out["hookSpecificOutput"]["permissionDecisionReason"].startswith(
        "agent_guard: `gh w` is not a known gh command"
    )


def test_drill_gate_refuses_without_pr_green(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    spec = importlib.util.spec_from_file_location("drill_gate_t", ROOT / "scripts/ci/drill_gate.py")
    assert spec is not None and spec.loader is not None
    gate = importlib.util.module_from_spec(spec)
    sys.modules["drill_gate_t"] = gate
    spec.loader.exec_module(gate)
    monkeypatch.setattr(gate, "pr_green", None)
    calls: list[list[str]] = []

    def runner(argv: Sequence[str]) -> str:
        calls.append(list(argv))
        if argv[:3] == ["gh", "run", "list"]:
            return "[]"
        if argv[:2] == ["git", "rev-parse"]:
            return "a" * 40
        return json.dumps({"headRefName": "b", "headRefOid": "a" * 40, "state": "OPEN"})

    assert gate.main(["5", "--yes"], runner=runner, workflows=["drill.yml"]) == 1
    assert capsys.readouterr().out.startswith("REFUSED: cannot decide")
    assert not any(c[:3] == ["gh", "workflow", "run"] for c in calls)
