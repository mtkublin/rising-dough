"""agent_guard: role agents never watch CI (ADR-0177 §2, T-OR04); quoted text is not a wait."""

from __future__ import annotations

import importlib.util
import re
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
HEREDOC_COMMIT = "git commit -F - <<'EOF'\nfix\n\nsleep 300 and gh run watch 7\nEOF"


def _reason(role: str | None, command: str, background: bool = False) -> str | None:
    reason: str | None = guard.decide_pre(role, command, background, FRESH).reason
    return reason


@pytest.mark.parametrize("role", sorted(guard.ROLES))
@pytest.mark.parametrize("background", [False, True])
def test_gh_run_watch_is_denied_for_every_role(role: str, background: bool) -> None:
    reason = _reason(role, "gh run watch 123 --exit-status", background)
    assert reason == guard.CI_WATCH_REASON
    assert reason is not None
    assert re.search(r"`gh run view <id> --json conclusion,headSha`$", reason)


def test_gh_run_watch_in_a_chain_is_denied() -> None:
    assert _reason("implementer", "git push && gh run watch 9", True) == guard.CI_WATCH_REASON


def test_main_thread_may_watch() -> None:
    assert _reason(None, "gh run watch 123") is None


@pytest.mark.parametrize(
    "command",
    [
        'git commit -m "sleep 60 then gh run watch"',
        "git commit -m 'do not gh run watch 5'",
        HEREDOC_COMMIT,
    ],
)
def test_quoted_text_is_not_a_wait(command: str) -> None:
    assert _reason("implementer", command) is None


def test_foreground_sleep_still_denied() -> None:
    assert _reason("implementer", "sleep 60") == guard.WAIT_REASON
    assert _reason("implementer", "sleep 60", background=True) is None
    assert _reason("implementer", 'git commit -m "x"; sleep 60') == guard.WAIT_REASON


@pytest.mark.parametrize(
    "command",
    [
        'bash -c "sleep 600"',
        "sh -c 'gh run watch 1'",
        'eval "sleep 300"',
        "timeout 900 bash -c 'until x; do sleep 30; done'",
        "bash -c 'sleep 60'",
        "ssh h 'sleep 100'",
        "bash -c 'gh run watch 1' &",
    ],
)
def test_wrapped_waits_and_watches_are_denied(command: str) -> None:
    assert _reason("implementer", command) is not None
    watch = "watch" in command
    assert (_reason("implementer", command, True) == guard.CI_WATCH_REASON) is watch


def test_escaped_quotes_in_python_c_are_not_a_run() -> None:
    command = 'python3 -c "print(\\"uv run pytest .\\")"'
    assert guard.run_kind(command) is None
    assert _reason("implementer", command) is None


@pytest.mark.parametrize(
    "command",
    [
        "git -c alias.x='!sleep 600' x",
        "git -c core.pager='sleep 100' log",
        'echo "$(sleep 100)"',
        "python3 -c \"import os; os.system('sleep 600')\"",
        'git commit -m "$(sleep 100)"',
        'git commit -m "`sleep 100`"',
    ],
)
def test_executing_quotes_are_still_waits(command: str) -> None:
    assert _reason("implementer", command) == guard.WAIT_REASON


@pytest.mark.parametrize(
    "command",
    [
        'git commit -m "sleep 600"',
        'git commit -am "sleep 600"',
        'git commit --message="gh run watch 1"',
        'gh pr comment 1 -b "gh run watch"',
        'gh pr create --title "sleep 90" --body "gh run watch 1"',
    ],
)
def test_message_option_values_are_data(command: str) -> None:
    assert _reason("implementer", command) is None
