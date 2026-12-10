"""Mail port DTOs: HTML part, redacted repr, frozen (T-IE13, ADR-0171)."""

from __future__ import annotations

import dataclasses
from datetime import date

import pytest

from budget_planner.adapters.mail.noop import NoopMailSender
from budget_planner.domain.ports import (
    InviteMailContent,
    InviteMailRenderer,
    MailMessage,
    RenderedMail,
)

LINK = "https://app.example/invite/SECRET-TOKEN"


def test_mail_message_html_defaults_to_none() -> None:
    msg = MailMessage(to="a@example.com", subject="s", body="b")
    assert msg.html is None
    assert not hasattr(msg, "reply_to")


def test_mail_message_repr_hides_everything() -> None:
    msg = MailMessage(to="a@example.com", subject="s", body=LINK, html=f"<a>{LINK}</a>")
    for text in (repr(msg), str(msg)):
        assert text == "MailMessage(<redacted>)"
        assert "SECRET-TOKEN" not in text
        assert "a@example.com" not in text
        assert "<a>" not in text


def test_rendered_mail_and_content_are_frozen_and_redacted() -> None:
    content = InviteMailContent(
        inviter="Ann", link=LINK, expires_on=date(2026, 12, 20), lifetime_days=7
    )
    rendered = RenderedMail(subject="s", text=LINK, html=f"<p>{LINK}</p>")
    assert repr(content) == "InviteMailContent(<redacted>)"
    assert str(rendered) == "RenderedMail(<redacted>)"
    assert content.expires_on == date(2026, 12, 20)
    assert content.lifetime_days == 7
    with pytest.raises(dataclasses.FrozenInstanceError):
        rendered.html = "x"  # type: ignore[misc]  # proves the DTO is frozen
    with pytest.raises(dataclasses.FrozenInstanceError):
        content.link = "x"  # type: ignore[misc]  # proves the DTO is frozen


def test_renderer_protocol_is_satisfiable() -> None:
    class Fake:
        def render(self, content: InviteMailContent) -> RenderedMail:
            return RenderedMail(subject=content.inviter, text=content.link, html="<p/>")

    renderer: InviteMailRenderer = Fake()
    out = renderer.render(
        InviteMailContent(inviter="Ann", link=LINK, expires_on=date(2026, 12, 20), lifetime_days=7)
    )
    assert (out.subject, out.text, out.html) == ("Ann", LINK, "<p/>")


def test_noop_sender_accepts_html_message() -> None:
    NoopMailSender().send(MailMessage(to="a@example.com", subject="s", body="b", html="<p>b</p>"))
