"""HTMX helpers: request detection + response trigger packing."""

from __future__ import annotations

import json
from collections.abc import Mapping
from enum import StrEnum
from http import HTTPStatus
from typing import Final, Literal
from urllib.parse import urlparse

from fastapi import Request
from fastapi.responses import Response

from budget_planner.web.http_headers import (
    HTML_MEDIA_TYPE,
    HX_CURRENT_URL,
    HX_REDIRECT,
    HX_RESWAP,
    JSON_MEDIA_TYPE,
)

HX_TRIGGER: Final = "HX-Trigger"
"""Response: the events to fire. Request: the id of the element that fired the request."""


class Event(StrEnum):
    """Every server-emitted HX-Trigger event; the value is the wire name (ADR-0143)."""

    BALANCE_STALE = "balance-stale"
    BUDGET_STALE = "budget-stale"
    DIALOG_CLOSE = "dialog-close"
    FORECAST_STALE = "forecast-stale"
    GUIDE_CHANGED = "guide-changed"
    LEDGER_STALE = "ledger-stale"
    TODAY_STALE = "today-stale"
    SETTINGS_CATEGORIES_STALE = "settings-categories-stale"
    STARTER_CHANGED = "starter-changed"
    TOAST = "toast"


ToastVariant = Literal["info", "success", "warning", "error"]


def toast_payload(
    variant: ToastVariant,
    message: str,
    *,
    undo_url: str | None = None,
    undo_payload: Mapping[str, object] | None = None,
    action_url: str | None = None,
    action_label: str = "view \N{RIGHTWARDS ARROW}",
    action_target: str | None = None,
    icon_html: str | None = None,
) -> dict[str, object]:
    """Build the one toast payload shape the client (``app-init.js``) reads."""
    payload: dict[str, object] = {"variant": variant, "message": message}
    if undo_url is not None:
        payload["undo_url"] = undo_url
    if undo_payload is not None:
        payload["undo_payload"] = dict(undo_payload)
    if action_url is not None:
        payload["action_url"] = action_url
        payload["action_label"] = action_label
        if action_target is not None:  # the action link loads into this selector (a dialog host)
            payload["action_target"] = action_target
    if icon_html is not None:  # server-rendered art for the toast's .rd-toast__icon cell
        payload["icon_html"] = icon_html
    return payload


def trigger(response: Response, *events: Event, toast: Mapping[str, object] | None = None) -> None:
    """Set the HX-Trigger header: stale events plus an optional toast.

    Always the JSON object form so stacked events survive the HTMX parser.
    """
    payload: dict[str, object] = dict.fromkeys((str(e) for e in events), True)
    if toast is not None:
        payload[str(Event.TOAST)] = dict(toast)
    if not payload:
        return
    response.headers[HX_TRIGGER] = json.dumps(payload)


def _merge_events(response: Response, events: tuple[Event, ...]) -> None:
    """Add ``events`` to the response's HX-Trigger object, keeping what it already carries."""
    raw = response.headers.get(HX_TRIGGER)
    payload: dict[str, object] = json.loads(raw) if raw else {}
    payload.update(dict.fromkeys((str(e) for e in events), True))
    response.headers[HX_TRIGGER] = json.dumps(payload)


def add_events(response: Response, *events: Event) -> Response:
    """Merge ``events`` into the response's HX-Trigger (existing events and toast kept).

    For a mutation whose response a shared helper built: a failed write (status >= 400) is left
    untouched. Returns the response for ``return add_events(...)``.
    """
    if response.status_code < HTTPStatus.BAD_REQUEST:
        _merge_events(response, events)
    return response


_OFF_LEDGER_STALE: Final = (Event.TODAY_STALE, Event.BUDGET_STALE)
"""Listened for by Today (today-stale) and the Plan budget and year tabs (budget-stale)."""


def refresh_unless_on(request: Request, response: Response, path_prefix: str) -> None:
    """On ``path_prefix`` skip the swap; elsewhere fire the page-stale events (refetch).

    The page a form was submitted from is read from ``HX-Current-URL``. A full
    ``HX-Refresh`` reload would drop the out-of-band success flash, so no page
    reloads: the caller's events (plus ``today-stale`` and ``budget-stale`` off the prefix: the
    Today and Plan budget/year regions listen) refresh the page's own regions (ADR-0143).
    """
    current = urlparse(request.headers.get(HX_CURRENT_URL, "")).path
    if current.startswith(path_prefix):
        response.headers[HX_RESWAP] = "none"
        return
    _merge_events(response, _OFF_LEDGER_STALE)


def redirect_headers_from(request: Request, path_prefix: str, url: str) -> dict[str, str]:
    """``HX-Redirect`` to ``url`` when the request came from a page under ``path_prefix``.

    For a write whose own page is gone. The page is read from ``HX-Current-URL``; else ``{}``.
    """
    current = urlparse(request.headers.get(HX_CURRENT_URL, "")).path
    on_page = current == path_prefix or current.startswith(path_prefix + "/")
    return {HX_REDIRECT: url} if on_page else {}


def wants_json(request: Request) -> bool:
    """True when the client asked for JSON and not HTML (single owner, T-Q262)."""
    accept = request.headers.get("accept", "").lower()
    return JSON_MEDIA_TYPE in accept and HTML_MEDIA_TYPE not in accept
