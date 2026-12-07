"""agent_guard: `cd X && git ...` is denied with the exact `git -C` rewrite (T-OR06)."""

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


def _reason(role: str | None, command: str) -> str | None:
    reason: str | None = guard.decide_pre(role, command, False, FRESH).reason
    return reason


def _expected(command: str) -> str:
    return str(guard.CD_GIT_REASON.format(command=command))


def _backticked(reason: str) -> str:
    found = re.search(r"`([^`]+)`$", reason)
    assert found is not None
    return found.group(1)


REWRITES = [
    ("cd /a/b && git status", "git -C /a/b status"),
    ("cd /a/b; git log --oneline -3", "git -C /a/b log --oneline -3"),
    (
        'cd "/a b" && git add -A && git commit -m "x y"',
        'git -C "/a b" add -A && git -C "/a b" commit -m "x y"',
    ),
    ("cd /P && git status | head", "git -C /P status | head"),
    ("cd /P && git log -3 | grep fix | wc -l", "git -C /P log -3 | grep fix | wc -l"),
    ("cd /P && GIT_DIR=x git status", "GIT_DIR=x git -C /P status"),
]


@pytest.mark.parametrize(("command", "rewritten"), REWRITES)
def test_rewrite_round_trips_to_an_allowed_command(command: str, rewritten: str) -> None:
    reason = _reason("implementer", command)
    assert reason is not None
    assert _backticked(reason) == rewritten
    assert _reason("implementer", _backticked(reason)) is None


@pytest.mark.parametrize("command", ["cd - && git status", "cd && git status", "cd -P && git log"])
def test_unusable_cd_target_gets_a_generic_reason(command: str) -> None:
    reason = _reason("implementer", command)
    assert reason is not None
    assert reason == guard.CD_GIT_GENERIC_REASON
    assert _backticked(reason) == "git -C <abs path> <args>"


@pytest.mark.parametrize(
    ("command", "rewritten"),
    [
        ("cd /a/b && git status", "git -C /a/b status"),
        ("cd /a/b; git log --oneline -3", "git -C /a/b log --oneline -3"),
        (
            'cd "/a b" && git add -A && git commit -m "x y"',
            'git -C "/a b" add -A && git -C "/a b" commit -m "x y"',
        ),
    ],
)
def test_cd_git_is_denied_with_exact_rewrite(command: str, rewritten: str) -> None:
    assert _reason("implementer", command) == _expected(rewritten)


def test_reason_template_ends_with_backticked_command() -> None:
    reason = _reason("tester", "cd /a/b && git status --short")
    assert reason is not None
    assert reason.endswith("`git -C /a/b status --short`")


def test_non_git_follow_up_is_not_this_rule() -> None:
    assert _reason("implementer", "cd x && uv run pytest tests/unit/x.py -q") is None
    assert _reason("implementer", "cd x && git status && ls") is None


def test_heredoc_commit_reason_says_use_commit_file() -> None:
    command = "cd /a/b && git commit -F - <<'EOF'\nfix it\nEOF"
    reason = _reason("implementer", command)
    assert reason == guard.CD_GIT_HEREDOC_REASON.format(path="/a/b")
    assert reason is not None
    assert reason.endswith("`git -C /a/b commit -F <file>`")


def test_main_thread_and_git_dash_c_allowed() -> None:
    assert _reason(None, "cd /a/b && git status") is None
    assert _reason("implementer", "git -C /a status") is None
