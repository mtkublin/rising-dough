"""Operator CLI: copy one user's data from a source DB to an existing user (T-MT04, ADR-0099).

Usage::

    python -m budget_planner.db.demo_seed --db <target> --source <demo.sqlite> \\
        --email <target user email> [--dry-run] [--source-user-id <id>]

``--db`` is mandatory (no default DB) and ``data/budget.sqlite`` on the operator laptop is
refused. The source file is never modified: it is copied to a temp directory and migrated
there to the target's schema version with the app's migration runner.

The copy goes through the repositories only (audit rows, user scoping, soft delete) inside
one transaction on the target. It refuses unless the target user owns nothing beyond what
user creation makes (the two system categories): soft-deleted and archived rows count. The
check runs inside the same transaction as the copy. There is no bypass flag.

Not restored (no repository path): original ``created_at`` / ``updated_at`` stamps (rows get
the copy time; snapshot ``taken_at`` IS restored), ``last_promoted_date`` on rules, the
``promoted_to_txn_id`` stamp on rule overrides, and overrides of soft-deleted rules.

Exit codes: 0 success, 1 refusal or runtime failure, 2 usage error (argparse).
"""

from __future__ import annotations

import argparse
import shutil
import sqlite3
import sys
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Final, TextIO

from budget_planner.config import Settings
from budget_planner.db.connection import JOB_ERRORS, get_connection
from budget_planner.db.migrate import applied_versions, apply_migrations, discover
from budget_planner.domain.accounts import Account, NewAccount
from budget_planner.domain.budgets import (
    BudgetDefault,
    BudgetOneOffOverride,
    BudgetRecurringOverride,
    NewBudgetDefault,
    NewBudgetOneOffOverride,
    NewBudgetRecurringOverride,
)
from budget_planner.domain.categories import Category, NewCategory
from budget_planner.domain.planned import NewPlannedTransaction, PlannedFilter, PlannedTransaction
from budget_planner.domain.preferences import PREF_INCOME_ANCHOR_CATEGORY_ID
from budget_planner.domain.recurring import (
    AmountFormula,
    FormulaTerm,
    NewRecurringOverride,
    NewRecurringRule,
    PatchRecurringRule,
    RecurringOverride,
    RecurringRule,
)
from budget_planner.domain.snapshots import AccountSnapshot, NewAccountSnapshot
from budget_planner.domain.system_categories import SYSTEM_CATEGORY_NAMES
from budget_planner.domain.transactions import NewTransaction, Transaction, TransactionFilter
from budget_planner.repositories import (
    accounts as accounts_repo,
    auth_users as auth_users_repo,
    budgets as budgets_repo,
    categories as categories_repo,
    planned as planned_repo,
    preferences as preferences_repo,
    recurring as recurring_repo,
    snapshots as snapshots_repo,
    transactions as transactions_repo,
    users as users_repo,
)
from budget_planner.repositories._shared import transaction as db_transaction

_DB_FLAG: Final = "--db"
_SQLITE_SCHEME: Final = "sqlite:///"

#: The repo's own prod DB; refused as ``--db`` (the VM's DB lives elsewhere and is allowed).
PROD_DB_PATH: Path = Path(__file__).resolve().parents[3] / "data" / "budget.sqlite"

#: Tables the empty-user check guards and the copy fills, in report order.
TABLES: tuple[str, ...] = (
    "accounts",
    "categories",
    "transactions",
    "planned_transactions",
    "recurring_rules",
    "recurring_rule_overrides",
    "budget_defaults",
    "budget_recurring_overrides",
    "budget_one_off_overrides",
    "account_snapshots",
)
#: Counted for the report only: kept as is when the target already has one.
PREFERENCES = "user_preferences"


class DemoSeedError(Exception):
    """User-facing refusal or failure; the message is printed to stderr."""


@dataclass(frozen=True, slots=True)
class SourceData:
    """Everything read from the source user, soft-deleted rows included."""

    accounts: tuple[Account, ...]
    categories: tuple[Category, ...]
    transactions: tuple[Transaction, ...]
    planned: tuple[PlannedTransaction, ...]
    rules: tuple[RecurringRule, ...]
    overrides: tuple[RecurringOverride, ...]
    defaults: tuple[BudgetDefault, ...]
    recurring_budgets: tuple[BudgetRecurringOverride, ...]
    one_off_budgets: tuple[BudgetOneOffOverride, ...]
    snapshots: tuple[AccountSnapshot, ...]
    anchor_category_id: int | None


@dataclass(frozen=True, slots=True)
class _Ids:
    """Source id to target id maps built while copying."""

    accounts: dict[int, int]
    categories: dict[int, int]
    rules: dict[int, int]
    planned: dict[int, int]
    transactions: dict[int, int]


def _is_seeded_system(category: Category) -> bool:
    return category.is_system and category.name in SYSTEM_CATEGORY_NAMES


def owned_counts(conn: sqlite3.Connection, user_id: int) -> dict[str, int]:
    """Per guarded table, rows ``user_id`` owns (soft-deleted and archived included)."""
    rules = recurring_repo.list_rules(conn, user_id, include_deleted=True)
    overrides = sum(
        len(recurring_repo.list_overrides_all(conn, user_id, r.id))
        for r in rules
        if r.deleted_at is None
    )
    snapshots = sum(len(v) for v in snapshots_repo.list_for_user(conn, user_id).values())
    return {
        "accounts": len(accounts_repo.list_all(conn, user_id, include_deleted=True)),
        "categories": sum(
            1
            for c in categories_repo.list_all(conn, user_id, include_deleted=True)
            if not _is_seeded_system(c)
        ),
        "transactions": transactions_repo.count_filtered(conn, user_id, include_deleted=True),
        "planned_transactions": len(
            planned_repo.list_filtered(conn, user_id, PlannedFilter(), include_deleted=True)
        ),
        "recurring_rules": len(rules),
        "recurring_rule_overrides": overrides,
        "budget_defaults": len(budgets_repo.list_defaults(conn, user_id, include_deleted=True)),
        "budget_recurring_overrides": len(
            budgets_repo.list_recurring(conn, user_id, include_deleted=True)
        ),
        "budget_one_off_overrides": len(
            budgets_repo.list_one_off(conn, user_id, include_deleted=True)
        ),
        "account_snapshots": snapshots,
    }


def require_empty(conn: sqlite3.Connection, user_id: int) -> None:
    """Raise :class:`DemoSeedError` naming each table the user already has rows in."""
    held = {t: n for t, n in owned_counts(conn, user_id).items() if n}
    if held:
        listing = ", ".join(f"{t}={n}" for t, n in held.items())
        raise DemoSeedError(f"target user already owns data ({listing}); nothing written")


def load_source(conn: sqlite3.Connection, user_id: int) -> SourceData:
    """Read the source user's rows through the repositories."""
    rules = recurring_repo.list_rules(conn, user_id, include_deleted=True)
    overrides = [
        o
        for r in rules
        if r.deleted_at is None
        for o in recurring_repo.list_overrides_all(conn, user_id, r.id)
    ]
    snapshots = [s for group in snapshots_repo.list_for_user(conn, user_id).values() for s in group]
    anchor = preferences_repo.get(conn, user_id, PREF_INCOME_ANCHOR_CATEGORY_ID)
    return SourceData(
        accounts=tuple(accounts_repo.list_all(conn, user_id, include_deleted=True)),
        categories=tuple(categories_repo.list_all(conn, user_id, include_deleted=True)),
        transactions=tuple(
            transactions_repo.list_filtered(
                conn, user_id, TransactionFilter(), include_deleted=True
            )
        ),
        planned=tuple(
            planned_repo.list_filtered(conn, user_id, PlannedFilter(), include_deleted=True)
        ),
        rules=tuple(rules),
        overrides=tuple(overrides),
        defaults=tuple(budgets_repo.list_defaults(conn, user_id, include_deleted=True)),
        recurring_budgets=tuple(budgets_repo.list_recurring(conn, user_id, include_deleted=True)),
        one_off_budgets=tuple(budgets_repo.list_one_off(conn, user_id, include_deleted=True)),
        snapshots=tuple(snapshots),
        anchor_category_id=int(anchor.value) if anchor and anchor.value.isdigit() else None,
    )


def source_counts(data: SourceData) -> dict[str, int]:
    """Per table, the rows a run copies (the source's system categories are matched, not copied)."""
    return {
        "accounts": len(data.accounts),
        "categories": sum(1 for c in data.categories if not _is_seeded_system(c)),
        "transactions": len(data.transactions),
        "planned_transactions": len(data.planned),
        "recurring_rules": len(data.rules),
        "recurring_rule_overrides": len(data.overrides),
        "budget_defaults": len(data.defaults),
        "budget_recurring_overrides": len(data.recurring_budgets),
        "budget_one_off_overrides": len(data.one_off_budgets),
        "account_snapshots": len(data.snapshots),
        PREFERENCES: 0 if data.anchor_category_id is None else 1,
    }


def _copy_accounts(conn: sqlite3.Connection, uid: int, data: SourceData) -> dict[int, int]:
    return {
        a.id: accounts_repo.create(
            conn,
            uid,
            NewAccount(
                name=a.name,
                currency=a.currency,
                opening_balance=a.opening_balance,
                type=a.type,
                is_liability=a.is_liability,
                credit_limit_minor=a.credit_limit_minor,
            ),
        ).id
        for a in data.accounts
    }


def _copy_categories(conn: sqlite3.Connection, uid: int, data: SourceData) -> dict[int, int]:
    ids: dict[int, int] = {}
    for c in data.categories:
        existing = categories_repo.find_by_name(conn, uid, c.name) if c.is_system else None
        if existing is None:
            existing = categories_repo.create(
                conn,
                uid,
                NewCategory(
                    name=c.name, direction=c.direction, is_system=c.is_system, color=c.color
                ),
            )
        ids[c.id] = existing.id
    return ids


def _remap_formula(
    formula: AmountFormula | None, categories: dict[int, int]
) -> AmountFormula | None:
    if formula is None:
        return None
    terms = tuple(
        FormulaTerm(
            sign=t.sign,
            coefficient_bps=t.coefficient_bps,
            source_category_ids=tuple(categories[i] for i in t.source_category_ids),
        )
        for t in formula.terms
    )
    return replace(formula, terms=terms)


def _optional(mapping: dict[int, int], key: int | None) -> int | None:
    return None if key is None else mapping[key]


def _copy_rules(conn: sqlite3.Connection, uid: int, data: SourceData, ids: _Ids) -> dict[int, int]:
    out: dict[int, int] = {}
    for r in data.rules:
        created = recurring_repo.create_rule(
            conn,
            uid,
            NewRecurringRule(
                cadence=r.cadence,
                start_date=r.start_date,
                end_date=r.end_date,
                category_id=ids.categories[r.category_id],
                account_id=ids.accounts[r.account_id],
                dest_account_id=_optional(ids.accounts, r.dest_account_id),
                default_amount=r.default_amount,
                default_description=r.default_description,
                day_of_month=r.day_of_month,
                month_of_year=r.month_of_year,
                active=r.active,
                amount_formula=_remap_formula(r.amount_formula, ids.categories),
            ),
        )
        # create_rule recomputes next_due from today; restore the source's schedule.
        recurring_repo.update_rule(conn, uid, created.id, PatchRecurringRule(next_due=r.next_due))
        out[r.id] = created.id
    return out


def _copy_overrides(conn: sqlite3.Connection, uid: int, data: SourceData, ids: _Ids) -> None:
    for o in data.overrides:
        recurring_repo.upsert_override(
            conn,
            uid,
            NewRecurringOverride(
                rule_id=ids.rules[o.rule_id],
                occurrence_date=o.occurrence_date,
                state=o.state,
                amount_override=o.amount_override,
                description_override=o.description_override,
                date_override=o.date_override,
            ),
        )


def _copy_planned(
    conn: sqlite3.Connection, uid: int, data: SourceData, ids: _Ids
) -> dict[int, int]:
    return {
        p.id: planned_repo.create(
            conn,
            uid,
            NewPlannedTransaction(
                operation_date=p.operation_date,
                category_id=ids.categories[p.category_id],
                account_id=ids.accounts[p.account_id],
                amount=p.amount,
                description=p.description,
                dest_account_id=_optional(ids.accounts, p.dest_account_id),
                recurring_rule_id=_optional(ids.rules, p.recurring_rule_id),
                occurrence_date=p.occurrence_date,
            ),
        ).id
        for p in data.planned
    }


def _copy_transactions(
    conn: sqlite3.Connection, uid: int, data: SourceData, ids: _Ids
) -> dict[int, int]:
    return {
        t.id: transactions_repo.create(
            conn,
            uid,
            NewTransaction(
                operation_date=t.operation_date,
                category_id=ids.categories[t.category_id],
                account_id=ids.accounts[t.account_id],
                amount=t.amount,
                description=t.description,
                dest_account_id=_optional(ids.accounts, t.dest_account_id),
                promoted_from_planned_id=_optional(ids.planned, t.promoted_from_planned_id),
                promoted_from_recurring_rule_id=_optional(
                    ids.rules, t.promoted_from_recurring_rule_id
                ),
                promoted_from_recurring_date=t.promoted_from_recurring_date,
            ),
        ).id
        for t in data.transactions
    }


def _copy_budgets(conn: sqlite3.Connection, uid: int, data: SourceData, ids: _Ids) -> None:
    for d in data.defaults:
        budgets_repo.set_default(
            conn, uid, NewBudgetDefault(category_id=ids.categories[d.category_id], amount=d.amount)
        )
    for r in data.recurring_budgets:
        budgets_repo.set_recurring(
            conn,
            uid,
            NewBudgetRecurringOverride(
                category_id=ids.categories[r.category_id], month=r.month, amount=r.amount
            ),
        )
    for o in data.one_off_budgets:
        budgets_repo.set_one_off(
            conn,
            uid,
            NewBudgetOneOffOverride(
                category_id=ids.categories[o.category_id],
                year=o.year,
                month=o.month,
                amount=o.amount,
            ),
        )


def _copy_snapshots(conn: sqlite3.Connection, uid: int, data: SourceData, ids: _Ids) -> None:
    for s in data.snapshots:
        snapshots_repo.create(
            conn,
            uid,
            NewAccountSnapshot(
                account_id=ids.accounts[s.account_id],
                balance=s.balance,
                note=s.note,
                taken_at=s.taken_at,
            ),
        )


def _copy_preference(conn: sqlite3.Connection, uid: int, data: SourceData, ids: _Ids) -> None:
    anchor = data.anchor_category_id
    if anchor is None or anchor not in ids.categories:
        return
    if preferences_repo.get(conn, uid, PREF_INCOME_ANCHOR_CATEGORY_ID) is not None:
        return  # the target's own preference wins
    preferences_repo.upsert(conn, uid, PREF_INCOME_ANCHOR_CATEGORY_ID, str(ids.categories[anchor]))


def _archive_budgets(conn: sqlite3.Connection, uid: int, data: SourceData, ids: _Ids) -> None:
    for d in data.defaults:
        if d.deleted_at is not None:
            budgets_repo.clear_default(conn, uid, ids.categories[d.category_id])
    for rb in data.recurring_budgets:
        if rb.deleted_at is not None:
            budgets_repo.clear_recurring(conn, uid, ids.categories[rb.category_id], rb.month)
    for ob in data.one_off_budgets:
        if ob.deleted_at is not None:
            budgets_repo.clear_one_off(conn, uid, ids.categories[ob.category_id], ob.year, ob.month)


def _archive_activity(conn: sqlite3.Connection, uid: int, data: SourceData, ids: _Ids) -> None:
    for t in data.transactions:
        if t.deleted_at is not None:
            transactions_repo.soft_delete(conn, uid, ids.transactions[t.id])
    for p in data.planned:
        if p.deleted_at is not None:
            planned_repo.soft_delete(conn, uid, ids.planned[p.id])
    for r in data.rules:
        if r.deleted_at is not None:
            recurring_repo.soft_delete_rule(conn, uid, ids.rules[r.id])


def _archive_catalogue(conn: sqlite3.Connection, uid: int, data: SourceData, ids: _Ids) -> None:
    for c in data.categories:
        if c.deleted_at is not None and not _is_seeded_system(c):
            categories_repo.soft_delete(conn, uid, ids.categories[c.id])
    for a in data.accounts:
        if a.deleted_at is not None:
            accounts_repo.soft_delete(conn, uid, ids.accounts[a.id])


def _apply_soft_deletes(conn: sqlite3.Connection, uid: int, data: SourceData, ids: _Ids) -> None:
    """Re-archive the rows that were soft-deleted in the source (after every link exists)."""
    _archive_budgets(conn, uid, data, ids)
    _archive_activity(conn, uid, data, ids)
    _archive_catalogue(conn, uid, data, ids)


def copy_user_data(conn: sqlite3.Connection, uid: int, data: SourceData) -> None:
    """Copy ``data`` to ``uid``. The caller owns the transaction (and the empty check)."""
    accounts = _copy_accounts(conn, uid, data)
    categories = _copy_categories(conn, uid, data)
    ids = _Ids(accounts, categories, {}, {}, {})
    ids.rules.update(_copy_rules(conn, uid, data, ids))
    _copy_overrides(conn, uid, data, ids)
    ids.planned.update(_copy_planned(conn, uid, data, ids))
    ids.transactions.update(_copy_transactions(conn, uid, data, ids))
    for p in data.planned:
        if p.promoted_to_txn_id is not None and p.promoted_to_txn_id in ids.transactions:
            planned_repo.stamp_promotion(
                conn, uid, ids.planned[p.id], ids.transactions[p.promoted_to_txn_id]
            )
    _copy_budgets(conn, uid, data, ids)
    _copy_snapshots(conn, uid, data, ids)
    _copy_preference(conn, uid, data, ids)
    _apply_soft_deletes(conn, uid, data, ids)


def _settings_for(path: Path) -> Settings:
    return Settings(_env_file=None, env="test", database_url=f"{_SQLITE_SCHEME}{path.as_posix()}")


def _resolve_source_user(conn: sqlite3.Connection, requested: int | None) -> int:
    live = [u.id for u in users_repo.list_live(conn)]
    if requested is not None:
        if requested not in live:
            raise DemoSeedError(f"no live user with id {requested} in the source")
        return requested
    if len(live) != 1:
        raise DemoSeedError(
            f"source has {len(live)} live users; pick one with --source-user-id (ids: {live})"
        )
    return live[0]


def _migrated_source_copy(source: Path, workdir: Path) -> sqlite3.Connection:
    """Copy ``source`` into ``workdir`` and migrate the copy; the original is never opened."""
    copy = workdir / "source.sqlite"
    shutil.copyfile(source, copy)
    conn = get_connection(_settings_for(copy))
    try:
        apply_migrations(conn)
    except JOB_ERRORS:
        conn.close()
        raise
    return conn


def _require_head_schema(conn: sqlite3.Connection) -> None:
    missing = {m.version for m in discover()} - set(applied_versions(conn))
    if missing:
        raise DemoSeedError(
            f"target database is not at the current schema (pending: {sorted(missing)}); "
            "run the migrations first"
        )


def _check_paths(db: Path, source: Path) -> None:
    if db.resolve() == PROD_DB_PATH:
        raise DemoSeedError("refusing to write to the repo's production database file")
    if not db.is_file():
        raise DemoSeedError(f"database file not found: {db}")
    if not source.is_file():
        raise DemoSeedError(f"source file not found: {source}")
    if db.resolve() == source.resolve():
        raise DemoSeedError("--db and --source are the same file")


def seed_demo_user(
    *, db: Path, source: Path, email: str, dry_run: bool, source_user_id: int | None = None
) -> dict[str, int]:
    """Copy the source user's data to the live user with ``email``; return per-table counts."""
    _check_paths(db, source)
    with tempfile.TemporaryDirectory(prefix="demo-seed-") as workdir:
        src_conn = _migrated_source_copy(source, Path(workdir))
        try:
            data = load_source(src_conn, _resolve_source_user(src_conn, source_user_id))
        finally:
            src_conn.close()
    counts = source_counts(data)
    conn = get_connection(_settings_for(db))
    try:
        _require_head_schema(conn)
        with db_transaction(conn):
            user = auth_users_repo.find_live_by_email(conn, email)
            if user is None:
                raise DemoSeedError(f"no live user with email {email!r}")
            require_empty(conn, user.id)
            if not dry_run:
                copy_user_data(conn, user.id, data)
    finally:
        conn.close()
    return counts


def _arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="demo_seed",
        description="Copy one user's data from a source DB to an existing, empty user.",
    )
    parser.add_argument(_DB_FLAG, required=True, type=Path, help="Target SQLite DB (no default).")
    parser.add_argument("--source", required=True, type=Path, help="Source SQLite DB (read only).")
    parser.add_argument("--email", required=True, help="Email of the live target user.")
    parser.add_argument("--source-user-id", type=int, help="Source user when it has several.")
    parser.add_argument("--dry-run", action="store_true", help="Print the counts; write nothing.")
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    args = _arg_parser().parse_args(argv)
    out, err = stdout or sys.stdout, stderr or sys.stderr
    try:
        counts = seed_demo_user(
            db=args.db,
            source=args.source,
            email=args.email,
            dry_run=args.dry_run,
            source_user_id=args.source_user_id,
        )
    except (DemoSeedError, sqlite3.Error, OSError, LookupError, KeyError) as exc:
        err.write(f"demo_seed: {exc}\n")
        return 1
    verb = "would copy" if args.dry_run else "copied"
    out.write(f"{verb} for {args.email}:\n")
    for table, n in counts.items():
        out.write(f"  {table}: {n}\n")
    return 0


if __name__ == "__main__":  # pragma: no cover - module entry point, runs via `just seed-demo-user`
    sys.exit(main())
