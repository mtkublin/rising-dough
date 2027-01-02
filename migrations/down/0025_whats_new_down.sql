-- Companion down migration for `migrations/0025_whats_new.sql`.
--
-- Forward-smoke-only (see migrations/down/README.md). Drops the table; the
-- seen versions are not restorable.

DROP TABLE whats_new_state;
