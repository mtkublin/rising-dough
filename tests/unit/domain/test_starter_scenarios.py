"""The 16 simulator scenarios as regression tests for ``starter_view`` (requirements §12.2 S1.11).

Every target of the simulator README (ADR-0128) is one test: 47 tuning checks (s1-s13, each plus
the bounce check) and 8 held-back checks (h1-h3). Seeds 0..1 by default (the ~15 s CPU budget of
the default suite); ``STARTER_SCENARIO_SEEDS=20`` or ``=100`` runs the simulator's own counts, and
the strict xfails below are set from the default, so they can differ there. A target that misses
with the rules as written is a strict xfail with scenario, target and actual (decision GS3: a
retune is a requirements edit plus operator approval, never a constant change here).
"""

from __future__ import annotations

import os
import statistics
from collections.abc import Callable
from functools import cache
from typing import Any

import pytest

from tests.unit.domain.starter_scenarios import (
    BOUNCES,
    BY_KEY,
    CHECKS,
    SCENARIOS,
    Check,
    mean_band,
    simulate,
)

SEEDS = int(os.environ.get("STARTER_SCENARIO_SEEDS", "2"))

# (scenario, check label) -> reason, for targets that miss once the code matches S1.1-S1.11.
_BOUNCE = BOUNCES.label
_OVERFLOW = CHECKS["h1"][1].label
EXPECTED_MISSES: dict[tuple[str, str], str] = {
    ("s5", _BOUNCE): (
        "scenario s5: target bounces <= 1 per 30d (p90), actual 1.484 (2 seeds); "
        "GS3 retune follow-up"
    ),
    ("h2", _BOUNCE): (
        "scenario h2: target bounces <= 1 per 30d (p90), actual 2.637 (2 seeds); "
        "accepted miss (ADR-0128), GS3 retune follow-up"
    ),
    ("h1", _OVERFLOW): (
        "scenario h1: target overflowing share <= 0.35 (med), actual 0.408 (2 seeds); "
        "GS3 retune follow-up"
    ),
}


@cache
def _runs(key: str) -> tuple[dict[str, list[Any]], ...]:
    return tuple(simulate(BY_KEY[key], seed) for seed in range(SEEDS))


def _pct(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, max(0, round(q * (len(xs) - 1))))]


AGGREGATES: dict[str, Callable[[list[float]], float]] = {
    "med": statistics.median,
    "p90": lambda v: _pct(v, 0.9),
    "p10": lambda v: _pct(v, 0.1),
}


def measure(key: str, check: Check) -> float:
    runs = _runs(key)
    if check.metric is None:
        assert check.ref is not None
        mine = statistics.median(mean_band(r["states"], 30) for r in runs)
        ref = statistics.median(mean_band(r["states"], 30) for r in _runs(check.ref))
        return (ref - mine) if check.agg == "cmpsigned" else abs(mine - ref)
    return AGGREGATES[check.agg]([check.metric(r["states"]) for r in runs])


CASES = [
    pytest.param(
        sc.key,
        check,
        id=f"{sc.key}-{check.label}",
        marks=(
            [pytest.mark.xfail(strict=True, reason=EXPECTED_MISSES[(sc.key, check.label)])]
            if (sc.key, check.label) in EXPECTED_MISSES
            else []
        ),
    )
    for sc in SCENARIOS
    for check in [*CHECKS[sc.key], BOUNCES]
]


def test_sixteen_scenarios_47_tuning_and_8_held_back_checks() -> None:
    tuning = sum(len(CHECKS[s.key]) + 1 for s in SCENARIOS if not s.holdout)
    held_back = sum(len(CHECKS[s.key]) + 1 for s in SCENARIOS if s.holdout)
    assert [s.key for s in SCENARIOS] == [f"s{i}" for i in range(1, 14)] + ["h1", "h2", "h3"]
    assert (tuning, held_back) == (47, 8)


@pytest.mark.parametrize(("key", "check"), CASES)
def test_scenario_target(key: str, check: Check) -> None:
    value = measure(key, check)
    assert check.lo - 1e-9 <= value <= check.hi + 1e-9, (
        f"scenario {key}: target {check.label} in [{check.lo}, {check.hi}] "
        f"({check.agg}, {SEEDS} seeds), actual {value:.3f}"
    )
