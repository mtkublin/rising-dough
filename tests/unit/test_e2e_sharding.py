"""Pure e2e shard assignment (T-CS27)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.e2e.sharding import assign_files_to_shards, parse_shard_env

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_greedy_assignment_exact_values() -> None:
    weights = {"a.py": 10, "b.py": 7, "c.py": 5, "d.py": 4, "e.py": 3}
    got = assign_files_to_shards(list(weights), weights, 2)
    # a->1 (10), b->2 (7), c->2 (12), d->1 (14), e->2 (15)
    assert got == {"a.py": 1, "b.py": 2, "c.py": 2, "d.py": 1, "e.py": 2}


def test_missing_file_gets_median_weight() -> None:
    weights = {"a.py": 1, "b.py": 9, "c.py": 5}  # median 5
    got = assign_files_to_shards(["a.py", "b.py", "c.py", "new.py"], weights, 2)
    # b(9)->1; c(5),new(5) tie by path: c->2 (5), new->2 (10); a(1)->1 (10)
    assert got == {"b.py": 1, "c.py": 2, "new.py": 2, "a.py": 1}


def test_single_shard_takes_everything() -> None:
    assert assign_files_to_shards(["x.py", "y.py"], {}, 1) == {"x.py": 1, "y.py": 1}


def test_assignment_is_independent_of_input_order() -> None:
    weights = {"a.py": 3, "b.py": 3, "c.py": 3}
    assert assign_files_to_shards(["c.py", "a.py", "b.py"], weights, 2) == assign_files_to_shards(
        ["a.py", "b.py", "c.py"], weights, 2
    )


def test_rejects_zero_shards() -> None:
    with pytest.raises(ValueError, match="shards must be >= 1"):
        assign_files_to_shards(["a.py"], {}, 0)


def test_parse_shard_env() -> None:
    assert parse_shard_env(None, None) is None
    assert parse_shard_env("", "") is None
    assert parse_shard_env("2", "4") == (2, 4)
    with pytest.raises(ValueError, match="together"):
        parse_shard_env("2", None)
    with pytest.raises(ValueError, match=r"outside 1\.\.4"):
        parse_shard_env("5", "4")


def test_weight_map_has_no_stale_files() -> None:
    weights = json.loads((REPO_ROOT / "tests/e2e/shard_weights.json").read_text())
    assert [p for p in weights if not (REPO_ROOT / p).is_file()] == []
