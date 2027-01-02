"""Generated crawler smoke test (T-UT07, ADR-0106 section 3).

One test per page route. Each logs in on a seeded scratch DB, discovers every
control (link, button, ``hx-*``, menu item, dialog / popover trigger), activates
each one and asserts: no 4xx/5xx, no console errors, no failed requests, no
duplicate ids, no horizontal scroll at 375, 1024 and 1440, and that the control did
something (navigated, opened, closed or swapped). Destructive controls
(POST / delete) run after the scratch DB is restored from a pristine snapshot.

The discovered inventory must match ``crawl_inventory.json``; regenerate with
``CRAWL_UPDATE=1`` and review the diff as a UI change.

Themes: the app ships a single theme (no ``data-theme`` / dark-mode CSS), so
the crawl runs once. Revisit when the redesign adds a second theme.

Only the 1440 viewport activates controls (several are hidden at 375);
375 and 1024 get the load-time diagnostics (T-Q301: the
frontend-visual-audit viewport set).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Page

from budget_planner.web.app import app
from tests.e2e.crawl import inventory
from tests.e2e.crawl.dom import Control, match_index, normalise_name, picker_year
from tests.e2e.crawl.engine import (
    DESKTOP,
    MOBILE,
    TABLET,
    Recorder,
    activate,
    diagnose,
    find_controls,
    restore_db,
    settle,
    skip_reason,
)
from tests.e2e.crawl.seed import SeedIds, seed_world

pytestmark = pytest.mark.e2e

# Full-page GET routes. ``{account_id}`` and ``{goal_id}`` are filled from the seed.
PAGES: tuple[str, ...] = (
    "/accounts",
    "/auth/sessions",
    "/goals/{goal_id}",
    "/ledger",
    "/ledger/recently-deleted",
    "/plan",
    "/plan/rules",
    "/settings",
    "/settings/feedback",
    "/settings/password",
    "/settings/security",
    "/settings/users",
    "/today",
)

# Extra tab views of a page route, crawled as pages in their own right. A view
# is a query-string variant users open; its path must be in PAGES.
VIEWS: tuple[str, ...] = ("/plan?tab=year", "/plan?tab=goals", "/ledger?view=upcoming")

# GET routes deliberately not crawled as pages: htmx fragments, forms opened
# from a page control (reached through that control), downloads, and auth
# flows. ``test_every_get_route_is_classified`` keeps this list honest.
NOT_PAGES: dict[str, str] = {
    "/accounts/{account_id}/reconcile": "dialog fragment (no base template, no htmx)",
    "/add": "overlay fragment (no base template, no htmx)",
    "/accounts/new": "dialog fragment",
    "/accounts/{account_id}/edit": "dialog fragment",
    "/auth/login": "login form (crawl starts logged in)",
    "/auth/reauth": "re-auth form",
    "/auth/register": "WebAuthn registration",
    "/plan/rules/{rule_id}/delete": "dialog fragment",
    "/guide/card": "htmx fragment (card refetch, 204 when no card)",
    "/guide/tour": "htmx fragment (page-tour card with ?page=, overlay-tour card with ?overlay=)",
    "/guide/stop-confirm": "dialog fragment (stop the guide confirm, T-UG15)",
    "/guide/welcome": "dialog fragment (guide welcome, 204 when not due, T-UG15)",
    "/goals/new": "dialog fragment",
    "/goals/{goal_id}/edit": "dialog fragment",
    "/goals/{goal_id}/archive": "dialog fragment",
    "/goals/{goal_id}/delete": "dialog fragment",
    "/goals/{goal_id}/allocate": "dialog fragment (live result line with ?amount=)",
    "/goals/{goal_id}/release": "dialog fragment",
    "/goals/allocations/{allocation_id}/edit": "dialog fragment",
    "/budget": "redirect to /plan?tab=budget (T-UR15a)",
    "/budget/yearly": "redirect to /plan?tab=year (T-UR15a)",
    "/budget/rules/{category_id}/overrides/new": "dialog fragment",
    "/categories/new": "dialog fragment",
    "/categories/starter": "dialog fragment (the optional starter checklist, #772)",
    "/categories/{category_id}/archive": "dialog fragment",
    "/categories/{category_id}/edit": "dialog fragment",
    "/forecast": "redirect to /plan?tab=forecast (T-UR15a)",
    "/forecast/view": "redirect to /plan?tab=forecast (T-UR15a)",
    "/ledger/recently-deleted/panel": "fragment (self-refetching deleted panel, T-UR10a)",
    "/ledger/table": "fragment",
    "/starter/checkins/control": "fragment (starter check-in control refetch, T-GS15)",
    "/starter/badge": "fragment (header starter badge refetch, T-GS15b)",
    "/whats-new": "dialog fragment (release notes, #714); full page without HX-Request",
    "/starter": "dialog fragment (drawer, T-GS15b); full page without HX-Request (T-GS18)",
    "/ledger/upcoming/paid-by": "dialog fragment (paid by existing picker, T-LU19)",
    "/planned/table": "fragment",
    "/planned/{planned_id}/edit": "dialog fragment",
    "/planned/{planned_id}/promote": "dialog fragment",
    "/recurring/{rule_id}/edit": "dialog fragment",
    "/recurring/{rule_id}/overrides/new": "dialog fragment",
    "/recurring/{rule_id}/promote": "dialog fragment",
    "/upcoming/export": "download",
    "/settings/close": "fragment",
    "/invite/{token}": "public page behind an invite token (T-UR20a)",
    "/settings/users/invites/new": "dialog fragment",
    "/settings/feedback/{issue}": "dialog fragment (read-only report, T-FB24b)",
    "/settings/users/new": "dialog fragment",
    "/settings/users/invites/{invite_id}/revoke": "dialog fragment",
    "/settings/users/{user_id}/delete": "dialog fragment",
    "/settings/users/{user_id}/edit": "dialog fragment",
    "/settings/users/{user_id}/reset-password": "dialog fragment",
    # one-time token in the query; closed → 303 /auth/login (T-UR21, ADR-0134 §9)
    "/setup": "one-time token in the query; closed → 303 /auth/login (T-UR21, ADR-0134 §9)",
    "/today/afford": "fragment",
    "/today/upcoming": "fragment",
    "/transactions": "legacy list route (redirects into /ledger)",
    "/transactions/_limit_preview": "fragment",
    "/transactions/export": "download",
    "/transactions/table": "fragment",
    "/transactions/{txn_id}/edit": "dialog fragment",
}

# Real app bugs found by the crawl (not fixed here, ADR-0106 / T-UT07 notes).
# (Empty today: T-D-UT07-1 was a crawler artefact, see ADR-0106.)
# route -> (task id, substring identifying the problem, reason). The page test
# ignores matching problems; ``test_known_bug`` re-crawls and xfails strictly,
# so the day the bug is fixed the xfail turns into a failure and the entry must go.
KNOWN_BUGS: dict[str, tuple[str, str, str]] = {}

# Shell controls (header / nav / aside / footer) are identical on every page;
# activate each once per run and only list them per page. Serial-run state.
_SHELL_DONE: set[tuple[str, str, str]] = set()


@pytest.fixture
def crawl_env(
    live_server: tuple[str, Path], page: Page, tmp_path: Path
) -> tuple[str, Path, Path, SeedIds]:
    base_url, db_path = live_server
    ids = seed_world(page.request, base_url, db_path)
    snapshot = tmp_path / "pristine.sqlite"
    restore_db(db_path, snapshot)  # backup live -> snapshot (same API, either direction)
    return base_url, db_path, snapshot, ids


def _resolve(route: str, ids: SeedIds) -> str:
    return route.format(account_id=ids.account_id, goal_id=ids.goal_id)


def crawl_page(
    page: Page,
    *,
    base_url: str,
    route_template: str,
    route: str,
    on_destructive: Any,
    shell_done: set[tuple[str, str, str]],
    activate_controls: bool = True,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Return (inventory entries, problems) for one page."""
    recorder = Recorder(page, base_url)
    problems: list[str] = []

    page.set_viewport_size(MOBILE)  # type: ignore[arg-type]
    page.goto(base_url + route)
    settle(page)
    problems += [f"[load 375] {p}" for p in recorder.drain()]
    problems += diagnose(page, "[375]")

    page.set_viewport_size(TABLET)  # type: ignore[arg-type]
    page.goto(base_url + route)
    settle(page)
    problems += [f"[load 1024] {p}" for p in recorder.drain()]
    problems += diagnose(page, "[1024]")

    page.set_viewport_size(DESKTOP)  # type: ignore[arg-type]
    page.goto(base_url + route)
    settle(page)
    problems += [f"[load 1440] {p}" for p in recorder.drain()]
    problems += diagnose(page, "[1440]")

    if not activate_controls:
        return [], problems
    entries: list[dict[str, Any]] = []
    top = find_controls(page)
    queue: list[tuple[Control, Control | None]] = [(c, None) for c in top]
    seen: set[tuple[str, str, str, str]] = set()
    while queue:
        control, via = queue.pop(0)
        ident = (via.name if via else "", *control.key)
        # Children of shell controls (the Add dialog, ...) are crawled once per
        # run but not inventoried per page: whether a page activates the shell
        # control depends on run order, and the inventory must not.
        if via is None or not via.shell:
            entry = control.inventory(
                normalise_name(via.name) if via else None,
                year=picker_year(via.name) if via else None,
            )
            reason = skip_reason(control)
            if reason:
                entry["skipped"] = reason
            entries.append(entry)
        if ident in seen:
            continue
        seen.add(ident)
        if control.shell and via is None:
            if control.key in shell_done:
                continue
            shell_done.add(control.key)
        outcome = activate(
            page,
            recorder,
            base_url=base_url,
            route=route,
            control=control,
            via=via,
            on_destructive=on_destructive,
        )
        label = f"{route} :: {control.kind} {control.name!r} -> {control.target!r}"
        if via is not None:
            label += f" (via {via.name!r})"
        problems += [f"{label}: {p}" for p in outcome.problems]
        if via is None:  # one level of children: menu items, dialog buttons
            queue += [(child, control) for child in outcome.new_controls]
    return inventory.canonical(entries), problems


@pytest.mark.parametrize(
    "route_template", (*PAGES, *VIEWS), ids=lambda r: r.strip("/").replace("/", "_")
)
def test_crawl_page(
    route_template: str,
    page: Page,
    crawl_env: tuple[str, Path, Path, SeedIds],
) -> None:
    base_url, db_path, snapshot, ids = crawl_env
    route = _resolve(route_template, ids)
    entries, problems = crawl_page(
        page,
        base_url=base_url,
        route_template=route_template,
        route=route,
        on_destructive=lambda: restore_db(snapshot, db_path),
        shell_done=_SHELL_DONE,
    )
    committed = inventory.load()
    if inventory.updating():
        committed[route_template] = entries
        inventory.store(committed)
    else:
        drift = inventory.diff(committed.get(route_template, []), entries)
        if drift:
            problems.append(
                f"inventory drift for {route_template} (regenerate with CRAWL_UPDATE=1):\n"
                + "\n".join(drift)
            )
    known = KNOWN_BUGS.get(route_template)
    if known:
        problems = [p for p in problems if known[1] not in p]
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize(
    "route_template",
    [
        pytest.param(
            route,
            marks=pytest.mark.xfail(strict=True, reason=f"{task}: {reason}"),
            id=route.strip("/").replace("/", "_"),
        )
        for route, (task, _needle, reason) in KNOWN_BUGS.items()
    ],
)
def test_known_bug(
    route_template: str,
    page: Page,
    crawl_env: tuple[str, Path, Path, SeedIds],
) -> None:
    base_url, db_path, snapshot, ids = crawl_env
    _entries, problems = crawl_page(
        page,
        base_url=base_url,
        route_template=route_template,
        route=_resolve(route_template, ids),
        on_destructive=lambda: restore_db(snapshot, db_path),
        shell_done=set(),
    )
    needle = KNOWN_BUGS[route_template][1]
    assert not [p for p in problems if needle in p]


def test_normalise_month_label() -> None:
    """The period-picker trigger label must not leak the current month (T-UR108)."""
    assert normalise_name("December 2026 \u25be") == "{month} \u25be"
    assert normalise_name("2026 \u25be") == "{year} \u25be"
    assert normalise_name("2027 \u25be") == "{year} \u25be"
    assert normalise_name("Paid in 2026") == "Paid in 2026"
    assert normalise_name("Jan") == "Jan"
    assert normalise_name("Holiday 12% → oct 2028") == "Holiday 12% → {month}"


@pytest.mark.parametrize("year", [2026, 2027])
def test_year_picker_inventory_is_clock_independent(year: int) -> None:
    """AC4 evidence: the picker at 2026 and at 2027 yield the same inventory keys."""
    trigger = f"{year} ▾"
    assert picker_year(trigger) == year
    assert normalise_name(trigger) == "{year} ▾"
    options = [normalise_name(str(y), year=year) for y in (year - 1, year, year + 1)]
    assert options == ["{year-1}", "{year}", "{year+1}"]
    # A year outside the window is not folded into a placeholder: drift stays visible.
    assert normalise_name(str(year + 2), year=year) == str(year + 2)
    assert normalise_name(str(year)) == str(year)


def test_inventory_covers_exactly_the_pages() -> None:
    if inventory.updating():
        pytest.skip("regenerating")
    stale = sorted(set(inventory.load()) - {*PAGES, *VIEWS})
    missing = sorted({*PAGES, *VIEWS} - set(inventory.load()))
    assert not stale and not missing, f"inventory stale: {stale}, missing: {missing}"


def test_every_get_route_is_classified() -> None:
    """A new page must be added to PAGES (crawled) or NOT_PAGES (with a reason)."""
    get_paths = {p for p, ops in app.openapi()["paths"].items() if "get" in ops}
    assert all(v.split("?")[0] in PAGES for v in VIEWS)
    known = set(PAGES) | set(NOT_PAGES)
    assert not (get_paths - known), f"unclassified GET routes: {sorted(get_paths - known)}"
    assert not (known - get_paths), f"classified but not in the app: {sorted(known - get_paths)}"


def test_normalise_checkin_weekday() -> None:
    """The Today check-in line names yesterday's weekday: it must not leak into the inventory."""
    assert normalise_name("nothing on friday?") == "nothing on {weekday}?"
    assert normalise_name("✓ monday's covered undo") == "✓ {weekday}'s covered undo"
    assert normalise_name("Undo sunday's check-in") == "Undo {weekday}'s check-in"
    assert normalise_name("Undo today's check-in") == "Undo today's check-in"


def _checkin_undo(name: str, day: str) -> Control:
    return Control(
        kind="button",
        name=name,
        target=f"/starter/checkins/{day}/delete",
        destructive=True,
        shell=False,
        disabled=False,
        download=False,
        external=False,
        blank=False,
        invalid=False,
        nonclick=False,
        offscreen=False,
    )


def test_reload_finds_a_dated_control_after_local_midnight() -> None:
    """#732: captured before Warsaw midnight, reloaded after it; the check-in undo resolves."""
    captured = _checkin_undo("Undo today's check-in", "2026-12-13")
    other = Control(**{**captured.__dict__, "kind": "link", "name": "today", "target": "/today"})
    after = [other, _checkin_undo("Undo saturday's check-in", "2026-12-14")]
    assert match_index(after, captured) == 1
    assert match_index([other, captured], captured) == 1
    assert match_index([other], captured) is None
    two = [*after, _checkin_undo("Undo friday's check-in", "2026-12-12")]
    assert match_index(two, captured) is None
    assert match_index(after, other) == 0
    assert match_index(after[1:], other) is None
