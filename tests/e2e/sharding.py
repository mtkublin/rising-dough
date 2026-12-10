"""Pure e2e shard assignment (T-CS27, ADR-0176 section 3).

No Playwright or pytest import, so it is unit-testable on its own. Whole test FILES are
assigned to a shard, which keeps module-scoped fixtures and any xdist group intact. A file
too heavy for that (tests/e2e/test_crawl.py, T-CR08) is weighed per test: its weights are keyed
by node id (``file::test[param]``) and each such test is its own unit.
"""

from __future__ import annotations

import statistics
from collections.abc import Mapping, Sequence


def assign_files_to_shards(
    files: Sequence[str], weights: Mapping[str, float], shards: int
) -> dict[str, int]:
    """Greedy longest-first bin packing: file path -> 1-based shard number.

    Files absent from ``weights`` get the median recorded weight. Order and ties are
    deterministic (weight descending, then path; the lightest shard wins, lowest number
    on a tie), so every pytest process computes the same assignment.
    """
    if shards < 1:
        raise ValueError(f"shards must be >= 1, got {shards}")
    unique = sorted(set(files))
    default = statistics.median(weights.values()) if weights else 1
    weight_of = {path: weights.get(path, default) for path in unique}
    loads = [0.0] * shards
    assignment: dict[str, int] = {}
    for path in sorted(unique, key=lambda p: (-weight_of[p], p)):
        target = min(range(shards), key=lambda i: (loads[i], i))
        loads[target] += weight_of[path]
        assignment[path] = target + 1
    return assignment


def parse_shard_env(shard: str | None, shards: str | None) -> tuple[int, int] | None:
    """``(shard, shards)`` from the env values, or ``None`` when sharding is off."""
    if not shard and not shards:
        return None
    if not (shard and shards):
        raise ValueError("E2E_SHARD and E2E_SHARDS must be set together")
    index, total = int(shard), int(shards)
    if not 1 <= index <= total:
        raise ValueError(f"E2E_SHARD {index} outside 1..{total}")
    return index, total


def unit_of(nodeid: str, weights: Mapping[str, float]) -> str:
    """Packing unit of a test: its own node id when weighed per test, else its file path."""
    return nodeid if nodeid in weights else nodeid.split("::", 1)[0]


def assign_nodes_to_shards(
    nodeids: Sequence[str], weights: Mapping[str, float], shards: int
) -> dict[str, int]:
    """Node id -> 1-based shard; whole files stay together unless weighed per test."""
    units = {nodeid: unit_of(nodeid, weights) for nodeid in nodeids}
    by_unit = assign_files_to_shards(list(units.values()), weights, shards)
    return {nodeid: by_unit[unit] for nodeid, unit in units.items()}
