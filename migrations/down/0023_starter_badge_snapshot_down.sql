-- Companion down migration for `migrations/0023_starter_badge_snapshot.sql`.
--
-- Forward-smoke-only (see migrations/down/README.md). Drops the snapshot
-- table; snapshots are derived and rebuild on the next page render.

DROP TABLE starter_badge_snapshots;
