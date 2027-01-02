"""Release notes: parsing, app version comparison, pending-notes selection (ADR-0191 §1, §3).

Pure (G22): the file text and the tour catalogue come in as arguments; the
edge that reads the packaged file is :mod:`budget_planner.adapters.release_notes`.
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

Version = tuple[int, int, int]

TITLE_MAX = 60
BODY_MAX = 200

_NUM = r"(0|[1-9][0-9]*)"
_SEMVER = re.compile(rf"{_NUM}\.{_NUM}\.{_NUM}", re.ASCII)
_APP_VERSION = re.compile(rf"v{_NUM}\.{_NUM}\.{_NUM}", re.ASCII)

_TOP_KEYS = frozenset({"release"})
_RELEASE_KEYS = frozenset({"version", "entry"})
_ENTRY_KEYS = frozenset({"title", "body", "tours"})


class ReleaseNotesError(ValueError):
    """The notes file is malformed."""


@dataclass(frozen=True, slots=True)
class NoteEntry:
    title: str
    body: str
    tours: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ReleaseNotes:
    version: Version
    entries: tuple[NoteEntry, ...]

    @property
    def label(self) -> str:
        """``X.Y.Z`` without the ``v``."""
        return ".".join(str(part) for part in self.version)


@dataclass(frozen=True, slots=True)
class TourOffer:
    """A tour as the catalogue describes it; ``url`` is ``None`` when no fixed page opens it."""

    tour_id: str
    url: str | None
    admin_only: bool
    needs_starter: bool


def _version(text: str) -> Version:
    match = _SEMVER.fullmatch(text)
    if match is None:
        raise ReleaseNotesError(f"bad version {text!r}: expected X.Y.Z")
    return (int(match[1]), int(match[2]), int(match[3]))


def parse_app_version(text: str) -> Version | None:
    """``v3.11.0`` -> ``(3, 11, 0)``; ``None`` for ``dev``, ``sha-...`` or anything else."""
    match = _APP_VERSION.fullmatch(text)
    if match is None:
        return None
    return (int(match[1]), int(match[2]), int(match[3]))


def _check_keys(table: Mapping[str, object], allowed: frozenset[str], where: str) -> None:
    unknown = sorted(set(table) - allowed)
    if unknown:
        raise ReleaseNotesError(f"unknown key in {where}: {', '.join(unknown)}")


def _string_field(table: Mapping[str, object], key: str, limit: int, where: str) -> str:
    value = table.get(key)
    if not isinstance(value, str) or not value:
        raise ReleaseNotesError(f"{where}: {key} must be a non-empty string")
    if len(value) > limit:
        raise ReleaseNotesError(f"{where}: {key} is over {limit} characters")
    return value


def _parse_entry(raw: object, where: str) -> NoteEntry:
    if not isinstance(raw, dict):
        raise ReleaseNotesError(f"{where}: entry must be a table")
    _check_keys(raw, _ENTRY_KEYS, where)
    tours = raw.get("tours", [])
    if not isinstance(tours, list) or not all(isinstance(t, str) for t in tours):
        raise ReleaseNotesError(f"{where}: tours must be a list of strings")
    return NoteEntry(
        title=_string_field(raw, "title", TITLE_MAX, where),
        body=_string_field(raw, "body", BODY_MAX, where),
        tours=tuple(tours),
    )


def parse(text: str) -> tuple[ReleaseNotes, ...]:
    """Parse the notes file; raise :class:`ReleaseNotesError` on any rule break."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ReleaseNotesError(f"invalid TOML: {exc}") from exc
    _check_keys(data, _TOP_KEYS, "file")
    releases = data.get("release", [])
    if not isinstance(releases, list):
        raise ReleaseNotesError("release must be an array of tables")
    out: list[ReleaseNotes] = []
    seen: set[Version] = set()
    for raw in releases:
        _check_keys(raw, _RELEASE_KEYS, "release")
        version_text = raw.get("version")
        if not isinstance(version_text, str):
            raise ReleaseNotesError("release: version must be a string")
        version = _version(version_text)
        if version in seen:
            raise ReleaseNotesError(f"duplicate version {version_text}")
        seen.add(version)
        raw_entries = raw.get("entry", [])
        if not isinstance(raw_entries, list):
            raise ReleaseNotesError(f"release {version_text}: entry must be an array of tables")
        entries = tuple(_parse_entry(e, f"release {version_text}") for e in raw_entries)
        out.append(ReleaseNotes(version=version, entries=entries))
    return tuple(out)


def pending(
    notes: Sequence[ReleaseNotes], seen: Version | None, running: Version | None
) -> tuple[ReleaseNotes, ...]:
    """Releases with ``seen < version <= running``, newest first; nothing when either is unknown."""
    if seen is None or running is None:
        return ()
    chosen = [r for r in notes if seen < r.version <= running]
    return tuple(sorted(chosen, key=lambda r: r.version, reverse=True))


def visible_tours(
    entry: NoteEntry,
    catalogue: Mapping[str, TourOffer],
    *,
    is_admin: bool,
    starter_shown: bool,
) -> tuple[TourOffer, ...]:
    """The entry's tours a user can open with ``show me`` (ADR-0191 §3, W1.6).

    Drops unknown ids, tours without a fixed page (``url`` is ``None``), admin-only tours
    for a member and starter tours while the starter is hidden.
    """
    offers = (catalogue.get(tour_id) for tour_id in entry.tours)
    return tuple(
        offer
        for offer in offers
        if offer is not None
        and offer.url is not None
        and (is_admin or not offer.admin_only)
        and (starter_shown or not offer.needs_starter)
    )
