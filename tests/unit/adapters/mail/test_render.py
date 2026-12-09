"""Invite mail renderer: exact strings (requirements 6.2, ADR-0171)."""

from __future__ import annotations

from datetime import date

import pytest
from jinja2 import UndefinedError

from budget_planner.adapters.mail import render
from budget_planner.adapters.mail.render import JinjaInviteRenderer
from budget_planner.domain.ports import InviteMailContent

LINK = "https://budget.rising-dough.eu/invite/k3Td9xQ2mV7rLw8p"


def _content(inviter: str = "Ann") -> InviteMailContent:
    return InviteMailContent(
        inviter=inviter, link=LINK, expires_on=date(2026, 12, 3), lifetime_days=7
    )


def test_text_part_exact() -> None:
    mail = JinjaInviteRenderer().render(_content())
    assert mail.subject == "Ann invited you to Rising Dough"
    assert mail.text == (
        "You're invited to Rising Dough\n\n"
        "Ann invited you to join Rising Dough, a private budgeting app. "
        "Accept the invite to choose your name and a password.\n\n"
        "[ accept invite ]\n\n"
        "or paste this link into your browser\n"
        f"{LINK}\n\n"
        "This link expires on 3 DEC 2026, 7 days after it was sent.\n\n"
        "Not meant for you? You can ignore this email.\n"
    )
    assert mail.text.count("https://") == 1
    assert LINK in mail.text.splitlines()


def test_email_fallback_inviter() -> None:
    mail = JinjaInviteRenderer().render(_content("owner@example.test"))
    assert mail.subject == "owner@example.test invited you to Rising Dough"
    assert "\nowner@example.test invited you to join Rising Dough" in mail.text


def test_html_autoescapes_text_does_not() -> None:
    mail = JinjaInviteRenderer().render(_content("A<b>&Co"))
    assert "A&lt;b&gt;&amp;Co invited you to join" in mail.html
    assert "A<b>&Co invited you to join" in mail.text


def test_missing_field_raises() -> None:
    template = render._ENV.get_template("invite.txt.jinja")
    with pytest.raises(UndefinedError):
        template.render(inviter="Ann")
