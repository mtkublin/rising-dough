"""boot.js loads the shared modules after first paint (#749); htmx and csrf stay deferred tags."""

from __future__ import annotations

import re
from pathlib import Path

STATIC = Path("src/budget_planner/web/static/rd")
BASE = Path("src/budget_planner/web/templates/layouts/base.html")


def _modules() -> list[str]:
    text = (STATIC / "js/boot.js").read_text(encoding="utf-8")
    block = text[text.index("const MODULES") : text.index("];")]
    return re.findall(r"'((?:js|app)/[a-z-]+\.js)'", block)


def test_boot_lists_existing_modules_once() -> None:
    names = _modules()
    assert len(names) == 23
    assert len(set(names)) == len(names)
    assert [n for n in names if not (STATIC / n).is_file()] == []


def test_boot_keeps_the_toast_before_its_consumer_and_the_lazy_loader() -> None:
    names = _modules()
    assert names.index("js/toast.js") < names.index("js/app-toast.js")
    assert {"js/lazy.js", "js/starter-motion.js", "js/dialog.js", "js/help-menu.js"} <= set(names)


def test_base_layout_has_boot_and_no_per_module_tags() -> None:
    html = BASE.read_text(encoding="utf-8")
    assert html.count("rd/js/boot.js") == 1
    assert html.count('type="module"') == 1
    for tag in ("htmx-2.0.11.min.js", "rd/js/csrf.js", "rd/js/htmx-csrf.js"):
        assert html.count(tag) == 1
    order = [html.index(t) for t in ("htmx-2.0.11.min.js", "rd/js/csrf.js", "rd/js/htmx-csrf.js")]
    assert order == sorted(order)


def test_boot_signals_readiness_and_replays_htmx_load() -> None:
    text = (STATIC / "js/boot.js").read_text(encoding="utf-8")
    assert "dataset.rdReady = '1'" in text
    assert "'htmx:load'" in text
    assert "'rd:ready'" in text
