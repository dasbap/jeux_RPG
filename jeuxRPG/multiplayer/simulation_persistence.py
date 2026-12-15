import json
import math
from contextlib import contextmanager

from .simulation_contracts import Event, SimulationState


def _decode_tutorial_data(raw):
    party = json.loads(raw)
    if not isinstance(party, dict):
        raise ValueError("Données de tutoriel invalides")
    return party


class SQLiteSimulationStore:
    def __init__(self, connection):
        self.connection = connection

    @contextmanager
    def _atomic(self):
        nested = self.connection.in_transaction
        self.connection.execute(
            "SAVEPOINT simulation_store" if nested else "BEGIN IMMEDIATE"
        )
        try:
            yield
            self.connection.execute(
                "RELEASE SAVEPOINT simulation_store" if nested else "COMMIT"
            )
        except BaseException:
            if nested:
                self.connection.execute("ROLLBACK TO SAVEPOINT simulation_store")
                self.connection.execute("RELEASE SAVEPOINT simulation_store")
            else:
                self.connection.execute("ROLLBACK")
            raise

    def load_clock_metadata(self):
        rows = self.connection.execute(
            "SELECT key, value FROM meta "
            "WHERE key IN ('epoch_wall', 'epoch_game', 'clock_ratio', 'last_game')"
        ).fetchall()
        return {row["key"]: row["value"] for row in rows}

    def save_clock_metadata(self, **values):
        allowed = {"epoch_wall", "epoch_game", "clock_ratio", "last_game"}
        if not values or set(values) - allowed:
            raise ValueError("Métadonnées d'horloge invalides")
        for value in values.values():
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                raise ValueError("Métadonnées d'horloge invalides")
        with self._atomic():
            for key, value in values.items():
                self.connection.execute(
                    "INSERT INTO meta(key, value) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (key, str(value)),
                )

    def load_game_checkpoint(self):
        value = self.load_clock_metadata().get("last_game")
        if value is None:
            return None
        try:
            checkpoint = float(value)
        except (TypeError, ValueError) as error:
            raise ValueError("Checkpoint de simulation invalide") from error
        if not math.isfinite(checkpoint) or checkpoint < 0:
            raise ValueError("Checkpoint de simulation invalide")
        return checkpoint

    def save_game_checkpoint(self, game_time):
        if (
            type(game_time) not in (int, float)
            or not math.isfinite(game_time)
            or game_time < 0
        ):
            raise ValueError("Checkpoint de simulation invalide")
        self.save_clock_metadata(last_game=game_time)

    def has_active_sessions(self):
        row = self.connection.execute(
            "SELECT 1 FROM sessions WHERE state IN ('lobby', 'running') LIMIT 1"
        ).fetchone()
        return row is not None

    def find_invited_session(self, invite_hash, scope):
        row = self.connection.execute(
            "SELECT * FROM sessions WHERE invite_hash=? AND scope=? AND state='lobby'",
            (invite_hash, scope),
        ).fetchone()
        return dict(row) if row is not None else None

    def count_session_members(self, session_id):
        return self.connection.execute(
            "SELECT COUNT(*) FROM members WHERE session_id=?",
            (session_id,),
        ).fetchone()[0]

    def has_tutorial(self, session_id):
        return (
            self.connection.execute(
                "SELECT 1 FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()
            is not None
        )

    def find_session_member(self, session_id, player_id):
        row = self.connection.execute(
            "SELECT * FROM members WHERE session_id=? AND player_id=?",
            (session_id, player_id),
        ).fetchone()
        return dict(row) if row is not None else None

    def find_session_opponent(self, session_id, player_id):
        row = self.connection.execute(
            "SELECT * FROM members WHERE session_id=? AND player_id<>?",
            (session_id, player_id),
        ).fetchone()
        return dict(row) if row is not None else None

    def count_sessions(self):
        return self.connection.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]

    def create_session(
        self, session_id, scope, owner, invite_hash, deadline, created_at
    ):
        self.connection.execute(
            "INSERT INTO sessions VALUES (?, ?, ?, ?, 'lobby', 1, ?, NULL, ?)",
            (session_id, scope, owner, invite_hash, deadline, created_at),
        )

    def add_session_member(self, session_id, player_id, hp):
        self.connection.execute(
            "INSERT INTO members VALUES (?, ?, ?, 0)",
            (session_id, player_id, hp),
        )

    def increment_session_revision(self, session_id):
        self.connection.execute(
            "UPDATE sessions SET revision=revision+1 WHERE id=?",
            (session_id,),
        )

    def start_session(self, session_id, deadline):
        self.connection.execute(
            "UPDATE sessions SET state='running', deadline=?, revision=revision+1 WHERE id=?",
            (deadline, session_id),
        )

    def finish_session(self, session_id, winner, *, increment_revision=True):
        if increment_revision:
            self.connection.execute(
                "UPDATE sessions SET state='finished', winner=?, revision=revision+1 WHERE id=?",
                (winner, session_id),
            )
        else:
            self.connection.execute(
                "UPDATE sessions SET state='finished', winner=? WHERE id=?",
                (winner, session_id),
            )

    def update_member_hp(self, session_id, player_id, hp):
        self.connection.execute(
            "UPDATE members SET hp=? WHERE session_id=? AND player_id=?",
            (hp, session_id, player_id),
        )

    def update_member_ready_at(self, session_id, player_id, ready_at):
        self.connection.execute(
            "UPDATE members SET ready_at=? WHERE session_id=? AND player_id=?",
            (ready_at, session_id, player_id),
        )

    def list_session_players(self, session_id):
        rows = self.connection.execute(
            "SELECT p.* FROM players p JOIN members m ON m.player_id=p.id "
            "WHERE m.session_id=?",
            (session_id,),
        ).fetchall()
        return tuple(dict(row) for row in rows)

    def create_tutorial(self, session_id, party):
        encoded = json.dumps(party)
        self.connection.execute(
            "INSERT INTO tutorials VALUES (?, ?)",
            (session_id, encoded),
        )
        self.connection.execute(
            "UPDATE sessions SET state='running', revision=revision+1 WHERE id=?",
            (session_id,),
        )

    def find_active_session(self, player_id):
        row = self.connection.execute(
            """SELECT s.* FROM sessions s JOIN members m ON m.session_id=s.id
            WHERE m.player_id=? AND s.state IN ('lobby', 'running')""",
            (player_id,),
        ).fetchone()
        return dict(row) if row is not None else None

    def find_member_session(self, session_id, scope, player_id):
        row = self.connection.execute(
            """SELECT s.* FROM sessions s JOIN members m ON m.session_id=s.id
            WHERE s.id=? AND s.scope=? AND m.player_id=?""",
            (session_id, scope, player_id),
        ).fetchone()
        return dict(row) if row is not None else None

    def find_latest_member_session(self, player_id):
        row = self.connection.execute(
            """SELECT s.* FROM sessions s JOIN members m ON m.session_id=s.id
            JOIN tutorials t ON t.session_id=s.id WHERE m.player_id=?
            ORDER BY s.created DESC LIMIT 1""",
            (player_id,),
        ).fetchone()
        return dict(row) if row is not None else None

    def list_session_members(self, session_id):
        rows = self.connection.execute(
            """SELECT p.id, p.name, p.class_name, p.hp AS max_hp, p.damage,
            m.hp, m.ready_at FROM members m JOIN players p ON p.id=m.player_id
            WHERE m.session_id=? ORDER BY p.id""",
            (session_id,),
        ).fetchall()
        return tuple(dict(row) for row in rows)

    def list_session_events(self, session_id):
        rows = self.connection.execute(
            """SELECT id, sequence, tick, event_type, game_time, message
            FROM events WHERE session_id=? ORDER BY sequence""",
            (session_id,),
        ).fetchall()
        return [dict(row) for row in rows]

    def list_running_sessions(self, session_id=None, active_players=None):
        query = (
            "SELECT t.session_id FROM tutorials t "
            "JOIN sessions s ON s.id=t.session_id WHERE s.state='running'"
        )
        parameters = []
        if session_id is not None:
            query += " AND s.id=?"
            parameters.append(session_id)
        if active_players is not None:
            identifiers = tuple(active_players)
            if not identifiers:
                return ()
            query += (
                " AND s.id IN (SELECT session_id FROM members WHERE player_id IN ("
                + ",".join("?" for _ in identifiers)
                + "))"
            )
            parameters.extend(identifiers)
        rows = self.connection.execute(query, parameters).fetchall()
        return tuple(row["session_id"] for row in rows)

    def expire_sessions(self, game_time):
        if (
            type(game_time) not in (int, float)
            or not math.isfinite(game_time)
            or game_time < 0
        ):
            raise ValueError("Horloge d'expiration invalide")
        with self._atomic():
            rows = self.connection.execute(
                """
                SELECT id FROM sessions
                WHERE state IN ('lobby', 'running')
                  AND deadline<=?
                  AND id NOT IN (SELECT session_id FROM tutorials)
                ORDER BY id
                """,
                (game_time,),
            ).fetchall()
            expired = tuple(row["id"] for row in rows)
            for session_id in expired:
                cursor = self.connection.execute(
                    """
                    UPDATE sessions
                    SET state='finished', winner=NULL, revision=revision+1
                    WHERE id=? AND state IN ('lobby', 'running') AND deadline<=?
                    """,
                    (session_id, game_time),
                )
                if cursor.rowcount != 1:
                    raise RuntimeError("Expiration de session concurrente")
                self.append_message_event(
                    session_id,
                    game_time,
                    "Session expirée : aucun vainqueur.",
                )
        return expired

    def load_state(self, session_id, game_time=None):
        row = self.connection.execute(
            """
            SELECT s.revision, t.data
            FROM sessions s
            JOIN tutorials t ON t.session_id=s.id
            WHERE s.id=? AND s.state IN ('running', 'finished')
            """,
            (session_id,),
        ).fetchone()
        if row is None:
            return None
        if game_time is None:
            game_time = self.load_game_checkpoint() or 0.0
        revision = int(row["revision"])
        return SimulationState(
            session_id=session_id,
            revision=revision,
            tick=revision,
            game_time=float(game_time),
            data={"party": json.loads(row["data"])},
        )

    def save_state(self, state):
        party = state.data.get("party")
        if not isinstance(party, dict):
            raise ValueError("État de groupe de simulation invalide")
        encoded = json.dumps(party, allow_nan=False, separators=(",", ":"))
        with self._atomic():
            cursor = self.connection.execute(
                """
                UPDATE tutorials
                SET data=?
                WHERE session_id=? AND EXISTS (
                    SELECT 1 FROM sessions
                    WHERE id=? AND revision=? AND state IN ('running', 'finished')
                )
                """,
                (
                    encoded,
                    state.session_id,
                    state.session_id,
                    state.revision,
                ),
            )
            if cursor.rowcount != 1:
                raise RuntimeError("État de simulation périmé ou session inactive")
            cursor = self.connection.execute(
                """
                UPDATE sessions
                SET revision=revision+1, state='running'
                WHERE id=? AND revision=? AND state IN ('running', 'finished')
                """,
                (state.session_id, state.revision),
            )
            if cursor.rowcount != 1:
                raise RuntimeError("Révision de simulation concurrente")
        return SimulationState(
            session_id=state.session_id,
            revision=state.revision + 1,
            tick=state.tick,
            game_time=state.game_time,
            data=state.data,
        )

    def save_transition(self, state, messages):
        messages = tuple(messages)
        with self._atomic():
            saved_state = self.save_state(state)
            previous = self.connection.execute(
                "SELECT COALESCE(MAX(sequence), 0) FROM events WHERE session_id=?",
                (state.session_id,),
            ).fetchone()[0]
            events = tuple(
                Event(
                    event_id=f"{state.session_id}:{previous + index}",
                    session_id=state.session_id,
                    sequence=previous + index,
                    tick=saved_state.revision,
                    event_type="message",
                    payload={"game_time": state.game_time, "message": message},
                )
                for index, message in enumerate(messages, 1)
            )
            self.append_events(state.session_id, events)
        return saved_state

    def load_latest_tutorial_for_player(self, player_id):
        row = self.connection.execute(
            "SELECT t.session_id, t.data, s.revision FROM tutorials t "
            "JOIN members m ON m.session_id=t.session_id "
            "JOIN sessions s ON s.id=t.session_id "
            "WHERE m.player_id=? ORDER BY s.created DESC LIMIT 1",
            (player_id,),
        ).fetchone()
        if row is None:
            return None
        return {
            "session_id": row["session_id"],
            "revision": row["revision"],
            "data": _decode_tutorial_data(row["data"]),
        }

    def save_tutorial_pair(
        self, source_session_id, source_party, target_session_id, target_party
    ):
        if not isinstance(source_party, dict) or not isinstance(target_party, dict):
            raise ValueError("Données de tutoriel invalides")
        try:
            source_data = json.dumps(source_party)
            target_data = json.dumps(target_party)
        except (TypeError, ValueError) as error:
            raise ValueError("Données de tutoriel invalides") from error
        with self._atomic():
            self.connection.execute(
                "UPDATE tutorials SET data=? WHERE session_id=?",
                (source_data, source_session_id),
            )
            self.connection.execute(
                "UPDATE tutorials SET data=? WHERE session_id=?",
                (target_data, target_session_id),
            )
            self.connection.execute(
                "UPDATE sessions SET revision=revision+1 WHERE id IN (?,?)",
                (source_session_id, target_session_id),
            )

    def load_tutorial_data(self, session_id):
        row = self.connection.execute(
            "SELECT data FROM tutorials WHERE session_id=?", (session_id,)
        ).fetchone()
        if row is None:
            return None
        return _decode_tutorial_data(row["data"])

    def save_tutorial_data(self, session_id, party, *, expected_revision):
        if not isinstance(party, dict) or type(expected_revision) is not int:
            raise ValueError("Transition de tutoriel invalide")
        try:
            serialized = json.dumps(
                party, sort_keys=True, separators=(",", ":"), allow_nan=False
            )
        except (TypeError, ValueError) as error:
            raise ValueError("Données de tutoriel invalides") from error
        with self._atomic():
            session = self.connection.execute(
                "SELECT revision FROM sessions WHERE id=?", (session_id,)
            ).fetchone()
            if session is None or session["revision"] != expected_revision:
                raise ValueError("Révision de tutoriel obsolète")
            cursor = self.connection.execute(
                "UPDATE tutorials SET data=? WHERE session_id=?",
                (serialized, session_id),
            )
            if cursor.rowcount != 1:
                raise ValueError("Tutoriel introuvable")
            cursor = self.connection.execute(
                "UPDATE sessions SET revision=revision+1 WHERE id=? AND revision=?",
                (session_id, expected_revision),
            )
            if cursor.rowcount != 1:
                raise ValueError("Révision de tutoriel obsolète")
        return expected_revision + 1

    def append_message_event(self, session_id, game_time, message):
        with self._atomic():
            sequence = self.connection.execute(
                "SELECT COALESCE(MAX(sequence), 0) + 1 FROM events WHERE session_id=?",
                (session_id,),
            ).fetchone()[0]
            revision = self.connection.execute(
                "SELECT revision FROM sessions WHERE id=?",
                (session_id,),
            ).fetchone()
            if revision is None:
                raise ValueError("Session d'événement introuvable")
            event = Event(
                event_id=f"{session_id}:{sequence}",
                session_id=session_id,
                sequence=sequence,
                tick=revision["revision"],
                event_type="message",
                payload={"game_time": game_time, "message": message},
            )
            self.append_events(session_id, (event,))
        return event

    def append_events(self, session_id, events):
        events = tuple(events)
        if not events:
            return
        with self._atomic():
            previous = self.connection.execute(
                "SELECT COALESCE(MAX(sequence), 0) FROM events WHERE session_id=?",
                (session_id,),
            ).fetchone()[0]
            for event in events:
                if not isinstance(event, Event) or event.session_id != session_id:
                    raise ValueError("Événement de simulation invalide")
                payload = event.payload
                game_time = payload.get("game_time")
                message = payload.get("message")
                if (
                    type(game_time) not in (int, float)
                    or not math.isfinite(game_time)
                    or not isinstance(message, str)
                    or not message
                ):
                    raise ValueError("Charge utile d'événement invalide")
                if event.sequence != previous + 1:
                    raise ValueError("Séquence d'événement non monotone")
                self.connection.execute(
                    "INSERT INTO events(session_id, game_time, message, sequence, tick, event_type) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        session_id,
                        game_time,
                        message,
                        event.sequence,
                        event.tick,
                        event.event_type,
                    ),
                )
                previous = event.sequence
            self.connection.execute(
                """
                DELETE FROM events
                WHERE session_id=? AND id NOT IN (
                    SELECT id FROM events
                    WHERE session_id=?
                    ORDER BY id DESC LIMIT 100
                )
                """,
                (session_id, session_id),
            )
