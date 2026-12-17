CREATE TABLE p2p_signals (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    sender_id TEXT NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    recipient_id TEXT NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    message TEXT NOT NULL,
    created_at REAL NOT NULL
);

CREATE INDEX p2p_signals_recipient
ON p2p_signals(session_id, recipient_id, created_at, id);
