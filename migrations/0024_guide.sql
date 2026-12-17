-- 0024_guide - #331 (ADR-0192 decisions 1 and 3, plan guide).
--
-- `guide_state`: one row per user, guide progress bookkeeping. `status` is the
-- run state; `scope` is the whole guide or one chapter; `version` is the
-- GUIDE_VERSION the user started or finished (starts at 1). Rows are created
-- and audited by the repository.
--
-- `guide_steps`: one row per (user, step); `reason` records why a step is done
-- (derived, skipped), `tasks_json` the ticked sub-tasks. Unique per
-- (user, step).
--
-- `guide_tours_seen`: one row per (user, tour); the set grows with the
-- catalogue, `reset tours` is a row delete.
--
-- Rows hold step ids, statuses and timestamps only, no amounts or names.
--
-- Existing users get a `guide_state` row with `welcome_seen_at` set to the
-- migration time: no welcome pop-up for them (ADR-0192 decision 3).
-- Expand-only (three new tables): N-1 images keep working.

CREATE TABLE guide_state (
    user_id INTEGER PRIMARY KEY REFERENCES users (id),
    status TEXT NOT NULL DEFAULT 'not_started'
    CHECK (status IN ('not_started', 'in_progress', 'paused', 'finished', 'dismissed')),
    current_step TEXT,
    scope TEXT NOT NULL DEFAULT 'all',
    version INTEGER NOT NULL DEFAULT 1,
    welcome_seen_at TIMESTAMP,
    reoffer_dismissed_version INTEGER,
    started_at TIMESTAMP,
    finished_at TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE TABLE guide_steps (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users (id),
    step TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'todo'
    CHECK (status IN ('todo', 'done', 'skipped', 'unavailable')),
    done_at TIMESTAMP,
    reason TEXT,
    tasks_json TEXT,
    UNIQUE (user_id, step)
);

CREATE TABLE guide_tours_seen (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users (id),
    tour_id TEXT NOT NULL,
    seen_at TIMESTAMP NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (user_id, tour_id)
);

INSERT INTO guide_state (user_id, status, version, welcome_seen_at)
SELECT
    id AS user_id,
    'not_started' AS status,
    1 AS version,
    strftime('%Y-%m-%dT%H:%M:%fZ', 'now') AS welcome_seen_at
FROM users;
