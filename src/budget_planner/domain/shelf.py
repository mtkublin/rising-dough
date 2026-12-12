"""Bakery shelf: the loaf shape of a goal (requirements G1.13, ADR-0021).

Pure: the shape is a function of the goal id alone, so a goal keeps its loaf for good.
"""

from __future__ import annotations

from zlib import crc32

LOAF_SHAPES: tuple[str, ...] = ("boule", "batard", "baguette", "tin")
"""The four loaf drawings, in the order ``crc32`` indexes them."""

LOAVES_PER_SHELF = 11
"""A shelf holds this many loaves; the next ones go on a second shelf (handoff list--many)."""


def loaf_shape(goal_id: int) -> str:
    """``crc32("rd:" + goal_id) % 4`` over boule, batard, baguette, tin."""
    return LOAF_SHAPES[crc32(f"rd:{goal_id}".encode()) % len(LOAF_SHAPES)]
