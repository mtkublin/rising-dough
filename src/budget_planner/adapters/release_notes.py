"""Reads the release notes file (ADR-0191 §1).

The packaged ``release_notes.toml`` by default; ``BUDGET_RELEASE_NOTES_PATH`` points the
e2e test at another file. The caller calls :func:`load` once at startup and keeps the result;
parsing and selection are :mod:`budget_planner.domain.release_notes`.
"""

from __future__ import annotations

from importlib import resources
from pathlib import Path

from budget_planner.domain.release_notes import ReleaseNotes, parse


def load(path: Path | None = None) -> tuple[ReleaseNotes, ...]:
    """Read and parse the notes file; a malformed file raises."""
    source = path or resources.files("budget_planner").joinpath("release_notes.toml")
    return parse(source.read_bytes().decode())
