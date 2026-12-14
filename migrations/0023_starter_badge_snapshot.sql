-- 0023_starter_badge_snapshot - #721 (ADR draft starter-badge-state-cache).
--
-- `starter_badge_snapshots`: the header badge state (state, fed) of one user,
-- derived data valid while `fingerprint` equals the fingerprint of its source
-- rows plus the local day and settings. One row per user, no soft delete;
-- written and audited by the repository. Expand-only (one new table): N-1
-- images keep working.

CREATE TABLE starter_badge_snapshots (
    user_id INTEGER PRIMARY KEY REFERENCES users (id),
    fingerprint TEXT NOT NULL,
    state TEXT NOT NULL,
    fed INTEGER NOT NULL CHECK (fed IN (0, 1)),
    created_at TIMESTAMP NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TIMESTAMP NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
