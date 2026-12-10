"""Fixed-window rate limiting for the auth routes (T-D09, ADR-0072).

Pure policy over :mod:`budget_planner.repositories.rate_limit`:

- A :class:`RateRule` is ``limit`` hits per ``window_seconds``.
- :func:`consume` **counts first, then checks**: every attempt increments
  every rule's current bucket — throttled attempts and successful logins
  included — and the call is denied when any bucket is over its limit.
- Counter keys embed the window (``<scope>:<window>s:<identity>``) so a
  minute bucket and an hour bucket starting at the same instant never share
  a row.
- Stale buckets are pruned opportunistically on every write.
"""

from __future__ import annotations

import math
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import Final, Protocol

from budget_planner.domain.client_ip import EMAIL_MAX_LENGTH
from budget_planner.domain.request_ctx import RequestCtx
from budget_planner.repositories import rate_limit as rate_limit_repo
from budget_planner.repositories._shared import transaction, write_audit

AUTH_EVENT_ENTITY: Final = "auth_event"
UNKNOWN_USER_ENTITY_ID: Final = 0
MINUTE: Final = 60
HOUR: Final = 3600
# Buckets older than this are deleted. Must exceed every configured window.
RETENTION: Final = timedelta(days=1)

SCOPE_LOGIN: Final = "login"
SCOPE_LOGIN_IP: Final = "login_ip"
SCOPE_PASSKEY_LOGIN: Final = "passkey_login"
SCOPE_REGISTER: Final = "passkey_register"
SCOPE_PASSWORD_CHANGE: Final = "password_change"  # noqa: S105  # scope name, not a secret
SCOPE_REAUTH: Final = "reauth"
SCOPE_INVITE_EMAIL: Final = "invite_email"
SCOPE_FEEDBACK: Final = "feedback"
DAY: Final = 86400
# Invite-email abuse and cost guard per admin (ADR-0171 section 8): create and resend both count.
INVITE_EMAIL_PER_HOUR: Final = 10
INVITE_EMAIL_PER_DAY: Final = 30
# Feedback submit spam guard per user (ADR-0182, requirements section 17).
FEEDBACK_PER_MINUTE: Final = 5
FEEDBACK_PER_DAY: Final = 30


@dataclass(frozen=True, slots=True)
class RateRule:
    """At most ``limit`` hits per fixed ``window_seconds`` window."""

    limit: int
    window_seconds: int

    def __post_init__(self) -> None:
        if self.limit < 1:
            raise ValueError("limit must be >= 1")
        if not 0 < self.window_seconds <= RETENTION.total_seconds():
            raise ValueError("window_seconds must be in (0, RETENTION]")


@dataclass(frozen=True, slots=True)
class RateDecision:
    """Outcome of :func:`consume`. ``retry_after_seconds`` is 0 when allowed."""

    allowed: bool
    retry_after_seconds: int = 0
    scope: str = ""


ALLOWED: Final = RateDecision(allowed=True)


def bucket_start(now: datetime, window_seconds: int) -> datetime:
    """Floor ``now`` (UTC) to the start of its ``window_seconds`` window."""
    epoch = int(now.astimezone(UTC).timestamp())
    return datetime.fromtimestamp(epoch - epoch % window_seconds, tz=UTC)


def counter_key(scope: str, window_seconds: int, identity: str) -> str:
    """Build the opaque ``auth_rate_limit.key`` for one rule."""
    return f"{scope}:{window_seconds}s:{identity}"


def _retry_after(now: datetime, start: datetime, window_seconds: int) -> int:
    remaining = (start + timedelta(seconds=window_seconds) - now).total_seconds()
    return max(1, math.ceil(remaining))


def consume(
    conn: sqlite3.Connection,
    scope: str,
    identity: str,
    rules: Sequence[RateRule],
    *,
    now: datetime,
) -> RateDecision:
    """Record one attempt against every rule; deny if any bucket is now over limit."""
    if not rules:
        return ALLOWED
    retry_after = 0
    with transaction(conn):
        for rule in rules:
            start = bucket_start(now, rule.window_seconds)
            count = rate_limit_repo.hit(
                conn, counter_key(scope, rule.window_seconds, identity), start
            )
            if count > rule.limit:
                retry_after = max(retry_after, _retry_after(now, start, rule.window_seconds))
        rate_limit_repo.prune(conn, now - RETENTION)
    if retry_after:
        return RateDecision(allowed=False, retry_after_seconds=retry_after, scope=scope)
    return ALLOWED


def user_identity(user_id: int) -> str:
    """Counter identity for the per-signed-in-user scopes (re-auth, register, password change)."""
    return f"user={user_id}"


def attempts_left(
    conn: sqlite3.Connection,
    scope: str,
    identity: str,
    rules: Sequence[RateRule],
    *,
    now: datetime,
) -> int | None:
    """Attempts remaining in the current windows: the tightest ``limit - count``, floored at 0.

    Read-only (never counts a hit). ``consume`` counts every attempt, so after a
    failed attempt this already excludes it. ``None`` when ``rules`` is empty
    (limiter disabled, nothing to report).
    """
    if not rules:
        return None
    return min(
        max(
            0,
            rule.limit
            - rate_limit_repo.get_count(
                conn,
                counter_key(scope, rule.window_seconds, identity),
                bucket_start(now, rule.window_seconds),
            ),
        )
        for rule in rules
    )


def combine(*decisions: RateDecision) -> RateDecision:
    """Merge decisions: denied if any is denied, with the longest ``Retry-After``."""
    denied = [d for d in decisions if not d.allowed]
    if not denied:
        return ALLOWED
    return max(denied, key=lambda d: d.retry_after_seconds)


def audit_throttled(
    conn: sqlite3.Connection,
    ctx: RequestCtx,
    *,
    scope: str,
    user_id: int | None = None,
    email: str | None = None,
) -> None:
    """Write one ``auth_event`` audit row for a throttled attempt."""
    payload: dict[str, str] = {"event": "rate_limited", "scope": scope}
    if email:
        payload["email"] = email
    with transaction(conn):
        write_audit(
            conn,
            entity_type=AUTH_EVENT_ENTITY,
            entity_id=UNKNOWN_USER_ENTITY_ID if user_id is None else user_id,
            operation="create",
            prev=None,
            new=payload,
            request_ctx=replace(ctx, user_id=user_id),
        )


# ---------------------------------------------------------------------------
class RateLimitSettings(Protocol):
    """The slice of ``Settings`` the rule sets read (keeps services off ``config``)."""

    @property
    def rate_limit_enabled(self) -> bool: ...

    @property
    def rate_limit_login_ip_per_hour(self) -> int: ...

    @property
    def rate_limit_login_per_hour(self) -> int: ...

    @property
    def rate_limit_login_per_minute(self) -> int: ...

    @property
    def rate_limit_passkey_login_per_hour(self) -> int: ...

    @property
    def rate_limit_passkey_login_per_minute(self) -> int: ...

    @property
    def rate_limit_password_change_per_hour(self) -> int: ...

    @property
    def rate_limit_password_change_per_minute(self) -> int: ...

    @property
    def rate_limit_reauth_per_hour(self) -> int: ...

    @property
    def rate_limit_reauth_per_minute(self) -> int: ...

    @property
    def rate_limit_register_per_hour(self) -> int: ...

    @property
    def rate_limit_register_per_minute(self) -> int: ...


# Rule sets from settings (empty when the kill switch is off)
# ---------------------------------------------------------------------------


def _rules(settings: RateLimitSettings, *pairs: tuple[int, int]) -> tuple[RateRule, ...]:
    if not settings.rate_limit_enabled:
        return ()
    return tuple(RateRule(limit=limit, window_seconds=window) for limit, window in pairs)


def login_rules(settings: RateLimitSettings) -> tuple[RateRule, ...]:
    """Per IP + email: password login."""
    return _rules(
        settings,
        (settings.rate_limit_login_per_minute, MINUTE),
        (settings.rate_limit_login_per_hour, HOUR),
    )


def login_ip_rules(settings: RateLimitSettings) -> tuple[RateRule, ...]:
    """Per IP: backstop against spraying many emails from one address."""
    return _rules(settings, (settings.rate_limit_login_ip_per_hour, HOUR))


def passkey_login_rules(settings: RateLimitSettings) -> tuple[RateRule, ...]:
    """Per IP: usernameless passkey login finish."""
    return _rules(
        settings,
        (settings.rate_limit_passkey_login_per_minute, MINUTE),
        (settings.rate_limit_passkey_login_per_hour, HOUR),
    )


def register_rules(settings: RateLimitSettings) -> tuple[RateRule, ...]:
    """Per user: passkey registration finish."""
    return _rules(
        settings,
        (settings.rate_limit_register_per_minute, MINUTE),
        (settings.rate_limit_register_per_hour, HOUR),
    )


def password_change_rules(settings: RateLimitSettings) -> tuple[RateRule, ...]:
    """Per user: password change (T-D18a)."""
    return _rules(
        settings,
        (settings.rate_limit_password_change_per_minute, MINUTE),
        (settings.rate_limit_password_change_per_hour, HOUR),
    )


def reauth_rules(settings: RateLimitSettings) -> tuple[RateRule, ...]:
    """Per user: step-up re-authentication attempts (T-D53b, ADR-0076 §2)."""
    return _rules(
        settings,
        (settings.rate_limit_reauth_per_minute, MINUTE),
        (settings.rate_limit_reauth_per_hour, HOUR),
    )


def invite_email_rules() -> tuple[RateRule, ...]:
    """Per admin: invite emails sent (10 / hour and 30 / day; ADR-0171 section 8).

    Not behind the auth kill switch: the cap bounds mail cost, not login abuse.
    """
    return (
        RateRule(limit=INVITE_EMAIL_PER_HOUR, window_seconds=HOUR),
        RateRule(limit=INVITE_EMAIL_PER_DAY, window_seconds=DAY),
    )


def feedback_rules() -> tuple[RateRule, ...]:
    """Per user: feedback submits (5 / minute and 30 / day; ADR-0182).

    Not behind the auth kill switch: the cap bounds the public tracker's spam, not login abuse.
    """
    return (
        RateRule(limit=FEEDBACK_PER_MINUTE, window_seconds=MINUTE),
        RateRule(limit=FEEDBACK_PER_DAY, window_seconds=DAY),
    )


def normalise_email(email: str) -> str:
    """Case-fold + trim so ``A@x`` and ``a@x `` share one counter (bounded, ADR-0133 §3)."""
    return email.strip().lower()[:EMAIL_MAX_LENGTH]
