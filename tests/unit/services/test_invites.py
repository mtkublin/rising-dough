"""T-UR30: invite data layer (ADR-0134 section 1 and 10, ADR-0019, ADR-0022)."""

from __future__ import annotations

import hashlib
import json
import logging
import sqlite3
from datetime import UTC, date, datetime, timedelta

import pytest

from budget_planner.adapters.mail.noop import NoopMailSender
from budget_planner.adapters.mail.render import JinjaInviteRenderer
from budget_planner.domain.ports import InviteMailContent, MailMessage
from budget_planner.domain.request_ctx import RequestCtx
from budget_planner.repositories import invites as invites_repo, users as users_repo
from budget_planner.services import invites as invites_service
from budget_planner.services.invites import (
    INVITE_LIFETIME,
    InviteConflictError,
    InviteNotFoundError,
    IssuedInvite,
    accept_invite,
    create_invite,
    invite_state,
    link_state,
    list_invites,
    resend_invite,
    revoke_invite,
)
from budget_planner.services.password_change import MSG_TOO_SHORT
from budget_planner.services.setup import MSG_CONFIRM_MISMATCH
from budget_planner.services.users import (
    INVALID_EMAIL_MESSAGE,
    UserInputError,
)
from tests.auth_support import FAKE_HASHER, FakeMailSender, FakeTokenSource

ADMIN_ID = 1
PW = "pw"
PW_CHOSEN = "s3cret"
PW_EMPTY = ""
SHORT_VALUE = "-".join(("too", "short"))
TOK1 = "tok-1-32"
TOK2 = "tok-2-32"
NOW = datetime(2026, 11, 20, 9, 30, 15, 250000, tzinfo=UTC)
CTX = RequestCtx(ip="127.0.0.1", user_id=ADMIN_ID, session_id="h", user_agent="pytest")


def _sha(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _issue(
    conn: sqlite3.Connection, tokens: FakeTokenSource, email: str = "new@example.test"
) -> IssuedInvite:
    return create_invite(
        conn, ADMIN_ID, email=email, is_admin=False, tokens=tokens, now=NOW, request_ctx=CTX
    )


def _audit(conn: sqlite3.Connection, invite_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM audit_log WHERE entity_type = 'invites' AND entity_id = ? ORDER BY id",
        (invite_id,),
    ).fetchall()


def test_lifetime_is_seven_days() -> None:
    assert timedelta(days=7) == INVITE_LIFETIME


def test_create_stores_exact_row_and_audit(conn: sqlite3.Connection) -> None:
    issued = create_invite(
        conn,
        ADMIN_ID,
        email="  New@Example.TEST ",
        is_admin=True,
        tokens=FakeTokenSource(),
        now=NOW,
        request_ctx=CTX,
    )

    assert issued.token == TOK1
    row = conn.execute("SELECT * FROM invites").fetchone()
    assert row["email"] == "new@example.test"
    assert row["is_admin"] == 1
    assert row["invited_by"] == ADMIN_ID
    assert row["token_hash"] == _sha("tok-1-32")
    assert row["created_at"] == "2026-11-20T09:30:15.250Z"
    assert row["updated_at"] == "2026-11-20T09:30:15.250Z"
    assert row["expires_at"] == "2026-11-27T09:30:15.250Z"
    assert (row["used_at"], row["revoked_at"], row["deleted_at"]) == (None, None, None)
    audit = _audit(conn, issued.invite.id)
    assert [a["operation"] for a in audit] == ["create"]
    assert audit[0]["prev_json"] is None
    assert json.loads(audit[0]["new_json"]) == {
        "id": issued.invite.id,
        "email": "new@example.test",
        "is_admin": True,
        "invited_by": ADMIN_ID,
        "created_at": "2026-11-20T09:30:15.250Z",
        "expires_at": "2026-11-27T09:30:15.250Z",
        "used_at": None,
        "revoked_at": None,
    }
    assert audit[0]["actor_user_id"] == ADMIN_ID
    assert audit[0]["user_id"] == ADMIN_ID
    assert audit[0]["ip"] == "127.0.0.1"


def test_create_refuses_invalid_email(conn: sqlite3.Connection) -> None:
    with pytest.raises(UserInputError) as err:
        _issue(conn, FakeTokenSource(), email="nope")
    assert err.value.fields == {"email": INVALID_EMAIL_MESSAGE}
    assert conn.execute("SELECT count(*) FROM invites").fetchone()[0] == 0


def test_create_refuses_live_user_email(conn: sqlite3.Connection) -> None:
    conn.execute("UPDATE users SET email = 'root@example.test' WHERE id = ?", (ADMIN_ID,))
    with pytest.raises(UserInputError) as err:
        _issue(conn, FakeTokenSource(), email="ROOT@example.test")
    assert err.value.fields == {"email": invites_service.EXISTING_ACCOUNT_MESSAGE}
    assert conn.execute("SELECT count(*) FROM invites").fetchone()[0] == 0


def test_create_refuses_pending_invite_email(conn: sqlite3.Connection) -> None:
    tokens = FakeTokenSource()
    _issue(conn, tokens)
    with pytest.raises(UserInputError) as err:
        _issue(conn, tokens, email="NEW@example.test")
    assert err.value.fields == {"email": invites_service.PENDING_INVITE_MESSAGE}
    assert conn.execute("SELECT count(*) FROM invites").fetchone()[0] == 1


def test_create_allowed_after_expiry_revoke_and_use(conn: sqlite3.Connection) -> None:
    tokens = FakeTokenSource()
    first = _issue(conn, tokens)
    later = NOW + INVITE_LIFETIME  # exactly expired
    create_invite(
        conn, ADMIN_ID, email="new@example.test", is_admin=False, tokens=tokens, now=later
    )
    revoke_invite(conn, ADMIN_ID, first.invite.id, now=NOW)
    assert conn.execute("SELECT count(*) FROM invites").fetchone()[0] == 2


def test_resend_rotates_token_and_expiry_and_kills_old_token(conn: sqlite3.Connection) -> None:
    tokens = FakeTokenSource()
    first = _issue(conn, tokens)
    later = NOW + timedelta(days=3)

    second = resend_invite(
        conn, ADMIN_ID, first.invite.id, tokens=tokens, now=later, request_ctx=CTX
    )

    assert second.token == TOK2
    row = conn.execute("SELECT * FROM invites").fetchone()
    assert row["token_hash"] == _sha("tok-2-32")
    assert row["created_at"] == "2026-11-20T09:30:15.250Z"
    assert row["updated_at"] == "2026-11-23T09:30:15.250Z"
    assert row["expires_at"] == "2026-11-30T09:30:15.250Z"
    assert link_state(conn, first.token, now=later) == "invalid"
    assert link_state(conn, second.token, now=later) == "pending"
    audit = _audit(conn, first.invite.id)
    assert [a["operation"] for a in audit] == ["create", "update"]
    assert json.loads(audit[1]["prev_json"])["expires_at"] == "2026-11-27T09:30:15.250Z"
    assert json.loads(audit[1]["new_json"])["expires_at"] == "2026-11-30T09:30:15.250Z"
    assert "token_hash" not in audit[1]["new_json"]


def test_resend_revives_an_expired_invite(conn: sqlite3.Connection) -> None:
    tokens = FakeTokenSource()
    first = _issue(conn, tokens)
    late = NOW + timedelta(days=10)
    assert link_state(conn, first.token, now=late) == "expired"
    second = resend_invite(conn, ADMIN_ID, first.invite.id, tokens=tokens, now=late)
    assert link_state(conn, second.token, now=late) == "pending"


def test_resend_refused_on_revoked_and_used(conn: sqlite3.Connection) -> None:
    tokens = FakeTokenSource()
    revoked = _issue(conn, tokens, email="a@example.test")
    revoke_invite(conn, ADMIN_ID, revoked.invite.id, now=NOW)
    used = _issue(conn, tokens, email="b@example.test")
    accept_invite(conn, used.token, name="B", password=PW, hasher=FAKE_HASHER, now=NOW)

    for invite_id in (revoked.invite.id, used.invite.id):
        with pytest.raises(InviteConflictError) as err:
            resend_invite(conn, ADMIN_ID, invite_id, tokens=tokens, now=NOW)
        assert err.value.message == invites_service.INVITE_FINAL_MESSAGE
    assert conn.execute(
        "SELECT token_hash FROM invites WHERE id = ?", (revoked.invite.id,)
    ).fetchone()[0] == _sha(revoked.token)


def test_resend_and_revoke_unknown_invite(conn: sqlite3.Connection) -> None:
    with pytest.raises(InviteNotFoundError):
        resend_invite(conn, ADMIN_ID, 999, tokens=FakeTokenSource(), now=NOW)
    with pytest.raises(InviteNotFoundError):
        revoke_invite(conn, ADMIN_ID, 999, now=NOW)


def test_revoke_is_final(conn: sqlite3.Connection) -> None:
    tokens = FakeTokenSource()
    issued = _issue(conn, tokens)
    at = NOW + timedelta(hours=1)

    revoked = revoke_invite(conn, ADMIN_ID, issued.invite.id, now=at, request_ctx=CTX)

    assert revoked.revoked_at == at
    row = conn.execute("SELECT * FROM invites").fetchone()
    assert row["revoked_at"] == "2026-11-20T10:30:15.250Z"
    assert link_state(conn, issued.token, now=at) == "invalid"
    audit = _audit(conn, issued.invite.id)
    assert [a["operation"] for a in audit] == ["create", "update"]
    assert json.loads(audit[1]["new_json"])["revoked_at"] == "2026-11-20T10:30:15.250Z"
    with pytest.raises(InviteConflictError):
        revoke_invite(conn, ADMIN_ID, issued.invite.id, now=at)
    with pytest.raises(InviteConflictError):
        resend_invite(conn, ADMIN_ID, issued.invite.id, tokens=tokens, now=at)
    with pytest.raises(InviteConflictError):
        accept_invite(conn, issued.token, name="x", password=PW, hasher=FAKE_HASHER, now=at)


def test_accept_creates_user_marks_used_and_audits(conn: sqlite3.Connection) -> None:
    issued = create_invite(
        conn,
        ADMIN_ID,
        email="new@example.test",
        is_admin=True,
        tokens=FakeTokenSource(),
        now=NOW,
    )
    at = NOW + timedelta(days=1)

    user = accept_invite(
        conn, issued.token, name="  Newcomer  ", password=PW_CHOSEN, hasher=FAKE_HASHER, now=at
    )

    row = conn.execute("SELECT * FROM users WHERE id = ?", (user.id,)).fetchone()
    assert (row["email"], row["name"], row["is_admin"]) == ("new@example.test", "Newcomer", 1)
    assert row["password_hash"] == FAKE_HASHER.hash(PW_CHOSEN)
    assert row["must_change_password"] == 0
    inv = conn.execute("SELECT * FROM invites").fetchone()
    assert inv["used_at"] == "2026-11-21T09:30:15.250Z"
    audit = _audit(conn, issued.invite.id)
    assert [a["operation"] for a in audit] == ["create", "update"]
    assert audit[1]["actor_user_id"] == user.id
    assert link_state(conn, issued.token, now=at) == "used"
    with pytest.raises(InviteConflictError):
        accept_invite(conn, issued.token, name="x", password=PW, hasher=FAKE_HASHER, now=at)
    assert conn.execute("SELECT count(*) FROM users").fetchone()[0] == 2


def test_accept_member_role_and_name_fallback(conn: sqlite3.Connection) -> None:
    issued = _issue(conn, FakeTokenSource())
    user = accept_invite(conn, issued.token, name="", password=PW, hasher=FAKE_HASHER, now=NOW)
    assert (user.email, user.name, user.is_admin) == ("new@example.test", "new", False)


def test_accept_failure_persists_nothing(conn: sqlite3.Connection) -> None:
    issued = _issue(conn, FakeTokenSource())
    users_before = conn.execute("SELECT count(*) FROM users").fetchone()[0]
    audit_before = conn.execute("SELECT count(*) FROM audit_log").fetchone()[0]

    with pytest.raises(UserInputError):  # empty credential: raised after nothing is written
        accept_invite(conn, issued.token, name="n", password=PW_EMPTY, hasher=FAKE_HASHER, now=NOW)
    assert not conn.in_transaction

    # A live user took the email after the invite: the user insert fails inside the transaction.
    conn.execute("UPDATE users SET email = 'new@example.test' WHERE id = ?", (ADMIN_ID,))
    with pytest.raises(UserInputError):
        accept_invite(conn, issued.token, name="n", password=PW, hasher=FAKE_HASHER, now=NOW)

    assert conn.execute("SELECT count(*) FROM users").fetchone()[0] == users_before
    assert conn.execute("SELECT used_at FROM invites").fetchone()[0] is None
    assert conn.execute("SELECT count(*) FROM audit_log").fetchone()[0] == audit_before


def test_accept_rolls_back_user_when_marking_used_fails(
    conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    issued = _issue(conn, FakeTokenSource())

    def boom(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("mark_used failed")

    monkeypatch.setattr(invites_repo, "mark_used", boom)
    with pytest.raises(RuntimeError):
        accept_invite(conn, issued.token, name="n", password=PW, hasher=FAKE_HASHER, now=NOW)

    assert conn.execute("SELECT count(*) FROM users").fetchone()[0] == 1
    assert conn.execute("SELECT used_at FROM invites").fetchone()[0] is None
    assert (
        conn.execute(
            "SELECT count(*) FROM audit_log WHERE entity_type = 'users' AND operation = 'create'"
        ).fetchone()[0]
        == 0
    )


def test_accept_refused_when_expired(conn: sqlite3.Connection) -> None:
    issued = _issue(conn, FakeTokenSource())
    with pytest.raises(InviteConflictError):
        accept_invite(
            conn,
            issued.token,
            name="n",
            password=PW,
            hasher=FAKE_HASHER,
            now=NOW + INVITE_LIFETIME,
        )
    assert conn.execute("SELECT count(*) FROM users").fetchone()[0] == 1


def test_link_state_every_case(conn: sqlite3.Connection) -> None:
    tokens = FakeTokenSource()
    pending = _issue(conn, tokens, email="p@example.test")
    expiring = _issue(conn, tokens, email="e@example.test")
    revoked = _issue(conn, tokens, email="r@example.test")
    used = _issue(conn, tokens, email="u@example.test")
    revoke_invite(conn, ADMIN_ID, revoked.invite.id, now=NOW)
    accept_invite(conn, used.token, name="U", password=PW, hasher=FAKE_HASHER, now=NOW)
    just_before = NOW + INVITE_LIFETIME - timedelta(milliseconds=1)

    assert link_state(conn, pending.token, now=just_before) == "pending"
    assert link_state(conn, expiring.token, now=NOW + INVITE_LIFETIME) == "expired"
    assert link_state(conn, revoked.token, now=NOW) == "invalid"
    assert link_state(conn, used.token, now=NOW) == "used"
    assert link_state(conn, "unknown-token", now=NOW) == "invalid"
    assert link_state(conn, "", now=NOW) == "invalid"
    # used wins over expired
    assert link_state(conn, used.token, now=NOW + timedelta(days=30)) == "used"
    # the hash itself is not a token
    assert link_state(conn, _sha(pending.token), now=NOW) == "invalid"


def test_invite_state_and_list(conn: sqlite3.Connection) -> None:
    tokens = FakeTokenSource()
    a = _issue(conn, tokens, email="a@example.test")
    b = create_invite(
        conn,
        ADMIN_ID,
        email="b@example.test",
        is_admin=False,
        tokens=tokens,
        now=NOW + timedelta(minutes=1),
    )
    listed = list_invites(conn)
    assert [i.email for i in listed] == ["b@example.test", "a@example.test"]
    assert invite_state(a.invite, now=NOW) == "pending"
    assert invite_state(b.invite, now=NOW + timedelta(days=8)) == "expired"
    conn.execute(
        "UPDATE invites SET deleted_at = ? WHERE id = ?", ("2026-11-21T00:00:00.000Z", a.invite.id)
    )
    assert [i.email for i in list_invites(conn)] == ["b@example.test"]
    assert link_state(conn, a.token, now=NOW) == "invalid"


def test_token_and_hash_never_logged(
    conn: sqlite3.Connection, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    tokens = FakeTokenSource()
    first = _issue(conn, tokens)
    second = resend_invite(conn, ADMIN_ID, first.invite.id, tokens=tokens, now=NOW)
    link_state(conn, second.token, now=NOW)
    accept_invite(conn, second.token, name="n", password=PW, hasher=FAKE_HASHER, now=NOW)

    logged = caplog.text + "".join(str(r.__dict__) for r in caplog.records)
    for secret in (first.token, second.token, _sha(first.token), _sha(second.token)):
        assert secret not in logged
    assert second.token not in repr(second)


# --- T-UR31: invite email behind a switch -------------------------------------

BASE_URL = "https://app.example.test/"
RENDERER = JinjaInviteRenderer()
EMAIL = "a@example.test"


def _create_mail(
    conn: sqlite3.Connection, tokens: FakeTokenSource, mail: FakeMailSender, *, enabled: bool
) -> IssuedInvite:
    return create_invite(
        conn,
        ADMIN_ID,
        email=EMAIL,
        is_admin=False,
        tokens=tokens,
        now=NOW,
        mail=mail,
        renderer=RENDERER,
        email_enabled=enabled,
        base_url=BASE_URL,
    )


def _resend_mail(
    conn: sqlite3.Connection,
    invite_id: int,
    tokens: FakeTokenSource,
    mail: FakeMailSender,
    *,
    enabled: bool,
) -> IssuedInvite:
    return resend_invite(
        conn,
        ADMIN_ID,
        invite_id,
        tokens=tokens,
        now=NOW,
        mail=mail,
        renderer=RENDERER,
        email_enabled=enabled,
        base_url=BASE_URL,
    )


def test_mail_off_sends_nothing_on_create_and_resend(conn: sqlite3.Connection) -> None:
    mail, tokens = FakeMailSender(), FakeTokenSource()

    issued = _create_mail(conn, tokens, mail, enabled=False)
    resent = _resend_mail(conn, issued.invite.id, tokens, mail, enabled=False)

    assert mail.sent == []
    assert (issued.mail_sent, resent.mail_sent) == (False, False)


def test_mail_on_sends_one_message_per_create_and_resend(conn: sqlite3.Connection) -> None:
    mail, tokens = FakeMailSender(), FakeTokenSource()

    issued = _create_mail(conn, tokens, mail, enabled=True)

    assert issued.mail_sent is True
    assert len(mail.sent) == 1
    first = mail.sent[0]
    assert first.to == EMAIL
    assert "https://app.example.test/invite/tok-1-32" in first.body

    resent = _resend_mail(conn, issued.invite.id, tokens, mail, enabled=True)

    assert resent.mail_sent is True
    assert len(mail.sent) == 2
    assert mail.sent[1].to == EMAIL
    assert "https://app.example.test/invite/tok-2-32" in mail.sent[1].body
    assert "tok-1-32" not in mail.sent[1].body


def test_mail_on_without_base_url_uses_path_only(conn: sqlite3.Connection) -> None:
    mail = FakeMailSender()

    create_invite(
        conn,
        ADMIN_ID,
        email=EMAIL,
        is_admin=False,
        tokens=FakeTokenSource(),
        now=NOW,
        mail=mail,
        renderer=RENDERER,
        email_enabled=True,
    )

    assert "\n/invite/tok-1-32\n" in mail.sent[0].body


def test_mail_on_without_sender_is_refused_before_any_write(conn: sqlite3.Connection) -> None:
    with pytest.raises(ValueError, match="no mail sender or renderer"):
        create_invite(
            conn,
            ADMIN_ID,
            email=EMAIL,
            is_admin=False,
            tokens=FakeTokenSource(),
            now=NOW,
            email_enabled=True,
        )
    assert conn.execute("SELECT COUNT(*) FROM invites").fetchone()[0] == 0


def test_refused_resend_sends_nothing(conn: sqlite3.Connection) -> None:
    mail, tokens = FakeMailSender(), FakeTokenSource()
    used = _create_mail(conn, tokens, mail, enabled=True)
    accept_invite(conn, used.token, name="N", password=PW_CHOSEN, hasher=FAKE_HASHER, now=NOW)
    other = create_invite(
        conn, ADMIN_ID, email="b@example.test", is_admin=False, tokens=tokens, now=NOW
    )
    revoke_invite(conn, ADMIN_ID, other.invite.id, now=NOW)
    mail.sent.clear()

    with pytest.raises(InviteConflictError):
        _resend_mail(conn, used.invite.id, tokens, mail, enabled=True)
    with pytest.raises(InviteConflictError):
        _resend_mail(conn, other.invite.id, tokens, mail, enabled=True)
    with pytest.raises(InviteNotFoundError):
        _resend_mail(conn, 9999, tokens, mail, enabled=True)

    assert mail.sent == []


def test_mail_failure_keeps_invite_and_reports_not_sent(
    conn: sqlite3.Connection, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    mail = FakeMailSender(fail=True)

    issued = _create_mail(conn, FakeTokenSource(), mail, enabled=True)

    assert issued.mail_sent is False
    assert mail.sent == []
    assert conn.execute("SELECT COUNT(*) FROM invites").fetchone()[0] == 1
    assert link_state(conn, issued.token, now=NOW) == "pending"
    assert f"invite mail failed for invite {issued.invite.id}" in caplog.text
    assert issued.token not in caplog.text


def test_token_never_logged_by_service_or_noop_adapter(
    conn: sqlite3.Connection, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    tokens = FakeTokenSource()
    noop = NoopMailSender()

    issued = create_invite(
        conn,
        ADMIN_ID,
        email=EMAIL,
        is_admin=False,
        tokens=tokens,
        now=NOW,
        mail=noop,
        renderer=RENDERER,
        email_enabled=True,
        base_url=BASE_URL,
    )
    resent = resend_invite(
        conn,
        ADMIN_ID,
        issued.invite.id,
        tokens=tokens,
        now=NOW,
        mail=noop,
        renderer=RENDERER,
        email_enabled=True,
        base_url=BASE_URL,
    )

    logged = caplog.text + "".join(str(r.__dict__) for r in caplog.records)
    assert "mail.noop" in logged
    for secret in (issued.token, resent.token, _sha(issued.token), EMAIL, "/invite/"):
        assert secret not in logged


def test_mail_message_repr_is_redacted() -> None:
    message = MailMessage(to=EMAIL, subject="s", body="link tok-1-32")

    assert repr(message) == "MailMessage(<redacted>)"


def test_link_invite_returns_state_and_invite(conn: sqlite3.Connection) -> None:
    issued = _issue(conn, FakeTokenSource())

    assert invites_service.link_invite(conn, issued.token, now=NOW) == ("pending", issued.invite)
    assert (
        invites_service.link_invite(conn, issued.token, now=NOW + INVITE_LIFETIME)[0] == "expired"
    )
    assert invites_service.link_invite(conn, "unknown", now=NOW) == ("invalid", None)


def test_accept_with_confirm_checks_length_and_match_and_writes_nothing(
    conn: sqlite3.Connection,
) -> None:
    issued = _issue(conn, FakeTokenSource())
    good = "twelve-chars"

    with pytest.raises(UserInputError) as short:
        accept_invite(
            conn,
            issued.token,
            name="n",
            password=SHORT_VALUE,
            password_confirm=SHORT_VALUE,
            hasher=FAKE_HASHER,
            now=NOW,
        )
    assert short.value.fields == {"password": MSG_TOO_SHORT}
    with pytest.raises(UserInputError) as mismatch:
        accept_invite(
            conn,
            issued.token,
            name="n",
            password=good,
            password_confirm=good + "x",
            hasher=FAKE_HASHER,
            now=NOW,
        )
    assert mismatch.value.fields == {"password_confirm": MSG_CONFIRM_MISMATCH}
    assert link_state(conn, issued.token, now=NOW) == "pending"
    assert conn.execute("SELECT count(*) FROM users").fetchone()[0] == 1

    user = accept_invite(
        conn,
        issued.token,
        name="n",
        password=good,
        password_confirm=good,
        hasher=FAKE_HASHER,
        now=NOW,
    )
    assert user.email == "new@example.test"


def _expected(inviter: str, token: str, expires_on: date) -> tuple[str, str, str]:
    rendered = RENDERER.render(
        InviteMailContent(
            inviter=inviter,
            link=f"https://app.example.test/invite/{token}",
            expires_on=expires_on,
            lifetime_days=7,
        )
    )
    return rendered.subject, rendered.text, rendered.html


def _name_admin(conn: sqlite3.Connection, user_id: int, *, name: str, email: str) -> None:
    conn.execute("UPDATE users SET name = ?, email = ? WHERE id = ?", (name, email, user_id))


def test_message_equals_rendered_content_with_warsaw_expiry(conn: sqlite3.Connection) -> None:
    _name_admin(conn, ADMIN_ID, name="Ada Admin", email="ada@example.test")
    mail = FakeMailSender()
    now = datetime(2026, 11, 26, 10, 0, tzinfo=UTC)

    create_invite(
        conn,
        ADMIN_ID,
        email=EMAIL,
        is_admin=False,
        tokens=FakeTokenSource(),
        now=now,
        mail=mail,
        renderer=RENDERER,
        email_enabled=True,
        base_url=BASE_URL,
        display_timezone="Europe/Warsaw",
    )

    subject, text, html = _expected("Ada Admin", TOK1, date(2026, 12, 3))
    assert len(mail.sent) == 1
    sent = mail.sent[0]
    assert (sent.to, sent.subject, sent.body, sent.html) == (EMAIL, subject, text, html)
    assert subject == "Ada Admin invited you to Rising Dough"


def test_expiry_is_the_warsaw_date_not_the_utc_date(conn: sqlite3.Connection) -> None:
    _name_admin(conn, ADMIN_ID, name="Ada Admin", email="ada@example.test")
    mail = FakeMailSender()

    create_invite(
        conn,
        ADMIN_ID,
        email=EMAIL,
        is_admin=False,
        tokens=FakeTokenSource(),
        now=datetime(2026, 11, 26, 23, 30, tzinfo=UTC),
        mail=mail,
        renderer=RENDERER,
        email_enabled=True,
        base_url=BASE_URL,
        display_timezone="Europe/Warsaw",
    )

    _, text, html = _expected("Ada Admin", TOK1, date(2026, 12, 4))
    assert (mail.sent[0].body, mail.sent[0].html) == (text, html)


def test_admin_without_a_name_is_named_by_email(conn: sqlite3.Connection) -> None:
    _name_admin(conn, ADMIN_ID, name="", email="ada@example.test")
    mail = FakeMailSender()

    _create_mail(conn, FakeTokenSource(), mail, enabled=True)

    subject, text, _ = _expected("ada@example.test", TOK1, date(2026, 11, 27))
    assert mail.sent[0].subject == subject == "ada@example.test invited you to Rising Dough"
    assert mail.sent[0].body == text
    assert "ada@example.test" in mail.sent[0].body


def test_invite_names_the_acting_admin_only(conn: sqlite3.Connection) -> None:
    _name_admin(conn, ADMIN_ID, name="Alice Alpha", email="alice@example.test")
    admin_b = users_repo.create_user(
        conn,
        data=users_repo.NewUser(
            name="Bob Bravo",
            email="bob@example.test",
            password_hash=FAKE_HASHER.hash(PW_CHOSEN),
            is_admin=True,
            must_change_password=False,
        ),
        request_ctx=CTX,
    )
    mail = FakeMailSender()

    create_invite(
        conn,
        admin_b.id,
        email=EMAIL,
        is_admin=False,
        tokens=FakeTokenSource(),
        now=NOW,
        mail=mail,
        renderer=RENDERER,
        email_enabled=True,
        base_url=BASE_URL,
    )

    sent = mail.sent[0]
    assert sent.subject == "Bob Bravo invited you to Rising Dough"
    for part in (sent.subject, sent.body, sent.html or ""):
        assert "Alice" not in part
        assert "alice@example.test" not in part
