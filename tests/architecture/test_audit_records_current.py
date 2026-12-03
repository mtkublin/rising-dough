# Guard docstrings and teaching messages are prose; long lines are intentional.
# ruff: noqa: E501
"""ADR docs-structure §3: frontend audit records are kept for the current release cycle only (T-DD06, T-DD12).

No ``docs/audits/<date>-*.md`` may be dated before the latest release tag; release bookkeeping deletes them.
"""

from __future__ import annotations

import re
import subprocess

from tests.architecture._ratchet import REPO_ROOT

AUDITS = REPO_ROOT / "docs" / "audits"
RECORD = re.compile(r"^(\d{4}-\d{2}-\d{2})-.+\.md$")
TEACH = (
    "Audit records are kept for the current release cycle only: remove docs/audits/<date>-*.md dated before "
    "the latest release tag during release bookkeeping."
)


def stale_records(names: list[str], release_date: str) -> list[str]:
    """Record file names dated before the release date (ISO dates compare as strings)."""
    stale = []
    for name in sorted(names):
        match = RECORD.match(name)
        if match and match.group(1) < release_date:
            stale.append(name)
    return stale


def _git(*args: str) -> str:
    done = subprocess.run(  # noqa: S603 - fixed argv, no shell
        ["git", *args],  # noqa: S607 - git from PATH
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    return done.stdout.strip()


def test_no_audit_record_predates_the_latest_release() -> None:
    tag = _git("describe", "--tags", "--abbrev=0")
    assert tag, "no release tag reachable from HEAD: the audit-currency guard cannot run"
    release_date = _git("log", "-1", "--format=%cs", tag)
    names = [p.name for p in AUDITS.glob("*.md")]
    stale = stale_records(names, release_date)
    assert not stale, f"\n{TEACH} (latest release {tag}, {release_date})\n" + "\n".join(
        f"  - {s}" for s in stale
    )


def test_stale_records_by_date() -> None:
    names = ["2026-11-27-a.md", "2026-11-28-b.md", "2026-12-01-c.md", "README.md"]
    assert stale_records(names, "2026-11-28") == ["2026-11-27-a.md"]
    assert stale_records(names, "2026-11-27") == []
