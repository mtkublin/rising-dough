"""Guard G41: the step catalogue hash is pinned next to `GUIDE_VERSION` (ADR-0192 §9 rule 6).

The hash covers what a step or tour change moves for a returning user: step ids, chapters, routes,
kinds and ring targets (`domain.guide.STEPS`), and every tour's id, pin numbers and targets (the
card copy keys of `web.guide_copy`). Card wording is not hashed: a typo fix needs no version bump.
Changing the catalogue without `GUIDE_VERSION` and `GUIDE_CATALOGUE_HASH` fails with the bump
instruction (ADR-0192 decision 3: the re-offer rides on `GUIDE_VERSION`).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

from budget_planner.domain import guide

BUMP: str = (
    "The guide catalogue changed (steps, routes, rings, tours or pins). Bump GUIDE_VERSION in "
    "src/budget_planner/domain/guide.py and set GUIDE_CATALOGUE_HASH to {new!r} (was {old!r}), "
    "so returning users are offered the new tour."
)


ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location(
    "guide_catalogue", ROOT / "scripts/ci/guide_catalogue.py"
)
assert _spec is not None and _spec.loader is not None
_catalogue = importlib.util.module_from_spec(_spec)
sys.modules["guide_catalogue"] = _catalogue
_spec.loader.exec_module(_catalogue)
serialise = _catalogue.serialise
digest = _catalogue.digest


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
