"""Guard G41: the step catalogue hash is pinned next to `GUIDE_VERSION` (ADR-0192 §9 rule 6).

The hash covers what a step or tour change moves for a returning user: step ids, chapters, routes,
kinds and ring targets (`domain.guide.STEPS`), and every tour's id, pin numbers and targets (the
card copy keys of `web.guide_copy`). Card wording is not hashed: a typo fix needs no version bump.
Changing the catalogue without `GUIDE_VERSION` and `GUIDE_CATALOGUE_HASH` fails with the bump
instruction (ADR-0192 decision 3: the re-offer rides on `GUIDE_VERSION`).
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping

from budget_planner.domain import guide
from budget_planner.web import guide_copy as copy, guide_copy_overlay as overlay_copy

BUMP: str = (
    "The guide catalogue changed (steps, routes, rings, tours or pins). Bump GUIDE_VERSION in "
    "src/budget_planner/domain/guide.py and set GUIDE_CATALOGUE_HASH to {new!r} (was {old!r}), "
    "so returning users are offered the new tour."
)


def _pins(pins: Iterable[copy.PinCopy]) -> str:
    return ",".join(f"{p.number}:{p.target}:{int(p.starter_only)}" for p in pins)


def _tour_lines(kind: str, tours: Mapping[str, copy.PageTourCopy]) -> list[str]:
    lines: list[str] = []
    for key in sorted(tours):
        tour = tours[key]
        pins = tour.pins or (*copy.STEP_COPY[tour.step].pins, *copy.STEP_COPY[tour.step].done_pins)
        lines.append(f"{kind}|{key}|{tour.step}|{int(tour.admin_only)}|{_pins(pins)}")
    return lines


def serialise() -> str:
    """The catalogue as one deterministic text: sorted where order carries no meaning."""
    lines = [f"chapter|{c.number}|{c.name}" for c in guide.CHAPTERS]
    lines += [f"step|{s.key}|{s.chapter}|{s.route}|{s.kind}|{s.ring or ''}" for s in guide.STEPS]
    for step in guide.STEPS:
        text = copy.STEP_COPY[step.key]
        lines.append(f"stepcopy|{step.key}|{_pins(text.pins)}|{_pins(text.done_pins)}")
    lines += _tour_lines("page", copy.PAGE_TOURS)
    lines += _tour_lines("overlay", overlay_copy.OVERLAY_TOURS)
    lines += [
        f"registry|{t.tour_id}|{t.kind}|{int(t.admin_only)}|{int(t.needs_starter)}|"
        + ",".join(p.target for p in t.pins)
        for t in guide.GUIDE_OVERLAYS
    ]
    return "\n".join(lines)


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def test_the_catalogue_hash_is_pinned_next_to_the_version() -> None:
    assert digest(serialise()) == guide.GUIDE_CATALOGUE_HASH, BUMP.format(
        new=digest(serialise()), old=guide.GUIDE_CATALOGUE_HASH
    )


def test_the_serialisation_is_deterministic() -> None:
    assert serialise() == serialise()
    assert len(digest(serialise())) == 16


def test_a_changed_step_changes_the_hash() -> None:
    """Fixture: a moved ring target is not the pinned catalogue any more."""
    text = serialise()
    assert digest(text.replace("|do|new-account", "|do|new-acct")) != digest(text)
    assert digest(text.replace("page|/today|", "page|/tday|")) != digest(text)


def test_the_bump_message_tells_what_to_do() -> None:
    message = BUMP.format(new="abc", old="def")
    assert "Bump GUIDE_VERSION" in message
    assert "GUIDE_CATALOGUE_HASH to 'abc' (was 'def')" in message
