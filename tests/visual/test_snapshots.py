"""Accepted-UI screenshot regression suite (ADR-0154 sections 1-4, T-UR98; ADR-0027 section 4).

Every app page route and the main dialogs (``snapshot_routes.CASES``) x 1440/1024/375 x light/dark.
Data is the handoff base seed served by the frozen-clock server (2026-10-31), the data the operator
accepted; animations are frozen and the browser clock is pinned; fonts are the repo's local woff2.

Baselines live in ``tests/visual/__snapshots__/`` and are generated only inside the pinned
Playwright container (``just visual-update`` or the ``update_baselines`` dispatch of
``visual.yml``), never on macOS. A screenshot passes when at most ``MAX_DIFF_PIXEL_RATIO`` of its
pixels differ. A missing baseline fails when ``CI`` is set and skips with instructions otherwise.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from collections.abc import Callable, Iterable, Iterator
from contextlib import AbstractContextManager, ExitStack
from pathlib import Path
from typing import Final, TypedDict

import pytest
from playwright.sync_api import Browser

from budget_planner.config import Settings
from budget_planner.db.connection import get_connection
from budget_planner.web.auth_cookies import SESSION_DEV_COOKIE_NAME
from tests.e2e.crawl.seed import seeded_reports, write_sink
from tests.visual.conftest import FROZEN_DATE
from tests.visual.handoff import diff_ratio
from tests.visual.handoff_clicks import click_recipe
from tests.visual.handoff_openers import opener_url
from tests.visual.snapshot_routes import (
    CASE_VIEWPORTS,
    CASES,
    THEME_NAMES,
    SnapshotCase,
    dialog_route,
)

MAX_DIFF_PIXEL_RATIO: Final = 0.001
"""Perceptual tolerance: 0.1 percent of pixels may differ (raster noise floor)."""


class _Viewport(TypedDict):
    width: int
    height: int


VIEWPORTS: Final = {
    "1440": _Viewport(width=1440, height=900),
    "1024": _Viewport(width=1024, height=768),
    "375": _Viewport(width=375, height=812),
}
FONT_HOSTS: Final = ("**://fonts.googleapis.com/**", "**://fonts.gstatic.com/**")

# Kill transitions/animations/carets so a screenshot never lands mid-motion.
FREEZE_CSS: Final = """
*, *::before, *::after {
  animation: none !important;
  transition: none !important;
  caret-color: transparent !important;
  scroll-behavior: auto !important;
}
"""
UPDATE_HINT: Final = (
    "Baselines are generated only in the pinned Playwright container: run "
    "`just visual-update` (needs docker) or dispatch the Visual workflow with update_baselines."
)


@pytest.fixture(scope="module")
def modifier_servers(
    handoff_server: Callable[[Iterable[str]], AbstractContextManager[tuple[str, str]]],
) -> Iterator[Callable[[tuple[str, ...]], tuple[str, str]]]:
    """One server per modifier set, started on first use and kept for the module (T-GS24)."""
    with ExitStack() as stack:
        started: dict[tuple[str, ...], tuple[str, str]] = {}

        def get(modifiers: tuple[str, ...]) -> tuple[str, str]:
            if modifiers not in started:
                started[modifiers] = stack.enter_context(handoff_server(modifiers))
            return started[modifiers]

        yield get


def _dialog_url(case: SnapshotCase, db_path: Path) -> str | None:
    """Dialog route of the case, ids resolved from the seeded scratch DB (read-only)."""
    if case.dialog_page is None:
        return dialog_route(case)
    if (static := dialog_route(case)) is not None:
        return static
    conn = get_connection(Settings(_env_file=None, database_url=f"sqlite:///{db_path.as_posix()}"))
    try:
        return opener_url(case.dialog_page, conn)
    finally:
        conn.close()


def _shoot(
    browser: Browser,
    url: str,
    *,
    viewport: _Viewport,
    theme: str,
    cookies: list[dict[str, str]],
    out: Path,
    case: SnapshotCase,
    dialog: str | None,
) -> None:
    context = browser.new_context(
        viewport=viewport,
        reduced_motion="reduce",
        color_scheme=theme,  # type: ignore[arg-type]  # Playwright Literal vs str
        device_scale_factor=1,
    )
    try:
        if cookies:
            context.add_cookies(cookies)  # type: ignore[arg-type]  # Playwright Cookie TypedDict vs plain dict
        context.clock.set_fixed_time(f"{FROZEN_DATE}T10:00:00Z")
        page = context.new_page()
        for pattern in FONT_HOSTS:  # hermetic: only the repo's local fonts
            page.route(pattern, lambda route: route.abort())
        page.goto(url, wait_until="networkidle", timeout=15000)
        page.wait_for_function(  # boot.js wires the shared modules after the first frame (#749)
            "document.documentElement.dataset.rdReady"
            " || !document.querySelector('script[src*=\"boot.js\"]')"
        )
        if dialog:
            page.evaluate(
                "url => window.htmx.ajax('GET', url, {target: '#modal-root', swap: 'innerHTML'})",
                dialog,
            )
            page.wait_for_selector("#modal-root dialog[open]", timeout=15000)
        elif case.dialog_page and (recipe := click_recipe(case.dialog_page)) is not None:
            recipe(page)  # the key press a user makes (command palette)
        elif case.recipe is not None:
            case.recipe(page)  # the clicks of a feedback state (T-FB27)
        # Constructed stylesheet: style-src does not govern the CSSOM, so the page keeps the
        # production nonce-only CSP (add_style_tag injects an inline <style> and is blocked).
        page.evaluate(
            "css => { const s = new CSSStyleSheet(); s.replaceSync(css);"
            " document.adoptedStyleSheets = [...document.adoptedStyleSheets, s]; }",
            FREEZE_CSS,
        )
        page.evaluate("document.fonts.ready.then(() => undefined)")
        # A tab strip that scrolls sideways (segmented.js) puts its current tab in view after load.
        # Wait for that settled state (the same target segmented.js computes), bounded to 2 s.
        page.evaluate(
            "() => new Promise((resolve) => {"
            " const navs = [...document.querySelectorAll('.rd-tabs[data-scroll-current]')];"
            " const settled = () => navs.every((nav) => {"
            "  const cur = nav.querySelector('[aria-current=\"page\"]');"
            "  if (!cur || cur.offsetLeft + cur.offsetWidth <= nav.clientWidth) return true;"
            "  return Math.abs(nav.scrollLeft -"
            " (cur.offsetLeft + cur.offsetWidth - nav.clientWidth)) < 1; });"
            " const t0 = performance.now();"
            " const tick = () => (settled() || performance.now() - t0 > 2000)"
            " ? resolve(undefined) : requestAnimationFrame(tick);"
            " tick(); })"
        )
        page.evaluate("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
        page.screenshot(path=str(out), full_page=True)
    finally:
        context.close()


@pytest.mark.visual
@pytest.mark.parametrize("theme", THEME_NAMES)
@pytest.mark.parametrize(("route_name", "viewport_name"), CASE_VIEWPORTS)
def test_route_snapshot(
    *,
    route_name: str,
    viewport_name: str,
    theme: str,
    live_server: str,
    scratch_db: tuple[Path, str],
    session_cookies: list[dict[str, str]],
    browser: Browser,
    baselines_dir: Path,
    update_baseline: bool,
    modifier_servers: Callable[[tuple[str, ...]], tuple[str, str]],
) -> None:
    case = CASES[route_name]
    base_url = live_server
    if case.modifiers:  # its own seed (goals-empty, goals-over-allocated), same frozen clock
        base_url, token = modifier_servers(case.modifiers)
        session_cookies = [{"name": SESSION_DEV_COOKIE_NAME, "value": token, "url": base_url}]
    if case.reports is not None:  # the recording sink answers the reports pages (T-FB27)
        write_sink(scratch_db[0], seeded_reports() if case.reports else [])
    baseline = baselines_dir / f"{route_name}.{viewport_name}.{theme}.png"
    missing = not update_baseline and not baseline.exists()
    if missing and not os.environ.get("CI"):
        pytest.skip(f"missing baseline {baseline.name}. {UPDATE_HINT}")
    cookies = [] if case.anonymous else session_cookies
    with tempfile.TemporaryDirectory() as tmp:
        shot = Path(tmp) / baseline.name
        _shoot(
            browser,
            f"{base_url}{case.route}",
            viewport=VIEWPORTS[viewport_name],
            theme=theme,
            cookies=cookies,
            out=shot,
            case=case,
            dialog=_dialog_url(case, scratch_db[0]),
        )
        if update_baseline or missing:
            # Bootstrap: in CI a missing baseline still writes the actual shot to the baseline path
            # (the workflow uploads it as the visual-baselines artifact on failure), then fails.
            baselines_dir.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(shot, baseline)
            if update_baseline:
                return
            pytest.fail(
                f"missing baseline {baseline.name} (actual written for the artifact). {UPDATE_HINT}"
            )
        ratio = diff_ratio(baseline, shot)
        if ratio > MAX_DIFF_PIXEL_RATIO:
            keep = Path(os.environ.get("VISUAL_KEEP_DIR", "visual-actual"))
            keep.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(shot, keep / baseline.name)
        assert ratio <= MAX_DIFF_PIXEL_RATIO, (
            f"{route_name} @ {viewport_name} {theme}: {ratio:.4%} of pixels differ "
            f"(limit {MAX_DIFF_PIXEL_RATIO:.2%}); actual image kept as {baseline.name} in "
            "VISUAL_KEEP_DIR. If the change is intentional, refresh the baselines. " + UPDATE_HINT
        )
