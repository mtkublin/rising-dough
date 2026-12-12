"""Loaf shape of a goal: crc32 of ``rd:<id>`` over four shapes (G1.13)."""

from __future__ import annotations

import pytest

from budget_planner.domain.shelf import loaf_shape


@pytest.mark.parametrize(
    ("goal_id", "shape"),
    [(1, "boule"), (2, "baguette"), (3, "boule"), (4, "tin"), (5, "batard")],
)
def test_loaf_shape_ids_cover_all_four_shapes(goal_id: int, shape: str) -> None:
    assert loaf_shape(goal_id) == shape


def test_loaf_shape_is_stable() -> None:
    assert loaf_shape(37) == loaf_shape(37)
