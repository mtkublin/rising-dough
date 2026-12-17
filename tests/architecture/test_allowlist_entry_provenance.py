"""G42: allowlist entries added from 2026-12-17 name an issue and the ADR-0130 amendment (#750)."""

from __future__ import annotations

import re
import tomllib
from datetime import date
from pathlib import Path

from tests.architecture._ratchet import ALLOWLIST_DIR, TABLES

SINCE = date(2026, 12, 17)


def provenance_problems(name: str, data: dict[str, list[dict[str, str]]]) -> list[str]:
    """Entries with ``added >= SINCE`` need ``#<n>`` and ``ADR-0130`` in ``reason``."""
    problems: list[str] = []
    for table in TABLES:
        for raw in data.get(table, []):
            added = raw.get("added")
            if added is None or date.fromisoformat(added) < SINCE:
                continue
            reason = raw.get("reason", "")
            if not re.search(r"#\d+", reason) or "ADR-0130" not in reason:
                problems.append(
                    f"{name} [{table}] {raw.get('path')}: reason needs #<n> and ADR-0130"
                )
    return problems


def test_new_allowlist_entries_name_issue_and_amendment() -> None:
    problems: list[str] = []
    for path in sorted(Path(ALLOWLIST_DIR).glob("*.toml")):
        problems += provenance_problems(path.name, tomllib.loads(path.read_text(encoding="utf-8")))
    assert not problems, "\n".join(problems)


def test_provenance_check_cases() -> None:
    ok = {
        "entry": [
            {"path": "a", "added": "2026-12-17", "reason": "#745 ADR-0130 amendment 2026-12-17"}
        ]
    }
    assert provenance_problems("x", ok) == []
    bad = {"entry": [{"path": "a", "added": "2026-12-17", "reason": "needed"}]}
    assert len(provenance_problems("x", bad)) == 1
    old = {"entry": [{"path": "a", "added": "2026-11-01", "reason": "legacy"}]}
    assert provenance_problems("x", old) == []
    assert provenance_problems("x", {"entry": [{"path": "a"}]}) == []
