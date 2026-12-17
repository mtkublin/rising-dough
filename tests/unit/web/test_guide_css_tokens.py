"""Guide CSS tokens (#337): the light ring stays readable on the panel surface."""

from __future__ import annotations

import re
from pathlib import Path

from budget_planner.domain.category_colors import contrast_ratio

TOKENS = Path(__file__).resolve().parents[3] / "src/budget_planner/web/static/rd/css/tokens.css"


def _root_token(name: str) -> str:
    """Value of ``--name`` in the first (light) ``:root`` block."""
    root = TOKENS.read_text().split("\n:root {", 1)[1]
    match = re.search(
        rf"^\s*--{name}:\s*(#[0-9a-fA-F]{{6}}|var\(--[\w-]+\))\s*;", root, re.MULTILINE
    )
    assert match is not None, name
    alias = re.fullmatch(r"var\(--([\w-]+)\)", match.group(1))
    return _root_token(alias.group(1)) if alias else match.group(1)


def test_light_ring_has_3_to_1_contrast_on_the_panel() -> None:
    ring, panel = _root_token("ring"), _root_token("color-panel")
    assert (ring, panel) == ("#c9400c", "#faf7f3")
    assert contrast_ratio(ring, panel) >= 3.0
