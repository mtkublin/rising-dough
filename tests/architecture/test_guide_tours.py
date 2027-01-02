"""Guard G39: every page, tab, view and overlay has a guide tour (ADR-0192 section 9, rule 1).

The targets come from code, not from a list kept next to the tours: every `GET` route of the app
(`collect_routes`), the tab and view `Literal` types (`ViewKind`, `PlanTab`, `TabKind`) and the
overlay registry `GUIDE_OVERLAYS`. A new full-page route, a new `Literal` value or a new overlay
fails here, naming the target, until the guide gets its tour in `web/guide_copy.py`.

Every `GET` route sits in exactly one of three tables below: a page with a tour, an overlay route
(a dialog with a no-JS full page maps to its overlay tour), or an exclusion with its reason.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Final, get_args

from budget_planner.config import Settings
from budget_planner.domain import guide
from budget_planner.services.settings_drawer import TabKind
from budget_planner.web import (
    guide_copy as copy,
    guide_copy_overlay as overlay_copy,
    plan_rules_view,
)
from budget_planner.web.app import create_app
from budget_planner.web.guide_view import tour_id
from budget_planner.web.ledger_types import ViewKind
from budget_planner.web.routers.plan import PlanTab
from tests.contract.route_inventory import collect_routes

# Full signed-in pages whose tour the route alone fixes (tabs and views come from the Literals).
PAGE_ROUTES: Final[Mapping[str, str]] = {
    "/today": "/today",
    "/ledger/recently-deleted": "/ledger/recently-deleted",
    "/plan/rules": "/plan/rules",
    "/goals/{goal_id}": copy.GOAL_TOUR_ID,
    "/accounts": "/accounts",
    "/settings/security": "/settings/security",
    "/settings/users": "/settings/users",
    "/settings/feedback": "/settings/feedback",
}
# Routes whose tour is picked by a `Literal` (the tab or view query value).
LITERAL_ROUTES: Final[frozenset[str]] = frozenset({"/ledger", "/plan", "/settings"})
# A dialog route that also renders a no-JS full page maps to its overlay tour, not to an exclusion.
OVERLAY_ROUTES: Final[Mapping[str, str]] = {
    "/starter": "starter-drawer",
    "/add": "new-entry",
    "/ledger/upcoming/paid-by": "paid-by",
}
# The send-feedback dialog is drawn by the base layout on every page, so it has no route of its own.
LAYOUT_OVERLAYS: Final[frozenset[str]] = frozenset({"feedback"})

_DIALOG: Final = "a dialog, opened from a page that has its own tour"
_FRAGMENT: Final = "an HTMX fragment of a page that has its own tour"
_REDIRECT: Final = "redirects to a page that has its own tour"
_PROBE: Final = "an ops probe, not a page"
_AUTH: Final = "signed-out or re-authentication page, before the guide applies"
_EXPORT: Final = "a file download, not a page"
_DEV: Final = "a dev-only surface, never shipped (ADR-0053)"
_STARTER_FRAGMENT: Final = "a starter fragment, shown inside pages that have their own tour"

EXCLUDED: Final[Mapping[str, str]] = {
    **dict.fromkeys(("/health", "/ready", "/health/replication", "/health/fx"), _PROBE),
    **dict.fromkeys(("/health/host", "/health/host/warning"), _PROBE),
    "/auth/login": _AUTH,
    "/auth/register": _AUTH,
    "/auth/reauth": _AUTH,
    "/auth/sessions": "legacy URL that redirects to Settings > Security (ADR-0075)",
    "/setup": "first-run setup, before any user exists",
    "/invite/{token}": "invite acceptance, signed out",
    # pragma: allowlist nextline secret
    "/settings/password": "forced password change, not a destination page",
    "/debug/audit-tail": "a debug surface for the operator, no page of the app",
    "/": "redirects to Today",
    "/transactions": _REDIRECT,
    "/budget": _REDIRECT,
    "/budget/yearly": _REDIRECT,
    "/forecast": _REDIRECT,
    "/forecast/view": _REDIRECT,
    "/settings/close": "an empty fragment that closes the settings drawer",
    "/transactions/_limit_preview": _FRAGMENT,
    "/transactions/table": _FRAGMENT,
    "/ledger/table": _FRAGMENT,
    "/ledger/recently-deleted/panel": _FRAGMENT,
    "/planned/table": _FRAGMENT,
    "/today/upcoming": _FRAGMENT,
    "/today/afford": _FRAGMENT,
    "/guide/card": "the guide's own card fragment",
    "/guide/tour": "the guide's own card fragment",
    "/guide/stop-confirm": "the guide's stop confirm dialog",
    "/guide/welcome": "the guide's welcome dialog",
    "/starter/checkins/control": _STARTER_FRAGMENT,
    "/starter/badge": _STARTER_FRAGMENT,
    "/transactions/export": _EXPORT,
    "/upcoming/export": _EXPORT,
    "/whats-new": "the release notes dialog and its no-JS page; no tour of their own (#714)",
    "/accounts/new": _DIALOG,
    "/accounts/{account_id}/edit": _DIALOG,
    "/accounts/{account_id}/reconcile": _DIALOG,
    "/categories/new": _DIALOG,
    "/categories/starter": _DIALOG,
    "/categories/{category_id}/edit": _DIALOG,
    "/categories/{category_id}/archive": _DIALOG,
    "/transactions/{txn_id}/edit": _DIALOG,
    "/planned/{planned_id}/edit": _DIALOG,
    "/planned/{planned_id}/promote": _DIALOG,
    "/recurring/{rule_id}/edit": _DIALOG,
    "/recurring/{rule_id}/overrides/new": _DIALOG,
    "/recurring/{rule_id}/promote": _DIALOG,
    "/budget/rules/{category_id}/overrides/new": _DIALOG,
    "/plan/rules/{rule_id}/delete": _DIALOG,
    "/goals/new": _DIALOG,
    "/goals/{goal_id}/edit": _DIALOG,
    "/goals/{goal_id}/archive": _DIALOG,
    "/goals/{goal_id}/delete": _DIALOG,
    "/goals/{goal_id}/allocate": _DIALOG,
    "/goals/{goal_id}/release": _DIALOG,
    "/goals/allocations/{allocation_id}/edit": _DIALOG,
    "/settings/feedback/{issue}": _DIALOG,
    "/settings/users/new": _DIALOG,
    "/settings/users/invites/new": _DIALOG,
    "/settings/users/invites/{invite_id}/revoke": _DIALOG,
    "/settings/users/{user_id}/edit": _DIALOG,
    "/settings/users/{user_id}/reset-password": _DIALOG,
    "/settings/users/{user_id}/delete": _DIALOG,
    "/dev/components": _DEV,
    "/dev/shell": _DEV,
    "/dev/shell/dialog": _DEV,
    "/dev/shell/dialog/{variant}": _DEV,
}


def get_paths() -> frozenset[str]:
    """Every `GET` path of the app's routers (the framework's own docs routes excluded)."""
    app = create_app(Settings(_env_file=None))
    return frozenset(
        r.path for r in collect_routes(app) if r.method == "GET" and r.router != "framework"
    )


def unclassified(paths: Iterable[str]) -> list[str]:
    """Routes in none of the tables: a new page or dialog the guide has not been told about."""
    known = {*PAGE_ROUTES, *LITERAL_ROUTES, *OVERLAY_ROUTES, *EXCLUDED}
    return sorted(set(paths) - known)


def literal_targets() -> dict[str, str]:
    """Tour id -> where it comes from, for every value of the tab and view `Literal` types."""
    targets: dict[str, str] = {}
    for view in get_args(ViewKind):
        key = "/ledger" if view == "actual" else f"/ledger?view={view}"
        targets[key] = f"ViewKind {view!r}"
    for tab in get_args(PlanTab):
        if tab == "rules":  # `/plan?tab=rules` redirects: its target is the rules page's tour
            targets[plan_rules_view.RULES_URL] = "PlanTab 'rules' (redirects to /plan/rules)"
        elif tab == "budget":
            targets[copy.PLAN_TOUR_DEFAULT] = f"PlanTab {tab!r}"
        else:
            targets[f"/plan?tab={tab}"] = f"PlanTab {tab!r}"
    for settings_tab in get_args(TabKind):
        targets[f"/settings?tab={settings_tab}"] = f"TabKind {settings_tab!r}"
    return targets


def page_targets() -> dict[str, str]:
    """Every page-tour target: the fixed pages plus the `Literal` values."""
    return {**{t: f"route {r}" for r, t in PAGE_ROUTES.items()}, **literal_targets()}


def without_tour(targets: Mapping[str, str], catalogue: Iterable[str]) -> list[str]:
    """One line per target with no catalogue entry, naming the target and its source."""
    have = set(catalogue)
    return [
        f"{source}: no tour {target!r}"
        for target, source in sorted(targets.items())
        if target not in have
    ]


def test_every_get_route_is_classified() -> None:
    assert unclassified(get_paths()) == [], (
        "a new GET route needs a tour (PAGE_ROUTES / OVERLAY_ROUTES + web/guide_copy.PAGE_TOURS) "
        "or an exclusion with its reason (EXCLUDED), ADR-0192 section 9"
    )


def test_no_table_names_a_route_that_is_gone() -> None:
    known = {*PAGE_ROUTES, *LITERAL_ROUTES, *OVERLAY_ROUTES, *EXCLUDED}
    assert sorted(known - get_paths()) == []


def test_a_route_sits_in_exactly_one_table() -> None:
    tables = (PAGE_ROUTES, dict.fromkeys(LITERAL_ROUTES, ""), OVERLAY_ROUTES, EXCLUDED)
    seen = [path for table in tables for path in table]
    assert sorted({p for p in seen if seen.count(p) > 1}) == []


def test_every_exclusion_has_a_reason() -> None:
    assert sorted(path for path, why in EXCLUDED.items() if not why.strip()) == []


def test_every_page_target_has_a_tour() -> None:
    assert without_tour(page_targets(), copy.PAGE_TOURS) == []


def test_the_literal_targets_are_the_spec_pages() -> None:
    assert sorted(literal_targets()) == sorted(
        [
            "/ledger",
            "/ledger?view=upcoming",
            "/plan/rules",
            "/plan?tab=analytics",
            "/plan?tab=forecast",
            "/plan?tab=goals",
            "/plan?tab=year",
            copy.PLAN_TOUR_DEFAULT,
            "/settings?tab=categories",
            "/settings?tab=fx",
            "/settings?tab=prefs",
        ]
    )


def test_a_page_resolves_to_its_tour_through_the_real_resolver() -> None:
    """`tour_id` is what the menu and the card use: each target's URL resolves to its own tour."""
    for target in page_targets():
        path, _, query = target.partition("?")
        params = dict(pair.split("=", 1) for pair in query.split("&") if pair)
        path = path.replace("{goal_id}", "7")
        assert tour_id(path, params) == target, f"{target!r} does not resolve to its own tour"


def test_the_redirecting_plan_tab_maps_to_the_rules_tour() -> None:
    assert "rules" in get_args(PlanTab)
    assert tour_id(plan_rules_view.RULES_URL, {}) == plan_rules_view.RULES_URL
    assert plan_rules_view.RULES_URL in copy.PAGE_TOURS


def test_no_tour_is_left_without_its_page() -> None:
    assert sorted(set(copy.PAGE_TOURS) - set(page_targets())) == []


def test_every_overlay_has_a_tour_and_a_route_or_the_layout() -> None:
    registry = {t.tour_id for t in guide.GUIDE_OVERLAYS}
    assert registry == {*OVERLAY_ROUTES.values(), *LAYOUT_OVERLAYS}
    assert sorted(registry - set(overlay_copy.OVERLAY_TOURS)) == []
    assert sorted(set(overlay_copy.OVERLAY_TOURS) - registry) == []
    assert sorted(registry - set(overlay_copy.OVERLAY_TOP_LINES)) == []
    pins = {t.tour_id: [p.target for p in t.pins] for t in guide.GUIDE_OVERLAYS}
    for overlay, tour in overlay_copy.OVERLAY_TOURS.items():
        assert [str(p.number) for p in tour.pins] == pins[overlay], (
            f"overlay {overlay!r} pins differ"
        )


def test_the_guard_names_the_target_it_misses() -> None:
    """Fixture: a new `Literal` value and a new route without a tour."""
    targets = {**page_targets(), "/plan?tab=net": "PlanTab 'net'"}
    assert without_tour(targets, copy.PAGE_TOURS) == ["PlanTab 'net': no tour '/plan?tab=net'"]
    assert unclassified([*get_paths(), "/reports"]) == ["/reports"]
