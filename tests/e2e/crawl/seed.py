"""Deterministic-enough seed for the crawler, built through the real forms.

Runs against the per-test scratch DB only. Dates are relative to today so
the Today / ledger pages always have rows in range; the inventory
normalises dates and ids, so drift does not show up in the diff.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING

from budget_planner.domain.feedback_issue import reporter_marker
from tests.auth_support import seed_login_user
from tests.e2e import server_clock

if TYPE_CHECKING:
    from playwright.sync_api import APIRequestContext

FEEDBACK_MARKER_KEY = "e2e-feedback-marker-key-not-a-secret"  # pragma: allowlist secret
USER_B_EMAIL = "second@example.test"
USER_B_PASSWORD = "second-horse-battery"  # noqa: S105  # pragma: allowlist secret
USER_B_REPORT = 6  # the one report user B holds; user A holds 1..5


@dataclass(frozen=True)
class SeedIds:
    account_id: int
    savings_id: int
    expense_category_id: int
    income_category_id: int
    transaction_id: int
    planned_id: int
    recurring_id: int
    goal_id: int = 0


def sink_file(db_path: Path) -> Path:
    """Where the e2e server's recording feedback sink keeps its state (beside the scratch DB)."""
    return db_path.with_name("feedback-sink.json")


def _report(number: int, user_id: int, title: str, **over: object) -> dict[str, object]:
    row: dict[str, object] = {
        "number": number,
        "marker": reporter_marker(user_id, FEEDBACK_MARKER_KEY),
        "title": title,
        "state": "open",
        "created_at": f"2026-11-{10 + number:02d}T09:30:00+00:00",
        "issue_type": "Bug",
        "location": "ledger.actual",
        "body": f"Details of report {number}.",
    }
    row.update(over)
    return row


def seeded_reports() -> list[dict[str, object]]:
    """User A's reports in all five statuses (one with a note) and user B's (id 2) one report."""
    note = [["2026-11-20T10:00:00+00:00", "user-note: Fixed in the next release."]]
    return [
        _report(1, 1, "Received report"),
        _report(2, 1, "Planned report", project_status="Todo"),
        _report(3, 1, "In progress report", project_status="In progress", comments=note),
        _report(4, 1, "Done report", state="closed", state_reason="completed"),
        _report(5, 1, "Wont do report", state="closed", state_reason="not_planned"),
        _report(USER_B_REPORT, 2, "Second user report"),
    ]


def write_sink(db_path: Path, seeded: list[dict[str, object]]) -> None:
    """Put ``seeded`` reports in the recording sink's state file, as a tracker would hold them."""
    sink_file(db_path).write_text(
        json.dumps({"seeded": seeded, "filed": [], "snapshots": {}, "failed": []})
    )


def seed_feedback(db_path: Path) -> None:
    """Seed user B's login and the sink with ``seeded_reports()``."""
    conn = sqlite3.connect(db_path.as_posix(), timeout=10)
    try:
        seed_login_user(conn, user_id=2, email=USER_B_EMAIL, password=USER_B_PASSWORD)
    finally:
        conn.close()
    write_sink(db_path, seeded_reports())


def _post(request: APIRequestContext, url: str, form: dict[str, str | float | bool]) -> None:
    resp = request.post(url, form=form)
    assert resp.ok, f"seed POST {url} failed: {resp.status} {resp.text()[:300]}"


def _scalar(db_path: Path, sql: str, params: tuple[object, ...] = ()) -> int:
    conn = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
    try:
        row = conn.execute(sql, params).fetchone()
    finally:
        conn.close()
    assert row is not None, f"seed lookup returned nothing: {sql}"
    return int(row[0])


def seed_world(request: APIRequestContext, base_url: str, db_path: Path) -> SeedIds:
    # The owner login must be an admin so /settings/users (404 for others) is crawlable.
    conn = sqlite3.connect(db_path.as_posix(), timeout=10)
    try:
        conn.execute("UPDATE users SET is_admin = 1 WHERE id = 1")
        conn.commit()
    finally:
        conn.close()
    seed_feedback(db_path)
    today = server_clock.today()

    def d(offset: int) -> str:
        return (today + timedelta(days=offset)).isoformat()

    _post(
        request,
        f"{base_url}/accounts",
        {"name": "Checking", "currency": "PLN", "opening_balance": "1000.00"},
    )
    _post(
        request,
        f"{base_url}/accounts",
        {"name": "Savings", "currency": "PLN", "opening_balance": "5000.00"},
    )
    _post(request, f"{base_url}/categories", {"name": "Groceries", "direction": "expense"})
    _post(request, f"{base_url}/categories", {"name": "Paycheck", "direction": "income"})

    account_id = _scalar(db_path, "SELECT id FROM accounts WHERE name = 'Checking'")
    savings_id = _scalar(db_path, "SELECT id FROM accounts WHERE name = 'Savings'")
    expense_id = _scalar(db_path, "SELECT id FROM categories WHERE name = 'Groceries'")
    income_id = _scalar(db_path, "SELECT id FROM categories WHERE name = 'Paycheck'")

    for offset, amount, desc in ((-3, "42.50", "weekly shop"), (-1, "12.00", "bread")):
        _post(
            request,
            f"{base_url}/transactions",
            {
                "operation_date": d(offset),
                "category_id": str(expense_id),
                "account_id": str(account_id),
                "amount": amount,
                "description": desc,
            },
        )
    _post(
        request,
        f"{base_url}/transactions",
        {
            "operation_date": d(-2),
            "category_id": str(income_id),
            "account_id": str(account_id),
            "amount": "3000.00",
            "description": "salary",
        },
    )
    _post(
        request,
        f"{base_url}/planned",
        {
            "operation_date": d(5),
            "category_id": str(expense_id),
            "account_id": str(account_id),
            "amount": "80.00",
            "description": "planned shop",
        },
    )
    _post(
        request,
        f"{base_url}/recurring",
        {
            # Yearly from 3 days back: one overdue occurrence (pinned first, so independent
            # of the month end) and the next a year out, never in a default range (#794).
            "cadence": "yearly",
            "start_date": d(-3),
            "category_id": str(expense_id),
            "account_id": str(account_id),
            "default_amount": "55.00",
            "default_description": "subscription",
        },
    )
    txn_id = _scalar(db_path, "SELECT MIN(id) FROM transactions WHERE deleted_at IS NULL")
    planned_id = _scalar(
        db_path, "SELECT MIN(id) FROM planned_transactions WHERE deleted_at IS NULL"
    )
    rule_id = _scalar(db_path, "SELECT MIN(id) FROM recurring_rules WHERE deleted_at IS NULL")
    _post(
        request,
        f"{base_url}/goals",
        {
            "kind": "envelope",
            "name": "Holiday",
            "target_amount": "2000.00",
            "currency": "PLN",
            "deadline": "",
            "color": "",
            "note": "",
        },
    )
    goal_id = _scalar(db_path, "SELECT id FROM goals WHERE name = 'Holiday'")
    _post(
        request,
        f"{base_url}/goals/{goal_id}/allocate",
        {"account_id": str(savings_id), "amount": "250.00", "op_date": d(-1)},
    )
    return SeedIds(
        goal_id=goal_id,
        account_id=account_id,
        savings_id=savings_id,
        expense_category_id=expense_id,
        income_category_id=income_id,
        transaction_id=txn_id,
        planned_id=planned_id,
        recurring_id=rule_id,
    )
