"""Invite HTML part: email-safety and copy order (ADR-0171 amendment, requirements 6.2)."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import pytest

from budget_planner.adapters.mail.render import JinjaInviteRenderer
from budget_planner.domain.ports import InviteMailContent

LINK = "https://budget.rising-dough.eu/invite/k3Td9xQ2mV7rLw8p"
TOKENS = Path(__file__).parents[4] / "src/budget_planner/web/static/rd/css/tokens.css"
HEADING_STACK = "system-ui,-apple-system,'Segoe UI',Roboto,Arial,sans-serif"
BODY_STACK = "ui-monospace,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"


def _html(inviter: str = "owner@example.test") -> str:
    content = InviteMailContent(
        inviter=inviter, link=LINK, expires_on=date(2026, 12, 3), lifetime_days=7
    )
    return JinjaInviteRenderer().render(content).html


def test_copy_in_order() -> None:
    html = _html()
    strings = [
        ">Rising Dough</td>",
        "You're invited to Rising Dough</td>",
        "owner@example.test invited you to join Rising Dough, a private budgeting app. "
        "Accept the invite to choose your name and a password.",
        "[ accept invite ]",
        "or paste this link into your browser",
        LINK + "</td>",
        "This link expires on 3 DEC 2026, 7 days after it was sent.",
        "Not meant for you? You can ignore this email.",
    ]
    pos = html.index("<body")
    for s in strings:
        found = html.index(s, pos)
        pos = found + len(s)


def test_link_exactly_twice_and_no_other_url() -> None:
    html = _html()
    assert html.count(LINK) == 2  # CTA href + visible fallback text
    assert re.findall(r"https?://[^\s\"'<>]+", html) == [LINK, LINK]
    assert f'<a class="dm-cta-a dm-cta-f" href="{LINK}"' in html


def test_meta_lang_title() -> None:
    html = _html()
    assert '<meta name="color-scheme" content="light dark">' in html
    assert '<meta name="supported-color-schemes" content="light dark">' in html
    assert '<html lang="en">' in html
    assert re.search(r"<title>[^<]+</title>", html)
    assert "@media (prefers-color-scheme: dark)" in html


def test_only_presentation_tables() -> None:
    tables = re.findall(r"<table\b[^>]*>", _html())
    assert len(tables) == 2
    assert all('role="presentation"' in t for t in tables)


@pytest.mark.parametrize(
    "banned", ["<img", "<link", "<script", "@import", "url(", "@font-face", "Unbounded", "Geist"]
)
def test_banned_tokens(banned: str) -> None:
    assert banned not in _html()


def test_font_families_are_the_two_stacks() -> None:
    families = re.findall(r"font-family:([^;\"]+);", _html())
    assert set(families) == {HEADING_STACK, BODY_STACK}


def test_card_width_rules_and_wordmark() -> None:
    html = _html()
    card = re.search(r'<table role="presentation" class="dm-card"[^>]*>', html)
    assert card
    tag = card.group(0)
    assert 'width="100%"' in tag
    assert "max-width:600px" in tag
    assert not re.search(r"(?<!max-)width:\s*600px", html)
    assert re.search(r"<td[^>]*>Rising Dough</td>", html)


def test_inviter_is_escaped() -> None:
    html = _html("<b>Eve</b>")
    assert "&lt;b&gt;Eve&lt;/b&gt; invited you to join" in html
    assert "<b>Eve</b>" not in html


def test_colour_literals_are_token_values() -> None:
    pattern = r"#[0-9a-fA-F]{3,8}\b"
    token_values = {m.lower() for m in re.findall(pattern, TOKENS.read_text())}
    used = {m.lower() for m in re.findall(pattern, _html())}
    assert used
    assert used <= token_values
