# ADR-0160: Numbered SQL Migrations: Frozen Checksums, FK-Off Rebuilds, No-DROP Rule

- **Status**: Accepted
- **Date**: 2026-12-03
- **Relates to**: [ADR-0071](0071-production-startup-migrations.md)

Retrospective: records the runner contract that lived only in the module docstring.

## Context

- `src/budget_planner/db/migrate.py:1-26` states the policy. `migrations/` holds `0001_schema_meta.sql` onward; `migrations/down/` holds `NNNN_<slug>_down.sql`.
- `migrate.py:98` stores the sha256 of each file; `migrate.py:162` reads applied checksums back from `schema_migrations`.
- `migrate.py:308`: `FK_OFF_MIGRATIONS = frozenset({7, 8, 12})`.
- Startup, backup and N-1 rollout are decided by the production-startup ADR; naming, freeze and rebuild rules were not.

## Decision

1. Files are `migrations/NNNN_<slug>.sql`: four digits, zero-padded, strictly monotonic, no duplicates.
2. Append-only. An applied migration's bytes are frozen: the runner compares the stored sha256 and refuses a changed file.
3. A migration that rebuilds a table with incoming foreign keys registers its version in `FK_OFF_MIGRATIONS`; the runner turns `PRAGMA foreign_keys` off for that body only.
4. No `DROP TABLE` against production data, except the SQLite 12-step rebuild pattern (used by 0007, 0008, 0012).
5. `migrations/down/*_down.sql` are CI forward-smoke proofs of reversibility, not production rollback.
6. The runner uses a connection from `db/connection.get_connection`.

## Consequences

- Editing an applied migration fails fast; the fix is a new migration.
- Adding a rebuild migration means editing `FK_OFF_MIGRATIONS` in the same change.
- Production rollback is a restore from backup, not a down script.

## Alternatives Considered

- **Alembic or another framework.** Rejected: raw SQL, one dialect, a small runner.
- **Editable migrations with a re-apply step.** Rejected: breaks the checksum audit trail.
