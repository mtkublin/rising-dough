# ADR-0190: Starter Badge State Is a Persisted Snapshot Keyed by a Source Fingerprint

- **Status**: Proposed (draft; numbered at merge with `just adr-number`)
- **Date**: 2026-12-13
- **Relates to**: [ADR-0019](0019-soft-delete-and-audit-log.md), [ADR-0022](0022-repository-layer-soft-delete-audit-discipline.md), [ADR-0007](0007-timezone-handling.md)
- **Tasks**: #721 (T-MT94, parent #679), from #684

## Context

Every full page renders the starter badge in the header (state and "fed" dot). Its state needs the whole starter evaluation (`services.starter._evaluate`): accounts, reconciles, recurring rules, planned rows, entries, check-ins, allocations, FX rates, budgets, baselines, goals, milestones and the starter state row. #684 made that cost constant, but it is still about 40 statements on every page. The badge must equal `services.starter.view` in every state.

## Decision

1. **A per-user snapshot table** `starter_badge_snapshots` (migration 0023): `user_id` (primary key), `fingerprint`, `state`, `fed`, `created_at`, `updated_at`. It is derived data and holds no user input; it is written through the shared `OwnedTable` helpers, so each write is audited like `starter_state` (ADR-0019).
2. **The fingerprint covers every input of the evaluation.** One repository statement (`repositories.starter.source_fingerprint`) reads per source table, scoped to the user: the row count, `MAX(id)`, `MAX(updated_at)` and the sum of the `updated_at` epoch seconds (`deleted_at` and `fetched_at` where a table has no `updated_at`; the override columns for recurring overrides; the three columns of `starter_state`). FX rates are global and are read unscoped. The service prefixes the digest with the local day, the base currency and the display timezone, so the snapshot never survives a day or period boundary or a settings change.
3. **Read path** (`services.starter.badge_state`): show-starter preference, fingerprint, snapshot, name: 4 statements. On a mismatch it runs the unchanged `_evaluate` and upserts the snapshot in one `db_transaction`. The fingerprint is read before the evaluation, so a write that lands during it makes the next request recompute.
4. **No write-path invalidation.** Writers do not know the badge exists.

## Rejected alternatives

- **In-process cache at the web edge**: per-process state (G20), lost on restart, and it still needs the fingerprint to stay correct.
- **SQLite triggers that delete the snapshot**: about 50 triggers across 17 tables, an unaudited mutation inside every write, and a schema the down scripts and reviews must track.
- **Invalidation calls in services**: every current and future writer must remember them; one miss makes a stale badge.

## Consequences

- A full page with a warm snapshot adds 4 statements for the badge instead of about 40. The first page after a starter-relevant write, or of a new day, pays the evaluation plus the upsert.
- Each recompute writes one audit row (`starter_badge_snapshot`).
- Limitation: an in-place update stamped with the same millisecond as the newest row of its table, and within the same second as its old stamp, is not detected. With the real clock this needs two writes in one millisecond with a page render between them. Tests that pin the clock and edit rows in place advance the clock between the writes.
- A new input of the starter evaluation must be added to the fingerprint in the same change (the repository docstring lists the tables).
