"""The shipped release notes file and its loader (ADR-0191 §1, §4.1)."""

from __future__ import annotations

from pathlib import Path

from budget_planner.adapters import release_notes as loader
from budget_planner.domain.guide import GUIDE_OVERLAYS
from budget_planner.domain.release_notes import NoteEntry, ReleaseNotes
from budget_planner.web.guide_copy import PAGE_TOURS


def test_packaged_file_loads_through_the_loader() -> None:
    assert loader.load() == (
        ReleaseNotes(
            (3, 11, 0),
            (
                NoteEntry(
                    title="What's new",
                    body="After each update you see what changed, with a tour where there is one.",
                ),
            ),
        ),
    )


def test_every_named_tour_is_in_the_guide_catalogue() -> None:
    known = set(PAGE_TOURS) | {t.tour_id for t in GUIDE_OVERLAYS}
    named = {t for release in loader.load() for e in release.entries for t in e.tours}
    assert named <= known


def test_path_override_reads_another_file(tmp_path: Path) -> None:
    other = tmp_path / "notes.toml"
    other.write_text(
        '[[release]]\nversion = "9.9.9"\n[[release.entry]]\ntitle = "X"\nbody = "Y"\n',
        encoding="utf-8",
    )
    assert loader.load(other) == (ReleaseNotes((9, 9, 9), (NoteEntry("X", "Y"),)),)
