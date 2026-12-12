"""The Levi idle-motion CSS is page-scoped (T-MT75): every page that draws a Levi art links it."""

from __future__ import annotations

from pathlib import Path

PAGES = Path(__file__).resolve().parents[3] / "src/budget_planner/web/templates/pages"
LINK = "rd/css/components/starter-motion.css"
ART = "fragments/starter/art-"


def test_pages_drawing_the_levi_art_link_the_motion_css() -> None:
    drawing = sorted(p for p in PAGES.rglob("*.html") if ART in p.read_text(encoding="utf-8"))
    missing = [p.name for p in drawing if LINK not in p.read_text(encoding="utf-8")]
    assert missing == []
