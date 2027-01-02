-- 0025_whats_new - #712 (ADR-0191 decision 2, plan notifications).
--
-- `whats_new_state`: one row per user, the last release the user has seen the
-- "What's new" notes for. `seen_version` is X.Y.Z or NULL (never seen);
-- `seen_at` is the UTC time it was set. Rows are created by the repository.
--
-- Existing users get a row with `seen_version = '3.10.1'` (the live release
-- before this feature ships as 3.11.0), so they see the 3.11.0 notes once.
-- Expand-only (one new table): N-1 images keep working.

CREATE TABLE whats_new_state (
    user_id INTEGER PRIMARY KEY REFERENCES users (id),
    seen_version TEXT
    CHECK (
        seen_version IS NULL
        OR (
            seen_version GLOB '[0-9]*.[0-9]*.[0-9]*'
            AND seen_version NOT GLOB '*[^0-9.]*'
            AND seen_version NOT GLOB '*..*'
            AND seen_version NOT GLOB '.*'
            AND seen_version NOT GLOB '*.'
            AND seen_version NOT GLOB '*.*.*.*'
        )
    ),
    seen_at TIMESTAMP,
    created_at TIMESTAMP NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TIMESTAMP NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

INSERT INTO whats_new_state (user_id, seen_version)
SELECT
    id AS user_id,
    '3.10.1' AS seen_version
FROM users;
