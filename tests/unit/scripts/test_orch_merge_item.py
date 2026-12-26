"""`just merge-item` (scripts/ci/merge_item.sh) with issue-number and T-id work ids (#703).

A scratch repo stands in for the work branch; a fake ``uv`` makes the post-merge gates fail
right after the merge commit, so the test sees the branch the script picked and the merge
subject without running the real gates, pushing or pruning.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts/ci/merge_item.sh"
GIT = shutil.which("git") or "/usr/bin/git"
BASH = shutil.which("bash") or "/bin/bash"


def _run(argv: list[str], repo: Path) -> subprocess.CompletedProcess[str]:
    """The one process call: git or the merge script, inside the scratch repo."""
    env = _env(repo)
    return subprocess.run(argv, capture_output=True, text=True, check=False, cwd=repo, env=env)  # noqa: S603  # argv is GIT or BASH + the repo's own merge_item.sh, scratch repo only


def _git(repo: Path, *args: str) -> str:
    proc = _run([GIT, *args], repo)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout.strip()


def _env(repo: Path) -> dict[str, str]:
    fake = repo.parent / "bin"
    return {
        **os.environ,
        "PATH": f"{fake}{os.pathsep}{os.environ['PATH']}",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.invalid",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.invalid",
    }


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "uv").write_text("#!/bin/sh\necho fake-uv >&2\nexit 1\n")
    (fake / "uv").chmod(0o755)
    path = tmp_path / "repo"
    path.mkdir()
    _git(path, "init", "-q", "-b", "work")
    (path / "a.txt").write_text("a\n")
    _git(path, "add", "a.txt")
    _git(path, "commit", "-q", "-m", "base")
    for segment in ("703", "T-MT91"):
        _git(path, "checkout", "-q", "-b", f"wi/work/{segment}", "work")
        (path / f"{segment}.txt").write_text(segment)
        _git(path, "add", f"{segment}.txt")
        _git(path, "commit", "-q", "-m", f"feat({segment}): item")
    _git(path, "checkout", "-q", "work")
    return path


def _merge(repo: Path, item: str) -> subprocess.CompletedProcess[str]:
    return _run([BASH, str(SCRIPT), item, "the summary"], repo)


@pytest.mark.parametrize(
    ("item", "branch", "subject"),
    [
        ("703", "wi/work/703", "merge(#703): the summary"),
        ("#703", "wi/work/703", "merge(#703): the summary"),
        ("T-MT91", "wi/work/T-MT91", "merge(T-MT91): the summary"),
    ],
)
def test_merges_the_item_branch_with_the_id_in_the_subject(
    repo: Path, item: str, branch: str, subject: str
) -> None:
    tip = _git(repo, "rev-parse", branch)
    proc = _merge(repo, item)
    assert proc.returncode == 1  # the fake uv fails the first gate after the merge
    assert proc.stderr.splitlines()[-1] == (
        "FAILED: adr_number.py. The merge commit is left in place (not reset, not pushed, "
        "nothing pruned)."
    )
    assert _git(repo, "log", "-1", "--format=%s") == subject
    assert _git(repo, "rev-parse", "HEAD^2") == tip
    assert _git(repo, "rev-parse", "--verify", branch) == tip  # not pruned


@pytest.mark.parametrize(
    ("item", "error"),
    [
        ("x y", "refusing: bad work id x y"),
        ("#0", "refusing: bad work id #0"),
        ("704", "no such branch: wi/work/704"),
    ],
)
def test_refuses_a_bad_id_or_a_missing_branch(repo: Path, item: str, error: str) -> None:
    head = _git(repo, "rev-parse", "HEAD")
    proc = _merge(repo, item)
    assert proc.returncode == 1
    assert proc.stderr.splitlines()[-1] == error
    assert _git(repo, "rev-parse", "HEAD") == head


def _stub_gates_pass(repo: Path) -> None:
    """Fake uv and just that succeed, so the script runs through the push and the cleanup."""
    fake = repo.parent / "bin"
    for name in ("uv", "just"):
        (fake / name).write_text("#!/bin/sh\nexit 0\n")
        (fake / name).chmod(0o755)


def _stub_git_refusing_a_missing_worktree(repo: Path) -> None:
    """A git shim failing `worktree remove` on a missing directory, as the reported git did (#809).

    Local git 2.39 removes such a worktree with rc=0, so the shim reproduces the reported
    `is not a working tree` (exit 128) for the script's own calls; the test's calls use GIT.
    """
    fake = repo.parent / "bin"
    shim = (
        "#!/bin/sh\n"
        'if [ "$1" = worktree ] && [ "$2" = remove ]; then\n'
        '    for last in "$@"; do :; done\n'
        '    if [ ! -d "$last" ]; then\n'
        "        echo \"fatal: '$last' is not a working tree\" >&2\n"
        "        exit 128\n"
        "    fi\n"
        "fi\n"
        f'exec "{GIT}" "$@"\n'
    )
    (fake / "git").write_text(shim)
    (fake / "git").chmod(0o755)


def _branches(repo: Path) -> set[str]:
    return set(_git(repo, "for-each-ref", "--format=%(refname:short)", "refs/heads/").splitlines())


def test_merges_when_the_item_worktree_directory_is_already_gone(repo: Path) -> None:
    # The item's agent worktree is registered but its directory was removed (the #809 case).
    _git(repo, "init", "-q", "--bare", str(repo.parent / "origin.git"))
    _git(repo, "remote", "add", "origin", str(repo.parent / "origin.git"))
    _git(repo, "push", "-q", "origin", "work")
    _stub_gates_pass(repo)
    _stub_git_refusing_a_missing_worktree(repo)
    gone = repo.parent / "agent-703"
    _git(repo, "worktree", "add", "-q", str(gone), "wi/work/703")
    shutil.rmtree(gone)
    # A live agent worktree on a no-commit worktree-agent-* branch must survive the stale cleanup;
    # a no-commit worktree-agent-* branch with no worktree must go.
    live = repo.parent / "agent-live"
    _git(repo, "worktree", "add", "-q", "-b", "worktree-agent-live", str(live), "work")
    _git(repo, "branch", "worktree-agent-stale", "work")

    proc = _merge(repo, "703")

    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.splitlines()[-1] == _git(repo, "rev-parse", "HEAD")
    assert _git(repo, "log", "-1", "--format=%s") == "merge(#703): the summary"
    assert "wi/work/703" not in _branches(repo)
    assert "worktree-agent-stale" not in _branches(repo)
    assert "worktree-agent-live" in _branches(repo)
    worktrees = _git(repo, "worktree", "list", "--porcelain")
    assert str(gone) not in worktrees
    assert str(live) in worktrees
