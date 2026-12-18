-- Freeze the legacy insertion sequence before rowid can change during VACUUM.
-- Existing tick ordering used rowid; this backfill preserves that order for old databases.
ALTER TABLE sessions ADD COLUMN insertion_order INTEGER NOT NULL DEFAULT 0;
ALTER TABLE members ADD COLUMN insertion_order INTEGER NOT NULL DEFAULT 0;

UPDATE sessions
SET insertion_order = (
    SELECT COUNT(*)
    FROM sessions AS earlier
    WHERE earlier.rowid <= sessions.rowid
);

UPDATE members
SET insertion_order = (
    SELECT COUNT(*)
    FROM members AS earlier
    WHERE earlier.session_id = members.session_id
      AND earlier.rowid <= members.rowid
);

CREATE UNIQUE INDEX IF NOT EXISTS sessions_insertion_order
ON sessions(insertion_order);

CREATE UNIQUE INDEX IF NOT EXISTS members_insertion_order
ON members(session_id, insertion_order);
