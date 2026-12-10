"""Jinja renderer for the invite mail (ADR-0171 section 7, requirements 6.2).

Templates live next to this module, not under ``web/templates``. The link is a
secret: nothing here logs or reprs it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

from budget_planner.domain.ports import InviteMailContent, RenderedMail

_TEMPLATES_DIR = Path(__file__).parent / "templates"
_MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")


def _expiry_filter(value: date) -> str:
    """Format ``3 DEC 2026`` (locale independent, upper-case month)."""
    return f"{value.day} {_MONTHS[value.month - 1]} {value.year}"


def _build_env() -> Environment:
    env = Environment(
        loader=FileSystemLoader(str(_TEMPLATES_DIR)),
        autoescape=select_autoescape(enabled_extensions=("html.jinja",), default=False),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )
    env.filters["expiry_date"] = _expiry_filter
    return env


_ENV = _build_env()


@dataclass(frozen=True, slots=True)
class JinjaInviteRenderer:
    """``InviteMailRenderer`` backed by the templates in ``templates/``."""

    def render(self, content: InviteMailContent) -> RenderedMail:
        context = {
            "inviter": content.inviter,
            "link": content.link,
            "expires_on": content.expires_on,
            "lifetime_days": content.lifetime_days,
        }
        return RenderedMail(
            subject=f"{content.inviter} invited you to Rising Dough",
            text=_ENV.get_template("invite.txt.jinja").render(context),
            html=_ENV.get_template("invite.html.jinja").render(context),
        )
