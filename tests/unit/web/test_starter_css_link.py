"""The Levi card CSS is page-scoped (T-MT75): a template drawing the card or compact Levi links it.

A template that uses ``rd-starter--card`` or ``rd-starter--compact`` is either a page that links
``starter-motion.css`` itself, or a fragment named in ``FRAGMENT_HOSTS`` below with the pages that
include it; each host must then link the sheet (or itself be a fragment host, one level up). Add
a fragment here when you add one that draws the card; the test fails for an unlisted one.
"""

from __future__ import annotations

import re
from pathlib import Path

TEMPLATES = Path(__file__).resolve().parents[3] / "src/budget_planner/web/templates"
LINK = "rd/css/components/starter-motion.css"
CLASSES = ("rd-starter--card", "rd-starter--compact")

# fragment (relative to templates/) -> pages that include it, resolved by hand
FRAGMENT_HOSTS: dict[str, tuple[str, ...]] = {
    "fragments/today/starter-card.html": ("pages/today/index.html",),
    "fragments/today/starter-art.html": ("pages/today/index.html",),
}


def _text(rel: str) -> str:
    return (TEMPLATES / rel).read_text(encoding="utf-8")


def test_templates_drawing_the_levi_card_link_the_motion_css() -> None:
    drawing = sorted(
        p.relative_to(TEMPLATES).as_posix()
        for p in TEMPLATES.rglob("*.html")
        if any(c in p.read_text(encoding="utf-8") for c in CLASSES)
    )
    assert drawing, "no template draws the Levi card any more: delete this test"
    missing: list[str] = []
    for rel in drawing:
        if rel in FRAGMENT_HOSTS:
            missing += [h for h in FRAGMENT_HOSTS[rel] if LINK not in _text(h)]
        elif LINK not in _text(rel):
            missing.append(rel)
    assert missing == []


STATIC = Path(__file__).resolve().parents[3] / "src/budget_planner/web/static/rd"
ANIMATED = {"opacity", "transform"}
KEYFRAMES = re.compile(r"@keyframes\s+([\w-]+)\s*\{((?:[^{}]*\{[^{}]*\})+)\s*\}")


def test_starter_keyframes_animate_only_transform_and_opacity() -> None:
    """ADR-0123: the ported Levi keyframes touch compositor properties only."""
    seen = 0
    for sheet in ("starter.css", "starter-motion.css"):
        text = (STATIC / "css/components" / sheet).read_text(encoding="utf-8")
        for name, body in KEYFRAMES.findall(text):
            props = set(re.findall(r"([\w-]+)\s*:", body))
            assert props <= ANIMATED, f"{name} animates {sorted(props - ANIMATED)}"
            seen += 1
    assert seen >= 10


def test_starter_motion_js_is_one_small_csp_safe_module() -> None:
    js = (STATIC / "js/starter-motion.js").read_text(encoding="utf-8")
    assert "htmx:afterSwap" in js
    assert "setInterval" not in js
    assert len(js.encode()) < 6144  # 4096 + the two-still crossfade (T-MT97)
