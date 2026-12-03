# Guard docstrings and teaching messages are prose; long lines are intentional.
# ruff: noqa: E501
"""ADR docs-structure §3: docs/CHANGELOG.md is one line per release tag, newest first (T-DD06, T-DD12).

Every bullet is ``- YYYY-MM-DD vX.Y.Z: <summary>`` for an existing git tag, or one ``- Unreleased: <summary>``.
Per-item history lives in commit messages, PR descriptions and the issue tracker, not here.
"""

from __future__ import annotations

import re
import subprocess

import pytest

from tests.architecture._ratchet import REPO_ROOT

CHANGELOG = REPO_ROOT / "docs" / "CHANGELOG.md"
LINE = re.compile(r"^- (?:(\d{4}-\d{2}-\d{2}) (v\d+\.\d+\.\d+)|Unreleased): .+")
TEACH = (
    "CHANGELOG format: one line per release, `- YYYY-MM-DD vX.Y.Z: <summary>` (an existing git tag), plus at "
    "most one `- Unreleased: <summary>`. Per-item history goes in the commit message and PR description."
)


def changelog_problems(text: str, tags: set[str]) -> list[str]:
    """Problems for a CHANGELOG body: non-conforming bullets, unknown tags, more than one Unreleased."""
    problems: list[str] = []
    unreleased = 0
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.startswith("- "):
            continue
        match = LINE.match(line)
        if match is None:
            problems.append(f"line {number}: not a release line: {line[:80]}")
        elif match.group(2) is None:
            unreleased += 1
        elif match.group(2) not in tags:
            problems.append(f"line {number}: {match.group(2)} is not a git tag")
    if unreleased > 1:
        problems.append(f"{unreleased} Unreleased lines (at most one)")
    return problems


def _tags() -> set[str]:
    done = subprocess.run(
        ["git", "tag"],  # noqa: S607 - git from PATH
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    return set(done.stdout.split())


def test_changelog_is_release_lines_only() -> None:
    tags = _tags()
    assert tags, "no git tags in this checkout: the CHANGELOG guard cannot run"
    text = CHANGELOG.read_text(encoding="utf-8")
    assert "\n- " in text
    problems = changelog_problems(text, tags)
    assert not problems, "\n" + TEACH + "\n" + "\n".join(f"  - {p}" for p in problems)


def test_changelog_format_detects_bad_lines() -> None:
    tags = {"v3.3.0"}
    good = "# Changelog\n\n- Unreleased: docs diet.\n- 2026-11-28 v3.3.0: UI redesign released.\n"
    assert changelog_problems(good, tags) == []
    assert changelog_problems("- 2026-11-28 T-UR16: polish (abc123).\n", tags) == [
        "line 1: not a release line: - 2026-11-28 T-UR16: polish (abc123)."
    ]
    assert changelog_problems("- 2026-11-28 v9.9.9: nope.\n", tags) == [
        "line 1: v9.9.9 is not a git tag"
    ]
    assert changelog_problems("- Unreleased: a.\n- Unreleased: b.\n", tags) == [
        "2 Unreleased lines (at most one)"
    ]
    assert changelog_problems("- 2026-11-28 v3.3.0:\n", tags)


@pytest.mark.parametrize("line", ["- 2026-11-28 v3.3.0: x", "- Unreleased: x"])
def test_release_line_pattern_accepts(line: str) -> None:
    assert LINE.match(line)
