-- Companion down migration for `migrations/0024_guide.sql`.
--
-- Forward-smoke-only (see migrations/down/README.md). Drops the three guide
-- tables; guide progress is not restorable.

DROP TABLE guide_tours_seen;

DROP TABLE guide_steps;

DROP TABLE guide_state;
