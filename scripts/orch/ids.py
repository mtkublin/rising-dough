"""Work-item ids (issue-number work ids ADR, #703): the one owner of the id forms.

The issue number is the work id: key ``#703``, commit subject ``feat(#703): ...``, branch
``wi/<work>/703`` (no ``#`` in a branch name). Legacy ``T-XXnn`` ids (``T-MT91``) and the ad-hoc
ids older runs used for bookkeeping items (``MERGEMAIN``, ``T-MT98-baselines``) stay valid
everywhere: key, subject token and branch segment are the id itself.

``item_key`` normalizes user input (``703``, ``#703``, ``T-MT91``); ``branch_segment`` is the
last part of ``wi/<work>/<segment>``; ``subject_ok`` checks a commit subject. Loaded by path from
``scripts/ci/check_item.py``, ``scripts/ci/agent_guard.py`` and the other ``scripts/orch``
scripts. Stdlib only; must import on Python 3.9 (the SessionStart hook loads the ledger).
"""

from __future__ import annotations

import re
import sys

# A legacy id starts with a letter (``T-MT91``, ``SCRIBE8``, ``T-MT98-baselines``); digits only
# would be an issue number.
LEGACY_ID = re.compile(r"^[A-Za-z][A-Za-z0-9._-]*$")
ISSUE_ID = re.compile(r"^#?([1-9][0-9]*)$")
SUBJECT_TYPES = "feat|fix|docs|refactor|test|chore|ci|perf|build|style|revert"


def item_key(raw: str) -> str:
    """``#<n>`` for ``<n>`` or ``#<n>``; a legacy id (``T-MT91``) unchanged; else ValueError."""
    value = raw.strip()
    found = ISSUE_ID.match(value)
    if found:
        return f"#{found.group(1)}"
    if LEGACY_ID.match(value):
        return value
    raise ValueError(f"bad work id {raw!r}: use the issue number (#703 or 703) or a T-id")


def issue_number(key: str) -> int | None:
    """The issue number of a ``#<n>`` key (or ``<n>``); None for a ``T-...`` id."""
    found = ISSUE_ID.match(key.strip())
    return int(found.group(1)) if found else None


def branch_segment(key: str) -> str:
    """Last part of the item branch ``wi/<work>/<segment>``: ``703`` for ``#703``."""
    number = issue_number(key)
    return str(number) if number is not None else key


def item_branch(work: str, key: str) -> str:
    return f"wi/{work}/{branch_segment(key)}"


def _token_pattern(key: str) -> str:
    if issue_number(key) is not None:
        # ``(#70)`` must not accept ``(#703)``; ``(#703, #704)`` is fine
        return rf"{re.escape(item_key(key))}(?![0-9])[^)]*"
    return rf"{re.escape(key)}[^)]*"  # legacy: ``(T-GS46a)`` passes for T-GS46, as before


def subject_ok(subject: str, keys: tuple[str, ...]) -> bool:
    """``<type>(<one of keys>...)!?: <text>``; a key is ``#<n>`` or a ``T-...`` id."""
    tokens = "|".join(f"(?:{_token_pattern(k)})" for k in keys)
    return re.match(rf"^({SUBJECT_TYPES})\((?:{tokens})\)!?: \S", subject) is not None


def subject_form(key: str) -> str:
    """The subject example for a key: ``<type>(#703): ...``."""
    token = item_key(key) if issue_number(key) is not None else key
    return f"'<type>({token}): ...'"


def main(argv: list[str]) -> int:
    """``ids.py <id>`` prints ``<key> <branch segment>`` (``#703 703``); exit 2 on a bad id.

    Used by ``scripts/ci/merge_item.sh`` (a shell script cannot load this module)."""
    if len(argv) != 1:
        print("usage: ids.py <id>", file=sys.stderr)
        return 2
    try:
        key = item_key(argv[0])
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    print(f"{key} {branch_segment(key)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
