"""Invites: create, resend, revoke, accept, link state (T-UR30, ADR-0134 section 1 and 10).

An admin invites a person by email and role. The plain token is returned to the
caller once (``IssuedInvite.token``; the mail port of T-UR31 and the copy-link
UI use it) and only ``sha256(token)`` is stored. The token and its hash are
never logged. Clock, entropy, hashing and mail come in as arguments (ADR-0021).

Mail (T-UR31): ``create_invite`` and ``resend_invite`` send the invite email through
the injected :class:`~budget_planner.domain.ports.MailSender` only when the caller
passes ``email_enabled=True`` (``Settings.invite_email_enabled``, default off). The
send runs AFTER the transaction commits: a mail failure (``MailSendError``) is
logged without the token and reported as ``IssuedInvite.mail_sent = False``; the
invite stays valid, so the admin can resend or copy the link. No half-state.
The link is ``<base_url>/invite/<token>``; the caller passes ``base_url`` (the
public origin, e.g. ``Settings.webauthn_origin``); empty gives the path only. The
route is T-UR20's; ``INVITE_LINK_PATH`` is the one place that names it.

Lifecycle: ``pending`` -> ``used`` (accepted) | revoked (final, reads as
``invalid``) | ``expired`` (resend revives it with a new token and expiry).
"""

from __future__ import annotations

import hmac
import logging
import sqlite3
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Final, Literal
from zoneinfo import ZoneInfo

from budget_planner import clock
from budget_planner.domain.ports import (
    InviteMailContent,
    InviteMailRenderer,
    MailMessage,
    MailSender,
    MailSendError,
    PasswordHasher,
    TokenSource,
)
from budget_planner.domain.request_ctx import RequestCtx
from budget_planner.repositories import (
    auth_users as auth_users_repo,
    invites as invites_repo,
    sessions as sessions_repo,
    users as users_repo,
)
from budget_planner.repositories._shared import transaction
from budget_planner.repositories.auth_users import AuthUser
from budget_planner.repositories.invites import Invite
from budget_planner.services import (
    rate_limit,
    users as users_service,
    whats_new as whats_new_service,
)
from budget_planner.services.password_change import MIN_PASSWORD_LENGTH, MSG_TOO_SHORT
from budget_planner.services.setup import MSG_CONFIRM_MISMATCH

#: An invite link works for 7 days from create or resend (ADR-0134 section 1).
INVITE_LIFETIME: Final = timedelta(days=7)
INVITE_TOKEN_BYTES: Final = 32
INVITE_LINK_PATH: Final = "/invite/"

logger = logging.getLogger(__name__)

EXISTING_ACCOUNT_MESSAGE: Final = "This person already has an account"
PENDING_INVITE_MESSAGE: Final = "This email already has a pending invite."
INVITE_NOT_FOUND_MESSAGE: Final = "Invite not found."
INVITE_FINAL_MESSAGE: Final = "This invite was already used or revoked. Create a new one."
INVITE_LINK_UNUSABLE_MESSAGE: Final = "This invite link can't be used."

InviteLinkState = Literal["pending", "expired", "used", "invalid"]
PENDING: Final = "pending"
EXPIRED: Final = "expired"
USED: Final = "used"
INVALID: Final = "invalid"

_EMPTY_REQUEST_CTX: Final = RequestCtx.empty()


class InviteError(Exception):
    """Base for invite refusals (plain exception, re-raisable through dependencies)."""


class InviteNotFoundError(InviteError):
    """No live invite with this id (404)."""


class InviteConflictError(InviteError):
    """The invite is in a state that refuses the action (409)."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


@dataclass(frozen=True, slots=True, kw_only=True)
class IssuedInvite:
    """An invite plus its plain token; the token is only available here."""

    invite: Invite
    token: str
    mail_sent: bool = False
    mail_limited: bool = False

    def __repr__(self) -> str:
        return f"IssuedInvite(invite_id={self.invite.id})"


def _hash(token: str) -> str:
    return sessions_repo.hash_token(token)


def invite_link(base_url: str, token: str) -> str:
    """``<base_url>/invite/<token>``; the path alone when ``base_url`` is empty."""
    return f"{base_url.rstrip('/')}{INVITE_LINK_PATH}{token}"


def _require_mail(
    mail: MailSender | None, renderer: InviteMailRenderer | None, email_enabled: bool
) -> None:
    if email_enabled and (mail is None or renderer is None):
        raise ValueError("invite email is enabled but no mail sender or renderer was injected")


def _inviter_label(conn: sqlite3.Connection, actor_user_id: int) -> str:
    """The acting admin's name, else their email (ADR-0171 amendment)."""
    actor = auth_users_repo.get_live_by_id(conn, actor_user_id)
    if actor is None:
        return ""
    return actor.name.strip() or actor.email or ""


def _deliver(
    conn: sqlite3.Connection,
    issued: IssuedInvite,
    *,
    actor_user_id: int,
    mail: MailSender | None,
    renderer: InviteMailRenderer | None,
    email_enabled: bool,
    base_url: str,
    display_timezone: str,
    now: datetime,
) -> IssuedInvite:
    """Render and send the invite mail after commit; never raises, never logs the token.

    Over the per-admin limit (ADR-0171 section 8) the mail is skipped and
    ``mail_limited`` is set; the invite itself is already written and valid.
    """
    if not email_enabled or mail is None or renderer is None:
        return issued
    decision = rate_limit.consume(
        conn,
        rate_limit.SCOPE_INVITE_EMAIL,
        rate_limit.user_identity(actor_user_id),
        rate_limit.invite_email_rules(),
        now=now,
    )
    if not decision.allowed:
        logger.warning("invite mail skipped (admin limit) for invite %s", issued.invite.id)
        return replace(issued, mail_limited=True)
    content = InviteMailContent(
        inviter=_inviter_label(conn, actor_user_id),
        link=invite_link(base_url, issued.token),
        expires_on=issued.invite.expires_at.astimezone(ZoneInfo(display_timezone)).date(),
        lifetime_days=INVITE_LIFETIME.days,
    )
    rendered = renderer.render(content)
    message = MailMessage(
        to=issued.invite.email, subject=rendered.subject, body=rendered.text, html=rendered.html
    )
    try:
        mail.send(message)
    except MailSendError:
        logger.warning("invite mail failed for invite %s", issued.invite.id)
        return issued
    return replace(issued, mail_sent=True)


def invite_state(invite: Invite, *, now: datetime) -> InviteLinkState:
    """State of a known invite at ``now``; a revoked invite reads as ``invalid``."""
    if invite.used_at is not None:
        return USED
    if invite.revoked_at is not None:
        return INVALID
    if invite.expires_at <= now:
        return EXPIRED
    return PENDING


def list_invites(conn: sqlite3.Connection) -> list[Invite]:
    """Every live invite, newest first (admin roster)."""
    return invites_repo.list_live(conn)


def _live_invite_or_404(conn: sqlite3.Connection, invite_id: int) -> Invite:
    invite = invites_repo.get_live(conn, invite_id)
    if invite is None:
        raise InviteNotFoundError(INVITE_NOT_FOUND_MESSAGE)
    return invite


def create_invite(
    conn: sqlite3.Connection,
    actor_user_id: int,
    *,
    email: str,
    is_admin: bool,
    tokens: TokenSource,
    now: datetime,
    request_ctx: RequestCtx = _EMPTY_REQUEST_CTX,
    mail: MailSender | None = None,
    renderer: InviteMailRenderer | None = None,
    email_enabled: bool = False,
    base_url: str = "",
    display_timezone: str = clock.DEFAULT_DISPLAY_TIMEZONE,
) -> IssuedInvite:
    """Invite ``email`` with a role. Refuses a live user's or a pending invite's email.

    Raises :class:`~budget_planner.services.users.UserInputError` (keyed ``email``).
    """
    _require_mail(mail, renderer, email_enabled)
    draft = users_service.build_draft(email=email, name="", is_admin=is_admin)
    token = tokens.new_token(INVITE_TOKEN_BYTES)
    with transaction(conn):
        if users_repo.get_by_email_live(conn, draft.email) is not None:
            raise users_service.UserInputError({"email": EXISTING_ACCOUNT_MESSAGE})
        if invites_repo.find_pending_for_email(conn, draft.email, now=now) is not None:
            raise users_service.UserInputError({"email": PENDING_INVITE_MESSAGE})
        invite = invites_repo.insert(
            conn,
            email=draft.email,
            is_admin=is_admin,
            invited_by=actor_user_id,
            token_hash=_hash(token),
            created_at=now,
            expires_at=now + INVITE_LIFETIME,
            request_ctx=request_ctx,
        )
    return _deliver(
        conn,
        IssuedInvite(invite=invite, token=token),
        actor_user_id=actor_user_id,
        mail=mail,
        renderer=renderer,
        email_enabled=email_enabled,
        base_url=base_url,
        display_timezone=display_timezone,
        now=now,
    )


def resend_invite(
    conn: sqlite3.Connection,
    actor_user_id: int,
    invite_id: int,
    *,
    tokens: TokenSource,
    now: datetime,
    request_ctx: RequestCtx = _EMPTY_REQUEST_CTX,
    mail: MailSender | None = None,
    renderer: InviteMailRenderer | None = None,
    email_enabled: bool = False,
    base_url: str = "",
    display_timezone: str = clock.DEFAULT_DISPLAY_TIMEZONE,
) -> IssuedInvite:
    """New token and a fresh 7 days; the old token stops working. Refused if used or revoked."""
    _require_mail(mail, renderer, email_enabled)
    token = tokens.new_token(INVITE_TOKEN_BYTES)
    with transaction(conn):
        current = _live_invite_or_404(conn, invite_id)
        if current.used_at is not None or current.revoked_at is not None:
            raise InviteConflictError(INVITE_FINAL_MESSAGE)
        invite = invites_repo.rotate_token(
            conn,
            invite_id,
            token_hash=_hash(token),
            expires_at=now + INVITE_LIFETIME,
            now=now,
            actor_user_id=actor_user_id,
            request_ctx=request_ctx,
        )
    return _deliver(
        conn,
        IssuedInvite(invite=invite, token=token),
        actor_user_id=actor_user_id,
        mail=mail,
        renderer=renderer,
        email_enabled=email_enabled,
        base_url=base_url,
        display_timezone=display_timezone,
        now=now,
    )


def revoke_invite(
    conn: sqlite3.Connection,
    actor_user_id: int,
    invite_id: int,
    *,
    now: datetime,
    request_ctx: RequestCtx = _EMPTY_REQUEST_CTX,
) -> Invite:
    """Revoke (final). Refused if already used or revoked."""
    with transaction(conn):
        current = _live_invite_or_404(conn, invite_id)
        if current.used_at is not None or current.revoked_at is not None:
            raise InviteConflictError(INVITE_FINAL_MESSAGE)
        return invites_repo.mark_revoked(
            conn, invite_id, now=now, actor_user_id=actor_user_id, request_ctx=request_ctx
        )


def _invite_for_token(conn: sqlite3.Connection, token: str) -> Invite | None:
    """Resolve a plain token; re-checks the stored hash in constant time."""
    if not token:
        return None
    digest = _hash(token)
    invite = invites_repo.find_by_token_hash(conn, digest)
    if invite is None or not hmac.compare_digest(invite.token_hash, digest):
        return None
    return invite


def link_state(conn: sqlite3.Connection, token: str, *, now: datetime) -> InviteLinkState:
    """``pending``, ``expired``, ``used`` or ``invalid`` (unknown or revoked) for a link token."""
    invite = _invite_for_token(conn, token)
    return INVALID if invite is None else invite_state(invite, now=now)


def link_invite(
    conn: sqlite3.Connection, token: str, *, now: datetime
) -> tuple[InviteLinkState, Invite | None]:
    """State and invite of a link token (``None`` for an unknown token), for the landing page."""
    invite = _invite_for_token(conn, token)
    if invite is None:
        return INVALID, None
    return invite_state(invite, now=now), invite


def _check_new_password(password: str, password_confirm: str) -> None:
    errors: dict[str, str] = {}
    if len(password) < MIN_PASSWORD_LENGTH:
        errors["password"] = MSG_TOO_SHORT
    elif password != password_confirm:
        errors["password_confirm"] = MSG_CONFIRM_MISMATCH
    if errors:
        raise users_service.UserInputError(errors)


def accept_invite(
    conn: sqlite3.Connection,
    token: str,
    *,
    name: str,
    password: str,
    hasher: PasswordHasher,
    now: datetime,
    password_confirm: str | None = None,
    app_version: str = whats_new_service.DEV_VERSION,
    request_ctx: RequestCtx = _EMPTY_REQUEST_CTX,
) -> AuthUser:
    """Create the user (invite's email and role), mark the invite used; one transaction.

    Raises :class:`InviteConflictError` unless the link is ``pending``; user input
    errors propagate as :class:`~budget_planner.services.users.UserInputError`
    and roll everything back. With ``password_confirm`` (the landing page) the
    password needs 12 characters and must match it, keyed ``password`` /
    ``password_confirm``.
    """
    with transaction(conn):
        invite = _invite_for_token(conn, token)
        if invite is None or invite_state(invite, now=now) != PENDING:
            raise InviteConflictError(INVITE_LINK_UNUSABLE_MESSAGE)
        if password_confirm is not None:
            _check_new_password(password, password_confirm)
        draft = users_service.build_draft(email=invite.email, name=name, is_admin=invite.is_admin)
        user = users_service.create_invited_user(
            conn,
            draft,
            password=password,
            hasher=hasher,
            app_version=app_version,
            request_ctx=request_ctx,
        )
        invites_repo.mark_used(
            conn, invite.id, now=now, actor_user_id=user.id, request_ctx=request_ctx
        )
    return user
