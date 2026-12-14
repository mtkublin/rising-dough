"""Executable Definition of Done for a handoff package (T-DW04, ADR-0155 §3-§4)."""

from __future__ import annotations

import importlib.util
import json
import sys
import tomllib
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Error, sync_playwright

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location(
    "check_handoff", ROOT / "scripts/ci/check_handoff.py"
)
assert _spec is not None and _spec.loader is not None
check_handoff = importlib.util.module_from_spec(_spec)
sys.modules["check_handoff"] = check_handoff
_spec.loader.exec_module(check_handoff)

MANIFEST = """\
name = "demo"
kind = "extension"
base = "base-pkg"
canvas = "https://claude.ai/artifact/abc"
spec = "docs/design/specs/demo.md"
delivered = "2026-11-25"

[[board]]
artboard = "Goals-light.dc.html"
page = "pages/goals.html"
viewport = 1440
theme = "light"

[[board]]
artboard = "Goals-dark.dc.html"
page = "pages/goals.html"
viewport = 1440
theme = "dark"
"""
README = """\
# Demo
## Source
canvas
## What changed
new
## Deviations
none
## Not in this package
nothing
"""
BASE_TOKENS = """\
:root { --color-ground: #fff; --color-ink: #121010; }
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) { --color-ground: #0d0d0b; --color-ink: #edede6; }
}
:root[data-theme="dark"] { --color-ground: #0d0d0b; --color-ink: #edede6; }
"""
PAGE = """\
<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Goals</title>
<link rel="stylesheet" href="../../base-pkg/static/css/tokens.css">
<link rel="stylesheet" href="../static/css/goals.css">
</head><body>
<a href="../index.html">home</a>
<button type="button" id="open" aria-expanded="false">open</button>
<div id="menu" hidden>menu</div>
<button type="button" data-handoff-inert="decorative">look</button>
<script src="../static/js/goals.js"></script>
</body></html>
"""
GOALS_CSS = """\
@import url("../../../base-pkg/static/css/tokens.css");
body { background: var(--color-ground); color: var(--color-ink); }
.goal { background: var(--color-goal); }
"""
SHELL = """\
<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Demo</title>
<link rel="stylesheet" href="{css}"></head><body>{body}</body></html>
"""
INDEX_BODY = '<a href="components.html">c</a> <a href="pages/goals.html">g</a>'
JS = """\
document.getElementById("open").addEventListener("click", (e) => {
  e.currentTarget.setAttribute("aria-expanded", "true");
  document.getElementById("menu").hidden = false;
});
"""


def make_package(tmp: Path, **overrides: str) -> Path:
    base = tmp / "base-pkg" / "static" / "css"
    base.mkdir(parents=True)
    (base / "tokens.css").write_text(BASE_TOKENS)
    pkg = tmp / "demo"
    files = {
        "handoff.toml": MANIFEST,
        "README.md": README,
        "index.html": SHELL.format(css="static/css/goals.css", body=INDEX_BODY),
        "components.html": SHELL.format(
            css="static/css/goals.css", body='<a href="index.html">home</a>'
        ),
        "pages/goals.html": PAGE,
        "static/css/goals.css": GOALS_CSS,
        "static/css/tokens.css": ":root { --color-goal: #ffe9db; }\n",
        "static/js/goals.js": JS,
    } | overrides
    for rel, text in files.items():
        (pkg / rel).parent.mkdir(parents=True, exist_ok=True)
        (pkg / rel).write_text(text)
    return pkg


def lines(findings: list[Any]) -> list[str]:
    return [f.line() for f in findings]


# --- manifest -------------------------------------------------------------------


def test_manifest_problems_are_named() -> None:
    manifest, problems = check_handoff.parse_manifest(
        {"name": "x", "kind": "extension", "canvas": "http://example.com", "board": [{"page": "p"}]}
    )
    assert manifest is None
    assert problems == [
        "missing key spec",
        "missing key delivered",
        "an extension names its base package",
        "canvas must be a claude.ai artifact URL",
        "board 1: missing artboard, viewport, theme",
        "no [[board]] rows",
    ]


def test_manifest_reads_boards_and_deviation_ratios() -> None:
    data = tomllib.loads(
        MANIFEST + '\n[[deviation]]\nid = 1\npage = "pages/goals.html"\nratio = 0.01\n'
    )
    manifest, problems = check_handoff.parse_manifest(data)
    assert problems == []
    assert manifest.kind == "extension"
    assert manifest.base == "base-pkg"
    assert [(b.artboard, b.theme, b.viewport) for b in manifest.boards] == [
        ("Goals-light.dc.html", "light", 1440),
        ("Goals-dark.dc.html", "dark", 1440),
    ]
    assert manifest.ratios == {"pages/goals.html": 0.01}
    assert manifest.clusters == {}


def test_manifest_reads_deviation_cluster_caps() -> None:
    rows = '\n[[deviation]]\nid = 1\npage = "pages/goals.html"\ncluster = 120\n'
    manifest, problems = check_handoff.parse_manifest(tomllib.loads(MANIFEST + rows))
    assert problems == []
    assert manifest.clusters == {"pages/goals.html": 120}
    bad = '\n[[deviation]]\nid = 2\npage = "pages/goals.html"\ncluster = 0\n'
    manifest, problems = check_handoff.parse_manifest(tomllib.loads(MANIFEST + bad))
    assert manifest is None
    assert problems == ["deviation 2: cluster must be a positive px count"]


# --- parity (T-DW08) --------------------------------------------------------------

VISUAL = check_handoff.visual_handoff()
W, H = 400, 300  # 120000 px: the 0.1 % ratio allows 120 differing pixels


def _png(path: Path, *, size: tuple[int, int] = (W, H), block: int = 0) -> Path:
    """White image; ``block`` > 0 paints a black ``block`` x ``block`` square at (10, 10)."""
    w, h = size
    rows = bytearray(b"\xff" * (w * h * 3))
    for y in range(10, 10 + block):
        for x in range(10, 10 + block):
            rows[(y * w + x) * 3 : (y * w + x) * 3 + 3] = b"\x00\x00\x00"
    path.write_bytes(VISUAL._png(w, h, bytes(rows)))
    return path


def _problem(
    ref: Path, actual: Path, *, cluster_cap: int = VISUAL.MAX_DIFF_CLUSTER_PX
) -> str | None:
    problem: str | None = check_handoff.parity_problem(
        VISUAL,
        "A.dc.html vs pages/a.html",
        ref,
        actual,
        ratio_limit=check_handoff.PARITY_RATIO,
        cluster_cap=cluster_cap,
    )
    return problem


def test_parity_cluster_over_the_cap_fails_under_the_ratio(tmp_path: Path) -> None:
    ref = _png(tmp_path / "ref.png")
    actual = _png(tmp_path / "actual.png", block=10)  # 100 px: 0.083 % < 0.1 %, cluster 100 > 52
    assert VISUAL.MAX_DIFF_CLUSTER_PX == 52
    assert _problem(ref, actual) == (
        "A.dc.html vs pages/a.html: a differing region over 52 px at (10, 10, 19, 19) "
        "(left, top, right, bottom; 0.0833% differs)"
    )
    assert _problem(ref, actual, cluster_cap=120) is None  # a [[deviation]] cluster cap


def test_parity_cluster_under_the_cap_passes(tmp_path: Path) -> None:
    ref = _png(tmp_path / "ref.png")
    assert _problem(ref, _png(tmp_path / "actual.png", block=7)) is None  # 49 px <= 52


def test_parity_ratio_over_the_limit_fails(tmp_path: Path) -> None:
    ref = _png(tmp_path / "ref.png")
    actual = _png(tmp_path / "actual.png", block=12)  # 144 px: 0.12 % > 0.1 %
    assert _problem(ref, actual) == "A.dc.html vs pages/a.html: 0.1200% differs (limit 0.10%)"


def test_parity_size_mismatch_fails(tmp_path: Path) -> None:
    ref = _png(tmp_path / "ref.png")
    actual = _png(tmp_path / "actual.png", size=(W, H + 20))
    assert _problem(ref, actual) == (
        "A.dc.html vs pages/a.html: page is 400x320 px, artboard 400x300 px"
    )


# --- static checks ----------------------------------------------------------------


def test_theme_copies_fail() -> None:
    finding = check_handoff.check_theme_copies(["pages/a.html", "pages/a.light.html"])
    assert (
        finding.line()
        == "FAIL theme-copies: pages/a.light.html: one markup per page, themes from tokens"
    )


def test_readme_needs_every_section() -> None:
    finding = check_handoff.check_readme("# X\n## Source\n## Deviations (3)\n")
    assert (
        finding.line()
        == "FAIL readme: no '## What changed' section; no '## Not in this package' section"
    )


def test_colour_literals_outside_tokens_are_found_with_lines() -> None:
    css = (
        "/* #abc in a comment */\n.a { color: #fff; }\n"
        ".b { background: rgb(0 0 0 / 10%); }\n#bed { color: var(--color-ink); }\n"
    )
    assert check_handoff.colour_literals("static/css/a.css", css) == [
        "static/css/a.css:2 #fff",
        "static/css/a.css:3 rgb(",
    ]
    assert check_handoff.colour_literals("static/css/tokens.css", css) == []
    html = (
        '<p style="color: #123456">x</p>\n<svg><path fill="#000" d="M0"/></svg>\n<p>#1 in text</p>'
    )
    assert check_handoff.colour_literals("pages/a.html", html) == [
        "pages/a.html:1 #123456",
        "pages/a.html:2 #000",
    ]


def test_extension_may_not_redefine_a_base_token() -> None:
    finding = check_handoff.check_base_tokens(
        ":root { --color-ink: red; --color-new: #fff; }", BASE_TOKENS
    )
    assert finding.line() == "FAIL base-tokens: redefines base token --color-ink"


def test_outside_urls_fail_but_svg_namespaces_do_not() -> None:
    texts = {
        "pages/a.html": '<svg xmlns="http://www.w3.org/2000/svg"></svg><link href="https://fonts.googleapis.com/x">',
        "static/css/a.css": "@import url('//cdn.example.com/x.css');",
    }
    assert check_handoff.check_urls(texts).line() == (
        "FAIL outside-urls: pages/a.html -> https://fonts.googleapis.com/x; "
        "static/css/a.css -> //cdn.example.com/x.css"
    )


def test_links_must_resolve_inside_allowed_roots() -> None:
    texts = {
        "pages/a.html": '<a href="b.html#x">b</a><img src="../../secret.png"><a href="#top">t</a>'
    }
    finding = check_handoff.check_links(
        texts,
        exists=lambda _f, target: target.startswith("../"),
        allowed=lambda _f, target: not target.startswith("../../"),
    )
    assert finding.line() == (
        "FAIL links: pages/a.html -> b.html#x: missing; "
        "pages/a.html -> ../../secret.png: outside the package and its base"
    )


def _page_linking(target: str) -> str:
    return PAGE.replace("</body>", f'<a href="{target}">go</a></body>')


def _links_finding(tmp_path: Path, target: str) -> str:
    tmp_path = tmp_path / str(abs(hash(target)))
    tmp_path.mkdir()
    pkg = make_package(tmp_path, **{"pages/goals.html": _page_linking(target)})
    base = tmp_path / "base-pkg"
    (base / "pages").mkdir()
    (base / "pages" / "today.html").write_text("<html></html>")
    (base / "index.html").write_text("<html></html>")
    (tmp_path / "secret.html").write_text("<html></html>")
    found = lines(check_handoff.run(pkg, render=False, refs=None, write_manifest=False))
    return next(line for line in found if line.split(":")[0].endswith(" links"))


def test_extension_may_link_a_base_page_and_the_base_index(tmp_path: Path) -> None:
    assert _links_finding(tmp_path, "../../base-pkg/pages/today.html").startswith("PASS links")
    assert _links_finding(tmp_path, "../../base-pkg/index.html").startswith("PASS links")


def test_link_to_a_missing_base_page_fails(tmp_path: Path) -> None:
    assert _links_finding(tmp_path, "../../base-pkg/pages/nope.html") == (
        "FAIL links: pages/goals.html -> ../../base-pkg/pages/nope.html: missing"
    )


def test_link_outside_the_package_and_its_base_fails(tmp_path: Path) -> None:
    assert _links_finding(tmp_path, "../../secret.html") == (
        "FAIL links: pages/goals.html -> ../../secret.html: outside the package and its base"
    )
    assert _links_finding(tmp_path, "../../base-pkg/handoff.toml").startswith("FAIL links")


def _sibling_finding(tmp_path: Path, target: str, *, declared: bool) -> str:
    manifest = MANIFEST.replace("\n[[board]]", '\nlinks_to = ["art"]\n\n[[board]]', 1)
    overrides = {"pages/goals.html": _page_linking(target)}
    if declared:
        overrides["handoff.toml"] = manifest
    pkg = make_package(tmp_path, **overrides)
    art = tmp_path / "art"
    (art / "static" / "img").mkdir(parents=True)
    (art / "static" / "img" / "levi.svg").write_text("<svg/>")
    (art / "pages").mkdir()
    (art / "pages" / "levi.html").write_text("<html></html>")
    found = lines(check_handoff.run(pkg, render=False, refs=None, write_manifest=False))
    return next(line for line in found if line.split(":")[0].endswith(" links"))


def test_declared_sibling_static_link_passes(tmp_path: Path) -> None:
    assert _sibling_finding(tmp_path, "../../art/static/img/levi.svg", declared=True).startswith(
        "PASS links"
    )


def test_undeclared_sibling_link_fails_with_the_current_message(tmp_path: Path) -> None:
    assert _sibling_finding(tmp_path, "../../art/static/img/levi.svg", declared=False) == (
        "FAIL links: pages/goals.html -> ../../art/static/img/levi.svg: "
        "outside the package and its base"
    )


def test_declared_sibling_pages_link_still_fails_and_names_the_sibling(tmp_path: Path) -> None:
    assert _sibling_finding(tmp_path, "../../art/pages/levi.html", declared=True) == (
        "FAIL links: pages/goals.html -> ../../art/pages/levi.html: outside the package and its "
        "base (declared siblings: art, static/ only)"
    )


def test_declared_sibling_that_does_not_exist_is_a_manifest_failure(tmp_path: Path) -> None:
    manifest = MANIFEST.replace("\n[[board]]", '\nlinks_to = ["ghost"]\n\n[[board]]', 1)
    pkg = make_package(tmp_path, **{"handoff.toml": manifest})
    found = lines(check_handoff.run(pkg, render=False, refs=None, write_manifest=False))
    assert "FAIL manifest: links_to ghost: no sibling package ghost next to the package" in found


def test_render_roots_include_a_declared_sibling_static_and_not_its_pages(tmp_path: Path) -> None:
    manifest = MANIFEST.replace("\n[[board]]", '\nlinks_to = ["art"]\n\n[[board]]', 1)
    pkg = make_package(tmp_path, **{"handoff.toml": manifest})
    (tmp_path / "art" / "static").mkdir(parents=True)
    (tmp_path / "art" / "pages").mkdir()
    loaded = check_handoff.load(pkg, "base-pkg", ("art",))
    roots = check_handoff._render_roots(loaded)
    assert (tmp_path / "art" / "static").resolve().as_uri() + "/" in roots
    assert all(not r.startswith((tmp_path / "art" / "pages").resolve().as_uri()) for r in roots)


def test_every_page_is_reachable_from_index() -> None:
    texts = {
        "index.html": '<a href="pages/a.html">a</a>',
        "pages/a.html": '<a href="./b.html">b</a>',
        "pages/b.html": "",
        "pages/orphan.html": "",
    }
    assert check_handoff.check_reachable(texts).line() == (
        "FAIL reachable: pages/orphan.html not reachable from index.html"
    )


def test_manifest_reads_board_region_and_selector_and_no_board_pages() -> None:
    rows = (
        '\n[[board]]\nartboard = "P.dc.html"\npage = "pages/piece.html"\nviewport = 1440\n'
        'theme = "dark"\nregion = [80, 120, 560, 750]\nselector = "dialog[open]"\n'
        '\n[[deviation]]\nid = 5\npage = "pages/undrawn.html"\nno_board = true\n'
        'reason = "the canvas has no board for it"\n'
    )
    manifest, problems = check_handoff.parse_manifest(tomllib.loads(MANIFEST + rows))
    assert problems == []
    piece = manifest.boards[-1]
    assert (piece.region, piece.selector) == ((80, 120, 560, 750), "dialog[open]")
    assert manifest.boards[0].region is None
    assert manifest.no_board == frozenset({"pages/undrawn.html"})


def test_manifest_rejects_a_bad_region_and_a_reasonless_no_board() -> None:
    rows = (
        '\n[[board]]\nartboard = "P.dc.html"\npage = "pages/p.html"\nviewport = 1440\n'
        'theme = "dark"\nregion = [1, 2, 0, 4]\n'
        '\n[[deviation]]\nid = 5\npage = "pages/u.html"\nno_board = true\n'
        '\n[[deviation]]\nid = 6\npage = "pages/goals.html"\nno_board = true\nreason = "x"\n'
    )
    manifest, problems = check_handoff.parse_manifest(tomllib.loads(MANIFEST + rows))
    assert manifest is None
    assert problems == [
        "board 3: region must be [x, y] or [x, y, width, height] in px",
        "deviation 5: no_board needs a page and a reason",
        "pages/goals.html: declared no_board but has a [[board]] row",
    ]


def test_a_declared_no_board_page_needs_no_artboard() -> None:
    boards = [check_handoff.Board("A.dc.html", "pages/a.html", 1440, "light")]
    pages = ["pages/a.html", "pages/undrawn.html"]

    def exists(_page: str) -> bool:
        return True

    assert check_handoff.check_coverage(pages, boards, exists).line() == (
        "FAIL coverage: pages/a.html: no dark artboard; "
        "pages/undrawn.html: no light or dark artboard"
    )
    assert (
        check_handoff.check_coverage(
            pages, boards, exists, frozenset({"pages/undrawn.html"})
        ).line()
        == "FAIL coverage: pages/a.html: no dark artboard"
    )


def test_every_page_needs_a_light_and_a_dark_board() -> None:
    boards = [
        check_handoff.Board("A-light.dc.html", "pages/a.html", 1440, "light"),
        check_handoff.Board("Gone.dc.html", "pages/gone.html", 375, "dark"),
    ]
    finding = check_handoff.check_coverage(["pages/a.html"], boards, lambda p: p == "pages/a.html")
    assert finding.line() == (
        "FAIL coverage: board Gone.dc.html -> pages/gone.html: no such page; "
        "pages/a.html: no dark artboard"
    )


def test_checksums_must_be_current() -> None:
    expected = check_handoff.manifest_lines({"b.txt": b"b", "a.txt": b"a"})
    assert expected.splitlines()[0].endswith("  ./a.txt")
    assert check_handoff.check_checksums(expected, None).level == "FAIL"
    assert check_handoff.check_checksums(expected, expected + "x").line() == (
        "FAIL checksums: manifest is stale: run with --write-manifest"
    )
    assert check_handoff.check_checksums(expected, expected).level == "PASS"


# --- whole package ------------------------------------------------------------------


def test_clean_package_passes_and_writes_its_manifest(tmp_path: Path) -> None:
    pkg = make_package(tmp_path)
    first = lines(check_handoff.run(pkg, render=False, refs=None, write_manifest=False))
    assert first[-1] == "FAIL checksums: no checksum manifest: run with --write-manifest"
    assert [line for line in first[:-1] if not line.startswith("PASS")] == []
    written = lines(check_handoff.run(pkg, render=False, refs=None, write_manifest=True))
    assert written[-1] == "PASS checksums: wrote demo.sha256"
    again = lines(check_handoff.run(pkg, render=False, refs=None, write_manifest=False))
    assert all(line.startswith("PASS") for line in again)
    assert check_handoff.main([str(pkg)]) == 0


def test_package_with_a_colour_literal_fails(tmp_path: Path) -> None:
    pkg = make_package(tmp_path, **{"static/css/goals.css": ".goal { color: #f00; }\n"})
    found = lines(check_handoff.run(pkg, render=False, refs=None, write_manifest=True))
    assert "FAIL colours: static/css/goals.css:1 #f00" in found
    assert not (tmp_path / "demo.sha256").exists()


def test_missing_manifest_fails(tmp_path: Path) -> None:
    assert lines(check_handoff.run(tmp_path, render=False, refs=None, write_manifest=False)) == [
        f"FAIL manifest: no handoff.toml in {tmp_path}"
    ]


def _chromium_available() -> bool:
    try:
        with sync_playwright() as p:
            p.chromium.launch().close()
    except Error:
        return False
    return True


@pytest.mark.skipif(not _chromium_available(), reason="Playwright Chromium is not installed")
def test_render_flags_an_unwired_button_and_passes_a_wired_one(tmp_path: Path) -> None:
    inert = '<button type="button" data-handoff-inert'
    dead = PAGE.replace(inert, '<button type="button">dead</button>\n' + inert)
    pkg = make_package(tmp_path, **{"pages/goals.html": dead})
    found = lines(check_handoff.run(pkg, render=True, refs=None, write_manifest=False))
    assert "PASS render: no console error, failed or outside request, or horizontal scroll" in found
    assert "PASS themes: dark differs from light on every page" in found
    assert (
        "FAIL wiring: pages/goals.html: 'dead' does nothing (wire it or mark data-handoff-inert)"
        in found
    )


# --- artboard references from a canvas download (T-DW07) ---------------------------

# Stand-in for the Design type's dc-runtime.js: unwraps <x-dc> the way the runtime mounts it.
STUB_RUNTIME = """
addEventListener("DOMContentLoaded", () => {
  const dc = document.querySelector("x-dc");
  if (dc) dc.replaceWith(...dc.childNodes);
});
"""
FONT_LINK = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Geist+Mono">'


def _artboard(body: str) -> str:
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<script src="./support.js"></script></head><body><x-dc><helmet>'
        f"{FONT_LINK}<style>body{{margin:0}}</style></helmet>{body}</x-dc></body></html>"
    )


def _canvas(tmp_path: Path, artboards: dict[str, tuple[int, int, str]]) -> Path:
    canvas = tmp_path / "canvas"
    (canvas / "project").mkdir(parents=True)
    (canvas / "artifact-type").mkdir()
    (canvas / "artifact-type" / "dc-runtime.js").write_text(STUB_RUNTIME)
    boards = {name: {"x": 0, "y": 0, "w": w, "h": h} for name, (w, h, _) in artboards.items()}
    (canvas / "project" / "canvas.json").write_text(json.dumps({"v": 3, "boards": boards}))
    for name, (_, _, body) in artboards.items():
        (canvas / "project" / name).write_text(_artboard(body))
    return canvas


def test_font_faces_inline_the_base_fonts(tmp_path: Path) -> None:
    (tmp_path / "static" / "css").mkdir(parents=True)
    (tmp_path / "static" / "fonts").mkdir()
    (tmp_path / "static" / "fonts" / "mono.woff2").write_bytes(b"abc")
    (tmp_path / "static" / "css" / "base.css").write_text(
        '@font-face {\n  font-family: "Geist Mono";\n'
        '  src: url("../fonts/mono.woff2") format("woff2");\n}\nbody { margin: 0; }\n'
    )
    assert check_handoff.font_faces_css(tmp_path) == (
        '@font-face {\n  font-family: "Geist Mono";\n'
        '  src: url("data:font/woff2;base64,YWJj") format("woff2");\n}'
    )


def test_canvas_without_the_runtime_is_named(tmp_path: Path) -> None:
    manifest = check_handoff.Manifest("demo", "extension", None, ())
    assert check_handoff.artboard_refs(None, tmp_path, manifest, tmp_path / "refs", "") == [
        f"{tmp_path}: needs project/canvas.json and artifact-type/dc-runtime.js"
    ]


@pytest.mark.skipif(not _chromium_available(), reason="Playwright Chromium is not installed")
def test_artboard_refs_render_offline_at_the_board_size(tmp_path: Path) -> None:
    square = '<div style="width:200px;height:120px;background:#123456"></div>'
    canvas = _canvas(
        tmp_path,
        {
            "A.dc.html": (200, 120, square),
            "Wide.dc.html": (300, 120, square),
            "Leak.dc.html": (200, 120, '<img src="https://example.test/x.png" alt="">'),
        },
    )
    board = check_handoff.Board
    manifest = check_handoff.Manifest(
        "demo",
        "extension",
        None,
        (
            board("A.dc.html", "pages/a.html", 200, "light"),
            board("Wide.dc.html", "pages/a.html", 200, "dark"),
            board("Leak.dc.html", "pages/a.html", 200, "dark"),
            board("Gone.dc.html", "pages/a.html", 200, "light"),
        ),
    )
    refs = tmp_path / "refs"
    refs.mkdir()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        problems = check_handoff.artboard_refs(browser, canvas, manifest, refs, "")
        browser.close()
    assert problems == [
        "Wide.dc.html: canvas width 300, row viewport 200",
        "Leak.dc.html: outside https://example.test/x.png",
        "Gone.dc.html: not on the canvas",
    ]
    assert check_handoff.png_size(refs / "A.png") == (200, 120)
    assert not (refs / "Wide.png").exists()


@pytest.mark.skipif(not _chromium_available(), reason="Playwright Chromium is not installed")
def test_crop_png_cuts_the_region_pixel_for_pixel(tmp_path: Path) -> None:
    ref = _png(tmp_path / "ref.png", block=20)  # black 20x20 square at (10, 10) on white
    black = tmp_path / "black.png"
    black.write_bytes(VISUAL._png(20, 20, b"\x00" * (20 * 20 * 3)))
    with sync_playwright() as p:
        browser = p.chromium.launch()

        def context(width: int, theme: str, height: int = 900) -> Any:
            return browser.new_context(
                viewport={"width": width, "height": height}, device_scale_factor=1
            )

        inside = check_handoff.crop_png(context, ref, (10, 10, 20, 20), tmp_path / "in.png")
        outside = check_handoff.crop_png(context, ref, (40, 40, 20, 20), tmp_path / "out.png")
        browser.close()
    assert check_handoff.png_size(inside) == (20, 20)
    assert VISUAL.compare(black, inside, ratio_limit=1.0, cluster_cap=10**6).ratio == 0.0
    assert VISUAL.compare(black, outside, ratio_limit=1.0, cluster_cap=10**6).ratio == 1.0


def _tour_manifest(extra: str) -> Any:
    manifest, problems = check_handoff.parse_manifest(tomllib.loads(MANIFEST + extra))
    assert problems == []
    return manifest


NEW_PAGE = """
[[board]]
artboard = "Newtab-light.dc.html"
page = "pages/newtab.html"
viewport = 1440
theme = "light"
adds = "tab"
"""


def test_an_added_surface_without_a_tour_board_fails() -> None:
    manifest = _tour_manifest(NEW_PAGE)
    assert check_handoff.check_tours(manifest.boards).line() == (
        "FAIL tours: pages/newtab.html: adds a surface, no tour-* light or dark board"
    )


def test_an_added_surface_with_light_and_dark_tour_boards_passes() -> None:
    tour = "".join(
        f"""
[[board]]
artboard = "tour-newtab-{theme}.dc.html"
page = "pages/steps/newtab-tour.html"
viewport = 1440
theme = "{theme}"
tour_for = "pages/newtab.html"
"""
        for theme in ("light", "dark")
    )
    manifest = _tour_manifest(NEW_PAGE + tour)
    assert check_handoff.check_tours(manifest.boards).line() == (
        "PASS tours: 1 added surfaces with a tour board"
    )


def test_a_package_that_adds_nothing_passes_the_tour_rule() -> None:
    manifest = _tour_manifest("")
    assert check_handoff.check_tours(manifest.boards).line() == (
        "PASS tours: 0 added surfaces with a tour board"
    )


def test_tour_keys_are_validated() -> None:
    bad = NEW_PAGE.replace('adds = "tab"', 'adds = "widget"\ntour_for = "pages/x.html"')
    _, problems = check_handoff.parse_manifest(tomllib.loads(MANIFEST + bad))
    assert problems == [
        "board 3: adds must be one of page, tab, view, overlay",
        "board 3: tour_for needs a tour-* artboard and a page",
    ]
