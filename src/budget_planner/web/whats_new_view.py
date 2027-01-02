"""What's new view model: the tour catalogue, version labels and the banner context (ADR-0191 §3).

The catalogue is built here (services cannot import ``web``) from the page tours of
``web.guide_copy`` and the overlay tours of ``domain.guide``. The parsed notes file is read once
per app (``app.state.release_notes``) and kept there.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from urllib.parse import urlsplit

from fastapi import Request

from budget_planner import clock
from budget_planner.adapters import release_notes as release_notes_adapter
from budget_planner.domain.guide import GUIDE_OVERLAYS
from budget_planner.domain.release_notes import ReleaseNotes, TourOffer, parse_app_version
from budget_planner.logging import get_logger
from budget_planner.services import whats_new as whats_new_service
from budget_planner.services.connections import get_connection
from budget_planner.services.whats_new import PendingResult, ReleaseView
from budget_planner.web import guide_copy, guide_page
from budget_planner.web.auth_cookies import DEFAULT_LANDING, safe_next
from budget_planner.web.http_headers import HX_REQUEST
from budget_planner.web.middleware.auth import CurrentUser

SCROLL_AFTER = 3  # releases shown before the list scrolls inside the dialog (handoff dialog--long)
TOUR_QUERY = f"{guide_page.TOUR_PARAM}=1"
_BANNER_CHANGES = "{n} changes since you last looked"
_BANNER_ONE = "1 change since you last looked"


def catalogue() -> tuple[TourOffer, ...]:
    """Every tour a note may name: page tours open at their id (no page when it holds ``{``),
    overlay tours have no fixed page."""
    pages = tuple(
        TourOffer(
            tour_id=tour_id,
            url=None if "{" in tour_id else tour_id,
            admin_only=copy.admin_only,
            needs_starter=False,
        )
        for tour_id, copy in guide_copy.PAGE_TOURS.items()
    )
    overlays = tuple(
        TourOffer(
            tour_id=t.tour_id, url=None, admin_only=t.admin_only, needs_starter=t.needs_starter
        )
        for t in GUIDE_OVERLAYS
    )
    return pages + overlays


def release_notes(request: Request) -> tuple[ReleaseNotes, ...]:
    """The parsed notes file, read on first use and kept on the app."""
    state = request.app.state
    loaded: tuple[ReleaseNotes, ...] | None = getattr(state, "release_notes", None)
    if loaded is None:
        loaded = release_notes_adapter.load(request.app.state.settings.release_notes_path)
        state.release_notes = loaded
    return loaded


def is_release_version(app_version: str) -> bool:
    """Whether the running version is a SemVer release (``dev`` and ``sha-...`` are not)."""
    return parse_app_version(app_version) is not None


def tour_url(url: str) -> str:
    """The tour's page URL plus the one-shot ``tour=1`` query."""
    return f"{url}{'&' if '?' in url else '?'}{TOUR_QUERY}"


@dataclass(frozen=True, slots=True)
class BannerView:
    """The banner for ``layouts/base.html``: counts and the short and long copy."""

    entry_count: int
    tour_entry_count: int
    short: str
    long: str


def banner(result: PendingResult) -> BannerView | None:
    """``None`` when nothing is pending."""
    if result.entry_count == 0:
        return None
    n, m = result.entry_count, result.tour_entry_count
    head = _BANNER_ONE if n == 1 else _BANNER_CHANGES.format(n=n)
    long = f"{head}, {m} with a tour." if m else f"{head}."
    return BannerView(entry_count=n, tour_entry_count=m, short=f"{head}.", long=long)


@dataclass(frozen=True, slots=True)
class DialogPage:
    """The dialog and the no-JS page: releases newest first (pending ones flagged new)."""

    version: str
    releases: tuple[ReleaseView, ...]
    scroll: bool


def dialog_page(app_version: str, result: PendingResult) -> DialogPage:
    parsed = parse_app_version(app_version)
    label = ".".join(str(p) for p in parsed) if parsed else app_version
    return DialogPage(
        version=label, releases=result.releases, scroll=len(result.releases) > SCROLL_AFTER
    )


def back_path(request: Request) -> str:
    """The same-origin ``Referer`` path (and query), else Today."""
    parts = urlsplit(request.headers.get("referer", ""))
    if not parts.path or parts.netloc != request.url.netloc:
        return DEFAULT_LANDING
    return safe_next(f"{parts.path}?{parts.query}" if parts.query else parts.path)


def menu_version(app_version: str) -> str:
    """The running version for the menu row's caption; ``""`` for a build that is not a release."""
    parsed = parse_app_version(app_version)
    return ".".join(str(p) for p in parsed) if parsed else ""


def page_banner(request: Request) -> BannerView | None:
    """The banner of a full-page render: one read of the pending notes, ``None`` for an HTMX
    swap, no signed-in user, a build that is not a release or nothing pending."""
    user = getattr(request.state, "user", None)
    settings = request.app.state.settings
    if (
        not isinstance(user, CurrentUser)
        or request.headers.get(HX_REQUEST, "").lower() == "true"
        or not is_release_version(settings.app_version)
    ):
        return None
    conn = get_connection(settings)
    try:
        result = whats_new_service.pending_for(
            conn,
            user.id,
            release_notes(request),
            settings.app_version,
            catalogue(),
            is_admin=user.is_admin,
            now=clock.utc_now(),
        )
    except (ValueError, OSError, sqlite3.Error) as exc:
        # a bad notes file or a failed read must never break the page: no banner, a warning
        get_logger("budget_planner.whats_new").warning("whats_new_banner_skipped", error=str(exc))
        return None
    finally:
        conn.close()
    return banner(result)
