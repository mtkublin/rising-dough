# Guard docstrings and teaching messages are prose; long lines are intentional.
# ruff: noqa: E501
"""ADR docs-structure §3: frontend audit records are kept for the current release cycle only (T-DD06, T-DD12).

No ``docs/audits/<date>-*.md`` may be dated before the latest release; release bookkeeping deletes them.
"""

from __future__ import annotations

import re
from datetime import date

import pytest

from tests.architecture._ratchet import REPO_ROOT

AUDITS = REPO_ROOT / "docs" / "audits"
CHANGELOG = REPO_ROOT / "docs" / "CHANGELOG.md"
RELEASE = re.compile(r"^- (\d{4}-\d{2}-\d{2}) v\d+\.\d+\.\d+: ")
RECORD = re.compile(r"^(\d{4}-\d{2}-\d{2})-.+\.md$")
TEACH = (
    "Audit records are kept for the current release cycle only: remove docs/audits/<date>-*.md dated before "
    "the latest release during release bookkeeping."
)


def stale_records(names: list[str], release_date: str) -> list[str]:
    """Record file names dated before the release date (ISO dates compare as strings)."""
    stale = []
    for name in sorted(names):
        match = RECORD.match(name)
        if match and match.group(1) < release_date:
            stale.append(name)
    return stale


def latest_release_date(text: str) -> date:
    """Date of the first (newest) ``- YYYY-MM-DD vX.Y.Z:`` line of a CHANGELOG body."""
    for line in text.splitlines():
        match = RELEASE.match(line)
        if match:
            return date.fromisoformat(match.group(1))
    raise AssertionError(
        "no release line in docs/CHANGELOG.md: the audit-currency guard cannot run"
    )


def test_no_audit_record_predates_the_latest_release() -> None:
    release_date = latest_release_date(CHANGELOG.read_text(encoding="utf-8")).isoformat()
    names = [p.name for p in AUDITS.glob("*.md")]
    stale = stale_records(names, release_date)
    assert not stale, f"\n{TEACH} (latest release {release_date})\n" + "\n".join(
        f"  - {s}" for s in stale
    )


def test_latest_release_date_is_first_release_line() -> None:
    text = "# C\n\n- Unreleased: x.\n- 2026-11-28 v3.3.0: a.\n- 2026-11-24 v3.2.1: b.\n"
    assert latest_release_date(text) == date(2026, 11, 28)
    with pytest.raises(AssertionError):
        latest_release_date("- Unreleased: x.\n")


def test_stale_records_by_date() -> None:
    names = ["2026-11-27-a.md", "2026-11-28-b.md", "2026-12-01-c.md", "README.md"]
    assert stale_records(names, "2026-11-28") == ["2026-11-27-a.md"]
    assert stale_records(names, "2026-11-27") == []
