ALTER TABLE tutorials
ADD COLUMN format_version INTEGER NOT NULL DEFAULT 0
CHECK (format_version >= 0);

CREATE TABLE IF NOT EXISTS p2p_clients (
    client_id TEXT PRIMARY KEY,
    player_id TEXT NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    resume_token_hash TEXT NOT NULL
        CHECK (length(resume_token_hash) = 64),
    expires_at REAL NOT NULL,
    revoked INTEGER NOT NULL DEFAULT 0 CHECK (revoked IN (0, 1)),
    created_at REAL NOT NULL
);
