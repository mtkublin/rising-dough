"""Invite email safety: goldens, text/html parity, link and email-safe HTML rules (T-IE17).

Golden files live in ``golden/``. After an intended template change regenerate them with
``UPDATE_GOLDEN=1 uv run pytest tests/unit/adapters/mail/test_invite_email_safety.py -p no:xdist``
and review the diff.
"""

from __future__ import annotations

import html as htmllib
import os
import re
from datetime import date
from pathlib import Path

import pytest

from budget_planner.adapters.mail.render import JinjaInviteRenderer
from budget_planner.domain.ports import InviteMailContent, RenderedMail
from budget_planner.services.invites import invite_link

GOLDEN = Path(__file__).parent / "golden"
BASE_URL = "https://budget.rising-dough.eu"
LINK = f"{BASE_URL}/invite/k3Td9xQ2mV7rLw8p"
URL_RE = re.compile(r"https?://[^\s\"'<>]+")
DENY = ("img", "link", "script", "iframe", "form", "video")


def _render(base_url: str = BASE_URL) -> RenderedMail:
    content = InviteMailContent(
        inviter="owner@example.test",
        link=invite_link(base_url, LINK.rsplit("/", 1)[1]),
        expires_on=date(2026, 12, 3),
        lifetime_days=7,
    )
    return JinjaInviteRenderer().render(content)


def _visible_text(html: str) -> str:
    body = html[html.index("<body") :]
    body = re.sub(r"<(style|script)\b.*?</\1>", "", body, flags=re.S | re.I)
    body = re.sub(r"<[^>]+>", " ", body)
    return re.sub(r"\s+", " ", htmllib.unescape(body)).strip()


@pytest.mark.parametrize(("name", "part"), [("invite.txt", "text"), ("invite.html", "html")])
def test_golden(name: str, part: str) -> None:
    rendered = getattr(_render(), part)
    path = GOLDEN / name
    if os.environ.get("UPDATE_GOLDEN") == "1":
        path.write_text(rendered, encoding="utf-8", newline="")
    assert rendered == path.read_text(encoding="utf-8")


def test_html_visible_text_contains_every_text_line_in_order() -> None:
    mail = _render()
    visible = _visible_text(mail.html)
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in mail.text.splitlines()]
    pos = 0
    for line in (ln for ln in lines if ln):
        found = visible.find(line, pos)
        assert found >= 0, f"text line missing or out of order in html: {line!r}"
        pos = found + len(line)


def test_link_sets_are_exactly_the_invite_url() -> None:
    mail = _render()
    assert set(URL_RE.findall(mail.text)) == {LINK}
    assert set(URL_RE.findall(mail.html)) == {LINK}


def test_trailing_slash_base_url_has_no_double_slash() -> None:
    mail = _render(BASE_URL + "/")
    for part in (mail.text, mail.html):
        assert set(URL_RE.findall(part)) == {LINK}
        assert "//invite" not in part


def test_html_size_under_gmail_clip() -> None:
    assert len(_render().html.encode("utf-8")) < 102 * 1024


@pytest.mark.parametrize("tag", DENY)
def test_no_denied_element(tag: str) -> None:
    assert re.search(rf"<{tag}[\s>/]", _render().html, re.I) is None


def test_no_position_or_float_styles() -> None:
    html = _render().html
    assert re.search(r"(?<![\w-])position\s*:", html) is None
    assert re.search(r"(?<![\w-])float\s*:", html) is None


def test_every_table_is_presentation() -> None:
    tables = re.findall(r"<table\b[^>]*>", _render().html)
    assert tables
    assert all('role="presentation"' in t for t in tables)
