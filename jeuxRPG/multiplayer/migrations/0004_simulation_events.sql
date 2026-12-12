ALTER TABLE events ADD COLUMN sequence INTEGER NOT NULL DEFAULT 0;
ALTER TABLE events ADD COLUMN tick INTEGER NOT NULL DEFAULT 0;
ALTER TABLE events ADD COLUMN event_type TEXT NOT NULL DEFAULT 'message';

UPDATE events
SET sequence = (
    SELECT COUNT(*)
    FROM events AS previous
    WHERE previous.session_id = events.session_id
      AND previous.id <= events.id
);

CREATE UNIQUE INDEX IF NOT EXISTS session_event_sequence
ON events(session_id, sequence);
