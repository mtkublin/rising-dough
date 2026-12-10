"""Scaleway Transactional Email ``MailSender`` (ADR-0171 sections 2, 3, 7).

One HTTPS call per message to the TEM API (not SMTP). Both parts are sent (``text``
and, when present, ``html``); there is no Reply-To. The message carries a secret
link and the recipient: the key, recipient, subject and bodies are never logged or
repr'd. Only the TEM message id and the HTTP status reach the log. There is no
retry: a retry after an ambiguous failure could double-send an invite.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from http import HTTPStatus
from typing import Final

import httpx
from pydantic import SecretStr

from budget_planner.domain.ports import MailMessage, MailSendError

logger = logging.getLogger(__name__)

TEM_URL: Final = "https://api.scaleway.com/transactional-email/v1alpha1/regions/fr-par/emails"
HTTP_TIMEOUT_SECONDS: Final = 10.0
SENDER_NAME: Final = "Rising Dough"


@dataclass(frozen=True, slots=True)
class ScalewayTemMailSender:
    """``MailSender`` backed by Scaleway TEM (fr-par)."""

    secret_key: SecretStr = field(repr=False)
    project_id: str
    from_email: str
    transport: httpx.BaseTransport | None = field(default=None, repr=False)

    def __repr__(self) -> str:
        return "ScalewayTemMailSender(<redacted>)"

    def _payload(self, message: MailMessage) -> dict[str, object]:
        payload: dict[str, object] = {
            "from": {"email": self.from_email, "name": SENDER_NAME},
            "to": [{"email": message.to}],
            "subject": message.subject,
            "text": message.body,
            "project_id": self.project_id,
        }
        if message.html is not None:
            payload["html"] = message.html
        return payload

    def send(self, message: MailMessage) -> None:
        try:
            with httpx.Client(
                timeout=HTTP_TIMEOUT_SECONDS, follow_redirects=False, transport=self.transport
            ) as client:
                response = client.post(
                    TEM_URL,
                    json=self._payload(message),
                    headers={"X-Auth-Token": self.secret_key.get_secret_value()},
                )
        except httpx.HTTPError as exc:
            # Exception text can embed the request; log the type only.
            logger.warning("mail.tem: transport failure %s", type(exc).__name__)
            raise MailSendError("mail provider unreachable") from None
        if response.status_code >= HTTPStatus.BAD_REQUEST:
            logger.warning("mail.tem: rejected status=%s", response.status_code)
            raise MailSendError(f"mail provider rejected the message ({response.status_code})")
        logger.info(
            "mail.tem: accepted status=%s id=%s", response.status_code, _message_id(response)
        )


def _message_id(response: httpx.Response) -> str:
    try:
        body = response.json()
        return str(body["emails"][0]["id"])
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        logger.info("mail.tem: no message id in response (%s)", type(exc).__name__)
        return "unknown"
