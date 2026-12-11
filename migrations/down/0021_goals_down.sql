-- Companion down migration for `migrations/0021_goals.sql`.
--
-- Forward-smoke-only (see migrations/down/README.md). Drops the indexes and
-- both tables; goal rows are not restorable.

DROP INDEX ix_goal_allocations_user_account_live;

DROP INDEX ix_goal_allocations_user_goal_live;

DROP TABLE goal_allocations;

DROP INDEX ix_goals_user_live_sort;

DROP INDEX ux_goals_user_name_live;

DROP TABLE goals;
