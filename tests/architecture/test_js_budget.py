# Guard docstrings are prose; long lines are intentional.
# ruff: noqa: E501
"""JS budget (requirements 10.2, T-MT86): app JS is at most 40 kB gzip per full page, htmx not counted.

Every full-page template (``layouts/*.html`` and ``pages/**``) is resolved through its ``extends`` and
``include`` chain; each ``<script src=...>`` with a ``url_for('static', path=...)`` is a script the page
loads at first paint. Modules brought in later by a dynamic ``import()`` or the lazy loader are not part
of first paint and do not count. Sizes are gzip at a fixed compresslevel, so the sum is deterministic.
"""

from __future__ import annotations

import gzip
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2] / "src" / "budget_planner" / "web"
TEMPLATES = ROOT / "templates"
STATIC = ROOT / "static"
LIMIT = 40_000  # requirements 10.2: "JS <= 40 kB gzipped plus htmx"
HTMX_PREFIX = "vendor/htmx"

_SCRIPT = re.compile(r"<script\b[^>]*?\bsrc=\"\{\{\s*url_for\('static',\s*path='([^']+)'\)", re.S)
_LINKED = re.compile(r"\{%-?\s*(?:include|extends)\s+\"([^\"]+)\"")


def _scripts(template: str, seen: set[str]) -> list[str]:
    if (
        template in seen or not (TEMPLATES / template).is_file()
    ):  # dynamic include names are skipped
        return []
    seen.add(template)
    text = (TEMPLATES / template).read_text(encoding="utf-8")
    found = _SCRIPT.findall(text)
    for linked in _LINKED.findall(text):
        found += _scripts(linked, seen)
    return found


def _gzip_size(static_path: str) -> int:
    return len(gzip.compress((STATIC / static_path).read_bytes(), compresslevel=9, mtime=0))


def _full_pages() -> list[str]:
    pages = [p.relative_to(TEMPLATES).as_posix() for p in (TEMPLATES / "pages").rglob("*.html")]
    layouts = [p.relative_to(TEMPLATES).as_posix() for p in (TEMPLATES / "layouts").glob("*.html")]
    return sorted(
        t
        for t in pages + layouts
        if re.search(r"\{%-?\s*extends\s", (TEMPLATES / t).read_text(encoding="utf-8"))
        or t.startswith("layouts/")
    )


def page_sizes() -> dict[str, tuple[int, dict[str, int]]]:
    result: dict[str, tuple[int, dict[str, int]]] = {}
    for template in _full_pages():
        files = sorted({s for s in _scripts(template, set()) if not s.startswith(HTMX_PREFIX)})
        sizes = {f: _gzip_size(f) for f in files}
        result[template] = (sum(sizes.values()), sizes)
    return result


def test_scripts_resolve_to_files() -> None:
    for template in _full_pages():
        for script in _scripts(template, set()):
            assert (STATIC / script).is_file(), f"{template} loads missing {script}"


def test_every_full_page_stays_within_the_js_budget() -> None:
    sizes = page_sizes()
    assert sizes, "no full-page templates found"
    over = {t: total for t, (total, _) in sizes.items() if total > LIMIT}
    assert not over, f"JS over {LIMIT} B gzip (requirements 10.2): {over}"


@pytest.mark.parametrize("template", ["layouts/base.html", "pages/settings/security.html"])
def test_the_heaviest_layouts_are_measured(template: str) -> None:
    total, files = page_sizes()[template]
    assert total == sum(files.values()) > 0
