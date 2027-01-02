"""Release notes parsing, version comparison and selection (ADR-0191 §1, §3)."""

from __future__ import annotations

import pytest

from budget_planner.domain.release_notes import (
    BODY_MAX,
    TITLE_MAX,
    NoteEntry,
    ReleaseNotes,
    ReleaseNotesError,
    TourOffer,
    parse,
    parse_app_version,
    pending,
    visible_tours,
)


def _rel(version: tuple[int, int, int]) -> ReleaseNotes:
    return ReleaseNotes(version=version, entries=(NoteEntry("t", "b"),))


def _file(version: str = "3.11.0", extra: str = "") -> str:
    return (
        f'[[release]]\nversion = "{version}"\n\n[[release.entry]]\ntitle = "T"\nbody = "B"\n{extra}'
    )


def test_parse_reads_versions_entries_and_tours() -> None:
    text = (
        _file("3.11.0", 'tours = ["/today", "paid-by"]\n') + '\n[[release]]\nversion = "3.12.10"\n'
    )
    notes = parse(text)
    assert notes == (
        ReleaseNotes((3, 11, 0), (NoteEntry(title="T", body="B", tours=("/today", "paid-by")),)),
        ReleaseNotes((3, 12, 10), ()),
    )
    assert notes[1].label == "3.12.10"


def test_parse_empty_file_is_no_releases() -> None:
    assert parse("") == ()


@pytest.mark.parametrize("bad", ["v3.11.0", "3.11", "3.11.0.1", "03.1.0", "3.x.0", "", "3.11.0 "])
def test_parse_rejects_bad_semver(bad: str) -> None:
    with pytest.raises(ReleaseNotesError, match="bad version"):
        parse(_file(bad))


def test_parse_rejects_non_string_version() -> None:
    with pytest.raises(ReleaseNotesError, match="version must be a string"):
        parse("[[release]]\nversion = 3\n")


def test_parse_rejects_duplicate_version() -> None:
    with pytest.raises(ReleaseNotesError, match=r"duplicate version 3\.11\.0"):
        parse(_file("3.11.0") + "\n" + _file("3.11.0"))


def test_parse_title_and_body_limits() -> None:
    ok = (
        '[[release]]\nversion = "1.0.0"\n[[release.entry]]\n'
        f'title = "{"a" * TITLE_MAX}"\nbody = "{"b" * BODY_MAX}"\n'
    )
    assert len(parse(ok)[0].entries[0].title) == TITLE_MAX
    assert len(parse(ok)[0].entries[0].body) == BODY_MAX
    long_title = ok.replace("a" * TITLE_MAX, "a" * (TITLE_MAX + 1))
    with pytest.raises(ReleaseNotesError, match="title is over 60"):
        parse(long_title)
    long_body = ok.replace("b" * BODY_MAX, "b" * (BODY_MAX + 1))
    with pytest.raises(ReleaseNotesError, match="body is over 200"):
        parse(long_body)


def test_parse_requires_title_and_body() -> None:
    with pytest.raises(ReleaseNotesError, match="title must be a non-empty string"):
        parse('[[release]]\nversion = "1.0.0"\n[[release.entry]]\nbody = "b"\n')
    with pytest.raises(ReleaseNotesError, match="body must be a non-empty string"):
        parse('[[release]]\nversion = "1.0.0"\n[[release.entry]]\ntitle = "t"\nbody = ""\n')


@pytest.mark.parametrize(
    ("text", "key"),
    [
        ("[other]\nx = 1\n", "other"),
        ('[[release]]\nversion = "1.0.0"\nnote = "x"\n', "note"),
        (_file(extra='colour = "red"\n'), "colour"),
    ],
)
def test_parse_rejects_unknown_key(text: str, key: str) -> None:
    with pytest.raises(ReleaseNotesError, match=f"unknown key.*{key}"):
        parse(text)


def test_parse_rejects_bad_shapes() -> None:
    with pytest.raises(ReleaseNotesError, match="tours must be a list"):
        parse(_file(extra="tours = 5\n"))
    with pytest.raises(ReleaseNotesError, match="tours must be a list"):
        parse(_file(extra="tours = [1]\n"))
    with pytest.raises(ReleaseNotesError, match="invalid TOML"):
        parse("[[release")
    with pytest.raises(ReleaseNotesError, match="release must be an array"):
        parse('release = "x"\n')
    with pytest.raises(ReleaseNotesError, match="entry must be an array"):
        parse('[[release]]\nversion = "1.0.0"\nentry = "x"\n')
    with pytest.raises(ReleaseNotesError, match="entry must be a table"):
        parse('[[release]]\nversion = "1.0.0"\nentry = ["x"]\n')


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("v3.11.0", (3, 11, 0)),
        ("v0.0.1", (0, 0, 1)),
        ("v10.20.30", (10, 20, 30)),
        ("dev", None),
        ("sha-1a2b3c4", None),
        ("3.11.0", None),
        ("v3.11", None),
        ("v3.11.0-rc1", None),
        ("xv3.11.0", None),
        ("v3.11.0x", None),
    ],
)
def test_parse_app_version(text: str, expected: tuple[int, int, int] | None) -> None:
    assert parse_app_version(text) == expected


def test_pending_selects_between_seen_and_running_newest_first() -> None:
    notes = (_rel((3, 11, 0)), _rel((3, 13, 0)), _rel((3, 14, 0)))
    got = pending(notes, (3, 10, 1), (3, 13, 0))
    assert [r.version for r in got] == [(3, 13, 0), (3, 11, 0)]


def test_pending_bounds_are_seen_exclusive_running_inclusive() -> None:
    notes = (_rel((3, 10, 1)), _rel((3, 11, 0)))
    assert [r.version for r in pending(notes, (3, 10, 1), (3, 11, 0))] == [(3, 11, 0)]
    assert pending(notes, (3, 11, 0), (3, 11, 0)) == ()
    assert pending(notes, (3, 11, 0), (3, 10, 1)) == ()


def test_pending_none_seen_or_running_is_nothing() -> None:
    notes = (_rel((3, 11, 0)),)
    assert pending(notes, None, (3, 11, 0)) == ()
    assert pending(notes, (3, 10, 1), None) == ()
    assert pending(notes, None, None) == ()


_CATALOGUE = {
    "/today": TourOffer("/today", "/today", admin_only=False, needs_starter=False),
    "/admin": TourOffer("/admin", "/admin", admin_only=True, needs_starter=False),
    "/starter": TourOffer("/starter", "/starter", admin_only=False, needs_starter=True),
    "paid-by": TourOffer("paid-by", None, admin_only=False, needs_starter=False),
    "/goals/{goal_id}": TourOffer("/goals/{goal_id}", None, admin_only=False, needs_starter=False),
}


def _visible(tours: tuple[str, ...], *, admin: bool, starter: bool) -> list[str]:
    entry = NoteEntry("t", "b", tours)
    got = visible_tours(entry, _CATALOGUE, is_admin=admin, starter_shown=starter)
    return [o.tour_id for o in got]


def test_visible_tours_member_without_starter() -> None:
    tours = ("/today", "/admin", "/starter", "paid-by", "/goals/{goal_id}")
    assert _visible(tours, admin=False, starter=False) == ["/today"]


def test_visible_tours_admin_with_starter_keeps_fixed_pages_only() -> None:
    tours = ("/today", "/admin", "/starter", "paid-by", "/goals/{goal_id}")
    assert _visible(tours, admin=True, starter=True) == ["/today", "/admin", "/starter"]


def test_visible_tours_each_filter_alone() -> None:
    assert _visible(("/admin",), admin=True, starter=False) == ["/admin"]
    assert _visible(("/admin",), admin=False, starter=True) == []
    assert _visible(("/starter",), admin=False, starter=True) == ["/starter"]
    assert _visible(("/starter",), admin=True, starter=False) == []


def test_visible_tours_drops_unknown_ids_and_keeps_order() -> None:
    assert _visible(("/starter", "nope", "/today"), admin=False, starter=True) == [
        "/starter",
        "/today",
    ]
    assert _visible((), admin=True, starter=True) == []
