-- Companion down migration for `migrations/0022_starter.sql`.
--
-- Forward-smoke-only (see migrations/down/README.md). Drops the index and the
-- four tables; starter rows are not restorable.

DROP TABLE budget_period_baselines;

DROP TABLE starter_state;

DROP INDEX ux_starter_checkins_user_day_live;

DROP TABLE starter_checkins;

DROP TABLE starter_milestones;
