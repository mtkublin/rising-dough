"""Scaleway TEM adapter (T-IE04): exact request, error mapping, no leaks."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable

import httpx
import pytest
from fastapi import FastAPI, Request
from pydantic import SecretStr

from budget_planner.adapters.mail.noop import NoopMailSender
from budget_planner.adapters.mail.scaleway_tem import TEM_URL, ScalewayTemMailSender
from budget_planner.config import Settings
from budget_planner.domain.ports import MailMessage, MailSendError
from budget_planner.web.deps import get_mail_sender

KEY = "scw-secret-key-123"
TO = "rcpt@example.com"
SUBJECT = "Ann invited you to Rising Dough"
TEXT = "plain body with https://x/invite/tok-abc"
HTML = "<p>html body tok-abc</p>"

Handler = Callable[[httpx.Request], httpx.Response]


def _sender(handler: Handler) -> ScalewayTemMailSender:
    return ScalewayTemMailSender(
        secret_key=SecretStr(KEY),
        project_id="proj-1",
        from_email="noreply@rising-dough.eu",
        transport=httpx.MockTransport(handler),
    )


def _ok(captured: list[httpx.Request]) -> Handler:
    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json={"emails": [{"id": "tem-id-1"}]})

    return handler


def test_sends_exact_request() -> None:
    seen: list[httpx.Request] = []
    _sender(_ok(seen)).send(MailMessage(to=TO, subject=SUBJECT, body=TEXT, html=HTML))
    (req,) = seen
    assert req.method == "POST"
    assert str(req.url) == (
        "https://api.scaleway.com/transactional-email/v1alpha1/regions/fr-par/emails"
    )
    assert str(req.url) == TEM_URL
    assert req.headers["X-Auth-Token"] == KEY
    assert "reply-to" not in {k.lower() for k in req.headers}
    assert json.loads(req.content) == {
        "from": {"email": "noreply@rising-dough.eu", "name": "Rising Dough"},
        "to": [{"email": TO}],
        "subject": SUBJECT,
        "text": TEXT,
        "html": HTML,
        "project_id": "proj-1",
    }


def test_no_html_key_when_html_is_none() -> None:
    seen: list[httpx.Request] = []
    _sender(_ok(seen)).send(MailMessage(to=TO, subject=SUBJECT, body=TEXT))
    body = json.loads(seen[0].content)
    assert "html" not in body
    assert "reply_to" not in body
    assert body["text"] == TEXT


@pytest.mark.parametrize("status", [400, 401, 403, 429, 500, 503])
def test_error_status_raises(status: int) -> None:
    sender = _sender(lambda _request: httpx.Response(status, json={"message": TEXT}))
    with pytest.raises(MailSendError) as info:
        sender.send(MailMessage(to=TO, subject=SUBJECT, body=TEXT, html=HTML))
    assert str(status) in str(info.value)
    assert TEXT not in str(info.value)


def test_timeout_raises() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(MailSendError):
        _sender(handler).send(MailMessage(to=TO, subject=SUBJECT, body=TEXT))


def test_client_timeout_is_ten_seconds() -> None:
    seen: list[httpx.Request] = []
    _sender(_ok(seen)).send(MailMessage(to=TO, subject=SUBJECT, body=TEXT))
    assert seen[0].extensions["timeout"] == {
        "connect": 10.0,
        "read": 10.0,
        "write": 10.0,
        "pool": 10.0,
    }


@pytest.mark.parametrize("fail", [False, True])
def test_logs_hold_no_secret_or_content(fail: bool, caplog: pytest.LogCaptureFixture) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if fail:
            return httpx.Response(500, json={"message": f"{TO} {SUBJECT} {TEXT}"})
        return httpx.Response(200, json={"emails": [{"id": "tem-id-1"}]})

    caplog.set_level(logging.DEBUG)
    sender = _sender(handler)
    message = MailMessage(to=TO, subject=SUBJECT, body=TEXT, html=HTML)
    if fail:
        with pytest.raises(MailSendError):
            sender.send(message)
    else:
        sender.send(message)
    logged = caplog.text
    for secret in (KEY, TO, SUBJECT, TEXT, HTML, "tok-abc"):
        assert secret not in logged
    assert ("status=500" in logged) if fail else ("id=tem-id-1" in logged)


def test_repr_hides_secret() -> None:
    sender = _sender(lambda _request: httpx.Response(200))
    assert KEY not in repr(sender)
    assert "noreply" not in repr(sender)


def _request_with(settings: Settings) -> Request:
    app = FastAPI()
    app.state.settings = settings
    return Request({"type": "http", "app": app, "headers": []})


def _tem_settings(*, enabled: bool) -> Settings:
    return Settings(
        _env_file=None,
        invite_email_enabled=enabled,
        mail_tem_secret_key=SecretStr(KEY),
        mail_tem_project_id="proj-1",
        mail_from="noreply@rising-dough.eu",
    )


def test_get_mail_sender_picks_tem_when_switch_on_and_keyed() -> None:
    sender = get_mail_sender(_request_with(_tem_settings(enabled=True)))
    assert sender == ScalewayTemMailSender(
        secret_key=SecretStr(KEY), project_id="proj-1", from_email="noreply@rising-dough.eu"
    )


def test_get_mail_sender_is_noop_when_switch_off_even_with_key() -> None:
    assert isinstance(get_mail_sender(_request_with(_tem_settings(enabled=False))), NoopMailSender)


def test_get_mail_sender_is_noop_by_default() -> None:
    assert isinstance(get_mail_sender(_request_with(Settings(_env_file=None))), NoopMailSender)
