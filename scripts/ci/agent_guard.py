"""Claude Code hook guard for orchestrated runs (ADR-0150 amendment 2026-11-25, T-Q331).

Two modes, wired in ``.claude/settings.json``; the hook JSON arrives on stdin.

``pre-tool`` (PreToolUse, Bash): acts only when ``agent_type`` is one of the six role agents
(``.claude/agents/``). Denies, with a reason the agent sees: out-of-scope test runs per role,
``-n auto``, foreground waits, local e2e runs past the implementer budget, and heavy work past the
role's runtime budget. For every session, raw ``gh run cancel`` and drill dispatch are denied
(T-OR12); otherwise the main thread and other agents pass untouched.

``stop`` (Stop): acts only in a session that loaded the ``orchestrator-mode`` skill. Refuses, once,
a stop whose last message has no ``RUN-STATE:`` line. While the ledger run is active (phase not
``done``, T-OA05) it also refuses, on every try, a stop with no live wake source (the payload's
``background_tasks`` and ``session_crons`` both empty), RUN-STATE ``question``/``blocked`` and
operator-waiting text, except a prod-approval wait with a live wake source. In the same state
``pre-tool`` denies the session's ``AskUserQuestion`` calls; all are allowed once the run is done.

The decisions are pure functions; ``main`` does the I/O. Any error allows the call (fail open):
a broken guard must never stop every agent. Command matching is a guardrail, not a security
boundary.

``subagent-stop`` (SubagentStop): checks a role agent's final report block against
``REPORT_SCHEMA``; blocks once with the template, saves the parsed block when valid.

Usage: agent_guard.py pre-tool|stop|subagent-stop   (hook JSON on stdin)
"""

from __future__ import annotations

import ast
import importlib.util
import json
import os
import re
import shlex
import sys
import tempfile
import time
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

ROLES = frozenset({"implementer", "reviewer", "tester", "visual-auditor", "scribe", "explorer"})
# Extra types the orchestrator may dispatch; they get no role budget or Bash rules (T-LU30).
DISPATCH_EXTRA = frozenset({"ui-reviewer", "handoff-builder", "fork"})

# Final-report schema per role (T-OR08). Keys and enums mirror the "Report" section of
# .claude/agents/<role>.md; test_agent_guard_report.py fails when the two drift.
REPORT_PROSE_MAX = 15
REPORT_SCHEMA: dict[str, dict[str, Any]] = {
    "implementer": {
        "keys": [
            "STATUS",
            "BRANCH",
            "SHA",
            "STEPS",
            "CHECKS",
            "E2E",
            "SEARCHED/REUSED/NEW_HELPER",
            "ALLOWLISTS",
            "LEFT",
            "QUESTIONS",
        ],
        "enums": {"STATUS": ("DONE", "PARTIAL", "BLOCKED")},
    },
    "reviewer": {
        "keys": [
            "VERDICT",
            "ITEM",
            "BRANCH",
            "SHA",
            "CHECK_ITEM",
            "E2E",
            "AUDIT",
            "FINDINGS",
            "CHECKS",
        ],
        "enums": {"VERDICT": ("MERGE", "RETURN")},
    },
    "tester": {
        "keys": ["STATUS", "WAVE", "BASE", "HEAD", "RUNS", "FAILURES", "LOCK"],
        "enums": {"STATUS": ("GREEN", "RED", "BLOCKED")},
    },
    "visual-auditor": {
        "keys": [
            "STATUS",
            "BRANCH",
            "SHA",
            "ROUTES",
            "DIAGNOSTICS",
            "STEP_3B",
            "FINDINGS",
            "RECORD",
            "LOCK",
        ],
        "enums": {"STATUS": ("CLEAN", "FINDINGS", "BLOCKED")},
    },
    "scribe": {
        "keys": ["STATUS", "BRANCH", "SHA", "STEPS", "CHECKS", "LEFT", "QUESTIONS"],
        "enums": {"STATUS": ("DONE", "PARTIAL", "BLOCKED")},
    },
    "explorer": {
        "keys": ["STATUS", "ANSWERS", "SEARCHED", "UNKNOWN"],
        "enums": {"STATUS": ("DONE", "PARTIAL")},
    },
}
BUDGET_MIN = {
    "implementer": 60,
    "tester": 60,
    "visual-auditor": 45,
    "reviewer": 30,
    "scribe": 20,
    "explorer": 20,
}
E2E_LOCAL_BUDGET = (
    4  # local e2e-file runs per implementer, then the pr.yml run on the pushed branch
)
IDLE_CAP_S = 15 * 60  # an idle gap counts at most this much active time
MAX_FG_SLEEP_S = 30
MAX_WORKERS = 2
SMALL_DIRS = ("tests/architecture", "tests/ui_map")  # cheap directory runs, treated as files
STATE_DIR = "agent-guard"
SKILL_MARKER = "Base directory for this skill:"
ORCHESTRATOR_SKILL = "/.claude/skills/orchestrator-mode"
TAIL_BYTES = 2_000_000

# Test-run kinds, worst first.
FULL, E2E_SUITE, DIR, E2E_FILE, FILE = "full", "e2e-suite", "dir", "e2e-file", "file"
_RANK = (FULL, E2E_SUITE, DIR, E2E_FILE, FILE)
_FULL_RECIPES = frozenset({"test", "test-changed", "test-fast", "ci", "mutate"})
_E2E_SUITE_RECIPES = frozenset({"test-e2e-browsers", "visual", "visual-update", "test-visual"})
_FILE_RECIPES = frozenset({"guards"})
_VALUE_OPTS = frozenset(
    {
        "-k", "-m", "-p", "-n", "-c", "-o", "-W", "--maxfail", "--deselect", "--ignore",
        "--rootdir", "--override-ini", "--junitxml", "--basetemp", "--db", "--e2e-browser",
        "--tb", "--durations", "--cov", "--cov-report", "--numprocesses", "--dist",
    }
)  # fmt: skip
_NON_RUNNERS = frozenset(
    {
        "rg", "grep", "egrep", "fgrep", "git", "cat", "ls", "echo", "sed", "awk", "head", "tail",
        "find", "printf", "gh", "wc", "less", "more", "diff", "cp", "mv", "rm", "mkdir", "touch",
        "cd", "test", "which", "type", "stat", "file", "tee", "sort", "uniq", "cut", "tr", "jq",
        "bat", "fd", "tree", "date", "pwd", "basename", "dirname", "realpath", "readlink",
    }
)  # fmt: skip
_ENV = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
_HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
_REDIR = re.compile(r"^(?:\d*|&)(?:>>?|<)(?P<target>.*)$")
_OUT_REDIR = re.compile(r"^(?:\d*|&)>>?(?P<target>.*)$")
_LOOP_WAIT = re.compile(r"\b(until|while)\b.*?\bdo\b.*?\bsleep\b", re.S)
_PROC_LOOP = re.compile(
    r"\b(?:until|while)\b(?P<cond>(?:(?!\bdo\b).)*?\b(?:pgrep|pkill|ps)\b(?:(?!\bdo\b).)*)\bdo\b.*?\bsleep\b",
    re.S,
)
_SLEEP = re.compile(r"\bsleep\s+(\d+)")
_GH_WATCH = re.compile(r"\bgh\s+run\s+watch\b")
_MESSAGE_OPT = re.compile(r"^(?:--message|--body|--title|-[A-Za-z]*[mbt])$")
_MESSAGE_EQ = re.compile(r"^(--message|--body|--title)=(.*)$", re.S)
_LOCK = re.compile(r"\bmkdir\s+(-p\s+)?\S*\.lock\b")
_AUDIT = re.compile(r"audit_frontend\.py|\bplaywright\b")
_RETIRED = re.compile(
    r"^docs/(?:runs/.*"
    r"|plans/(?:.*/)?(?:HANDOFF[^/]*\.md|operator-decisions-[^/]*\.md"
    r"|operator-options[^/]*|operator-review-[^/]*\.md))$"
)
WRITE_TOOLS = frozenset({"Write", "Edit", "NotebookEdit"})
RETIRED_REASON = (
    "{path} is a retired doc generator output (run logs, HANDOFF, operator-decisions, "
    "operator-options, operator-review). Put the content in the plan's parent issue Status "
    "section or the PR description; decisions go to an ADR amendment "
    "(docs-structure ADR, lean generators). Allowed: `gh pr edit <n> --body-file <file>`"
)
RUN_STATE = re.compile(
    r"^RUN-STATE: (?:waiting|question|blocked|paused|done)"
    r" merged=\d+ in-flight=\d+ queued=\d+ blocked=\d+ questions=\d+(?!\d)",
    re.M,
)

ASK_REASON = (
    "agent_guard: no-interruption lock: during a run the orchestrator never calls AskUserQuestion "
    "(SKILL.md Human contract). Take the option you would recommend, record it with "
    "`just orch decision add` and in the PR's 'Decisions and questions', keep dispatching, and ask "
    "once at the finish. Park the question with `just orch question add`"
)
_PRECEDENCE = (
    "apply the precedence rule: decide the recommended option, record it with "
    "`just orch decision add` and in the PR's 'Decisions and questions', file a follow-up issue "
    "the operator can use to override it, and keep dispatching"
)
QUESTION_STATE_REASON = (
    "agent_guard: no-interruption lock: a turn mid-run must not wait on the operator "
    "(RUN-STATE `question`/`blocked` or text asking for an answer). Only the GitHub `prod` "
    "approval click, prod instance data and a denied action with no allowed alternative may wait, "
    "and then only with a live wake source. Otherwise " + _PRECEDENCE + ". Allowed: "
    "`just orch decision add`"
)
NO_WAKE_REASON = (
    "agent_guard: no live wake source: no background task and no session cron will re-invoke you, "
    "so ending the turn stalls the run. Do the next step now, " + _PRECEDENCE + ", or start a "
    "wake source (a recurring session cron, or in the background): "
    "`just orch-watch --run <run> --branch <work branch>`"
)
OPERATOR_WAIT = re.compile(
    r"your (?:a|b|go|answer|choice|call)\b|awaiting operator|needs your|waits on your",
    re.I,
)
PROD_APPROVAL = re.compile(r"\bprod\b.{0,40}approv|approv\w*.{0,40}\bprod\b", re.I | re.S)
RUN_STATE_WAITS = re.compile(r"^RUN-STATE: (?:question|blocked)\b", re.M)

WAIT_REASON = (
    "agent_guard: foreground waits are not allowed for role agents (ADR-0150 am. 2026-11-25 §2). "
    "Run the wait or watch with run_in_background: true; you are re-invoked "
    "when it exits. This avoids the 10-minute Bash cap and keeps the lock queue moving. "
    "Allowed, with run_in_background: true: "
    "`until gh run view <run-id> --json conclusion --jq .conclusion | grep -q .; do sleep 20; done`"
)
PROC_WAIT_REASON = (
    "agent_guard: a loop that waits on another process by pattern can match itself and never "
    "end (licensing run, 76 stuck shells, #669). Run the command itself, in the foreground or "
    "with run_in_background: true, and wait for its completion notification. "
    "Allowed, with run_in_background: true: "
    "`until gh run view <run-id> --json conclusion --jq .conclusion | grep -q .; do sleep 20; done`"
)
CI_WATCH_REASON = (
    "agent_guard: role agents never watch CI (ADR-0178 §2): report now, the orchestrator's "
    "watcher tracks the run and dispatches the next step. DONE means pushed. To read a run "
    "once, allowed: `gh run view <id> --json conclusion,headSha`"
)
CD_GIT_REASON = (
    "agent_guard: never `cd X && git ...` (T-OR06): the worktree check cannot see the target "
    "directory. Use `git -C <abs path>` and absolute paths. Copy-ready rewrite: `{command}`"
)
CD_WORDS_MAX = 2  # `cd <path>`
CD_GIT_GENERIC_REASON = (
    "agent_guard: never `cd X && git ...` (T-OR06), and this `cd` target cannot be passed to "
    "`-C`. Use an absolute path: `git -C <abs path> <args>`"
)
CD_GIT_HEREDOC_REASON = (
    "agent_guard: never `cd X && git ...` (T-OR06), and a heredoc body cannot be carried into a "
    "rewrite. Write the message to a file and run: `git -C {path} commit -F <file>`"
)
AGENT_REASON = (
    "agent_guard: the orchestrator main thread dispatches only role agents or a fork "
    "(T-OR09, ADR-0178). Use one of: "
    "`subagent_type: implementer|reviewer|tester|visual-auditor|scribe|explorer|ui-reviewer|"
    "handoff-builder|fork`"
)
SKILL_REASON = (
    "agent_guard: load the orchestrator-mode skill before dispatching role agents "
    "(T-OR09, ADR-0178): the run rules and guards depend on it. Load it with: "
    "`Skill(orchestrator-mode)`"
)
WRITE_REASON = (
    "agent_guard: the orchestrator main thread does not edit files in an item worktree "
    "(T-OR09, ADR-0178); only trivial conflict hunks (file has conflict markers) are allowed. "
    "Send the change to the item's agent: `SendMessage to: <implementer> message: <the change>`"
)
LOG_REASON = (
    "agent_guard: the orchestrator main thread never reads full CI logs (T-OR09, ADR-0178): "
    "they flood the context. Read the failing jobs only: "
    "`gh run view <id> --json jobs --jq '.jobs[] | select(.conclusion == \"failure\") | .name'`"
)
WATCH_REASON = (
    "agent_guard: a run watcher is already running (T-OR09, ADR-0178): one watcher per run, "
    "and no sleep polling loops. Its events re-invoke you. Check it with: "
    "`cat ~/.cache/budget-orch/<run>/watch.json`"
)
LOCK_REASON = (
    "agent_guard: no mkdir lock files or lock wait loops (T-OR05, ADR-0178 heavy lock). One call "
    "waits for the lock, runs the command while holding it and frees it when it exits; use it "
    "in a background Bash call when it may wait. Allowed: "
    "`uv run python scripts/ci/heavy.py run --plan <plan> -- <cmd>`"
)
WORKERS_REASON = (
    "agent_guard: pytest with more than 2 workers or -n auto is not allowed (ADR-0150 §6). "
    "Use -p no:xdist for single files; full runs belong to the PR's pr.yml run (pr-gate). "
    "Allowed: `uv run pytest <file> -q --no-cov -p no:xdist`"
)
E2E_BUDGET_REASON = (
    "agent_guard: local e2e budget spent ({n} runs). Commit and push your wi/** branch (a "
    "push runs no CI; the orchestrator opens the PR or dispatches pr.yml), then read the "
    "pr.yml run once; the wave verdict is pr-green. "
    "Allowed: `gh run list --workflow pr.yml --branch <branch> --limit 1`"
)
BUDGET_REASON = (
    "agent_guard: the {role} runtime budget ({minutes} min of active time) is spent. No more "
    "test runs, locks or audits: commit what is green and report now ({report}). "
    "Allowed: `git commit -F <msg file>`"
)
STOP_REASON = (
    "agent_guard: an orchestrator turn must end with one line "
    "'RUN-STATE: <waiting|question|blocked|paused|done> merged=<n> in-flight=<n> queued=<n> "
    "blocked=<n> questions=<n> <free text>' (ADR-0178; the counts are "
    "the `orch status --line` output). If work is unblocked (finished reports to act on, "
    "items to merge or dispatch), do it now instead of stopping. If you wait, use the run "
    "watcher (`just orch-watch --run <run> --branch <work branch>`); its events re-invoke "
    "you. Get the counts with: "
    "`just orch status --line --run <run>`"
)
CANCEL_REASON = (
    "agent_guard: raw `gh run cancel` can kill a run mid terraform apply or teardown and "
    "orphan drill resources (ADR-0099). The wrapper refuses those steps. "
    "Allowed: `just run-cancel <run id>`"
)
DISPATCH_REASON = (
    "agent_guard: raw drill dispatch skips the drill-group, head-sha and pr-green checks "
    "(ADR-0099) and needs the operator's go. The wrapper checks them and prints the command. "
    "Allowed: `just drill-gate <pr>`"
)
ALIAS_REASON = (
    "agent_guard: `gh alias` can rename a denied gh command into one the guard cannot see "
    "(run watch, run cancel, dispatch). Use the full command. Allowed: "
    "`gh run view <id> --json conclusion,headSha`"
)
UNKNOWN_GH_REASON = (
    "agent_guard: `gh {word}` is not a known gh command, so it may be an alias for a denied "
    "one (run watch, run cancel, dispatch). Use the full command. Allowed: "
    "`gh run view <id> --json conclusion,headSha`"
)
PY_SLEEP_REASON = (
    "agent_guard: a python one-liner that sleeps 60 s or more is a foreground wait "
    "(ADR-0150 am. 2026-11-25 §2). Run it with run_in_background: true. Allowed: "
    "`until gh run view <run-id> --json conclusion --jq .conclusion | grep -q .; do sleep 20; done`"
)
_ONE_FILE = "`uv run pytest <file> -q --no-cov -p no:xdist`"
_SCOPE_REASON = {
    FULL: "the full test suite runs in the PR's pr.yml run (pr-gate); run one named file instead: "
    + _ONE_FILE,
    E2E_SUITE: "the e2e/visual suite runs in the PR's pr.yml run (pr-gate), not locally: "
    "`git push -u origin <branch>`",
    DIR: "directory runs belong to the PR's pr.yml run (pr-gate); run a single test file "
    "your brief names: " + _ONE_FILE,
    E2E_FILE: "e2e evidence comes from the pr.yml run on the pushed wi/** branch: "
    "`gh run list --workflow pr.yml --branch <branch> --limit 1`",
}
_REPORT = {
    "implementer": "STATUS: PARTIAL with the rest under LEFT",
    "reviewer": "your verdict with the checks done so far",
    "visual-auditor": "STATUS: BLOCKED with what was audited",
    "tester": "STATUS: BLOCKED with the runs done so far",
}
# Kinds each role may run locally (E2E_FILE for the implementer is also budgeted).
_ALLOWED = {
    "implementer": frozenset({FILE, E2E_FILE}),
    "tester": frozenset(_RANK),
}
_DEFAULT_ALLOWED = frozenset({FILE})


@dataclass(frozen=True)
class AgentState:
    active_s: float = 0.0
    last: float | None = None
    e2e_runs: int = 0


@dataclass(frozen=True)
class Decision:
    reason: str | None  # None allows the call
    counts_e2e: bool = False


def strip_heredocs(command: str) -> str:
    """Drop heredoc bodies: writing a file that mentions pytest is not a test run."""
    out: list[str] = []
    delimiter: str | None = None
    for line in command.split("\n"):
        if delimiter is not None:
            if line.strip() == delimiter:
                delimiter = None
            continue
        out.append(line)
        found = _HEREDOC.search(line)
        if found:
            delimiter = found.group(2)
    return "\n".join(out)


def segments(command: str, pipes: bool = True) -> list[str]:
    """Split on shell operators outside quotes (a newline inside a quoted message is text)."""
    parts: list[str] = []
    buf: list[str] = []
    quote = ""
    i = 0
    while i < len(command):
        ch = command[i]
        nxt = command[i + 1 : i + 2]
        if quote:
            if ch == "\\" and quote == '"':
                buf.append(ch + nxt)
                i += 2
                continue
            if ch == quote:
                quote = ""
        elif ch in "'\"":
            quote = ch
        elif ch == "\\":
            buf.append(ch + nxt)
            i += 2
            continue
        elif ch in ";\n" or (pipes and ch == "|") or (ch == "&" and _splits_amp(command, i)):
            parts.append("".join(buf))
            buf = []
            i += 2 if (ch in "&|" and nxt == ch) else 1
            continue
        buf.append(ch)
        i += 1
    parts.append("".join(buf))
    return [p.strip() for p in parts if p.strip()]


def _splits_amp(command: str, i: int) -> bool:
    """`&&` and a lone `&` split; `>&`, `&>`, `2>&1` are redirects."""
    if command[i + 1 : i + 2] == "&":
        return True
    return command[i - 1 : i] not in ("<", ">") and command[i + 1 : i + 2] != ">"


def _raw_words(segment: str) -> list[str]:
    """Words with their quotes kept, so a quoted `">x"` stays distinguishable from a redirect."""
    words: list[str] = []
    buf: list[str] = []
    quote = ""
    i = 0
    while i < len(segment):
        ch = segment[i]
        if ch == "\\" and quote != "'":  # an escaped quote does not end or start a string
            buf.append(segment[i : i + 2])
            i += 2
            continue
        if quote:
            quote = "" if ch == quote else quote
        elif ch in "'\"":
            quote = ch
        elif ch.isspace():
            if buf:
                words.append("".join(buf))
                buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    if buf:
        words.append("".join(buf))
    return words


def _unquote(word: str) -> str:
    try:
        parts = shlex.split(word)
    except ValueError:
        return word
    return "".join(parts)


def _tokens(segment: str) -> list[str]:
    words = _raw_words(segment)
    while words and _ENV.match(words[0]):
        words = words[1:]
    return [_unquote(w) for w in _drop_redirects(words)]


def _drop_redirects(words: Sequence[str]) -> list[str]:
    """Remove unquoted `>`, `>>`, `<`, `2>&1`, `&>` and their target words (not arguments)."""
    kept: list[str] = []
    skip = False
    for word in words:
        if skip:
            skip = False
            continue
        found = _REDIR.match(word)
        if found is None:
            kept.append(word)
        elif not found.group("target"):
            skip = True  # target is the next word
    return kept


def _pytest_args(tokens: Sequence[str]) -> list[str] | None:
    """Arguments of a pytest run: pytest as a command word, unless the command is a non-runner."""
    words = list(tokens)
    if words and words[0].startswith("("):
        words[0] = words[0].lstrip("(")
        words[-1] = words[-1].rstrip(")")
        words = [w for w in words if w]
    if not words or words[0] in _NON_RUNNERS:
        return None  # rg, git, cat...: pytest is only an argument
    for i, word in enumerate(words):
        if word == "pytest" or word.endswith("/pytest"):
            return words[i + 1 :]
        if word == "-m" and i + 1 < len(words) and words[i + 1] == "pytest":
            return words[i + 2 :]
    return None


def _paths(args: Sequence[str]) -> list[str]:
    paths: list[str] = []
    skip = False
    for arg in args:
        if skip:
            skip = False
        elif arg in _VALUE_OPTS:
            skip = True
        elif not arg.startswith("-"):
            paths.append(arg)
    return paths


def _is_non_test_file(target: str) -> bool:
    """Clearly not a test: under docs/, or a file with a non-.py extension."""
    if any(c in target for c in "$`("):
        return False
    if target == "docs" or target.startswith("docs/"):
        return True
    name = target.rsplit("/", maxsplit=1)[-1]
    return "." in name.strip(".") and not name.endswith(".py")


def _path_kind(path: str) -> str | None:
    """Kind of one pytest path argument; None for a clearly non-test file (not a run)."""
    target = path.split("::", maxsplit=1)[0].rstrip("/")
    if _is_non_test_file(target):
        return None
    e2e = target == "tests/e2e" or target.startswith("tests/e2e/")
    if target.endswith(".py"):
        return E2E_FILE if e2e else FILE
    if e2e:
        return E2E_SUITE
    small = any(target == d or target.startswith(d + "/") for d in SMALL_DIRS)
    return FILE if small else DIR


def worst(kinds: Iterable[str]) -> str | None:
    ranked = sorted(kinds, key=_RANK.index)
    return ranked[0] if ranked else None


def _just_kind(tokens: Sequence[str]) -> str | None:
    recipe = tokens[1] if len(tokens) > 1 else ""
    if recipe in _FULL_RECIPES:
        return FULL
    if recipe in _E2E_SUITE_RECIPES:
        return E2E_SUITE
    if recipe in _FILE_RECIPES:
        return FILE
    if recipe == "test-e2e":
        files = [p for p in _paths(tokens[2:]) if _path_kind(p) == E2E_FILE]
        return E2E_FILE if files and len(files) == len(_paths(tokens[2:])) else E2E_SUITE
    return None


def run_kind(segment: str) -> str | None:
    """The worst kind of test run a command (one or more segments) starts, or None."""
    return worst(k for k in (_segment_kind(p) for p in segments(segment)) if k is not None)


def _segment_kind(segment: str) -> str | None:
    tokens = _tokens(segment)
    if tokens[:1] == ["just"]:
        return _just_kind(tokens)
    args = _pytest_args(tokens)
    if args is None:
        return None
    paths = _paths(args)
    if not paths:
        return FULL
    kinds = [k for k in (_path_kind(p) for p in paths) if k is not None]
    return worst(kinds)


def too_many_workers(segment: str) -> bool:
    args = _pytest_args(_tokens(segment))
    if args is None:
        return False
    for i, arg in enumerate(args):
        value: str | None = None
        if arg in ("-n", "--numprocesses") and i + 1 < len(args):
            value = args[i + 1]
        elif arg.startswith(("-n=", "--numprocesses=")):
            value = arg.split("=", 1)[1]
        elif arg.startswith("-n") and len(arg) > len("-n") and not arg.startswith("-n="):
            value = arg[2:]
        if value is not None and not (value.isdigit() and int(value) <= MAX_WORKERS):
            return True
    return False


def _plain_text(word: str) -> bool:
    """A fully quoted word that cannot run anything: single-quoted, or double-quoted with no
    `$(` and no backtick (those execute inside double quotes)."""
    if word[:1] not in ("'", '"') or word[-1:] != word[:1] or word == word[:1]:
        return False
    return word[0] == "'" or not ("$(" in word or "`" in word)


def _strip_messages(segment: str) -> str:
    """Empty the quoted value of a message option (`-m`, `--message`, `-b`, `--body`, `-t`,
    `--title`) of a git or gh command: a commit or PR text that mentions `sleep 60` is data.
    Every other quoted string stays in the scan (`bash -c '...'`, `git -c alias.x='!sleep 9'`)."""
    words = _raw_words(segment)
    if not words or _unquote(words[0]) not in ("git", "gh"):
        return segment
    out: list[str] = []
    after_opt = False
    for word in words:
        eq = _MESSAGE_EQ.match(word)
        if after_opt and _plain_text(word):
            out.append('""')
        elif eq is not None and _plain_text(eq.group(2)):
            out.append(f'{eq.group(1)}=""')
        else:
            out.append(word)
        after_opt = _MESSAGE_OPT.match(word) is not None
    return " ".join(out)


def unquoted(text: str) -> str:
    """Wait-scan text: only quoted message-option values of git/gh are emptied."""
    return "\n".join(_strip_messages(seg) for seg in segments(text))


def watches_ci(text: str) -> bool:
    """Whether an (unquoted, heredoc-free) command runs `gh run watch`."""
    return bool(_GH_WATCH.search(unquoted(text)))


GH_COMMANDS = frozenset(
    {
        "alias",
        "api",
        "attestation",
        "auth",
        "browse",
        "cache",
        "codespace",
        "completion",
        "config",
        "extension",
        "gist",
        "gpg-key",
        "help",
        "issue",
        "label",
        "org",
        "pr",
        "project",
        "release",
        "repo",
        "ruleset",
        "run",
        "search",
        "secret",
        "ssh-key",
        "status",
        "variable",
        "workflow",
    }
)
_PY_MIN_SLEEP_S = 60
_PY_PROGRAM = re.compile(r"^python[\d.]*$")
_PY_SHELL_SLEEP = re.compile(r"\bsleep\s+(\d+)")
_PY_SPAWN = re.compile(r"\b(?:subprocess|os\.system|os\.popen)\b")


def _py_number(node: ast.expr) -> float | None:
    """Value of a numeric literal expression (`120`, `1e3`, `60 * 5`, `2 + 60`), else None."""
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.BinOp):
        left, right = _py_number(node.left), _py_number(node.right)
        if left is not None and right is not None:
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
    return None


def _py_code_sleeps(code: str) -> bool:
    """`<anything>.sleep(N)` / `sleep(N)` with N >= 60 (time, `time as t`, `from time import
    sleep`, asyncio), or a spawned `sleep N` of 60 s or more."""
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError):
        return _PY_SPAWN.search(code) is not None and any(
            int(n) >= _PY_MIN_SLEEP_S for n in _PY_SHELL_SLEEP.findall(code)
        )
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and node.args:
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
            value = _py_number(node.args[0]) if name == "sleep" else None
            if value is not None and value >= _PY_MIN_SLEEP_S:
                return True
    spawns = _PY_SPAWN.search(code) is not None
    return spawns and any(int(n) >= _PY_MIN_SLEEP_S for n in _PY_SHELL_SLEEP.findall(code))


def python_sleep(text: str) -> bool:
    """Whether a `python -c` one-liner sleeps 60 s or more."""
    for part in segments(text):
        words = _tokens(part)
        if words[:2] == ["uv", "run"]:
            words = words[2:]
        if not words or _PY_PROGRAM.match(Path(words[0]).name) is None:
            continue
        for i, flag in enumerate(words[1:-1], 1):
            if re.fullmatch(r"-[A-Za-z]*c", flag) and _py_code_sleeps(words[i + 1]):
                return True
    return False


def gh_alias_reason(text: str, depth: int = 0) -> str | None:
    """Deny reason for `gh alias set|import` or a `gh <word>` that is no gh command (alias)."""
    for part in segments(text):
        words = _tokens(part)
        if words and Path(words[0]).name == "gh":
            pos = _gh_positionals(words[1:])
            if pos[:2] in (["alias", "set"], ["alias", "import"]):
                return ALIAS_REASON
            if pos and pos[0] not in GH_COMMANDS:
                return UNKNOWN_GH_REASON.format(word=pos[0])
        if depth < _MAX_UNWRAP:
            for inner in _inner_strings(words):
                reason = gh_alias_reason(inner, depth + 1)
                if reason is not None:
                    return reason
    return None


def waits_on_process(text: str) -> bool:
    """Whether an (unquoted, heredoc-free) command loops on a process-table poll."""
    return bool(_PROC_LOOP.search(unquoted(text)))


def foreground_wait(text: str) -> bool:
    plain = unquoted(text)
    if _LOOP_WAIT.search(plain) or python_sleep(plain):
        return True
    return any(int(s) > MAX_FG_SLEEP_S for s in _SLEEP.findall(plain))


def advance(state: AgentState, now: float) -> AgentState:
    """Add the time since the agent's last Bash call, an idle gap capped at IDLE_CAP_S."""
    if state.last is None:
        return replace(state, last=now)
    gap = min(max(now - state.last, 0.0), IDLE_CAP_S)
    return replace(state, active_s=state.active_s + gap, last=now)


def _scope(role: str, kind: str, state: AgentState) -> Decision:
    allowed = _ALLOWED.get(role, _DEFAULT_ALLOWED)
    if kind not in allowed:
        return Decision(
            f"agent_guard: {role} may not run this (ADR-0150 am. 2026-11-25 §1): "
            f"{_SCOPE_REASON[kind]}"
        )
    if role == "implementer" and kind == E2E_FILE:
        if state.e2e_runs >= E2E_LOCAL_BUDGET:
            return Decision(E2E_BUDGET_REASON.format(n=state.e2e_runs))
        return Decision(None, counts_e2e=True)
    return Decision(None)


def retired_doc(path: str) -> str | None:
    """Deny reason when a repo-relative path is a retired doc generator output, else None."""
    norm = os.path.normpath(path.replace("\\", "/")).replace("\\", "/")
    found = re.search(r"(?:^|/)(docs/(?:runs|plans)/.*)$", norm)
    if found is None or _RETIRED.match(found.group(1)) is None:
        return None
    return RETIRED_REASON.format(path=found.group(1))


_WORKTREES = "/.claude/worktrees/"
_ITEM_WT = "/budget_planner-wt-"
_CONFLICT = "<<<<<<<"
_WATCH_START = re.compile(r"(?:\bjust\s+orch-watch\b|scripts/orch/watch\.py)")
_WATCH_RUN = re.compile(r"--run[=\s]+([\w.-]+)")
_HEARTBEAT = re.compile(r"\bsleep\s+\d+.*\becho\b.*heartbeat", re.I | re.S)
_LOG_FLAGS = frozenset({"--log", "--log-failed"})


def project_dir() -> str:
    """The project dir Claude Code sets for hooks; empty when unset."""
    return os.environ.get("CLAUDE_PROJECT_DIR", "")


def _repo_relative(path: str, cwd: str, project: str = "") -> str | None:
    """Path relative to the cwd; None when an absolute path lies outside this repo.

    Inside means under the project dir (`CLAUDE_PROJECT_DIR`, else the repo root a worktree cwd
    belongs to, else the cwd), inside any worktree, or inside a sibling `budget_planner-wt-*`
    dir. Relative paths keep their text.
    """
    if not (Path(path).is_absolute() and cwd):
        return path
    norm = os.path.normpath(path)
    root = project or (cwd.split(_WORKTREES, maxsplit=1)[0] if _WORKTREES in cwd else cwd)
    root = os.path.normpath(root)
    inside = (
        norm == root
        or norm.startswith(root.rstrip("/") + "/")
        or _WORKTREES in norm
        or "/budget_planner-wt-" in norm
    )
    if not inside:
        return None
    rel = os.path.relpath(path, cwd)
    return norm if rel.startswith("..") else rel


def _retired_at(path: str, cwd: str, project: str = "") -> str | None:
    rel = _repo_relative(path, cwd, project)
    return None if rel is None else retired_doc(rel)


def decide_write(
    tool_name: str, tool_input: Mapping[str, object], cwd: str = "", project: str = ""
) -> Decision:
    """PreToolUse decision for a Write/Edit/NotebookEdit call, for every agent."""
    if tool_name not in WRITE_TOOLS:
        return Decision(None)
    raw = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not isinstance(raw, str) or not raw:
        return Decision(None)
    return Decision(_retired_at(raw, cwd, project))


def bash_retired_write(command: str, cwd: str = "", project: str = "") -> str | None:
    """Deny reason when a Bash segment redirects or tees into a retired doc path."""
    for part in segments(strip_heredocs(command)):
        words = _raw_words(part)
        targets: list[str] = []
        for i, word in enumerate(words):
            found = _OUT_REDIR.match(word)
            if found is not None:
                target = found.group("target") or (words[i + 1] if i + 1 < len(words) else "")
                targets.append(target)
        tokens = [_unquote(w) for w in _drop_redirects(words)]
        if "tee" in tokens:
            targets.extend(t for t in tokens[tokens.index("tee") + 1 :] if not t.startswith("-"))
        for target in targets:
            reason = _retired_at(_unquote(target), cwd, project)
            if reason is not None:
                return reason
    return None


def lock_reason(text: str) -> str | None:
    """Deny reason when the command creates a `*.lock` directory (the retired mkdir lock)."""
    return LOCK_REASON if _LOCK.search(text) else None


def cd_git_reason(text: str, heredoc: bool = False) -> str | None:
    """Deny reason with the `git -C` rewrite for `cd <path> && git ...` (every segment git).

    A pipeline counts as git when its first command is git; its tail is kept verbatim.
    """
    parts = segments(text, pipes=False)
    if not parts[1:]:
        return None
    head = _tokens(parts[0])
    if not head or head[0] != "cd" or len(head) > CD_WORDS_MAX:
        return None
    path = _raw_words(parts[0])[-1] if len(head) == CD_WORDS_MAX else ""
    rewritten: list[str] = []
    for part in parts[1:]:
        words = _raw_words(part)
        at = next((i for i, w in enumerate(words) if not _ENV.match(w)), len(words))
        if at >= len(words) or _unquote(words[at]) != "git":
            return None
        rewritten.append(" ".join([*words[:at], "git", "-C", path, *words[at + 1 :]]))
    if not path or path.startswith("-"):
        return CD_GIT_GENERIC_REASON
    if heredoc:
        return CD_GIT_HEREDOC_REASON.format(path=path)
    return CD_GIT_REASON.format(command=" && ".join(rewritten))


def _watch_module() -> Any:
    spec = importlib.util.spec_from_file_location(
        "orch_watch", Path(__file__).resolve().parents[1] / "orch" / "watch.py"
    )
    if spec is None or spec.loader is None:
        raise ImportError("scripts/orch/watch.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def watcher_running(run: str, base_dir: Path | None = None) -> bool:
    """Whether the run's watcher pidfile (`watch.py` `pidfile_path`) names a live pid."""
    watch = _watch_module()
    try:
        pid = int(watch.pidfile_path(run, base_dir).read_text().strip())
    except (OSError, ValueError):
        return False
    return bool(watch.pid_alive(pid))


def agent_dispatch_reason(tool_input: Mapping[str, object]) -> str | None:
    """Deny reason for an Agent call whose subagent_type is not dispatchable."""
    kind = tool_input.get("subagent_type")
    return None if kind in ROLES or kind in DISPATCH_EXTRA else AGENT_REASON


def worktree_write_reason(tool_input: Mapping[str, object]) -> str | None:
    """Deny reason for a main-thread edit inside a worktree, unless the file has conflict hunks."""
    raw = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not isinstance(raw, str) or not (_WORKTREES in raw or _ITEM_WT in raw):
        return None
    try:
        if _CONFLICT in Path(raw).read_text(errors="replace"):
            return None
    except OSError:
        pass
    return WRITE_REASON


def full_log_reason(text: str) -> str | None:
    """Deny reason for `gh run view ... --log|--log-failed`."""
    for part in segments(text):
        tokens = _tokens(part)
        if {"gh", "run", "view"} <= set(tokens) and _LOG_FLAGS & set(tokens):
            return LOG_REASON
    return None


def second_watcher_reason(
    text: str, background: bool, base_dir: Path | None = None, session: str = ""
) -> str | None:
    """Deny reason for a second watcher or heartbeat loop of the SAME run (`--run`, else the
    session's run); another run's watcher does not count."""
    starts = background and _WATCH_START.search(unquoted(text)) is not None
    if not (starts or _HEARTBEAT.search(text)):
        return None
    named = _WATCH_RUN.search(unquoted(text))
    run = named.group(1) if named else session_run(session)
    return WATCH_REASON if run and watcher_running(run, base_dir) else None


def _ledger_module() -> Any:
    spec = importlib.util.spec_from_file_location(
        "orch_ledger", Path(__file__).resolve().parents[1] / "orch" / "ledger.py"
    )
    if spec is None or spec.loader is None:
        raise ImportError("scripts/orch/ledger.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # its dataclasses resolve annotations through sys.modules
    spec.loader.exec_module(module)
    return module


def session_run(session: str) -> str | None:
    """The run a session is judged by (T-OA07): ``ORCH_RUN``, else the run it owns, else None.

    No "most recent run" fallback: a session without a run is not mid-run. Fails open.
    """
    try:
        ledger = _ledger_module()
        env_run = os.environ.get("ORCH_RUN")
        if env_run:
            return str(ledger.active_run(env_run) or "") or None
        owned = ledger.run_for_session(session)
        return str(owned) if owned else None
    except Exception:  # fail open: a broken ledger must not lock the operator out
        return None


def run_in_progress(session: str = "") -> bool:
    """Whether the session's run (ledger) is live (phase not done); fails open on any error."""
    try:
        run = session_run(session)
        if not run:
            return False
        ledger = _ledger_module()
        return bool(ledger.run_active(ledger.load(run)))
    except Exception:  # fail open: a broken ledger must not lock the operator out
        return False


def main_thread_reason(
    tool: str, tool_input: Mapping[str, object], session: str = ""
) -> str | None:
    """Orchestrator main-thread rules (T-OR09); the caller checks role and session."""
    if tool == "AskUserQuestion":
        return ASK_REASON if run_in_progress(session) else None
    if tool == "Agent":
        return agent_dispatch_reason(tool_input)
    if tool in WRITE_TOOLS:
        return worktree_write_reason(tool_input)
    if tool == "Bash":
        text = strip_heredocs(str(tool_input.get("command", "")))
        return full_log_reason(text) or second_watcher_reason(
            text, bool(tool_input.get("run_in_background")), None, session
        )
    return None


def decide_pre(role: str | None, command: str, background: bool, state: AgentState) -> Decision:
    """PreToolUse decision for one Bash call of a role agent."""
    if role not in ROLES:
        return Decision(None)
    text = strip_heredocs(command)
    parts = segments(text)
    early = (
        CI_WATCH_REASON
        if watches_ci(text)
        else PROC_WAIT_REASON
        if waits_on_process(text)
        else gh_alias_reason(text)
        or lock_reason(text)
        or cd_git_reason(text, text != command)
        or (WORKERS_REASON if any(too_many_workers(p) for p in parts) else None)
    )
    if early:
        return Decision(early)
    kind = worst(k for k in (run_kind(p) for p in parts) if k is not None)
    waits = not background and foreground_wait(text)
    heavy = kind is not None or bool(_LOCK.search(text) or _AUDIT.search(text))
    if heavy and state.active_s > BUDGET_MIN[role] * 60:
        report = _REPORT.get(role, "your report block")
        return Decision(BUDGET_REASON.format(role=role, minutes=BUDGET_MIN[role], report=report))
    if waits:
        return Decision(WAIT_REASON)
    if kind is None:
        return Decision(None)
    return _scope(role, kind, state)


_VALUE_FLAGS = frozenset(
    {"-R", "--repo", "-r", "--ref", "-f", "--raw-field", "-F", "--field", "-X", "--method"}
    | {"-H", "--header", "--jq", "-q", "--template", "-t", "--hostname", "--input"}
)
_API_CANCEL = re.compile(
    r"actions/runs/[^/\s]+/(?:force-)?cancel|actions/workflows/[^/\s]+/dispatches"
)
_WORKFLOW_ARG = 2  # index of the workflow in `workflow run <x>`
_MAX_UNWRAP = 3  # nested `bash -c` levels scanned
_SHELLS = frozenset({"bash", "sh", "zsh", "dash"})
_WORKFLOWS_DIR = Path(__file__).resolve().parents[2] / ".github" / "workflows"


def _dispatch_allowed(name: str) -> bool:
    """Whether `name` may be dispatched; an unreadable workflows dir denies (never fail open)."""
    try:
        return name.lower() in allowed_workflows()
    except (OSError, UnicodeDecodeError):
        return False


def allowed_workflows() -> frozenset[str]:
    """Dispatchable ids: every workflow file (and its stem) outside the drill concurrency group."""
    spec = importlib.util.spec_from_file_location(
        "drill_gate_for_guard", Path(__file__).with_name("drill_gate.py")
    )
    if spec is None or spec.loader is None:
        return frozenset()
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    drill = set(module.drill_workflows(_WORKFLOWS_DIR))
    names = {p.name for p in _WORKFLOWS_DIR.glob("*.yml")} - drill
    return frozenset(n.lower() for n in names | {n.removesuffix(".yml") for n in names})


def _gh_positionals(words: Sequence[str]) -> list[str]:
    """Non-flag words after a `gh` token; flag values are skipped."""
    found: list[str] = []
    skip = False
    for word in words:
        if skip:
            skip = False
        elif word.startswith("-"):
            skip = word in _VALUE_FLAGS
        else:
            found.append(word)
    return found


def _inner_strings(words: Sequence[str]) -> list[str]:
    """Command strings handed to `bash -c` / `eval`."""
    inner: list[str] = []
    for i, word in enumerate(words):
        name = Path(word).name
        if name == "eval":
            inner.append(" ".join(words[i + 1 :]))
        elif name in _SHELLS:
            rest = words[i + 1 :]
            for j, flag in enumerate(rest):
                if re.fullmatch(r"-[a-z]*c[a-z]*", flag) and j + 1 < len(rest):
                    inner.append(rest[j + 1])
                    break
    return inner


def _gh_reason(words: Sequence[str]) -> str | None:
    for i, word in enumerate(words):
        if Path(word).name != "gh":
            continue
        rest = words[i + 1 :]
        pos = _gh_positionals(rest)
        if pos[:2] == ["run", "cancel"]:
            return CANCEL_REASON
        if pos[:2] == ["workflow", "run"] and (
            len(pos) <= _WORKFLOW_ARG or not _dispatch_allowed(pos[_WORKFLOW_ARG])
        ):
            return DISPATCH_REASON
        if pos[:1] == ["api"]:
            hit = _API_CANCEL.search(" ".join(rest))
            if hit:
                return DISPATCH_REASON if "dispatches" in hit.group(0) else CANCEL_REASON
    return None


def raw_run_control(command: str, depth: int = 0) -> str | None:
    """Deny reason for raw run cancel, drill/unknown workflow dispatch, or the same via gh api."""
    text = re.sub(r"\$\(|[()`]", ";", strip_heredocs(command))
    for part in segments(text):
        words = _tokens(part)
        reason = _gh_reason(words)
        if reason is not None:
            return reason
        if depth < _MAX_UNWRAP:
            for inner in _inner_strings(words):
                reason = raw_run_control(inner, depth + 1)
                if reason is not None:
                    return reason
    return None


def _text_blocks(content: object) -> list[str]:
    if not isinstance(content, list):
        return []
    return [
        str(b.get("text", "")) for b in content if isinstance(b, dict) and b.get("type") == "text"
    ]


def is_skill_load(record: Mapping[str, object]) -> bool:
    """A user record that is the orchestrator-mode skill text (not a tool result quoting it)."""
    if record.get("type") != "user":
        return False
    message = record.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    texts = [content] if isinstance(content, str) else _text_blocks(content)
    return any(
        t.startswith(SKILL_MARKER) and ORCHESTRATOR_SKILL in t.split("\n", maxsplit=1)[0]
        for t in texts
    )


def last_assistant_text(lines: Iterable[str]) -> str:
    text = ""
    for line in lines:
        try:
            record = json.loads(line)
        except ValueError:
            continue
        message = record.get("message") if isinstance(record, dict) else None
        if record.get("type") != "assistant" or not isinstance(message, dict):
            continue
        found = _text_blocks(message.get("content"))
        if found:
            text = "\n".join(found)
    return text


def decide_stop(
    orchestrator: bool,
    stop_hook_active: bool,
    last_message: str,
    mid_run: bool = False,
    wake: bool | None = None,
) -> str | None:
    """Stop decision: a reason blocks the stop; None allows it.

    ``wake``: a live background task or cron exists; None = the payload did not say (unknown).
    A missing RUN-STATE line is refused once; the mid-run refusals repeat on every try.
    """
    if not orchestrator:
        return None
    if not RUN_STATE.search(last_message) and not stop_hook_active:
        return STOP_REASON
    if not mid_run:
        return None
    waits = RUN_STATE_WAITS.search(last_message) or OPERATOR_WAIT.search(last_message)
    if waits and not (PROD_APPROVAL.search(last_message) and wake is not False):
        return QUESTION_STATE_REASON
    return NO_WAKE_REASON if wake is False else None


# --- I/O -------------------------------------------------------------------------------------


def _safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "_", name or "none")


def _state_path(session: str, name: str) -> Path:
    return Path(tempfile.gettempdir()) / STATE_DIR / _safe(session) / f"{_safe(name)}.json"


def _load(path: Path) -> dict[str, object]:
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save(path: Path, data: Mapping[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data))
    tmp.replace(path)


def _number(value: object, default: float = 0.0) -> float:
    return float(value) if isinstance(value, (int, float)) else default


def _deny(reason: str) -> dict[str, object]:
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }


MAIN_TOOLS = frozenset({"Agent", "AskUserQuestion", "Bash", *WRITE_TOOLS})


def _main_orchestrator(payload: Mapping[str, object]) -> bool:
    transcript = Path(str(payload.get("transcript_path", "")))
    session = str(payload.get("session_id", ""))
    return transcript.is_file() and _scan_orchestrator(transcript, session)


def _tool_reason(payload: Mapping[str, object], role: object) -> str | None:
    """Deny reason from the rules that apply to every tool call, else None."""
    tool_input = payload.get("tool_input")
    tool = payload.get("tool_name")
    if not (isinstance(tool_input, dict) and isinstance(tool, str)):
        return None
    cwd = str(payload.get("cwd") or "")
    if not role and tool in MAIN_TOOLS:
        if _main_orchestrator(payload):
            reason = main_thread_reason(tool, tool_input, str(payload.get("session_id", "")))
            if reason is not None:
                return reason
        elif tool == "Agent" and tool_input.get("subagent_type") in ROLES:
            return SKILL_REASON
    if tool in WRITE_TOOLS:
        return decide_write(tool, tool_input, cwd, project_dir()).reason
    if tool == "Bash":
        command = str(tool_input.get("command", ""))
        return bash_retired_write(command, cwd, project_dir()) or raw_run_control(command)
    return None


def run_pre(payload: Mapping[str, object], now: float) -> dict[str, object] | None:
    role = payload.get("agent_type")
    tool_input = payload.get("tool_input")
    reason = _tool_reason(payload, role)
    if reason is not None:
        return _deny(reason)
    if payload.get("tool_name") in WRITE_TOOLS:
        return None
    if payload.get("tool_name") != "Bash" or role not in ROLES or not isinstance(tool_input, dict):
        return None
    path = _state_path(str(payload.get("session_id", "")), str(payload.get("agent_id") or role))
    raw = _load(path)
    last = raw.get("last")
    state = AgentState(
        active_s=_number(raw.get("active_s")),
        last=_number(last) if isinstance(last, (int, float)) else None,
        e2e_runs=int(_number(raw.get("e2e_runs"))),
    )
    state = advance(state, now)
    decision = decide_pre(
        str(role),
        str(tool_input.get("command", "")),
        bool(tool_input.get("run_in_background")),
        state,
    )
    if decision.counts_e2e:
        state = replace(state, e2e_runs=state.e2e_runs + 1)
    _save(path, {"active_s": state.active_s, "last": state.last, "e2e_runs": state.e2e_runs})
    if decision.reason is None:
        return None
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": decision.reason,
        }
    }


def _scan_orchestrator(transcript: Path, session: str) -> bool:
    """Whether the session loaded the skill; scans only bytes added since the last call."""
    cache_path = _state_path(session, "_stop")
    cache = _load(cache_path)
    if cache.get("orchestrator") is True:
        return True
    offset = int(_number(cache.get("offset")))
    found = False
    with transcript.open("rb") as handle:
        if offset > transcript.stat().st_size:
            offset = 0
        handle.seek(offset)
        for raw in handle:
            if not raw.endswith(b"\n"):
                break  # a record still being written; read it next time
            offset += len(raw)
            if SKILL_MARKER.encode() in raw:
                try:
                    record = json.loads(raw)
                except ValueError:
                    continue
                if isinstance(record, dict) and is_skill_load(record):
                    found = True
                    break
    _save(cache_path, {"orchestrator": found, "offset": offset})
    return found


def _tail_lines(transcript: Path) -> list[str]:
    with transcript.open("rb") as handle:
        size = transcript.stat().st_size
        handle.seek(max(size - TAIL_BYTES, 0))
        return handle.read().decode("utf-8", "replace").splitlines()


def run_stop(payload: Mapping[str, object]) -> str | None:
    if payload.get("agent_type"):
        return None
    transcript = Path(str(payload.get("transcript_path", "")))
    if not transcript.is_file():
        return None
    orchestrator = _scan_orchestrator(transcript, str(payload.get("session_id", "")))
    message = payload.get("last_assistant_message")
    if not isinstance(message, str) and orchestrator:
        message = last_assistant_text(_tail_lines(transcript))
    tasks, crons = payload.get("background_tasks"), payload.get("session_crons")
    wake = None if tasks is None and crons is None else bool(tasks) or bool(crons)
    return decide_stop(
        orchestrator,
        bool(payload.get("stop_hook_active")),
        str(message or ""),
        orchestrator and run_in_progress(str(payload.get("session_id", ""))),
        wake,
    )


def report_template(role: str) -> str:
    schema = REPORT_SCHEMA[role]
    lines = []
    for key in schema["keys"]:
        values = schema["enums"].get(key)
        lines.append(f"{key}: " + (" | ".join(values) if values else "<...>"))
    return "\n".join(lines)


def _report_fields(text: str, keys: Sequence[str]) -> dict[str, str]:
    """Last ``KEY: value`` per key; a key may sit mid-line after two spaces."""
    fields: dict[str, str] = {}
    for key in keys:
        found = re.findall(rf"(?m)(?:^|  ){re.escape(key)}:[ ]*(.*)$", text)
        if found:
            fields[key] = re.split(r"\s{2,}[A-Z][A-Z_0-9/]*:", found[-1])[0].strip()
    return fields


def _report_prose(text: str, keys: Sequence[str]) -> int:
    lines = text.splitlines()
    starts = tuple(f"{k}:" for k in keys)
    last = max(
        (
            i
            for i, ln in enumerate(lines)
            if ln.startswith(starts) or ln[:1].isspace() or ln.startswith("```")
        ),
        default=-1,
    )
    return sum(1 for ln in lines[last + 1 :] if ln.strip())


def check_report(role: str, text: str) -> tuple[dict[str, str], list[str]]:
    """Parsed report fields and the list of problems (empty = valid)."""
    schema = REPORT_SCHEMA[role]
    fields = _report_fields(text, schema["keys"])
    problems = [f"missing {k}" for k in schema["keys"] if k not in fields]
    for key, values in schema["enums"].items():
        value = fields.get(key)
        if value is not None and (value.split()[:1] not in [[v] for v in values] or "|" in value):
            problems.append(f"bad {key} {value!r}: use exactly one of {' | '.join(values)}")
    prose = _report_prose(text, schema["keys"])
    if prose > REPORT_PROSE_MAX:
        problems.append(f"{prose} prose lines after the block (max {REPORT_PROSE_MAX})")
    return fields, problems


def run_subagent_stop(payload: Mapping[str, object]) -> dict[str, object] | None:
    role = payload.get("agent_type")
    if not isinstance(role, str) or role not in ROLES:
        return None
    message = payload.get("last_assistant_message")
    if not isinstance(message, str) or not message.strip():
        transcript = Path(str(payload.get("agent_transcript_path", "")))
        message = last_assistant_text(_tail_lines(transcript)) if transcript.is_file() else ""
    fields, problems = check_report(role, message)
    session = str(payload.get("session_id", ""))
    agent = str(payload.get("agent_id") or role)
    if not problems:
        _save(_state_path(session, f"report-{agent}"), {"role": role, "fields": fields})
        return None
    if payload.get("stop_hook_active"):
        print(f"agent_guard report ({role}): {'; '.join(problems)}", file=sys.stderr)
        return None
    reason = (
        f"Your final report is invalid: {'; '.join(problems)}. End your message with exactly "
        f"this block, then at most {REPORT_PROSE_MAX} lines of prose:\n{report_template(role)}"
    )
    return {"decision": "block", "reason": reason}


def main(argv: Sequence[str]) -> int:
    mode = argv[1] if len(argv) > 1 else ""
    try:
        payload = json.loads(sys.stdin.read() or "{}")
        if not isinstance(payload, dict):
            return 0
        if mode == "pre-tool":
            out = run_pre(payload, time.time())
            if out is not None:
                print(json.dumps(out))
        elif mode == "subagent-stop":
            block = run_subagent_stop(payload)
            if block is not None:
                print(json.dumps(block))
        elif mode == "stop":
            reason = run_stop(payload)
            if reason is not None:
                print(reason, file=sys.stderr)
                return 2
    except Exception as exc:  # fail open: a broken guard must not block every agent
        if os.environ.get("AGENT_GUARD_DEBUG"):
            print(f"agent_guard error: {exc!r}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
