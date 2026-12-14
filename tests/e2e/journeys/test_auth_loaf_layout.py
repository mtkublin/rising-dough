"""The ASCII loaf on the auth boards never overlaps the brand or headline (T-MT81)."""

from __future__ import annotations

import pytest

from tests.e2e.journeys._world import World

pytestmark = pytest.mark.e2e

_BOXES = """() => {
  const box = (s) => {
    const el = document.querySelector(s);
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return {l: r.left, t: r.top, r: r.right, b: r.bottom};
  };
  return {
    loaf: box('.rd-auth__loaf'),
    brand: box('.rd-auth__brand'),
    headline: box('.rd-auth__headline'),
    bake: box('.rd-auth__bake'),
  };
}"""


def _overlap(a: dict[str, float], b: dict[str, float]) -> bool:
    return a["l"] < b["r"] and b["l"] < a["r"] and a["t"] < b["b"] and b["t"] < a["b"]


@pytest.mark.parametrize("width", [320, 375, 1024])
def test_login_loaf_clears_the_brand_and_headline(anon_world: World, width: int) -> None:
    page = anon_world.page
    page.set_viewport_size({"width": width, "height": 800})
    anon_world.goto("/auth/login")
    anon_world.settle()
    boxes = page.evaluate(_BOXES)
    loaf, bake = boxes["loaf"], boxes["bake"]
    assert bake is not None
    if loaf is None or loaf["r"] <= loaf["l"]:
        return  # art hidden on very narrow phones: nothing can overlap
    for name in ("brand", "headline"):
        other = boxes[name]
        assert other is not None
        if other["r"] <= other["l"]:
            continue  # headline hidden on this board
        assert not _overlap(loaf, other), f"{width}px: loaf {loaf} overlaps {name} {other}"
    assert loaf["l"] >= bake["l"], f"{width}px: loaf clipped {loaf} in {bake}"
    assert loaf["r"] <= bake["r"] + 0.5, f"{width}px: loaf clipped {loaf} in {bake}"
