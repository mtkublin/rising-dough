"""The guide's weight and motion rules (#357, ADR-0192): JS budget, lazy loading, reduced motion.

- guide.js and guide-spotlight.js together are at most 8 kB gzip (`gzip -9`) and no template loads
  them with a `<script src>`: lazy.js brings them in only while a guide card shows.
- The rd CSS bundle is at most 50 kB gzip.
- Every `animation` / `transition` in the guide's CSS sits inside
  `@media (prefers-reduced-motion: no-preference)`, so reduced motion draws card, ring and
  spotlight at once.
- Every smooth scroll and WAAPI call in the guide's JS is gated on `prefers-reduced-motion`.
"""

from __future__ import annotations

import gzip
import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[2] / "src" / "budget_planner" / "web"
STATIC = WEB / "static" / "rd"
GUIDE_JS = ("guide.js", "guide-spotlight.js")
JS_LIMIT = 8_000
CSS_LIMIT = 50_000


def _gz(path: Path) -> int:
    return len(gzip.compress(path.read_bytes(), compresslevel=9, mtime=0))


def test_guide_js_is_within_eight_kb_gzip() -> None:
    total = sum(_gz(STATIC / "js" / name) for name in GUIDE_JS)
    assert 0 < total <= JS_LIMIT, f"guide JS is {total} B gzip, limit {JS_LIMIT}"


def test_guide_js_loads_only_through_the_lazy_loader() -> None:
    lazy = (STATIC / "js" / "lazy.js").read_text(encoding="utf-8")
    for name in GUIDE_JS:
        assert f"'{name}'" in lazy, f"{name} is not in lazy.js"
    for template in (WEB / "templates").rglob("*.html"):
        text = template.read_text(encoding="utf-8")
        for tag in re.findall(r"<script\b[^>]*>", text):
            for name in GUIDE_JS:
                assert name not in tag, f"{template.name} loads {name} with a script tag"


def test_css_bundle_is_within_fifty_kb_gzip() -> None:
    total = _gz(STATIC / "css" / "app.bundle.css")
    assert 0 < total <= CSS_LIMIT, f"CSS bundle is {total} B gzip, limit {CSS_LIMIT}"


def _outside_no_preference(css: str) -> list[str]:
    """`animation:` / `transition:` declarations that are not inside a no-preference media block."""
    bad: list[str] = []
    depth_stack: list[bool] = []  # per open brace: is this block (or an ancestor) no-preference
    for raw in css.splitlines():
        line = raw.strip()
        inside = any(depth_stack)
        if re.match(r"(animation|transition)\s*:", line) and not inside:
            bad.append(line)
        opens = line.count("{")
        closes = line.count("}")
        for _ in range(opens):
            depth_stack.append("prefers-reduced-motion: no-preference" in line)
        for _ in range(closes):
            if depth_stack:
                depth_stack.pop()
    return bad


def test_guide_css_motion_only_runs_without_a_reduced_motion_preference() -> None:
    css = (STATIC / "css" / "components" / "guide.css").read_text(encoding="utf-8")
    assert "prefers-reduced-motion: no-preference" in css
    assert _outside_no_preference(css) == []


def test_guide_js_motion_checks_reduced_motion() -> None:
    for name in GUIDE_JS:
        text = (STATIC / "js" / name).read_text(encoding="utf-8")
        for call in re.findall(r"behavior:[^}]*|\.animate\(", text):
            if "smooth" in call or ".animate(" in call:
                assert "reduce" in text, f"{name} animates without a reduced-motion check"
    guide = (STATIC / "js" / "guide.js").read_text(encoding="utf-8")
    assert "reduced() ||" in guide  # the card slide returns early under reduced motion


def test_checked_tick_has_empty_alt_text_so_it_stays_out_of_accessible_names() -> None:
    for name in ("chip.css", "category-picker.css"):
        css = (STATIC / "css" / "components" / name).read_text(encoding="utf-8")
        assert 'content: "✓" / "";' in css, f"{name}: the tick needs empty CSS alt text"
