"""Ports for effects the pure layers must not perform themselves (ADR-0021 amendment).

Entropy comes in through :class:`TokenSource`; the adapter over the stdlib CSPRNG lives in
``adapters/entropy.py``. Password hashing comes in through :class:`PasswordHasher`; the bcrypt
adapter lives in ``adapters/bcrypt_hasher.py`` (T-Q291). Both are injected at the web edge; tests
inject deterministic fakes. Live FX rates come in through :class:`RateSource` (ADR-0145); the NBP
adapter lives in ``adapters/fx/nbp.py``. Outbound mail comes in through :class:`MailSender`
(T-UR31, ADR-0134 section 1); the only adapter today is the no-op in ``adapters/mail/``.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Final, Protocol

from budget_planner.domain.feedback_issue import SNAPSHOT_FAILED_NOTE, IssueComment
from budget_planner.domain.fx import RateTable

#: bcrypt ignores everything past 72 bytes; hashers reject longer passwords instead of truncating.
MAX_PASSWORD_BYTES: Final = 72


class TokenSource(Protocol):
    """A source of URL-safe random tokens."""

    def new_token(self, nbytes: int) -> str:
        """Return a URL-safe text token built from ``nbytes`` random bytes."""
        ...


class PasswordHasher(Protocol):
    """One-way password hashing with a constant-time check (ADR-0033 §2, ADR-0061)."""

    def hash(self, password: str) -> str:
        """Return the stored hash of ``password``.

        Raises ``ValueError`` for an empty password or one over :data:`MAX_PASSWORD_BYTES`.
        """
        ...

    def verify(self, password: str, hashed: str | None) -> bool:
        """Return ``True`` iff ``password`` matches ``hashed``; never raises on bad input."""
        ...

    def needs_rehash(self, hashed: str | None) -> bool:
        """``True`` iff ``hashed`` was made at a cost other than the configured one (T-Q313)."""
        ...

    def verify_dummy(self, password: str) -> None:
        """Burn one verify's worth of CPU (unknown user / no hash) to equalize timing."""
        ...


class RateSource(Protocol):
    """A provider of the latest published FX rate table (PLN per unit)."""

    def latest_table(self) -> RateTable | None:
        """Return the latest table, or ``None`` when the provider has no data.

        Raises ``FxFetchError`` when the provider is unreachable or its answer is unusable.
        """
        ...


@dataclass(frozen=True, slots=True, kw_only=True)
class MailMessage:
    """One message: text plus an optional HTML part. It may carry a secret link: never repr it.

    No Reply-To (ADR-0171 section 3).
    """

    to: str
    subject: str
    body: str
    html: str | None = None

    def __repr__(self) -> str:
        return "MailMessage(<redacted>)"


@dataclass(frozen=True, slots=True, kw_only=True)
class InviteMailContent:
    """Facts the invite mail shows; ``link`` is a secret, never log or repr it."""

    inviter: str
    link: str
    expires_on: date
    lifetime_days: int

    def __repr__(self) -> str:
        return "InviteMailContent(<redacted>)"


@dataclass(frozen=True, slots=True, kw_only=True)
class RenderedMail:
    """A rendered subject with text and HTML parts; both may carry the secret link."""

    subject: str
    text: str
    html: str

    def __repr__(self) -> str:
        return "RenderedMail(<redacted>)"


class InviteMailRenderer(Protocol):
    """Renders the invite mail (an edge concern, ADR-0171 section 7)."""

    def render(self, content: InviteMailContent) -> RenderedMail:
        """Return the subject, text and HTML for ``content``."""
        ...


class MailSendError(Exception):
    """The mail provider is unreachable or refused the message."""


class MailSender(Protocol):
    """Sends one message (T-UR31). The default adapter does nothing."""

    def send(self, message: MailMessage) -> None:
        """Deliver ``message``.

        Raises :class:`MailSendError` when delivery fails.
        """
        ...


@dataclass(frozen=True, slots=True, kw_only=True)
class FeedbackIssue:
    """One report to file as a tracker issue (T-FB14). T-FB16 aligns it with ``domain.feedback``."""

    title: str
    body: str
    labels: tuple[str, ...] = ()
    marker: str = ""
    issue_type: str = ""  # native GitHub issue type ("Bug" / "Feature"); empty = untyped

    def __repr__(self) -> str:
        return "FeedbackIssue(<redacted>)"


@dataclass(frozen=True, slots=True, kw_only=True)
class IssueRef:
    """Where a filed report landed."""

    number: int
    url: str


@dataclass(frozen=True, slots=True, kw_only=True)
class IssueSummary:
    """A filed report found by its marker."""

    number: int
    url: str
    title: str
    state: str  # "open" | "closed"
    created_at: str = ""  # ISO 8601
    issue_type: str | None = None
    location: str | None = None  # the ``area:<key>`` label, key only
    state_reason: str | None = None  # "completed" | "not_planned" | "reopened" | None
    project_status: str | None = None  # the board column name
    comments: tuple[IssueComment, ...] = ()  # newest 20, for ``user_note``
    body: str = ""  # the issue body: details, field table, marker


@dataclass(frozen=True, slots=True, kw_only=True)
class PostedParts:
    """Snapshot comments posted on an issue: the first one's URL and every comment id."""

    url: str
    comment_ids: tuple[str, ...]


class SinkUnavailableError(Exception):
    """The feedback tracker is unreachable, timed out or refused the call (ADR-0182)."""


class FeedbackSink(Protocol):
    """Files user feedback outside the host (T-FB14). The default adapter sends nothing."""

    def file_report(self, issue: FeedbackIssue) -> IssueRef:
        """Create the issue and return its reference."""
        ...

    def post_snapshot_parts(self, ref: IssueRef, parts: Sequence[str]) -> PostedParts:
        """Post each part as a comment on ``ref``; return the first URL and the comment ids.

        On any failure the parts already posted are deleted and ``SinkUnavailableError`` is raised.
        """
        ...

    def delete_snapshot_parts(self, comment_ids: Sequence[str]) -> None:
        """Delete snapshot comments by id (best effort, never raises)."""
        ...

    def update_issue_body(self, ref: IssueRef, body: str) -> None:
        """Replace the body of the filed issue."""
        ...

    def note_snapshot_failed(self, ref: IssueRef, note: str = SNAPSHOT_FAILED_NOTE) -> None:
        """Append ``note`` to the filed issue's body (the page could not be attached)."""
        ...

    def find_reports(self, marker: str) -> list[IssueSummary]:
        """Return the filed reports carrying ``marker``."""
        ...
