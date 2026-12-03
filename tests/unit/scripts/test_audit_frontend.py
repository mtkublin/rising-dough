"""overflowingElements skips descendants of x-axis scroll containers (T-UR101).

Runs the real JS predicate in Chromium (Playwright, as the audit script does).
"""

from __future__ import annotations

import importlib.util
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import pytest
from playwright.sync_api import Page, sync_playwright


def _load() -> ModuleType:
    path = Path(__file__).resolve().parents[3] / "scripts" / "audit_frontend.py"
    spec = importlib.util.spec_from_file_location("audit_frontend", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


audit_frontend = _load()

_WIDE = "<div id='wide' style='width:900px;height:10px'></div>"
_CASES = {
    "scroll_auto": f"<div style='overflow-x:auto'>{_WIDE}</div>",
    "hidden": f"<div style='overflow:hidden'>{_WIDE}</div>",
    "unclipped": f"<div>{_WIDE}</div>",
    "nested": f"<div style='overflow-x:clip'><section><p>{_WIDE}</p></section></div>",
}


@pytest.fixture(scope="module")
def page() -> Iterator[Page]:
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        pg = browser.new_page(viewport={"width": 400, "height": 300})
        yield pg
        browser.close()


def _reported_ids(page: Page, body: str) -> list[str]:
    page.set_content(f"<body style='margin:0'>{body}</body>")
    ids: list[str] = page.evaluate(
        "p => Array.from(document.querySelectorAll('body *'))"
        ".filter(eval(p)).map(e => e.id).filter(Boolean)",
        audit_frontend.OVERFLOW_PREDICATE_JS,
    )
    return ids


@pytest.mark.parametrize(
    ("case", "expected"),
    [("scroll_auto", []), ("hidden", []), ("unclipped", ["wide"]), ("nested", [])],
)
def test_overflow_predicate(page: Page, case: str, expected: list[str]) -> None:
    assert _reported_ids(page, _CASES[case]) == expected
