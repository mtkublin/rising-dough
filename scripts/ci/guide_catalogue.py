"""The guide catalogue as text: one owner for G41 and the release-notes PR check.

Stdlib only. Needs ``budget_planner`` importable (``PYTHONPATH=<root>/src``). Run as a script it
prints the per-tour lines as JSON, so the PR check can read a ``git archive`` of any commit:

  PYTHONPATH=<root>/src python3 scripts/ci/guide_catalogue.py
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections.abc import Iterable, Mapping

from budget_planner.domain import guide
from budget_planner.web import guide_copy as copy, guide_copy_overlay as overlay_copy


def _pins(pins: Iterable[copy.PinCopy]) -> str:
    return ",".join(f"{p.number}:{p.target}:{int(p.starter_only)}" for p in pins)


def tour_lines(kind: str, tours: Mapping[str, copy.PageTourCopy]) -> dict[str, str]:
    """Tour id -> its G41 line (kind, id, step, admin flag, pin numbers and targets)."""
    lines: dict[str, str] = {}
    for key in sorted(tours):
        tour = tours[key]
        pins = tour.pins or (*copy.STEP_COPY[tour.step].pins, *copy.STEP_COPY[tour.step].done_pins)
        lines[key] = f"{kind}|{key}|{tour.step}|{int(tour.admin_only)}|{_pins(pins)}"
    return lines


def all_tour_lines() -> dict[str, str]:
    """Every page and overlay tour by id; an id in both kinds keeps both lines."""
    merged: dict[str, str] = tour_lines("page", copy.PAGE_TOURS)
    for key, line in tour_lines("overlay", overlay_copy.OVERLAY_TOURS).items():
        merged[key] = f"{merged[key]}\n{line}" if key in merged else line
    return merged


def serialise() -> str:
    """The catalogue as one deterministic text: sorted where order carries no meaning."""
    lines = [f"chapter|{c.number}|{c.name}" for c in guide.CHAPTERS]
    lines += [f"step|{s.key}|{s.chapter}|{s.route}|{s.kind}|{s.ring or ''}" for s in guide.STEPS]
    for step in guide.STEPS:
        text = copy.STEP_COPY[step.key]
        lines.append(f"stepcopy|{step.key}|{_pins(text.pins)}|{_pins(text.done_pins)}")
    lines += tour_lines("page", copy.PAGE_TOURS).values()
    lines += tour_lines("overlay", overlay_copy.OVERLAY_TOURS).values()
    lines += [
        f"registry|{t.tour_id}|{t.kind}|{int(t.admin_only)}|{int(t.needs_starter)}|"
        + ",".join(p.target for p in t.pins)
        for t in guide.GUIDE_OVERLAYS
    ]
    return "\n".join(lines)


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


if __name__ == "__main__":
    json.dump(all_tour_lines(), sys.stdout, sort_keys=True)
