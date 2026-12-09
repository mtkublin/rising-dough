"""T-MT04: ``budget_planner.db.demo_seed`` copies one user's data to an existing empty user."""

from __future__ import annotations

import hashlib
import io
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import closing
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from budget_planner import clock
from budget_planner.config import Settings
from budget_planner.db import demo_seed
from budget_planner.db.connection import get_connection
from budget_planner.domain.accounts import NewAccount
from budget_planner.domain.budgets import (
    NewBudgetDefault,
    NewBudgetOneOffOverride,
    NewBudgetRecurringOverride,
)
from budget_planner.domain.categories import NewCategory
from budget_planner.domain.enums import Cadence, Direction, OverrideState
from budget_planner.domain.planned import NewPlannedTransaction
from budget_planner.domain.preferences import PREF_INCOME_ANCHOR_CATEGORY_ID
from budget_planner.domain.recurring import (
    AmountFormula,
    FormulaTerm,
    NewRecurringOverride,
    NewRecurringRule,
)
from budget_planner.domain.snapshots import NewAccountSnapshot
from budget_planner.domain.transactions import NewTransaction
from budget_planner.repositories import (
    accounts as accounts_repo,
    budgets as budgets_repo,
    categories as categories_repo,
    planned as planned_repo,
    preferences as preferences_repo,
    recurring as recurring_repo,
    snapshots as snapshots_repo,
    transactions as transactions_repo,
    users as users_repo,
)
from tests.auth_support import FAKE_HASHER
from tests.db_template import copy_template, sqlite_url

REPO_DEMO = Path(__file__).resolve().parents[3] / "data" / "demo.sqlite"
SOURCE_USER = 1
EMAIL = "demo@example.test"

#: Every table the empty-user check guards (plus ``audit_log`` and the preferences row).
ALL_TABLES = (*demo_seed.TABLES, "user_preferences", "audit_log", "users")


def _open(path: Path) -> sqlite3.Connection:
    return get_connection(Settings(_env_file=None, database_url=sqlite_url(path)))


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


_COUNT_ALL = {
    "accounts": "SELECT COUNT(*) FROM accounts",
    "categories": "SELECT COUNT(*) FROM categories",
    "transactions": "SELECT COUNT(*) FROM transactions",
    "planned_transactions": "SELECT COUNT(*) FROM planned_transactions",
    "recurring_rules": "SELECT COUNT(*) FROM recurring_rules",
    "recurring_rule_overrides": "SELECT COUNT(*) FROM recurring_rule_overrides",
    "budget_defaults": "SELECT COUNT(*) FROM budget_defaults",
    "budget_recurring_overrides": "SELECT COUNT(*) FROM budget_recurring_overrides",
    "budget_one_off_overrides": "SELECT COUNT(*) FROM budget_one_off_overrides",
    "account_snapshots": "SELECT COUNT(*) FROM account_snapshots",
    "user_preferences": "SELECT COUNT(*) FROM user_preferences",
    "audit_log": "SELECT COUNT(*) FROM audit_log",
    "users": "SELECT COUNT(*) FROM users",
}
_COUNT_OWNED = {
    "accounts": "SELECT COUNT(*) FROM accounts WHERE user_id = ?",
    "categories": "SELECT COUNT(*) FROM categories WHERE user_id = ?",
    "transactions": "SELECT COUNT(*) FROM transactions WHERE user_id = ?",
    "planned_transactions": "SELECT COUNT(*) FROM planned_transactions WHERE user_id = ?",
    "recurring_rules": "SELECT COUNT(*) FROM recurring_rules WHERE user_id = ?",
    "budget_defaults": "SELECT COUNT(*) FROM budget_defaults WHERE user_id = ?",
    "budget_recurring_overrides": (
        "SELECT COUNT(*) FROM budget_recurring_overrides WHERE user_id = ?"
    ),
    "budget_one_off_overrides": ("SELECT COUNT(*) FROM budget_one_off_overrides WHERE user_id = ?"),
    "user_preferences": "SELECT COUNT(*) FROM user_preferences WHERE user_id = ?",
    "recurring_rule_overrides": (
        "SELECT COUNT(*) FROM recurring_rule_overrides o "
        "JOIN recurring_rules r ON r.id = o.rule_id WHERE r.user_id = ?"
    ),
    "account_snapshots": (
        "SELECT COUNT(*) FROM account_snapshots s JOIN accounts a ON a.id = s.account_id "
        "WHERE a.user_id = ?"
    ),
}
_ROWS_OWNED = {
    "accounts": "SELECT * FROM accounts WHERE user_id = ? ORDER BY id",
    "categories": "SELECT * FROM categories WHERE user_id = ? ORDER BY id",
    "transactions": "SELECT * FROM transactions WHERE user_id = ? ORDER BY id",
    "planned_transactions": "SELECT * FROM planned_transactions WHERE user_id = ? ORDER BY id",
    "recurring_rules": "SELECT * FROM recurring_rules WHERE user_id = ? ORDER BY id",
    "budget_defaults": "SELECT * FROM budget_defaults WHERE user_id = ? ORDER BY id",
    "budget_recurring_overrides": (
        "SELECT * FROM budget_recurring_overrides WHERE user_id = ? ORDER BY id"
    ),
    "budget_one_off_overrides": (
        "SELECT * FROM budget_one_off_overrides WHERE user_id = ? ORDER BY id"
    ),
    "user_preferences": "SELECT * FROM user_preferences WHERE user_id = ? ORDER BY id",
    "audit_log": "SELECT * FROM audit_log WHERE user_id = ? ORDER BY id",
}
_MAX_ID = {
    "accounts": "SELECT MAX(id) FROM accounts WHERE user_id = ?",
    "categories": "SELECT MAX(id) FROM categories WHERE user_id = ?",
    "transactions": "SELECT MAX(id) FROM transactions WHERE user_id = ?",
    "planned_transactions": "SELECT MAX(id) FROM planned_transactions WHERE user_id = ?",
    "recurring_rules": "SELECT MAX(id) FROM recurring_rules WHERE user_id = ?",
}


def _table_counts(conn: sqlite3.Connection) -> dict[str, int]:
    return {t: int(conn.execute(q).fetchone()[0]) for t, q in _COUNT_ALL.items()}


def _user_counts(conn: sqlite3.Connection, user_id: int) -> dict[str, int]:
    """Raw per-table row counts owned by ``user_id`` (overrides and snapshots via their parent)."""
    return {t: int(conn.execute(q, (user_id,)).fetchone()[0]) for t, q in _COUNT_OWNED.items()}


def _create_user(conn: sqlite3.Connection, name: str, email: str) -> int:
    user = users_repo.create_user(
        conn,
        data=users_repo.NewUser(
            name=name,
            email=email,
            password_hash=FAKE_HASHER.hash("pw"),
            is_admin=False,
            must_change_password=False,
        ),
    )
    return user.id


def _populate_source(conn: sqlite3.Connection) -> None:
    """User 1: 2 accounts, 3 own categories (one archived), rule + formula + override, data."""
    uid = SOURCE_USER
    bank = accounts_repo.create(
        conn, uid, NewAccount(name="Bank", currency="PLN", opening_balance=1_000_00, type="bank")
    )
    card = accounts_repo.create(
        conn,
        uid,
        NewAccount(
            name="Card",
            currency="PLN",
            type="credit_card",
            is_liability=True,
            credit_limit_minor=500_00,
        ),
    )
    salary = categories_repo.create(
        conn, uid, NewCategory(name="Salary", direction=Direction.INCOME, color="#aabbcc")
    )
    food = categories_repo.create(conn, uid, NewCategory(name="Food", direction=Direction.EXPENSE))
    old = categories_repo.create(conn, uid, NewCategory(name="Old", direction=Direction.EXPENSE))
    transit = categories_repo.find_by_name(conn, uid, "Transit")
    assert transit is not None
    rule = recurring_repo.create_rule(
        conn,
        uid,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=date(2026, 1, 5),
            category_id=food.id,
            account_id=bank.id,
            default_amount=1,
            amount_formula=AmountFormula(
                terms=(
                    FormulaTerm(sign="+", coefficient_bps=1200, source_category_ids=(salary.id,)),
                )
            ),
            day_of_month=5,
        ),
    )
    recurring_repo.upsert_override(
        conn,
        uid,
        NewRecurringOverride(
            rule_id=rule.id,
            occurrence_date=date(2026, 2, 5),
            state=OverrideState.OVERRIDDEN,
            amount_override=777,
            description_override="Feb special",
        ),
    )
    plan = planned_repo.create(
        conn,
        uid,
        NewPlannedTransaction(
            operation_date=date(2026, 3, 1),
            category_id=food.id,
            account_id=bank.id,
            amount=321,
            description="Planned shop",
        ),
    )
    transactions_repo.create(
        conn,
        uid,
        NewTransaction(
            operation_date=date(2026, 1, 31),
            category_id=salary.id,
            account_id=bank.id,
            amount=5_000_00,
            description="January pay",
        ),
    )
    shop = transactions_repo.create(
        conn,
        uid,
        NewTransaction(
            operation_date=date(2026, 2, 3),
            category_id=food.id,
            account_id=bank.id,
            amount=12_34,
            description="Groceries",
            promoted_from_planned_id=plan.id,
        ),
    )
    planned_repo.stamp_promotion(conn, uid, plan.id, shop.id)
    transactions_repo.create(
        conn,
        uid,
        NewTransaction(
            operation_date=date(2026, 2, 4),
            category_id=transit.id,
            account_id=bank.id,
            dest_account_id=card.id,
            amount=100_00,
            description="Pay card",
        ),
    )
    gone = transactions_repo.create(
        conn,
        uid,
        NewTransaction(
            operation_date=date(2026, 2, 5),
            category_id=old.id,
            account_id=card.id,
            amount=9_99,
            description="Deleted one",
        ),
    )
    transactions_repo.soft_delete(conn, uid, gone.id)
    categories_repo.soft_delete(conn, uid, old.id)
    budgets_repo.set_default(conn, uid, NewBudgetDefault(category_id=food.id, amount=400_00))
    budgets_repo.set_recurring(
        conn, uid, NewBudgetRecurringOverride(category_id=food.id, month=12, amount=600_00)
    )
    budgets_repo.set_one_off(
        conn, uid, NewBudgetOneOffOverride(category_id=food.id, year=2026, month=3, amount=450_00)
    )
    snapshots_repo.create(conn, uid, NewAccountSnapshot(account_id=bank.id, balance=4_321_00))
    preferences_repo.upsert(conn, uid, PREF_INCOME_ANCHOR_CATEGORY_ID, str(salary.id))


@pytest.fixture
def source_db(migrated_template: Path, tmp_path: Path) -> Path:
    path = copy_template(migrated_template, tmp_path / "source.sqlite")
    with closing(_open(path)) as conn:
        _populate_source(conn)
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    return path


@pytest.fixture
def target_db(migrated_template: Path, tmp_path: Path) -> Path:
    return copy_template(migrated_template, tmp_path / "target.sqlite")


@pytest.fixture
def target(target_db: Path) -> Iterator[sqlite3.Connection]:
    conn = _open(target_db)
    try:
        yield conn
    finally:
        conn.close()


def _run(db: Path, source: Path, *extra: str, email: str = EMAIL) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = demo_seed.main(
        ["--db", str(db), "--source", str(source), "--email", email, *extra],
        stdout=out,
        stderr=err,
    )
    return code, out.getvalue(), err.getvalue()


def _fingerprint(conn: sqlite3.Connection, user_id: int) -> list[tuple[object, ...]]:
    """Every row the user owns, as plain tuples (for the byte-for-byte comparison)."""
    return [(t, *tuple(r)) for t, q in _ROWS_OWNED.items() for r in conn.execute(q, (user_id,))]


# --- copy ---------------------------------------------------------------------


def test_copy_matches_source_per_table_and_values(
    source_db: Path, target_db: Path, target: sqlite3.Connection
) -> None:
    demo_id = _create_user(target, "Demo", EMAIL)
    other_id = _create_user(target, "Other", "other@example.test")
    accounts_repo.create(target, other_id, NewAccount(name="Mine", currency="PLN"))
    other_before = _fingerprint(target, other_id)
    source_sha = _sha(source_db)

    code, out, err = _run(target_db, source_db)

    assert (code, err) == (0, "")
    assert "copied for demo@example.test" in out
    assert _sha(source_db) == source_sha
    with closing(_open(source_db)) as src:
        src_counts = _user_counts(src, SOURCE_USER)
    assert _user_counts(target, demo_id) == {**src_counts, "user_preferences": 1}
    assert src_counts["transactions"] == 4 and src_counts["categories"] == 5
    assert _fingerprint(target, other_id) == other_before

    row = target.execute(
        "SELECT t.amount, t.operation_date, a.name AS account, c.name AS category, "
        "c.direction, d.name AS dest "
        "FROM transactions t JOIN accounts a ON a.id = t.account_id "
        "JOIN categories c ON c.id = t.category_id "
        "LEFT JOIN accounts d ON d.id = t.dest_account_id "
        "WHERE t.user_id = ? AND t.description = 'Pay card'",
        (demo_id,),
    ).fetchone()
    assert tuple(row) == (100_00, "2026-02-04", "Bank", "Transit", "transit", "Card")
    shop = target.execute(
        "SELECT t.amount, t.operation_date, a.name, c.name, c.direction, t.deleted_at "
        "FROM transactions t JOIN accounts a ON a.id = t.account_id "
        "JOIN categories c ON c.id = t.category_id "
        "WHERE t.user_id = ? AND t.description = 'Groceries'",
        (demo_id,),
    ).fetchone()
    assert tuple(shop) == (12_34, "2026-02-03", "Bank", "Food", "expense", None)
    deleted = target.execute(
        "SELECT deleted_at IS NOT NULL FROM transactions "
        "WHERE user_id = ? AND description = 'Deleted one'",
        (demo_id,),
    ).fetchone()
    assert deleted[0] == 1


def test_copy_remaps_every_foreign_key_to_the_target_rows(
    source_db: Path, target_db: Path, target: sqlite3.Connection
) -> None:
    demo_id = _create_user(target, "Demo", EMAIL)
    assert _run(target_db, source_db)[0] == 0

    own_cat = {
        r["name"]: r["id"]
        for r in target.execute("SELECT id, name FROM categories WHERE user_id = ?", (demo_id,))
    }
    own_acc = {
        r["name"]: r["id"]
        for r in target.execute("SELECT id, name FROM accounts WHERE user_id = ?", (demo_id,))
    }
    # the two system categories are the user's own, not duplicated
    assert sorted(n for n in own_cat if n in {"Transit", "Reconciliation"}) == [
        "Reconciliation",
        "Transit",
    ]
    assert len(own_cat) == 5
    rule = target.execute(
        "SELECT id, account_id, category_id, amount_formula, next_due FROM recurring_rules "
        "WHERE user_id = ?",
        (demo_id,),
    ).fetchone()
    assert (rule["account_id"], rule["category_id"]) == (own_acc["Bank"], own_cat["Food"])
    assert f'"source_category_ids":[{own_cat["Salary"]}]' in rule["amount_formula"].replace(" ", "")
    with closing(_open(source_db)) as src:
        src_rule = src.execute("SELECT next_due FROM recurring_rules").fetchone()
    assert rule["next_due"] == src_rule["next_due"]
    override = target.execute(
        "SELECT rule_id, amount_override, description_override FROM recurring_rule_overrides"
    ).fetchall()
    assert [tuple(o) for o in override if o["rule_id"] == rule["id"]] == [
        (rule["id"], 777, "Feb special")
    ]
    planned = target.execute(
        "SELECT p.id, p.promoted_to_txn_id, t.id AS tid, t.promoted_from_planned_id "
        "FROM planned_transactions p LEFT JOIN transactions t ON t.id = p.promoted_to_txn_id "
        "WHERE p.user_id = ?",
        (demo_id,),
    ).fetchone()
    assert planned["promoted_to_txn_id"] == planned["tid"] is not None
    assert planned["promoted_from_planned_id"] == planned["id"]
    pref = preferences_repo.get(target, demo_id, PREF_INCOME_ANCHOR_CATEGORY_ID)
    assert pref is not None and pref.value == str(own_cat["Salary"])
    budget = target.execute(
        "SELECT category_id, amount FROM budget_defaults WHERE user_id = ?", (demo_id,)
    ).fetchone()
    assert tuple(budget) == (own_cat["Food"], 400_00)
    snap = target.execute(
        "SELECT s.account_id, s.balance FROM account_snapshots s "
        "JOIN accounts a ON a.id = s.account_id WHERE a.user_id = ?",
        (demo_id,),
    ).fetchone()
    assert tuple(snap) == (own_acc["Bank"], 4_321_00)
    taken = target.execute(
        "SELECT s.taken_at FROM account_snapshots s JOIN accounts a ON a.id = s.account_id "
        "WHERE a.user_id = ?",
        (demo_id,),
    ).fetchone()[0]
    with closing(_open(source_db)) as src:
        assert taken == src.execute("SELECT taken_at FROM account_snapshots").fetchone()[0]


def test_copy_writes_audit_rows_for_the_target_user(
    source_db: Path, target_db: Path, target: sqlite3.Connection
) -> None:
    demo_id = _create_user(target, "Demo", EMAIL)
    before = target.execute(
        "SELECT COUNT(*) FROM audit_log WHERE user_id = ?", (demo_id,)
    ).fetchone()[0]
    assert _run(target_db, source_db)[0] == 0
    kinds = {
        r["entity_type"]
        for r in target.execute(
            "SELECT DISTINCT entity_type FROM audit_log WHERE user_id = ? AND operation = 'create'",
            (demo_id,),
        )
    }
    assert {"account", "category", "transaction", "planned_transaction"} <= kinds
    created_txns = target.execute(
        "SELECT COUNT(*) FROM audit_log WHERE user_id = ? AND entity_type = 'transaction' "
        "AND operation = 'create'",
        (demo_id,),
    ).fetchone()[0]
    assert created_txns == 4
    assert (
        target.execute("SELECT COUNT(*) FROM audit_log WHERE user_id = ?", (demo_id,)).fetchone()[0]
        > before
    )


def test_preference_the_target_already_has_is_kept(
    source_db: Path, target_db: Path, target: sqlite3.Connection
) -> None:
    demo_id = _create_user(target, "Demo", EMAIL)
    preferences_repo.upsert(target, demo_id, PREF_INCOME_ANCHOR_CATEGORY_ID, "424242")
    assert _run(target_db, source_db)[0] == 0
    rows = target.execute(
        "SELECT key, value FROM user_preferences WHERE user_id = ?", (demo_id,)
    ).fetchall()
    assert [tuple(r) for r in rows] == [(PREF_INCOME_ANCHOR_CATEGORY_ID, "424242")]


def test_fresh_user_with_and_without_a_preferences_row_passes(
    source_db: Path, target_db: Path, target: sqlite3.Connection
) -> None:
    plain = _create_user(target, "Plain", "plain@example.test")
    with_pref = _create_user(target, "WithPref", "pref@example.test")
    preferences_repo.upsert(target, with_pref, "other_key", "1")
    for uid, email in ((plain, "plain@example.test"), (with_pref, "pref@example.test")):
        code, _out, err = _run(target_db, source_db, email=email)
        assert (code, err) == (0, "")
        assert _user_counts(target, uid)["transactions"] == 4
    assert _user_counts(target, with_pref)["user_preferences"] == 2


# --- dry run ------------------------------------------------------------------


def test_dry_run_prints_counts_and_writes_nothing(
    source_db: Path, target_db: Path, target: sqlite3.Connection
) -> None:
    _create_user(target, "Demo", EMAIL)
    before = _table_counts(target)
    code, out, err = _run(target_db, source_db, "--dry-run")
    assert (code, err) == (0, "")
    assert out.splitlines() == [
        "would copy for demo@example.test:",
        "  accounts: 2",
        "  categories: 3",
        "  transactions: 4",
        "  planned_transactions: 1",
        "  recurring_rules: 1",
        "  recurring_rule_overrides: 1",
        "  budget_defaults: 1",
        "  budget_recurring_overrides: 1",
        "  budget_one_off_overrides: 1",
        "  account_snapshots: 1",
        "  user_preferences: 1",
    ]
    assert _table_counts(target) == before


def test_dry_run_still_runs_the_empty_user_check(
    source_db: Path, target_db: Path, target: sqlite3.Connection
) -> None:
    uid = _create_user(target, "Demo", EMAIL)
    accounts_repo.create(target, uid, NewAccount(name="Mine", currency="PLN"))
    code, _out, err = _run(target_db, source_db, "--dry-run")
    assert code == 1
    assert "accounts=1" in err


# --- empty-user safeguard -----------------------------------------------------

Setup = Callable[[sqlite3.Connection, int], object]


def _acc(conn: sqlite3.Connection, uid: int) -> int:
    return accounts_repo.create(conn, uid, NewAccount(name="A", currency="PLN")).id


def _cat(conn: sqlite3.Connection, uid: int) -> int:
    return categories_repo.create(conn, uid, NewCategory(name="C", direction=Direction.EXPENSE)).id


def _rule(conn: sqlite3.Connection, uid: int) -> int:
    return recurring_repo.create_rule(
        conn,
        uid,
        NewRecurringRule(
            cadence=Cadence.MONTHLY,
            start_date=date(2026, 1, 5),
            category_id=_cat(conn, uid),
            account_id=_acc(conn, uid),
            default_amount=100,
            day_of_month=5,
        ),
    ).id


def _txn(conn: sqlite3.Connection, uid: int) -> int:
    return transactions_repo.create(
        conn,
        uid,
        NewTransaction(
            operation_date=date(2026, 1, 2),
            category_id=_cat(conn, uid),
            account_id=_acc(conn, uid),
            amount=5,
        ),
    ).id


def _planned(conn: sqlite3.Connection, uid: int) -> int:
    return planned_repo.create(
        conn,
        uid,
        NewPlannedTransaction(
            operation_date=date(2026, 1, 2),
            category_id=_cat(conn, uid),
            account_id=_acc(conn, uid),
            amount=5,
        ),
    ).id


def _override(conn: sqlite3.Connection, uid: int) -> None:
    recurring_repo.upsert_override(
        conn,
        uid,
        NewRecurringOverride(
            rule_id=_rule(conn, uid),
            occurrence_date=date(2026, 2, 5),
            state=OverrideState.SKIPPED,
        ),
    )


def _snapshot(conn: sqlite3.Connection, uid: int) -> None:
    snapshots_repo.create(conn, uid, NewAccountSnapshot(account_id=_acc(conn, uid), balance=7))


def _budget_default(conn: sqlite3.Connection, uid: int) -> None:
    budgets_repo.set_default(conn, uid, NewBudgetDefault(category_id=_cat(conn, uid), amount=1))


def _budget_recurring(conn: sqlite3.Connection, uid: int) -> None:
    budgets_repo.set_recurring(
        conn, uid, NewBudgetRecurringOverride(category_id=_cat(conn, uid), month=3, amount=1)
    )


def _budget_one_off(conn: sqlite3.Connection, uid: int) -> None:
    budgets_repo.set_one_off(
        conn,
        uid,
        NewBudgetOneOffOverride(category_id=_cat(conn, uid), year=2026, month=3, amount=1),
    )


def _last_id(conn: sqlite3.Connection, uid: int, table: str) -> int:
    return int(conn.execute(_MAX_ID[table], (uid,)).fetchone()[0])


def _archive_account(conn: sqlite3.Connection, uid: int) -> None:
    accounts_repo.soft_delete(conn, uid, _last_id(conn, uid, "accounts"))


def _archive_category(conn: sqlite3.Connection, uid: int) -> None:
    categories_repo.soft_delete(conn, uid, _last_id(conn, uid, "categories"))


def _archive_txn(conn: sqlite3.Connection, uid: int) -> None:
    transactions_repo.soft_delete(conn, uid, _last_id(conn, uid, "transactions"))


def _archive_planned(conn: sqlite3.Connection, uid: int) -> None:
    planned_repo.soft_delete(conn, uid, _last_id(conn, uid, "planned_transactions"))


def _archive_rule(conn: sqlite3.Connection, uid: int) -> None:
    recurring_repo.soft_delete_rule(conn, uid, _last_id(conn, uid, "recurring_rules"))


def _archive_default(conn: sqlite3.Connection, uid: int) -> None:
    budgets_repo.clear_default(conn, uid, _last_id(conn, uid, "categories"))


def _archive_recurring_budget(conn: sqlite3.Connection, uid: int) -> None:
    budgets_repo.clear_recurring(conn, uid, _last_id(conn, uid, "categories"), 3)


def _archive_one_off(conn: sqlite3.Connection, uid: int) -> None:
    budgets_repo.clear_one_off(conn, uid, _last_id(conn, uid, "categories"), 2026, 3)


#: table -> (setup that leaves one live row in that table, archive step or None)
GUARDED: dict[str, tuple[Setup, Setup | None]] = {
    "accounts": (_acc, _archive_account),
    "categories": (_cat, _archive_category),
    "transactions": (_txn, _archive_txn),
    "planned_transactions": (_planned, _archive_planned),
    "recurring_rules": (_rule, _archive_rule),
    "recurring_rule_overrides": (_override, None),
    "budget_defaults": (_budget_default, _archive_default),
    "budget_recurring_overrides": (_budget_recurring, _archive_recurring_budget),
    "budget_one_off_overrides": (_budget_one_off, _archive_one_off),
    "account_snapshots": (_snapshot, None),
}


def test_guarded_tables_are_all_covered() -> None:
    assert tuple(GUARDED) == demo_seed.TABLES


@pytest.mark.parametrize("archived", [False, True], ids=["live", "soft-deleted"])
@pytest.mark.parametrize("table", list(GUARDED))
def test_target_owning_one_row_is_refused_and_nothing_is_written(
    table: str, archived: bool, source_db: Path, target_db: Path, target: sqlite3.Connection
) -> None:
    setup, archive = GUARDED[table]
    if archived and archive is None:
        pytest.skip("rows of this table cannot be soft-deleted on their own")
    uid = _create_user(target, "Demo", EMAIL)
    setup(target, uid)
    if archived and archive is not None:
        archive(target, uid)
    before = _table_counts(target)

    code, out, err = _run(target_db, source_db)

    assert (code, out) == (1, "")
    assert f"{table}=1" in err
    assert _table_counts(target) == before


def test_refusal_names_every_table_with_its_count(
    source_db: Path, target_db: Path, target: sqlite3.Connection
) -> None:
    uid = _create_user(target, "Demo", EMAIL)
    _txn(target, uid)
    code, _out, err = _run(target_db, source_db)
    assert code == 1
    assert err == (
        "demo_seed: target user already owns data "
        "(accounts=1, categories=1, transactions=1); nothing written\n"
    )


def test_second_run_is_refused(
    source_db: Path, target_db: Path, target: sqlite3.Connection
) -> None:
    _create_user(target, "Demo", EMAIL)
    assert _run(target_db, source_db)[0] == 0
    after_first = _table_counts(target)
    code, _out, err = _run(target_db, source_db)
    assert code == 1 and "transactions=4" in err
    assert _table_counts(target) == after_first


# --- other refusals -------------------------------------------------------------


def test_unknown_email_is_refused(
    source_db: Path, target_db: Path, target: sqlite3.Connection
) -> None:
    _create_user(target, "Demo", EMAIL)
    before = _table_counts(target)
    code, _out, err = _run(target_db, source_db, email="nobody@example.test")
    assert code == 1
    assert "no live user with email 'nobody@example.test'" in err
    assert _table_counts(target) == before


def test_soft_deleted_user_is_not_a_target(
    source_db: Path, target_db: Path, target: sqlite3.Connection
) -> None:
    uid = _create_user(target, "Gone", EMAIL)
    users_repo.soft_delete(target, uid, actor_user_id=SOURCE_USER)
    code, _out, err = _run(target_db, source_db)
    assert code == 1 and "no live user" in err


def test_the_repo_prod_database_path_is_refused_before_any_connection(source_db: Path) -> None:
    code, out, err = _run(demo_seed.PROD_DB_PATH, source_db)
    assert (code, out) == (1, "")
    assert "production database" in err


def test_target_behind_the_current_schema_is_refused(
    source_db: Path, target_db: Path, target: sqlite3.Connection
) -> None:
    _create_user(target, "Demo", EMAIL)
    target.execute(
        "DELETE FROM schema_migrations WHERE version = (SELECT MAX(version) FROM schema_migrations)"
    )
    code, _out, err = _run(target_db, source_db)
    assert code == 1 and "not at the current schema" in err


def test_source_with_several_users_needs_an_explicit_choice(
    source_db: Path, target_db: Path, target: sqlite3.Connection
) -> None:
    _create_user(target, "Demo", EMAIL)
    with closing(_open(source_db)) as src:
        second = _create_user(src, "Second", "second@example.test")
        accounts_repo.create(src, second, NewAccount(name="Second acc", currency="EUR"))
    code, _out, err = _run(target_db, source_db)
    assert code == 1 and "--source-user-id" in err
    code, _out, err = _run(target_db, source_db, "--source-user-id", str(second))
    assert (code, err) == (0, "")
    names = [r[0] for r in target.execute("SELECT name FROM accounts WHERE name = 'Second acc'")]
    assert names == ["Second acc"]


# --- the tracked demo database (schema 0011 -> head) ------------------------------


def test_tracked_demo_database_is_migrated_on_a_copy_and_copied(
    target_db: Path, target: sqlite3.Connection
) -> None:
    demo_id = _create_user(target, "Demo", EMAIL)
    sha = _sha(REPO_DEMO)

    code, _out, err = _run(target_db, REPO_DEMO)

    assert (code, err) == (0, "")
    assert _sha(REPO_DEMO) == sha
    assert _user_counts(target, demo_id) == {
        "accounts": 10,
        "categories": 26,
        "transactions": 616,
        "planned_transactions": 2,
        "recurring_rules": 34,
        "recurring_rule_overrides": 5,
        "budget_defaults": 13,
        "budget_recurring_overrides": 1,
        "budget_one_off_overrides": 26,
        "account_snapshots": 60,
        "user_preferences": 1,
    }
    demo_taken = target.execute(
        "SELECT s.taken_at FROM account_snapshots s JOIN accounts a ON a.id = s.account_id "
        "WHERE a.user_id = ? ORDER BY s.taken_at, s.balance",
        (demo_id,),
    ).fetchall()
    with closing(sqlite3.connect(f"file:{REPO_DEMO}?mode=ro", uri=True)) as raw:
        expected = raw.execute(
            "SELECT taken_at FROM account_snapshots ORDER BY taken_at, balance"
        ).fetchall()
    assert len(demo_taken) == 60
    assert [r[0] for r in demo_taken] == [r[0] for r in expected]
    dangling = target.execute("PRAGMA foreign_key_check").fetchall()
    assert dangling == []


def test_snapshot_create_honours_taken_at_and_defaults_to_the_clock(
    target: sqlite3.Connection,
) -> None:
    uid = _create_user(target, "Demo", EMAIL)
    acc = _acc(target, uid)
    pinned = datetime(2026, 4, 1, tzinfo=UTC)
    kept = snapshots_repo.create(
        target, uid, NewAccountSnapshot(account_id=acc, balance=1, taken_at=pinned)
    )
    now = snapshots_repo.create(target, uid, NewAccountSnapshot(account_id=acc, balance=2))
    assert kept.taken_at == pinned
    assert now.taken_at == clock.utc_now_ms()
