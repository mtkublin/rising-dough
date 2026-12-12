-- 0021_goals - T-GS01 (requirements section 12.1 G1.1, G1.3, G1.12; ADR-0160).
--
-- `goals`: two kinds, strictly per user. `kind` is immutable (envelope or
-- net_worth); `target_amount` is a positive integer in minor units of
-- `currency` (immutable). The name is unique among a user's live goals; the
-- nullable `name_bidx` is the data-protection blind index (G1.12), unused
-- while the columns are plaintext (T-GS00: plaintext now, T-GS03 joins them
-- to the encryption tasks).
--
-- `goal_allocations`: dated event ledger earmarking part of an account's
-- balance for an envelope goal; no transaction is written. `amount` is in the
-- account's currency and SIGNED (allocate +, release -). This is the second
-- signed-amount exception next to reconciliation (ADR-0008, requirements
-- G1.3); everywhere else amounts are positive with the direction taken from
-- the category. The current allocation per (goal, account) is the sum of the
-- live rows. Soft delete via `deleted_at`; every mutation is audited by the
-- repository.
--
-- Expand-only (two new tables, indexes): N-1 images keep working.

CREATE TABLE goals (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users (id),
    kind TEXT NOT NULL CHECK (kind IN ('envelope', 'net_worth')),
    name TEXT NOT NULL,
    name_bidx TEXT,
    target_amount INTEGER NOT NULL CHECK (target_amount > 0),
    currency TEXT NOT NULL,
    deadline DATE,
    color TEXT,
    note TEXT,
    sort_order INTEGER NOT NULL DEFAULT 0,
    first_reached_at TIMESTAMP,
    archived_at TIMESTAMP,
    created_at TIMESTAMP NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TIMESTAMP NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    deleted_at TIMESTAMP
);

CREATE UNIQUE INDEX ux_goals_user_name_live
ON goals (user_id, name)
WHERE deleted_at IS NULL;

CREATE INDEX ix_goals_user_live_sort
ON goals (user_id, sort_order)
WHERE deleted_at IS NULL;

CREATE TABLE goal_allocations (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users (id),
    goal_id INTEGER NOT NULL REFERENCES goals (id),
    account_id INTEGER NOT NULL REFERENCES accounts (id),
    op_date DATE NOT NULL,
    amount INTEGER NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TIMESTAMP NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    deleted_at TIMESTAMP
);

CREATE INDEX ix_goal_allocations_user_goal_live
ON goal_allocations (user_id, goal_id, account_id)
WHERE deleted_at IS NULL;

CREATE INDEX ix_goal_allocations_user_account_live
ON goal_allocations (user_id, account_id, op_date)
WHERE deleted_at IS NULL;
