"""pytest-fast pre-commit hook: a no-op on wi/* branches (T-OR03, #203).

On an item branch (``wi/*``) the PR CI runs the suite, so the hook prints one
line and passes. Everywhere else it runs ``just test-fast`` and returns its code.
"""

from __future__ import annotations

import subprocess  # nosec B404 - runs the fixed local test recipe
import sys
from collections.abc import Callable, Sequence

WI_PREFIX = "wi/"
TEST_FAST = ["just", "test-fast"]

Runner = Callable[[Sequence[str]], int]


def choose_command(branch: str) -> list[str] | None:
    """The command to run on ``branch``, or None when the hook is skipped."""
    if branch.startswith(WI_PREFIX):
        return None
    return list(TEST_FAST)


def _current_branch() -> str:
    out = subprocess.run(  # nosec B603  # fixed argv, no shell
        ["git", "rev-parse", "--abbrev-ref", "HEAD"],  # noqa: S607  # nosec B607  # git from PATH
        capture_output=True,
        text=True,
        check=False,
    )
    return out.stdout.strip()


def _run(cmd: Sequence[str]) -> int:
    return subprocess.run(list(cmd), check=False).returncode  # noqa: S603  # nosec B603  # fixed argv, no shell


def main(branch: str | None = None, runner: Runner = _run) -> int:
    name = _current_branch() if branch is None else branch
    cmd = choose_command(name)
    if cmd is None:
        print(
            f"pytest-fast: skipped on wi/* branch {name} "
            "(ADR orchestrator-run-lifecycle §3; PR CI runs the suite)"
        )
        return 0
    return runner(cmd)


if __name__ == "__main__":
    sys.exit(main())
