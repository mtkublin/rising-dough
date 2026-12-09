"""Route fragments and HTTP method sets the routers repeat (G19): one definition each."""

from __future__ import annotations

from typing import Final

LEDGER_PATH: Final = "/ledger"
SETTINGS_PATH: Final = "/settings"
CATEGORIES_PATH: Final = "/categories"
NEW_PATH: Final = "/new"
TABLE_PATH: Final = "/table"
EXPORT_PATH: Final = "/export"
UPCOMING_EXPORT_PATH: Final = "/upcoming/export"
UPCOMING_FORMULA_PATH: Final = "/upcoming/formula"
UPCOMING_PAID_BY_PATH: Final = "/upcoming/paid-by"
UPCOMING_UNLINK_PATH: Final = "/upcoming/unlink"
PLAN_RULES_PATH: Final = "/plan/rules"
TRANSACTIONS_PATH: Final = "/transactions"
PLANNED_PATH: Final = "/planned"
DELETE_PATH: Final = "/delete"
EDIT_PATH: Final = "/edit"
PROMOTE_PATH: Final = "/promote"
RECURRING_PATH: Final = "/recurring"
RESTORE_SEGMENT: Final = "restore"

GET_HEAD_METHODS: Final = ("GET", "HEAD")
