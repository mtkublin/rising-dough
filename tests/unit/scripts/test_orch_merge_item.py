"""`just merge-item` (scripts/ci/merge_item.sh) with issue-number and T-id work ids (#703).

A scratch repo stands in for the work branch; a fake ``uv`` makes the post-merge gates fail
right after the merge commit, so the test sees the branch the script picked and the merge
subject without running the real gates, pushing or pruning.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts/ci/merge_item.sh"


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(  # noqa: S603  # fixed git argv in a scratch repo
        ["git", "-C", str(repo), *args],  # noqa: S607  # git from PATH, as the script uses it
        capture_output=True,
        text=True,
        check=True,
        env=_env(repo),
    )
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
    return subprocess.run(  # noqa: S603  # fixed argv: the repo's own script
        ["bash", str(SCRIPT), item, "the summary"],  # noqa: S607  # bash from PATH
        capture_output=True,
        text=True,
        check=False,
        cwd=repo,
        env=_env(repo),
    )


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
