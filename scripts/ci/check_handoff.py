"""Executable Definition of Done for one handoff package (ADR-0155 §3-§4, T-DW04).

Checks a package under ``docs/design/<name>/`` against ``docs/design/handoff-template.md``.

Static (always): manifest, layout, README sections, no theme copies, colours from
tokens only, no base-token redefinition, no outside URLs, every relative link
resolves, every page reachable from ``index.html``, every page covered by a light
and a dark ``[[board]]`` row, checksum manifest current.
``--render``: every page in light and dark at its board viewports opens with no
console error, failed request, outside request or horizontal scroll; dark differs
from light; every visible control is wired (a click navigates, changes the hash or
changes the DOM; ``data-handoff-inert`` exempts).
``--parity <refs>``: each board's page against ``<refs>/<artboard stem>.png`` with the
handoff comparison of ``tests/visual/handoff.py`` (pixel ratio and largest differing cluster).
``--canvas <dir>`` (with ``--parity``): first render each board's artboard from a canvas
download (``<dir>/project/*.dc.html`` with the Design type's ``artifact-type/dc-runtime.js``)
to ``<refs>/<artboard stem>.png``, offline (Google Fonts from the base package's fonts).
``--write-manifest``: (re)write ``docs/design/<name>.sha256`` after the checks pass.

Output: one ``PASS|FAIL|WARN <check>: <detail>`` line per finding. Exit 1 on any FAIL.

Usage: check_handoff.py <dir> [--render] [--parity <refs-dir> [--canvas <dir>]] [--write-manifest]
"""

from __future__ import annotations

import argparse
import base64
import functools
import hashlib
import http.server
import importlib.util
import json
import re
import shutil
import struct
import sys
import threading
import tomllib
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Final, Literal, cast
from urllib.parse import unquote, urlsplit

from playwright.sync_api import Error as PlaywrightError, sync_playwright

ROOT: Final = Path(__file__).resolve().parents[2]
KINDS: Final = ("base", "extension")
THEMES: Final = ("light", "dark")
SURFACES: Final = ("page", "tab", "view", "overlay")
REQUIRED_KEYS: Final = ("name", "kind", "canvas", "spec", "delivered")
BOARD_KEYS: Final = ("artboard", "page", "viewport", "theme")
LAYOUT: Final = ("README.md", "index.html", "components.html", "pages")
README_SECTIONS: Final = ("Source", "What changed", "Deviations", "Not in this package")
PARITY_RATIO: Final = 0.001  # page-wide limit (ui-harness.md "Handoff comparison rules")
VIEWPORT_HEIGHT: Final = 900
PIECE_VIEWPORT_HEIGHT: Final = 2400
SETTLE_MS: Final = 1500  # a script-opened menu or dialog finishes fading in before the screenshot
MAX_SHOWN: Final = 20  # problems printed per check
TEXT_SUFFIXES: Final = (".html", ".css", ".js", ".svg")
_COLOUR: Final = re.compile(
    r"#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch)\(", re.IGNORECASE
)
_STYLE_ATTR: Final = re.compile(r"""\sstyle\s*=\s*("[^"]*"|'[^']*')""", re.IGNORECASE)
_STYLE_BLOCK: Final = re.compile(r"<style\b[^>]*>(.*?)</style>", re.IGNORECASE | re.DOTALL)
_PAINT_ATTR: Final = re.compile(
    r"""\s(?:fill|stroke|stop-color|flood-color|lighting-color|color)\s*=\s*("[^"]*"|'[^']*')""",
    re.IGNORECASE,
)
_CSS_URL: Final = re.compile(r"""url\(\s*(['"]?)([^'")]+)\1\s*\)|@import\s+(['"])([^'"]+)\3""")
_CUSTOM_PROP: Final = re.compile(r"(--[a-z0-9-]+)\s*:", re.IGNORECASE)
_CSS_COMMENT: Final = re.compile(r"/\*.*?\*/", re.DOTALL)
_CSS_VALUE: Final = re.compile(r"[a-z-]+\s*:\s*([^;{}]+)", re.IGNORECASE)
_HEADING: Final = re.compile(r"^#{2,3}\s+(.+?)\s*$", re.MULTILINE)
_LINK_ATTRS: Final = {"href", "src", "srcset", "poster", "data", "action"}


@dataclass(frozen=True)
class Finding:
    level: str  # PASS, FAIL or WARN
    check: str
    detail: str = ""

    def line(self) -> str:
        return f"{self.level} {self.check}" + (f": {self.detail}" if self.detail else "")


def _verdict(check: str, problems: Sequence[str], ok: str) -> Finding:
    if problems:
        extra = len(problems) - MAX_SHOWN
        shown = "; ".join(problems[:MAX_SHOWN]) + (f"; +{extra} more" if extra > 0 else "")
        return Finding("FAIL", check, shown)
    return Finding("PASS", check, ok)


# --- manifest -----------------------------------------------------------------


@dataclass(frozen=True)
class Board:
    artboard: str
    page: str
    viewport: int
    theme: str
    # A pieces board draws many pieces on one artboard: ``region`` crops the artboard to the piece
    # (x, y, width, height; width and height 0 = the size of the page element, so a size
    # difference shows as differing pixels) and ``selector`` screenshots the page element.
    region: tuple[int, int, int, int] | None = None
    selector: str | None = None
    # T-UG32 (G38): ``adds`` marks a board that draws a NEW page, tab, view or overlay; a
    # ``tour-*`` artboard with ``tour_for = <page>`` is that surface's tour board.
    adds: str | None = None
    tour_for: str | None = None


@dataclass(frozen=True)
class Manifest:
    name: str
    kind: str
    base: str | None
    boards: tuple[Board, ...]
    ratios: Mapping[str, float] = field(default_factory=dict)  # page -> deviation tolerance
    clusters: Mapping[str, int] = field(default_factory=dict)  # page -> deviation cluster cap
    no_board: frozenset[str] = frozenset()  # pages the canvas does not draw (declared, with reason)
    links_to: tuple[str, ...] = ()  # sibling packages whose static/ this one may link read-only


def _deviation_clusters(rows: Iterable[Mapping[str, Any]], problems: list[str]) -> dict[str, int]:
    """Page -> cluster cap of the ``[[deviation]]`` rows that set one; bad caps to ``problems``."""
    clusters: dict[str, int] = {}
    for d in rows:
        if "cluster" not in d or "page" not in d:
            continue
        cap = d["cluster"]
        if isinstance(cap, bool) or not isinstance(cap, int) or cap <= 0:
            problems.append(f"deviation {d.get('id', '?')}: cluster must be a positive px count")
        else:
            clusters[str(d["page"])] = cap
    return clusters


def _region(raw: Any) -> tuple[int, int, int, int] | None:
    """``[x, y, width, height]``, or ``[x, y]`` (size of the page element); else ``None``."""
    ok = isinstance(raw, list) and len(raw) in (2, 4)
    if not ok or not all(isinstance(v, int) and not isinstance(v, bool) and v >= 0 for v in raw):
        return None
    x, y, w, h = [*raw, 0, 0][:4]
    return (x, y, w, h) if (w > 0) == (h > 0) else None


def _no_board_pages(rows: Iterable[Mapping[str, Any]], problems: list[str]) -> frozenset[str]:
    """Pages a ``[[deviation]]`` row declares as not drawn on the canvas (reason required)."""
    pages: set[str] = set()
    for d in rows:
        if not d.get("no_board"):
            continue
        if "page" not in d or not str(d.get("reason", "")).strip():
            problems.append(f"deviation {d.get('id', '?')}: no_board needs a page and a reason")
        else:
            pages.add(str(d["page"]))
    return frozenset(pages)


def _tour_keys(
    n: int, row: Mapping[str, Any], problems: list[str]
) -> tuple[str | None, str | None]:
    """The validated ``adds`` and ``tour_for`` of board row ``n`` (T-UG32)."""
    adds, tour_for = row.get("adds"), row.get("tour_for")
    if adds is not None and adds not in SURFACES:
        problems.append(f"board {n}: adds must be one of {', '.join(SURFACES)}")
        adds = None
    if tour_for is not None and not (
        isinstance(tour_for, str) and str(row["artboard"]).startswith("tour-")
    ):
        problems.append(f"board {n}: tour_for needs a tour-* artboard and a page")
        tour_for = None
    return adds, tour_for


def parse_manifest(data: Mapping[str, Any]) -> tuple[Manifest | None, list[str]]:
    problems = [f"missing key {k}" for k in REQUIRED_KEYS if k not in data]
    kind = data.get("kind")
    if kind not in KINDS:
        problems.append(f"kind must be one of {', '.join(KINDS)}")
    base = data.get("base")
    if kind == "extension" and not base:
        problems.append("an extension names its base package")
    if not str(data.get("canvas", "")).startswith("https://claude.ai/"):
        problems.append("canvas must be a claude.ai artifact URL")
    links_to = data.get("links_to", [])
    if not isinstance(links_to, list) or not all(
        isinstance(n, str) and n and "/" not in n and n not in ("..", ".") for n in links_to
    ):
        problems.append("links_to must be a list of package folder names under docs/design/")
        links_to = []
    boards: list[Board] = []
    for i, row in enumerate(data.get("board", [])):
        missing = [k for k in BOARD_KEYS if k not in row]
        if missing:
            problems.append(f"board {i + 1}: missing {', '.join(missing)}")
            continue
        if row["theme"] not in THEMES:
            problems.append(f"board {i + 1}: theme must be light or dark")
        if not isinstance(row["viewport"], int) or row["viewport"] <= 0:
            problems.append(f"board {i + 1}: viewport must be a positive width in px")
        region = _region(row.get("region"))
        if "region" in row and region is None:
            problems.append(f"board {i + 1}: region must be [x, y] or [x, y, width, height] in px")
        selector = row.get("selector")
        if selector is not None and not (isinstance(selector, str) and selector):
            problems.append(f"board {i + 1}: selector must be a CSS selector")
            selector = None
        adds, tour_for = _tour_keys(i + 1, row, problems)
        boards.append(
            Board(
                str(row["artboard"]),
                str(row["page"]),
                int(row["viewport"]),
                str(row["theme"]),
                region,
                selector,
                adds,
                tour_for,
            )
        )
    if not boards:
        problems.append("no [[board]] rows")
    ratios = {
        str(d["page"]): float(d["ratio"])
        for d in data.get("deviation", [])
        if "ratio" in d and "page" in d
    }
    clusters = _deviation_clusters(data.get("deviation", []), problems)
    no_board = _no_board_pages(data.get("deviation", []), problems)
    drawn = {b.page for b in boards} & no_board
    problems.extend(f"{p}: declared no_board but has a [[board]] row" for p in sorted(drawn))
    if problems:
        return None, problems
    return Manifest(
        str(data["name"]),
        str(kind),
        str(base) if base else None,
        tuple(boards),
        ratios,
        clusters,
        no_board,
        tuple(links_to),
    ), []


# --- static checks ------------------------------------------------------------


def check_layout(present: Iterable[str]) -> Finding:
    have = set(present)
    return _verdict(
        "layout",
        [f"missing {p}" for p in LAYOUT if p not in have],
        "README, index, components, pages",
    )


def check_theme_copies(files: Iterable[str]) -> Finding:
    copies = [f for f in files if f.endswith((".light.html", ".dark.html"))]
    return _verdict(
        "theme-copies",
        [f"{f}: one markup per page, themes from tokens" for f in copies],
        "one markup per page",
    )


def check_readme(text: str) -> Finding:
    headings = [h.lower() for h in _HEADING.findall(text)]
    missing = [s for s in README_SECTIONS if not any(h.startswith(s.lower()) for h in headings)]
    return _verdict("readme", [f"no '## {s}' section" for s in missing], "all sections present")


def _blank(m: re.Match[str]) -> str:
    """Same-length blanks for a comment, so offsets and line numbers stay put."""
    return re.sub(r"[^\n]", " ", m.group())


def colour_literals(path: str, text: str) -> list[str]:
    """Colour literals outside a tokens.css.

    Scans CSS files, inline styles, ``<style>`` blocks and SVG paint attributes.
    """
    if path.endswith("tokens.css"):
        return []
    if path.endswith(".css"):
        # Declaration values only, so an id selector such as #bed is not a colour.
        values = list(_CSS_VALUE.finditer(_CSS_COMMENT.sub(_blank, text)))
        chunks = [m.group(1) for m in values]
        offsets = [m.start(1) for m in values]
    elif path.endswith((".html", ".svg")):
        found = [
            *_STYLE_ATTR.finditer(text),
            *_STYLE_BLOCK.finditer(text),
            *_PAINT_ATTR.finditer(text),
        ]
        chunks = [m.group(1) for m in found]
        offsets = [m.start(1) for m in found]
    else:
        return []
    hits: list[str] = []
    for chunk, offset in zip(chunks, offsets, strict=True):
        for m in _COLOUR.finditer(chunk):
            line = text.count("\n", 0, offset + m.start()) + 1
            hits.append(f"{path}:{line} {m.group()}")
    return sorted(set(hits), key=lambda h: (h.split(":")[0], int(h.split(":")[1].split()[0])))


def check_colours(texts: Mapping[str, str]) -> Finding:
    hits = [h for path, text in sorted(texts.items()) for h in colour_literals(path, text)]
    return _verdict("colours", hits, "colours from tokens only")


def custom_properties(css: str) -> set[str]:
    return set(_CUSTOM_PROP.findall(_CSS_COMMENT.sub("", css)))


def check_base_tokens(extension_tokens: str | None, base_tokens: str | None) -> Finding:
    if extension_tokens is None or base_tokens is None:
        return Finding("PASS", "base-tokens", "no extension tokens.css")
    clash = sorted(custom_properties(extension_tokens) & custom_properties(base_tokens))
    return _verdict(
        "base-tokens", [f"redefines base token {p}" for p in clash], "no base token redefined"
    )


class _Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.refs: list[tuple[str, str, str]] = []  # (tag, attr, value)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for name, value in attrs:
            if name not in _LINK_ATTRS or not value:
                continue
            if name == "srcset":
                self.refs.extend(
                    (tag, name, part.strip().split(" ")[0]) for part in value.split(",")
                )
            elif tag == "object" or name != "data":
                self.refs.append((tag, name, value))


def references(path: str, text: str) -> list[tuple[str, str]]:
    """(kind, url) pairs a file points at; kind is the tag name or ``css``."""
    if path.endswith(".css"):
        refs = []
        for m in _CSS_URL.finditer(_CSS_COMMENT.sub("", text)):
            refs.append(("css", m.group(2) or m.group(4)))
        return refs
    if path.endswith((".html", ".svg")):
        parser = _Links()
        parser.feed(text)
        css_refs = [
            ("css", u)
            for block in _STYLE_BLOCK.findall(text)
            for _, u in references("x.css", block)
        ]
        return [(tag, value) for tag, _, value in parser.refs] + css_refs
    return []


def is_outside(url: str) -> bool:
    parts = urlsplit(url)
    return bool(parts.scheme in ("http", "https") or url.startswith("//"))


def _local_target(url: str) -> str | None:
    """Path part of a relative URL, or None for anchors, data: and other non-file URLs."""
    parts = urlsplit(url)
    if parts.scheme or url.startswith("//") or not parts.path:
        return None
    return unquote(parts.path)


def check_urls(texts: Mapping[str, str]) -> Finding:
    hits = [
        f"{path} -> {url}"
        for path, text in sorted(texts.items())
        for _, url in references(path, text)
        if is_outside(url)
    ]
    return _verdict("outside-urls", hits, "no request outside the package")


def check_links(
    texts: Mapping[str, str],
    exists: Callable[[str, str], bool],
    allowed: Callable[[str, str], bool],
    siblings: Sequence[str] = (),
) -> Finding:
    """Every relative reference resolves (``exists(from, url)``) inside an allowed root."""
    problems: list[str] = []
    for path, text in sorted(texts.items()):
        for _, url in references(path, text):
            target = _local_target(url)
            if target is None:
                continue
            if not allowed(path, target):
                scope = "the package and its base"
                if siblings:
                    scope += f" (declared siblings: {', '.join(siblings)}, static/ only)"
                problems.append(f"{path} -> {url}: outside {scope}")
            elif not exists(path, target):
                problems.append(f"{path} -> {url}: missing")
    return _verdict("links", problems, "every relative link resolves")


def _resolve(from_path: str, target: str) -> str:
    parts: list[str] = [] if target.startswith("/") else from_path.split("/")[:-1]
    for seg in target.lstrip("/").split("/"):
        if seg in ("", "."):
            continue
        if seg == "..":
            if parts:
                parts.pop()
            else:
                return "../" + target
        else:
            parts.append(seg)
    return "/".join(parts)


def check_reachable(texts: Mapping[str, str]) -> Finding:
    pages = {p for p in texts if p.endswith(".html")}
    seen, todo = {"index.html"}, ["index.html"]
    while todo:
        current = todo.pop()
        for tag, url in references(current, texts.get(current, "")):
            target = _local_target(url)
            if tag != "a" or target is None:
                continue
            nxt = _resolve(current, target)
            if nxt in pages and nxt not in seen:
                seen.add(nxt)
                todo.append(nxt)
    orphans = sorted(pages - seen)
    return _verdict(
        "reachable", [f"{p} not reachable from index.html" for p in orphans], f"{len(pages)} pages"
    )


def check_coverage(
    pages: Iterable[str],
    boards: Sequence[Board],
    exists: Callable[[str], bool],
    no_board: frozenset[str] = frozenset(),
) -> Finding:
    problems = [
        f"board {b.artboard} -> {b.page}: no such page" for b in boards if not exists(b.page)
    ]
    themes: dict[str, set[str]] = {}
    for b in boards:
        themes.setdefault(b.page, set()).add(b.theme)
    for page in sorted(set(pages) - no_board):
        missing = [t for t in THEMES if t not in themes.get(page, set())]
        if missing:
            problems.append(f"{page}: no {' or '.join(missing)} artboard")
    return _verdict("coverage", problems, f"{len(boards)} boards, light and dark per page")


def check_tours(boards: Sequence[Board]) -> Finding:
    """A board that ``adds`` a surface needs a light and a dark ``tour-*`` board."""
    toured: dict[str, set[str]] = {}
    for b in boards:
        if b.tour_for:
            toured.setdefault(b.tour_for, set()).add(b.theme)
    problems: list[str] = []
    added = sorted({b.page for b in boards if b.adds})
    for page in added:
        missing = [t for t in THEMES if t not in toured.get(page, set())]
        if missing:
            problems.append(f"{page}: adds a surface, no tour-* {' or '.join(missing)} board")
    return _verdict("tours", problems, f"{len(added)} added surfaces with a tour board")


def manifest_lines(files: Mapping[str, bytes]) -> str:
    return "".join(f"{hashlib.sha256(files[p]).hexdigest()}  ./{p}\n" for p in sorted(files))


def check_checksums(expected: str, recorded: str | None) -> Finding:
    if recorded is None:
        return Finding("FAIL", "checksums", "no checksum manifest: run with --write-manifest")
    if recorded != expected:
        return Finding("FAIL", "checksums", "manifest is stale: run with --write-manifest")
    return Finding("PASS", "checksums", "manifest current")


# --- package I/O ---------------------------------------------------------------


@dataclass(frozen=True)
class Package:
    root: Path
    files: Mapping[str, bytes]
    base_root: Path | None
    links_to: tuple[Path, ...] = ()

    @property
    def texts(self) -> dict[str, str]:
        return {
            p: b.decode("utf-8", "replace")
            for p, b in self.files.items()
            if p.endswith(TEXT_SUFFIXES)
        }

    @property
    def pages(self) -> list[str]:
        return sorted(p for p in self.files if p.startswith("pages/") and p.endswith(".html"))

    def html(self) -> list[str]:
        return sorted(p for p in self.files if p.endswith(".html"))


def load(root: Path, base: str | None, links_to: Sequence[str] = ()) -> Package:
    files = {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file() and p.name != ".DS_Store"
    }
    siblings = tuple((root.parent / n).resolve() for n in links_to)
    return Package(root, files, (root.parent / base).resolve() if base else None, siblings)


def _exists_in(pkg: Package) -> Callable[[str, str], bool]:
    def exists(from_path: str, target: str) -> bool:
        return (pkg.root / from_path).parent.joinpath(target).resolve().is_file()

    return exists


def _allowed_in(pkg: Package) -> Callable[[str, str], bool]:
    # An extension may link the base package's static files and its pages (the screens it
    # leads to on the canvas), never anything else outside its own package.
    roots = [pkg.root.resolve()] + (
        [pkg.base_root / "static", pkg.base_root / "pages"] if pkg.base_root else []
    )
    # A declared sibling (``links_to``) contributes its static/ only, never its pages.
    roots += [s / "static" for s in pkg.links_to]
    base_index = pkg.base_root / "index.html" if pkg.base_root else None

    def allowed(from_path: str, target: str) -> bool:
        resolved = (pkg.root / from_path).parent.joinpath(target).resolve()
        return resolved == base_index or any(resolved.is_relative_to(r) for r in roots)

    return allowed


def static_checks(pkg: Package, manifest: Manifest, recorded: str | None) -> list[Finding]:
    texts = pkg.texts
    top = {p.split("/")[0] for p in pkg.files}
    ext_tokens = texts.get("static/css/tokens.css") if manifest.kind == "extension" else None
    base_tokens_path = pkg.base_root / "static" / "css" / "tokens.css" if pkg.base_root else None
    base_tokens = (
        base_tokens_path.read_text() if base_tokens_path and base_tokens_path.is_file() else None
    )
    findings = [
        check_layout(top),
        check_theme_copies(pkg.files),
        check_readme(texts.get("README.md", pkg.files.get("README.md", b"").decode())),
        check_colours(texts),
        check_base_tokens(ext_tokens, base_tokens),
        check_urls(texts),
        check_links(texts, _exists_in(pkg), _allowed_in(pkg), manifest.links_to),
        check_reachable(texts),
        check_coverage(pkg.pages, manifest.boards, lambda p: p in pkg.files, manifest.no_board),
        check_tours(manifest.boards),
    ]
    findings.extend(
        Finding("FAIL", "manifest", f"links_to {n}: no sibling package {n} next to the package")
        for n, r in zip(manifest.links_to, pkg.links_to, strict=True)
        if not r.is_dir()
    )
    if manifest.kind == "extension" and (pkg.base_root is None or not pkg.base_root.is_dir()):
        findings.append(
            Finding("FAIL", "base", f"base package {manifest.base} not found next to the package")
        )
    findings.append(check_checksums(manifest_lines(pkg.files), recorded))
    return findings


# --- render checks (Playwright) -------------------------------------------------

_WIRED_SELECTOR: Final = (
    "button, [role=button], [role=tab], [role=menuitem], [role=menuitemradio], [role=switch], "
    "[role=option], summary, a[href^='#'], input[type=checkbox], input[type=radio]"
)
_CONTROLS_JS: Final = """
sel => Array.from(document.querySelectorAll(sel)).map((el, i) => {
  const r = el.getBoundingClientRect();
  const onPage = r.right > 0 && r.bottom > 0;  // skip links parked off-screen until focused
  const visible = r.width > 0 && r.height > 0 && onPage
    && getComputedStyle(el).visibility !== 'hidden';
  const box = el.matches('input[type=checkbox], input[type=radio]');
  const inert = !!el.closest('[data-handoff-inert]') || el.disabled
    || el.getAttribute('aria-disabled') === 'true';
  const label = el.getAttribute('aria-label') || el.textContent || el.id || el.tagName;
  const name = label.trim().slice(0, 40);
  return {i, visible, inert, name, box};
})
"""
_OBSERVE_JS: Final = """
() => { window.__mut = 0;
  document.addEventListener('change', () => { window.__mut += 1; }, true);  // checkbox, radio
  new MutationObserver(m => { window.__mut += m.length; })
  .observe(document.documentElement,
    {subtree: true, childList: true, attributes: true, characterData: true}); }
"""


def _page_url(root: Path, page: str, theme: str) -> str:
    return (root / page).resolve().as_uri() + f"?theme={theme}"


def _render_roots(pkg: Package) -> list[str]:
    # Request URL prefixes the render check accepts: the package, its base, and each declared
    # sibling's static/ only (never its pages). Each carries a trailing "/" so a sibling named
    # "static-old" cannot match "static".
    roots = (
        [pkg.root]
        + ([pkg.base_root] if pkg.base_root else [])
        + [s / "static" for s in pkg.links_to]
    )
    return [r.resolve().as_uri() + "/" for r in roots]


def render_checks(
    pkg: Package, manifest: Manifest, refs: Path | None, canvas: Path | None = None
) -> list[Finding]:
    allowed = _render_roots(pkg)
    viewports: dict[str, set[int]] = {}
    for b in manifest.boards:
        viewports.setdefault(b.page, set()).add(b.viewport)
    load_problems: list[str] = []
    theme_problems: list[str] = []
    wiring_problems: list[str] = []
    parity_problems: list[str] = []
    artboard_problems: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch()

        def context(width: int, theme: str, height: int = VIEWPORT_HEIGHT) -> Any:
            return browser.new_context(
                viewport={"width": width, "height": height},
                color_scheme=cast("Literal['light', 'dark']", theme),
                reduced_motion="reduce",
                device_scale_factor=1,
            )

        for page in pkg.html():
            shots: dict[str, bytes] = {}
            for theme in THEMES:
                for width in sorted(viewports.get(page, {1440})):
                    ctx = context(width, theme)
                    pg = ctx.new_page()
                    errors: list[str] = []
                    pg.on(
                        "console",
                        lambda m, e=errors: e.append(m.text) if m.type == "error" else None,
                    )
                    pg.on("pageerror", lambda exc, e=errors: e.append(str(exc)))
                    pg.on("requestfailed", lambda r, e=errors: e.append(f"failed {r.url}"))
                    pg.on(
                        "request",
                        lambda r, e=errors: (
                            None
                            if r.url.startswith(("data:", "blob:"))
                            or any(r.url.startswith(a) for a in allowed)
                            else e.append(f"outside {r.url}")
                        ),
                    )
                    pg.goto(_page_url(pkg.root, page, theme), wait_until="load")
                    pg.evaluate("document.fonts.ready.then(() => undefined)")
                    if pg.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1"):
                        errors.append("horizontal scroll")
                    load_problems.extend(f"{page} {width} {theme}: {e}" for e in errors)
                    if width == max(viewports.get(page, {1440})):
                        shots[theme] = pg.screenshot(
                            full_page=True, animations="disabled", caret="hide"
                        )
                    ctx.close()
            if shots.get("light") == shots.get("dark"):
                theme_problems.append(f"{page}: dark renders the same as light")
            wiring_problems.extend(_wiring(context, pkg.root, page))
        if refs is not None and canvas is not None:
            fonts = font_faces_css(pkg.base_root or pkg.root)
            artboard_problems = artboard_refs(browser, canvas, manifest, refs, fonts)
        if refs is not None:
            parity_problems = _parity(context, pkg.root, manifest, refs)
        browser.close()
    findings = [
        _verdict(
            "render",
            load_problems,
            "no console error, failed or outside request, or horizontal scroll",
        ),
        _verdict("themes", theme_problems, "dark differs from light on every page"),
        _verdict("wiring", wiring_problems, "every visible control is wired"),
    ]
    if refs is not None and canvas is not None:
        findings.append(
            _verdict("artboards", artboard_problems, f"{len(manifest.boards)} references rendered")
        )
    if refs is not None:
        findings.append(
            _verdict("parity", parity_problems, f"{len(manifest.boards)} boards within tolerance")
        )
    return findings


def _wiring(context: Callable[[int, str], Any], root: Path, page: str) -> list[str]:
    problems: list[str] = []
    ctx = context(1440, "light")
    pg = ctx.new_page()
    url = _page_url(root, page, "light")
    pg.goto(url, wait_until="load")
    controls = [
        c for c in pg.evaluate(_CONTROLS_JS, _WIRED_SELECTOR) if c["visible"] and not c["inert"]
    ]
    for control in controls:
        pg.goto(url, wait_until="load")
        pg.evaluate(_OBSERVE_JS)
        before = pg.url
        try:
            target = pg.locator(_WIRED_SELECTOR).nth(control["i"])
            if control["box"]:  # custom boxes are visually hidden under their label
                target.evaluate("el => el.click()")
            else:
                target.click(timeout=2000)
            pg.wait_for_timeout(150)
            moved = pg.url != before
            changed = moved or pg.evaluate("window.__mut || 0") > 0
        except PlaywrightError as exc:
            problems.append(
                f"{page}: '{control['name']}' could not be clicked ({type(exc).__name__})"
            )
            continue
        if not changed:
            problems.append(
                f"{page}: '{control['name']}' does nothing (wire it or mark data-handoff-inert)"
            )
    ctx.close()
    return problems


def visual_handoff() -> Any:
    """``tests/visual/handoff.py``, the owner of the handoff comparison and its tolerance."""
    spec = importlib.util.spec_from_file_location(
        "visual_handoff", ROOT / "tests" / "visual" / "handoff.py"
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("tests/visual/handoff.py not found")
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))  # it imports tests.visual.*; a script run lacks the root
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # its dataclasses resolve their module by name
    spec.loader.exec_module(module)
    return module


def parity_problem(
    visual: Any, label: str, ref: Path, actual: Path, *, ratio_limit: float, cluster_cap: int
) -> str | None:
    """``None`` when ``actual`` matches ``ref`` within both limits, else the failure line."""
    result = visual.compare(ref, actual, ratio_limit=ratio_limit, cluster_cap=cluster_cap)
    if visual.passes(result, ratio_limit=ratio_limit, cluster_cap=cluster_cap):
        return None
    if result.size_mismatch:
        (ew, eh), (aw, ah) = result.expected_size, result.actual_size
        return f"{label}: page is {aw}x{ah} px, artboard {ew}x{eh} px"
    if result.cluster < 0:
        return f"{label}: {result.ratio:.4%} differs (limit {ratio_limit:.2%})"
    return (
        f"{label}: a differing region over {cluster_cap} px at {result.box} "
        f"(left, top, right, bottom; {result.ratio:.4%} differs)"
    )


_FONT_URL: Final = re.compile(r"""url\(\s*["']?([^"')]+\.woff2)["']?\s*\)""")
_FONT_FACE: Final = re.compile(r"@font-face\s*\{[^}]*\}")
GOOGLE_FONTS: Final = ("https://fonts.googleapis.com/", "https://fonts.gstatic.com/")


def font_faces_css(base: Path) -> str:
    """The base package's ``@font-face`` rules with each font inlined as a data URI."""
    rules: list[str] = []
    for css in sorted((base / "static" / "css").glob("*.css")):
        for rule in _FONT_FACE.findall(css.read_text(encoding="utf-8")):

            def inline(m: re.Match[str], folder: Path = css.parent) -> str:
                data = base64.b64encode((folder / m.group(1)).read_bytes()).decode("ascii")
                return f'url("data:font/woff2;base64,{data}")'

            rules.append(_FONT_URL.sub(inline, rule))
    return "\n".join(rules)


@contextmanager
def _serve(root: Path) -> Iterator[str]:
    """``root`` on a free loopback port: the Design runtime ``fetch``es artboards (no file://)."""

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *_: Any) -> None:
            return

    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(Quiet, directory=str(root))
    )
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


def png_size(path: Path) -> tuple[int, int]:
    """Width and height from a PNG's IHDR chunk."""
    width, height = struct.unpack(">II", path.read_bytes()[16:24])
    return int(width), int(height)


def artboard_refs(
    browser: Any, canvas: Path, manifest: Manifest, refs: Path, fonts_css: str
) -> list[str]:
    """Render each board's artboard to ``<refs>/<artboard stem>.png`` with the Design runtime.

    The artboards load ``./support.js``: a scratch copy of ``<canvas>/project`` gets the
    type's ``dc-runtime.js`` under that name. Google Fonts requests are answered with
    ``fonts_css`` (the package's own vendored fonts); any other request leaving the copy fails.
    """
    project, runtime = canvas / "project", canvas / "artifact-type" / "dc-runtime.js"
    if not (project / "canvas.json").is_file() or not runtime.is_file():
        return [f"{canvas}: needs project/canvas.json and artifact-type/dc-runtime.js"]
    boards = json.loads((project / "canvas.json").read_text(encoding="utf-8")).get("boards", {})
    work = refs / "_canvas"
    shutil.copytree(project, work, dirs_exist_ok=True)
    shutil.copyfile(runtime, work / "support.js")
    problems: list[str] = []
    with _serve(work) as local:
        for b in manifest.boards:
            problems += _artboard_ref(
                browser, local, boards.get(b.artboard), b, refs=refs, fonts_css=fonts_css
            )
    return problems


def _artboard_ref(
    browser: Any,
    local: str,
    size: Mapping[str, Any] | None,
    b: Board,
    *,
    refs: Path,
    fonts_css: str,
) -> list[str]:
    if size is None:
        return [f"{b.artboard}: not on the canvas"]
    if int(size["w"]) != b.viewport:
        return [f"{b.artboard}: canvas width {size['w']}, row viewport {b.viewport}"]
    ctx = browser.new_context(
        viewport={"width": int(size["w"]), "height": int(size["h"])},
        color_scheme=cast("Literal['light', 'dark']", b.theme),
        reduced_motion="reduce",
        device_scale_factor=1,
    )
    errors: list[str] = []

    def route(r: Any) -> None:
        url: str = r.request.url
        if url.startswith(GOOGLE_FONTS[0]):
            r.fulfill(status=200, content_type="text/css", body=fonts_css)
        elif url.startswith((local, "data:", "blob:")):
            r.continue_()
        else:
            errors.append(f"outside {url}")
            r.abort()

    pg = ctx.new_page()
    pg.route("**/*", route)
    pg.on("pageerror", lambda exc: errors.append(str(exc)))
    pg.on("response", lambda r: errors.append(f"{r.status} {r.url}") if not r.ok else None)
    pg.on(  # a failed load is named above, by URL
        "console",
        lambda m: (
            errors.append(m.text)
            if m.type == "error" and not m.text.startswith("Failed to load resource")
            else None
        ),
    )
    pg.goto(f"{local}/{b.artboard}", wait_until="networkidle")
    pg.evaluate("document.fonts.ready.then(() => undefined)")
    if pg.evaluate("!!document.querySelector('x-dc')"):
        errors.append("the runtime did not render the artboard")
    ref = refs / (b.artboard.removesuffix(".dc.html") + ".png")
    pg.screenshot(path=str(ref), full_page=True, animations="disabled", caret="hide")
    ctx.close()
    return [f"{b.artboard}: {e}" for e in errors]


def crop_png(
    context: Callable[..., Any], src: Path, region: tuple[int, int, int, int], dest: Path
) -> Path:
    """``dest`` = the ``region`` (x, y, width, height) of PNG ``src``, pixel for pixel."""
    x, y, w, h = region
    uri = "data:image/png;base64," + base64.b64encode(src.read_bytes()).decode("ascii")
    ctx = context(max(w, 1), "light", max(h, 1))
    pg = ctx.new_page()
    pg.set_content(
        f'<body style="margin:0;overflow:hidden"><img src="{uri}" '
        f'style="position:absolute;left:-{x}px;top:-{y}px;max-width:none"></body>'
    )
    pg.evaluate("Promise.all(Array.from(document.images, i => i.decode()))")
    pg.screenshot(path=str(dest), animations="disabled")
    ctx.close()
    return dest


def _parity(context: Callable[..., Any], root: Path, manifest: Manifest, refs: Path) -> list[str]:
    visual = visual_handoff()
    problems: list[str] = []
    out = refs / "_actual"
    out.mkdir(parents=True, exist_ok=True)
    for b in manifest.boards:
        ref = refs / (b.artboard.removesuffix(".dc.html") + ".png")
        if not ref.is_file():
            problems.append(f"{b.artboard}: no reference {ref.name}")
            continue
        # A short artboard sets the floor; a piece is shot on a tall viewport so that a menu the
        # page opens below the fold is still on screen.
        height = max(png_size(ref)[1], PIECE_VIEWPORT_HEIGHT) if b.selector else png_size(ref)[1]
        ctx = context(b.viewport, b.theme, height)
        pg = ctx.new_page()
        pg.goto(_page_url(root, b.page, b.theme), wait_until="load")
        pg.evaluate("document.fonts.ready.then(() => undefined)")
        pg.wait_for_timeout(SETTLE_MS)  # a menu or dialog opened by script finishes fading in
        actual = out / ref.name
        if b.selector:
            pg.locator(b.selector).first.screenshot(
                path=str(actual), animations="disabled", caret="hide"
            )
        else:
            pg.screenshot(path=str(actual), full_page=True, animations="disabled", caret="hide")
        ctx.close()
        if b.region:
            x, y, w, h = b.region
            w, h = (w, h) if w else png_size(actual)
            ref = crop_png(context, ref, (x, y, w, h), out / f"{ref.stem}.{x}-{y}.png")
            actual = actual.rename(out / f"{b.page.replace('/', '_')}.{b.theme}.piece.png")
        problem = parity_problem(
            visual,
            f"{b.artboard} vs {b.page}",
            ref,
            actual,
            ratio_limit=manifest.ratios.get(b.page, PARITY_RATIO),
            cluster_cap=manifest.clusters.get(b.page, visual.MAX_DIFF_CLUSTER_PX),
        )
        if problem:
            problems.append(problem)
    return problems


# --- main ------------------------------------------------------------------------


def run(
    root: Path,
    *,
    render: bool,
    refs: Path | None,
    write_manifest: bool,
    canvas: Path | None = None,
) -> list[Finding]:
    toml_path = root / "handoff.toml"
    if not toml_path.is_file():
        return [Finding("FAIL", "manifest", f"no handoff.toml in {root}")]
    manifest, problems = parse_manifest(tomllib.loads(toml_path.read_text()))
    if manifest is None:
        return [_verdict("manifest", problems, "")]
    pkg = load(root, manifest.base, manifest.links_to)
    sums = root.parent / f"{root.name}.sha256"
    recorded = sums.read_text() if sums.is_file() else None
    findings = [
        Finding("PASS", "manifest", f"{manifest.kind} {manifest.name}"),
        *static_checks(pkg, manifest, recorded),
    ]
    if render or refs is not None:
        findings += render_checks(pkg, manifest, refs, canvas)
    others_pass = all(f.level != "FAIL" for f in findings if f.check != "checksums")
    if write_manifest and others_pass:
        sums.write_text(manifest_lines(pkg.files))
        findings = [f for f in findings if f.check != "checksums"]
        findings.append(Finding("PASS", "checksums", f"wrote {sums.name}"))
    return findings


def main(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("package", type=Path)
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--parity", type=Path, default=None, metavar="REFS")
    parser.add_argument("--canvas", type=Path, default=None, metavar="DIR")
    parser.add_argument("--write-manifest", action="store_true")
    args = parser.parse_args(argv)
    if args.canvas is not None and args.parity is None:
        parser.error("--canvas renders the --parity references: give --parity too")
    findings = run(
        args.package.resolve(),
        render=args.render,
        refs=args.parity,
        write_manifest=args.write_manifest,
        canvas=args.canvas,
    )
    for f in findings:
        print(f.line())
    return 1 if any(f.level == "FAIL" for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
