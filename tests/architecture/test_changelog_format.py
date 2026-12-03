# Guard docstrings and teaching messages are prose; long lines are intentional.
# ruff: noqa: E501
"""ADR docs-structure §3: docs/CHANGELOG.md is one line per release, newest first (T-DD06, T-DD12).

Every bullet is ``- YYYY-MM-DD vX.Y.Z: <summary>`` or one ``- Unreleased: <summary>`` at the top.
Versions are unique and strictly descending, dates never increase going down. The file alone is the
source of truth (no git tags: CI checkouts have none). Per-item history lives in commit messages,
PR descriptions and the issue tracker, not here.
"""

from __future__ import annotations

import re
from datetime import date

import pytest

from tests.architecture._ratchet import REPO_ROOT

CHANGELOG = REPO_ROOT / "docs" / "CHANGELOG.md"
LINE = re.compile(r"^- (?:(\d{4}-\d{2}-\d{2}) v(\d+)\.(\d+)\.(\d+)|Unreleased): .+")
TEACH = (
    "CHANGELOG format: one line per release, `- YYYY-MM-DD vX.Y.Z: <summary>`, versions unique and "
    "descending, dates non-increasing, plus at most one `- Unreleased: <summary>` at the top. "
    "Per-item history goes in the commit message and PR description."
)


def changelog_problems(text: str) -> list[str]:
    """Problems for a CHANGELOG body: bad bullets, bad dates, duplicate or unordered versions, misplaced Unreleased."""
    problems: list[str] = []
    unreleased = 0
    seen = 0
    previous: tuple[int, int, int] | None = None
    previous_date: date | None = None
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.startswith("- "):
            continue
        match = LINE.match(line)
        if match is None:
            problems.append(f"line {number}: not a release line: {line[:80]}")
            continue
        seen += 1
        if match.group(1) is None:
            unreleased += 1
            if seen > 1:
                problems.append(f"line {number}: Unreleased must be the first line")
            continue
        version = (int(match.group(2)), int(match.group(3)), int(match.group(4)))
        label = "v{}.{}.{}".format(*version)
        try:
            released = date.fromisoformat(match.group(1))
        except ValueError:
            problems.append(f"line {number}: {match.group(1)} is not a valid date")
            released = None
        if previous is not None:
            if version == previous:
                problems.append(f"line {number}: duplicate version {label}")
            elif version > previous:
                problems.append(f"line {number}: {label} is not older than the line above")
        if released is not None:
            if previous_date is not None and released > previous_date:
                problems.append(f"line {number}: date {released} is later than the line above")
            previous_date = released
        previous = version
    if unreleased > 1:
        problems.append(f"{unreleased} Unreleased lines (at most one)")
    return problems


def test_changelog_is_release_lines_only() -> None:
    text = CHANGELOG.read_text(encoding="utf-8")
    assert "\n- " in text
    problems = changelog_problems(text)
    assert not problems, "\n" + TEACH + "\n" + "\n".join(f"  - {p}" for p in problems)


def test_changelog_format_accepts_good_file() -> None:
    good = "# Changelog\n\n- Unreleased: docs diet.\n- 2026-11-28 v3.3.0: UI.\n- 2026-11-28 v3.2.1: fix.\n- 2026-11-01 v3.0.0: old.\n"
    assert changelog_problems(good) == []


def test_changelog_format_detects_bad_lines() -> None:
    assert changelog_problems("- 2026-11-28 T-UR16: polish (abc123).\n") == [
        "line 1: not a release line: - 2026-11-28 T-UR16: polish (abc123)."
    ]
    assert changelog_problems("- 2026-11-28 v3.3.0:\n") == [
        "line 1: not a release line: - 2026-11-28 v3.3.0:"
    ]
    assert changelog_problems("- Unreleased: a.\n- Unreleased: b.\n") == [
        "line 2: Unreleased must be the first line",
        "2 Unreleased lines (at most one)",
    ]


def test_changelog_format_detects_duplicate_version() -> None:
    text = "- 2026-11-28 v3.3.0: a.\n- 2026-11-27 v3.3.0: b.\n"
    assert changelog_problems(text) == ["line 2: duplicate version v3.3.0"]


def test_changelog_format_detects_out_of_order() -> None:
    text = "- 2026-11-27 v3.2.0: a.\n- 2026-11-26 v3.3.0: b.\n"
    assert changelog_problems(text) == ["line 2: v3.3.0 is not older than the line above"]
    text = "- 2026-11-26 v3.3.0: a.\n- 2026-11-27 v3.2.0: b.\n"
    assert changelog_problems(text) == ["line 2: date 2026-11-27 is later than the line above"]


def test_changelog_format_detects_bad_date_and_late_unreleased() -> None:
    assert changelog_problems("- 2026-13-40 v3.3.0: a.\n") == [
        "line 1: 2026-13-40 is not a valid date"
    ]
    text = "- 2026-11-28 v3.3.0: a.\n- Unreleased: b.\n"
    assert changelog_problems(text) == ["line 2: Unreleased must be the first line"]


@pytest.mark.parametrize("line", ["- 2026-11-28 v3.3.0: x", "- Unreleased: x"])
def test_release_line_pattern_accepts(line: str) -> None:
    assert LINE.match(line)
