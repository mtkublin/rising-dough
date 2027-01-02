"""Template rendering helpers shared by every router.

Keeping this out of `templating.py` so filters remain pure and testable.
"""

from __future__ import annotations

from collections.abc import Mapping
from http import HTTPStatus
from typing import Any, cast

from fastapi import Request
from fastapi.responses import HTMLResponse

from budget_planner.services.starter import StarterOverview
from budget_planner.web.deps import header_badge
from budget_planner.web.guide_page import page_card, page_menu, page_pill
from budget_planner.web.http_headers import HX_REQUEST
from budget_planner.web.whats_new_view import menu_version, page_banner

HTTP_BAD_REQUEST = HTTPStatus.BAD_REQUEST


def is_hx_request(request: Request) -> bool:
    """True when the request originates from an HTMX swap (HX-Request header)."""
    return request.headers.get(HX_REQUEST, "").lower() == "true"


def render(
    request: Request,
    template_name: str,
    status_code: int = 200,
    **context: Any,
) -> HTMLResponse:
    """Render a Jinja template with keyword context; see :func:`render_context`."""
    return render_context(request, template_name, context, status_code=status_code)


def render_context(
    request: Request,
    template_name: str,
    context: Mapping[str, object],
    *,
    status_code: int = 200,
) -> HTMLResponse:
    """Render a Jinja template, injecting `request` + `url_for` + settings.

    Takes the template keys as one mapping (view-model builders return one).
    """
    env = request.app.state.jinja_env
    settings = request.app.state.settings
    base_ctx: dict[str, object] = {
        "request": request,
        "settings": settings,
        "url_for": request.url_for,
        "csp_nonce": getattr(request.state, "csp_nonce", ""),
        "csrf_token": getattr(request.state, "csrf_token", ""),
    }
    if status_code < HTTP_BAD_REQUEST:  # an error page carries no badge (D-BADGE)
        # lazy: only a template that extends the page shell calls it, once per render
        known: tuple[StarterOverview | None] | None = None
        if "starter_view" in context:
            known = (cast("StarterOverview | None", context["starter_view"]),)
        base_ctx["starter_badge"] = lambda: header_badge(request, known)
        base_ctx["guide_card"] = lambda: page_card(request)  # the shell's guide card, lazily
        base_ctx["guide_pill"] = lambda: page_pill(request)  # the paused run's resume pill (#761)
        base_ctx["whats_new_banner"] = lambda: page_banner(
            request
        )  # the pending-notes banner (#715)
        base_ctx["whats_new_version"] = menu_version(settings.app_version)  # the ⋮ row caption
        base_ctx["guide_menu"] = lambda: page_menu(request)  # the help menu's guide rows (#342)
    base_ctx.update(context)
    html: str = env.get_template(template_name).render(**base_ctx)
    return HTMLResponse(html, status_code=status_code)


def render_str(request: Request, source: str, **context: Any) -> str:
    """Render an inline template source string (test helper mostly)."""
    env = request.app.state.jinja_env
    settings = request.app.state.settings
    base_ctx: dict[str, Any] = {
        "request": request,
        "settings": settings,
        "url_for": request.url_for,
        "csp_nonce": getattr(request.state, "csp_nonce", ""),
        "csrf_token": getattr(request.state, "csrf_token", ""),
    }
    base_ctx.update(context)
    rendered: str = env.from_string(source).render(**base_ctx)
    return rendered
