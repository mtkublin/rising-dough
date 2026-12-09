"""T-D09 — fixed-window limiter: bucket maths, count-then-check, pruning (ADR-0072)."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime, timedelta

import pytest

from budget_planner.config import Settings
from budget_planner.domain.request_ctx import RequestCtx
from budget_planner.repositories import rate_limit as repo
from budget_planner.services import rate_limit as svc
from budget_planner.services.rate_limit import RateDecision, RateRule

pytestmark = pytest.mark.unit

T0 = datetime(2026, 11, 3, 12, 0, 10, tzinfo=UTC)
PER_MINUTE = (RateRule(limit=2, window_seconds=60),)


def test_bucket_start_floors_to_window() -> None:
    assert svc.bucket_start(T0, 60) == datetime(2026, 11, 3, 12, 0, tzinfo=UTC)
    assert svc.bucket_start(T0, 3600) == datetime(2026, 11, 3, 12, 0, tzinfo=UTC)
    assert svc.bucket_start(T0 + timedelta(minutes=59), 3600) == datetime(
        2026, 11, 3, 12, 0, tzinfo=UTC
    )


def test_counter_key_embeds_window() -> None:
    assert svc.counter_key("login", 60, "ip=1") != svc.counter_key("login", 3600, "ip=1")


@pytest.mark.parametrize(("limit", "window"), [(0, 60), (1, 0), (1, 86_401)])
def test_rate_rule_rejects_invalid_values(limit: int, window: int) -> None:
    with pytest.raises(ValueError, match="must be"):
        RateRule(limit=limit, window_seconds=window)


def test_consume_allows_up_to_limit_then_denies(conn: sqlite3.Connection) -> None:
    decisions = [svc.consume(conn, "s", "id", PER_MINUTE, now=T0) for _ in range(3)]
    assert [d.allowed for d in decisions] == [True, True, False]
    denied = decisions[-1]
    assert denied.retry_after_seconds == 50  # 12:00:10 → bucket ends 12:01:00
    assert denied.scope == "s"


def _count(conn: sqlite3.Connection, key: str, bucket_start: datetime) -> int:
    row = conn.execute(
        "SELECT count FROM auth_rate_limit WHERE key = ? AND bucket_start = ?",
        (key, bucket_start.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")),
    ).fetchone()
    return 0 if row is None else int(row[0])


def test_throttled_attempts_still_count(conn: sqlite3.Connection) -> None:
    for _ in range(4):
        svc.consume(conn, "s", "id", PER_MINUTE, now=T0)
    start = svc.bucket_start(T0, 60)
    assert _count(conn, svc.counter_key("s", 60, "id"), start) == 4


def test_window_reset_allows_again(conn: sqlite3.Connection) -> None:
    for _ in range(3):
        svc.consume(conn, "s", "id", PER_MINUTE, now=T0)
    later = T0 + timedelta(seconds=50)
    assert svc.consume(conn, "s", "id", PER_MINUTE, now=later).allowed


def test_identities_and_scopes_do_not_interfere(conn: sqlite3.Connection) -> None:
    for _ in range(3):
        svc.consume(conn, "s", "a", PER_MINUTE, now=T0)
    assert svc.consume(conn, "s", "b", PER_MINUTE, now=T0).allowed
    assert svc.consume(conn, "other", "a", PER_MINUTE, now=T0).allowed


def test_longest_violated_window_wins(conn: sqlite3.Connection) -> None:
    rules = (RateRule(limit=1, window_seconds=60), RateRule(limit=1, window_seconds=3600))
    svc.consume(conn, "s", "id", rules, now=T0)
    denied = svc.consume(conn, "s", "id", rules, now=T0)
    assert not denied.allowed
    assert denied.retry_after_seconds == 3600 - 10


def test_retry_after_is_at_least_one_second(conn: sqlite3.Connection) -> None:
    edge = datetime(2026, 11, 3, 12, 0, 59, 999_000, tzinfo=UTC)
    svc.consume(conn, "s", "id", (RateRule(1, 60),), now=edge)
    assert svc.consume(conn, "s", "id", (RateRule(1, 60),), now=edge).retry_after_seconds == 1


def test_no_rules_is_always_allowed(conn: sqlite3.Connection) -> None:
    assert svc.consume(conn, "s", "id", (), now=T0) is svc.ALLOWED
    assert conn.execute("SELECT COUNT(*) FROM auth_rate_limit").fetchone()[0] == 0


def test_consume_prunes_stale_buckets(conn: sqlite3.Connection) -> None:
    svc.consume(conn, "s", "old", PER_MINUTE, now=T0)
    svc.consume(conn, "s", "new", PER_MINUTE, now=T0 + svc.RETENTION + timedelta(minutes=1))
    keys = [r[0] for r in conn.execute("SELECT key FROM auth_rate_limit").fetchall()]
    assert keys == [svc.counter_key("s", 60, "new")]


def test_repo_prune_returns_rowcount(conn: sqlite3.Connection) -> None:
    repo.hit(conn, "k", T0)
    assert repo.prune(conn, T0) == 0
    assert repo.prune(conn, T0 + timedelta(seconds=1)) == 1
    assert _count(conn, "k", T0) == 0


def test_combine_picks_longest_denial() -> None:
    short = RateDecision(allowed=False, retry_after_seconds=5, scope="a")
    long = RateDecision(allowed=False, retry_after_seconds=50, scope="b")
    assert svc.combine(svc.ALLOWED, svc.ALLOWED) is svc.ALLOWED
    assert svc.combine(short, svc.ALLOWED, long) == long


def test_rule_builders_follow_settings() -> None:
    s = Settings(
        _env_file=None,
        rate_limit_login_per_minute=3,
        rate_limit_login_per_hour=9,
        rate_limit_login_ip_per_hour=50,
        rate_limit_passkey_login_per_minute=4,
        rate_limit_passkey_login_per_hour=8,
        rate_limit_register_per_minute=2,
        rate_limit_register_per_hour=6,
    )
    assert svc.login_rules(s) == (RateRule(3, 60), RateRule(9, 3600))
    assert svc.login_ip_rules(s) == (RateRule(50, 3600),)
    assert svc.passkey_login_rules(s) == (RateRule(4, 60), RateRule(8, 3600))
    assert svc.register_rules(s) == (RateRule(2, 60), RateRule(6, 3600))


def test_kill_switch_yields_no_rules() -> None:
    s = Settings(_env_file=None, rate_limit_enabled=False)
    assert svc.login_rules(s) == ()
    assert svc.login_ip_rules(s) == ()
    assert svc.passkey_login_rules(s) == ()
    assert svc.register_rules(s) == ()


def test_default_limits_match_adr() -> None:
    s = Settings(_env_file=None)
    assert svc.login_rules(s) == (RateRule(5, 60), RateRule(20, 3600))
    assert svc.login_ip_rules(s) == (RateRule(100, 3600),)


def test_normalise_email() -> None:
    assert svc.normalise_email("  Owner@Example.TEST ") == "owner@example.test"


def test_audit_throttled_writes_auth_event(conn: sqlite3.Connection) -> None:
    ctx = RequestCtx(ip="10.0.0.1", user_id=None, session_id=None, user_agent="ua")
    svc.audit_throttled(conn, ctx, scope="login", email="a@b.test")
    svc.audit_throttled(conn, ctx, scope="passkey_register", user_id=1)
    rows = conn.execute(
        "SELECT entity_type, entity_id, operation, new_json, ip, user_id FROM audit_log "
        "WHERE entity_type = 'auth_event' ORDER BY id"
    ).fetchall()
    assert [(r[0], r[1], r[2], r[4], r[5]) for r in rows] == [
        ("auth_event", 0, "create", "10.0.0.1", None),
        ("auth_event", 1, "create", "10.0.0.1", 1),
    ]
    assert json.loads(rows[0][3]) == {
        "event": "rate_limited",
        "scope": "login",
        "email": "a@b.test",
    }
    assert json.loads(rows[1][3]) == {"event": "rate_limited", "scope": "passkey_register"}


# --- attempts_left (G8, T-UR34i) -------------------------------------------
LIMIT5 = (RateRule(limit=5, window_seconds=60),)


def _hits(conn: sqlite3.Connection, identity: str, n: int, now: datetime = T0) -> None:
    for _ in range(n):
        svc.consume(conn, "reauth", identity, LIMIT5, now=now)


@pytest.mark.parametrize(("hits", "expected"), [(0, 5), (2, 3), (5, 0), (7, 0)])
def test_attempts_left_is_limit_minus_failures_floored_at_zero(
    conn: sqlite3.Connection, hits: int, expected: int
) -> None:
    _hits(conn, "user=1", hits)
    assert svc.attempts_left(conn, "reauth", "user=1", LIMIT5, now=T0) == expected


def test_attempts_left_resets_after_window_expiry(conn: sqlite3.Connection) -> None:
    _hits(conn, "user=1", 5)
    later = T0 + timedelta(seconds=60)
    assert svc.attempts_left(conn, "reauth", "user=1", LIMIT5, now=later) == 5


def test_attempts_left_is_isolated_per_identity(conn: sqlite3.Connection) -> None:
    _hits(conn, svc.user_identity(1), 4)
    assert svc.attempts_left(conn, "reauth", svc.user_identity(2), LIMIT5, now=T0) == 5
    assert svc.attempts_left(conn, "reauth", svc.user_identity(1), LIMIT5, now=T0) == 1


def test_attempts_left_takes_the_tightest_rule_and_never_counts(conn: sqlite3.Connection) -> None:
    rules = (RateRule(limit=3, window_seconds=60), RateRule(limit=50, window_seconds=3600))
    svc.consume(conn, "reauth", "user=1", rules, now=T0)
    assert svc.attempts_left(conn, "reauth", "user=1", rules, now=T0) == 2
    assert svc.attempts_left(conn, "reauth", "user=1", rules, now=T0) == 2


def test_attempts_left_is_none_when_limiter_disabled(conn: sqlite3.Connection) -> None:
    assert svc.attempts_left(conn, "reauth", "user=1", (), now=T0) is None


def test_invite_email_rules_are_10_per_hour_and_30_per_day() -> None:
    assert svc.invite_email_rules() == (
        RateRule(limit=10, window_seconds=3600),
        RateRule(limit=30, window_seconds=86_400),
    )


def _send(conn: sqlite3.Connection, admin_id: int, now: datetime) -> bool:
    return svc.consume(
        conn,
        svc.SCOPE_INVITE_EMAIL,
        svc.user_identity(admin_id),
        svc.invite_email_rules(),
        now=now,
    ).allowed


def test_invite_email_11th_in_an_hour_is_denied(conn: sqlite3.Connection) -> None:
    results = [_send(conn, 1, T0) for _ in range(11)]
    assert results == [True] * 10 + [False]


def test_invite_email_31st_in_a_day_is_denied(conn: sqlite3.Connection) -> None:
    results: list[bool] = []
    for hour in range(4):  # 10 per hour bucket, 3 full hours = 30, the 4th hour hits the day cap
        now = T0 + timedelta(hours=hour)
        results += [_send(conn, 1, now) for _ in range(10 if hour < 3 else 1)]
    assert results == [True] * 30 + [False]


def test_invite_email_second_admin_is_independent(conn: sqlite3.Connection) -> None:
    first = [_send(conn, 1, T0) for _ in range(10)]
    second = [_send(conn, 2, T0) for _ in range(10)]
    assert first == second == [True] * 10
    assert _send(conn, 1, T0) is False
    assert _send(conn, 2, T0) is False


def test_invite_email_hour_window_resets(conn: sqlite3.Connection) -> None:
    for _ in range(11):
        _send(conn, 1, T0)
    assert _send(conn, 1, T0 + timedelta(hours=1)) is True
