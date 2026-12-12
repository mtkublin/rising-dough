-- 0022_starter - T-GS10 (requirements section 12.2 S1.3-S1.6, section 12.3).
--
-- `starter_milestones`: persisted one-time milestones (S1.5); unique per
-- (user, milestone), so soft-deleted rows also block a duplicate. `retro`
-- marks a launch-time retroactive unlock. Soft delete, audited by the
-- repository.
--
-- `starter_checkins`: "nothing to log" check-ins (S1.3); unique per live
-- (user, day), undo is a soft delete, after which a new check-in succeeds.
-- `day` is a naive DATE.
--
-- `starter_state`: UI bookkeeping only, never health (S1.6); one row per user.
--
-- `budget_period_baselines`: write-once per-category baseline (S1.4);
-- `amount` is the resolved budget in minor units before the first change
-- (0 when none). Data-protection-ready (amount is an encrypted column later).
--
-- `account_snapshots` is untouched: the note text marks reconcile snapshots
-- (S1.10). Expand-only (four new tables): N-1 images keep working.

CREATE TABLE starter_milestones (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users (id),
    milestone TEXT NOT NULL,
    unlocked_at TIMESTAMP NOT NULL,
    retro INTEGER NOT NULL DEFAULT 0 CHECK (retro IN (0, 1)),
    announced_at TIMESTAMP,
    created_at TIMESTAMP NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TIMESTAMP NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    deleted_at TIMESTAMP,
    UNIQUE (user_id, milestone)
);

CREATE TABLE starter_checkins (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users (id),
    day DATE NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    deleted_at TIMESTAMP
);

CREATE UNIQUE INDEX ux_starter_checkins_user_day_live
ON starter_checkins (user_id, day)
WHERE deleted_at IS NULL;

CREATE TABLE starter_state (
    user_id INTEGER PRIMARY KEY REFERENCES users (id),
    launched_at TIMESTAMP,
    welcomed_at TIMESTAMP,
    last_seen_feed_at TIMESTAMP
);

CREATE TABLE budget_period_baselines (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users (id),
    year INTEGER NOT NULL,
    month INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
    category_id INTEGER NOT NULL REFERENCES categories (id),
    amount INTEGER NOT NULL CHECK (amount >= 0),
    created_at TIMESTAMP NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (user_id, year, month, category_id)
);
