"""Seeding and read-only DB access for the UI-map journeys (T-UT08b, ADR-0106).

Seeding goes through the app's own HTTP routes (the ``page`` fixture carries
the session and CSRF header), so no journey writes SQL. The DB handle is
read-only (query_only) against the scratch database the ``live_server`` uses; it
must never point at the production database.
"""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from playwright.sync_api import Page

from tests.e2e import server_clock
from tests.ui_map.locator import Locator, to_playwright

SqlParams = Sequence[Any]

# Same wait as the app connection (db/connection.py busy_timeout = 5000 ms).
_BUSY_TIMEOUT_S = 5.0
# boot.js (#749) wires the shared modules after the first frame: wait for html[data-rd-ready]
READY_JS = (
    "document.documentElement.dataset.rdReady"
    " || !document.querySelector('script[src*=\"boot.js\"]')"
)


def today() -> date:
    return server_clock.today()


def days_from_today(days: int) -> str:
    return (today() + timedelta(days=days)).isoformat()


@dataclass(frozen=True)
class World:
    """A signed-in page plus seeding / read-only DB helpers."""

    page: Page
    base_url: str
    db_path: Path

    # --- navigation / lookups -------------------------------------------
    def goto(self, route: str) -> None:
        self.page.goto(f"{self.base_url}{route}")
        self.settle()

    def settle(self) -> None:
        """Wait for deferred scripts (htmx) so the next click is wired."""
        self.page.wait_for_load_state("networkidle")
        self.page.wait_for_function(READY_JS)  # boot.js wired the shared modules (#749)

    def find(self, loc: Locator) -> Any:
        return to_playwright(self.page, loc)

    # --- read-only DB ----------------------------------------------------
    def rows(self, sql: str, params: SqlParams = ()) -> list[sqlite3.Row]:
        # Not ``mode=ro``: the app runs the scratch DB in WAL mode, and a
        # read-only handle cannot run WAL-index recovery or create the -shm file,
        # so it fails with SQLITE_BUSY at once (the busy handler is skipped) when
        # it opens while the app connection is mid-checkpoint/close. A normal
        # handle waits on busy_timeout like the app; query_only keeps it read-only.
        conn = sqlite3.connect(self.db_path, timeout=_BUSY_TIMEOUT_S)
        conn.execute(f"PRAGMA busy_timeout = {int(_BUSY_TIMEOUT_S * 1000)}")
        conn.execute("PRAGMA query_only = ON")
        conn.row_factory = sqlite3.Row
        try:
            return conn.execute(sql, tuple(params)).fetchall()
        finally:
            conn.close()

    def write(self, sql: str, params: SqlParams = ()) -> None:
        """Seed the scratch DB directly where no route exists (FX cache only)."""
        conn = sqlite3.connect(self.db_path, timeout=_BUSY_TIMEOUT_S)
        conn.execute(f"PRAGMA busy_timeout = {int(_BUSY_TIMEOUT_S * 1000)}")
        try:
            conn.execute(sql, tuple(params))
            conn.commit()
        finally:
            conn.close()

    def make_admin(self) -> None:
        """Promote the signed-in login user (scratch DB only; no route does this)."""
        self.write("UPDATE users SET is_admin = 1 WHERE id = 1")

    def wait_rows(
        self, sql: str, params: SqlParams = (), *, count: int = 1, timeout_s: float = 10.0
    ) -> list[sqlite3.Row]:
        """Poll until ``sql`` yields ``count`` rows (the UI write is asynchronous)."""
        deadline = time.monotonic() + timeout_s
        found = self.rows(sql, params)
        while len(found) != count and time.monotonic() < deadline:
            self.page.wait_for_timeout(100)
            found = self.rows(sql, params)
        assert len(found) == count, f"expected {count} rows for {sql!r}, got {len(found)}"
        return found

    def scalar(self, sql: str, params: SqlParams = ()) -> Any:
        found = self.rows(sql, params)
        assert found, f"no row for {sql!r} {tuple(params)!r}"
        return found[0][0]

    def audit_ops(self, entity_type: str, entity_id: int) -> list[str]:
        found = self.rows(
            "SELECT operation FROM audit_log WHERE entity_type = ? AND entity_id = ? ORDER BY id",
            (entity_type, entity_id),
        )
        return [r["operation"] for r in found]

    # --- seeding through the routes -------------------------------------
    def post(self, path: str, form: Mapping[str, str]) -> None:
        resp = self.page.request.post(
            f"{self.base_url}{path}", form=dict[str, str | float | bool](form)
        )
        assert resp.ok, f"POST {path} -> {resp.status}: {resp.text()[:300]}"

    def account(
        self,
        name: str = "Checking",
        *,
        opening: str = "500.00",
        currency: str = "PLN",
        liability: bool = False,
        credit_limit: str = "",
    ) -> int:
        form = {"name": name, "currency": currency, "opening_balance": opening}
        if liability:
            form["is_liability"] = "on"
            form["credit_limit"] = credit_limit
        self.post("/accounts", form)
        return int(self.scalar("SELECT id FROM accounts WHERE name = ?", (name,)))

    def category(self, name: str = "Groceries", direction: str = "expense") -> int:
        self.post("/categories", {"name": name, "direction": direction})
        return int(self.scalar("SELECT id FROM categories WHERE name = ?", (name,)))

    def transaction(
        self, account_id: int, category_id: int, amount: str, description: str, when: str = ""
    ) -> int:
        self.post(
            "/transactions",
            {
                "operation_date": when or today().isoformat(),
                "category_id": str(category_id),
                "account_id": str(account_id),
                "amount": amount,
                "description": description,
            },
        )
        return int(
            self.scalar(
                "SELECT id FROM transactions WHERE description = ? ORDER BY id DESC", (description,)
            )
        )

    def planned(
        self, account_id: int, category_id: int, amount: str, description: str, when: str = ""
    ) -> int:
        self.post(
            "/planned",
            {
                "operation_date": when or days_from_today(2),
                "category_id": str(category_id),
                "account_id": str(account_id),
                "amount": amount,
                "description": description,
            },
        )
        return int(
            self.scalar(
                "SELECT id FROM planned_transactions WHERE description = ? ORDER BY id DESC",
                (description,),
            )
        )

    def rule(
        self,
        account_id: int,
        category_id: int,
        amount: str,
        description: str,
        *,
        cadence: str = "monthly",
        start: str = "",
    ) -> int:
        self.post(
            "/recurring",
            {
                "cadence": cadence,
                "start_date": start or days_from_today(2),
                "category_id": str(category_id),
                "account_id": str(account_id),
                "default_amount": amount,
                "default_description": description,
            },
        )
        return int(
            self.scalar(
                "SELECT id FROM recurring_rules WHERE default_description = ? ORDER BY id DESC",
                (description,),
            )
        )
