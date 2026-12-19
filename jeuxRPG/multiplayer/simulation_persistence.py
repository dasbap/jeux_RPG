import json
import math
from contextlib import contextmanager

from .simulation_contracts import Event, SimulationState

TUTORIAL_FORMAT_VERSION = 1
LEGACY_TUTORIAL_FORMAT_VERSION = 0
_PARTY_REQUIRED_FIELDS = {
    "step",
    "kills",
    "quest",
    "mob",
    "characters",
    "inventory",
    "gold",
    "equipment",
    "ready",
    "visited",
    "seen_mobs",
    "position",
    "journey",
    "mobs",
    "combat_step",
    "transit",
}
_CHARACTER_REQUIRED_FIELDS = {
    "class_name",
    "id",
    "name",
    "level",
    "exp",
    "stats",
    "energies",
    "cooldowns",
    "effects",
    "invocations",
}
_CHARACTER_STATS = {"hp", "force", "endurance", "intelligence", "sagesse"}


def _reject_json_constant(value):
    raise ValueError(f"Constante JSON non finie interdite : {value}")


def _unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Clé JSON dupliquée : {key}")
        result[key] = value
    return result


def _finite_number(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def _validate_finite_values(value):
    if isinstance(value, dict):
        for key, nested in value.items():
            if not isinstance(key, str):
                raise ValueError("Clé de données persistées invalide")
            _validate_finite_values(nested)
    elif isinstance(value, list):
        for nested in value:
            _validate_finite_values(nested)
    elif type(value) is float and not math.isfinite(value):
        raise ValueError("Valeur numérique non finie dans les données persistées")


def _validate_character_stats(stats):
    if not isinstance(stats, dict) or _CHARACTER_STATS - stats.keys():
        raise ValueError("Statistiques de personnage persistées incomplètes")
    for entry in stats.values():
        if not isinstance(entry, dict) or not {"max", "current"} <= entry.keys():
            raise ValueError("Statistique de personnage persistée invalide")
        if any(not _finite_number(entry[key]) for key in ("max", "current")):
            raise ValueError("Valeur de statistique persistée invalide")


def _validate_character_energies(energies):
    if not isinstance(energies, list):
        raise ValueError("Énergies de personnage persistées invalides")
    required_fields = {"type", "max", "current", "regen"}
    for energy in energies:
        if not isinstance(energy, dict) or required_fields - energy.keys():
            raise ValueError("Énergie persistée incomplète")
        if not isinstance(energy["type"], str) or not energy["type"]:
            raise ValueError("Type d'énergie persisté invalide")
        if any(not _finite_number(energy[key]) for key in ("max", "current", "regen")):
            raise ValueError("Valeur d'énergie persistée invalide")


def _validate_character_cooldowns(cooldowns):
    if not isinstance(cooldowns, dict) or any(
        not isinstance(key, str) or not key or not _finite_number(value) or value < 0
        for key, value in cooldowns.items()
    ):
        raise ValueError("Temps de recharge persistés invalides")


def _validate_character_effects(effects):
    if not isinstance(effects, list):
        raise ValueError("Effets de personnage persistés invalides")
    for effect in effects:
        if not isinstance(effect, dict):
            raise ValueError("Effet de personnage persisté invalide")
        if effect.get("synthetic"):
            continue
        required = {"group", "type", "name", "value", "duration", "stat"}
        if required - effect.keys():
            raise ValueError("Effet de personnage persisté incomplet")
        if effect["group"] not in ("buff", "debuff", "stun", "invulnerability"):
            raise ValueError("Groupe d'effet persisté invalide")
        if (
            not isinstance(effect["type"], str)
            or not effect["type"]
            or not isinstance(effect["name"], str)
            or not effect["name"]
            or not _finite_number(effect["value"])
            or not _finite_number(effect["duration"])
            or effect["duration"] < 0
            or (effect["stat"] is not None and not isinstance(effect["stat"], str))
        ):
            raise ValueError("Valeur d'effet persisté invalide")


def _validate_packed_character(value, expected_id=None):
    if not isinstance(value, dict) or _CHARACTER_REQUIRED_FIELDS - value.keys():
        raise ValueError("Personnage persisté incomplet")
    identity = ("class_name", "id", "name")
    if not all(isinstance(value[field], str) and value[field] for field in identity):
        raise ValueError("Identité de personnage persistée invalide")
    if expected_id is not None and value["id"] != expected_id:
        raise ValueError("Identifiant de personnage incohérent")
    if type(value["level"]) is not int or value["level"] < 1:
        raise ValueError("Niveau de personnage persisté invalide")
    if not _finite_number(value["exp"]) or value["exp"] < 0:
        raise ValueError("Expérience de personnage persistée invalide")
    _validate_character_stats(value["stats"])
    _validate_character_energies(value["energies"])
    _validate_character_cooldowns(value["cooldowns"])
    _validate_character_effects(value["effects"])
    if not isinstance(value["invocations"], list):
        raise ValueError("Invocations de personnage persistées invalides")
    for invocation in value["invocations"]:
        _validate_packed_character(invocation)


def _validate_party_identity(party):
    for field in ("step", "quest", "position", "combat_step"):
        if not isinstance(party[field], str) or not party[field]:
            raise ValueError(f"Champ de tutoriel invalide : {field}")
    if type(party["kills"]) is not int or party["kills"] < 0:
        raise ValueError("Compteur de victimes persisté invalide")


def _validate_party_members(party):
    for field in ("characters", "inventory", "gold", "equipment", "ready"):
        if not isinstance(party[field], dict):
            raise ValueError(f"Structure de tutoriel invalide : {field}")
    characters = party["characters"]
    if not characters:
        raise ValueError("Aucun personnage dans les données persistées")
    if not all(isinstance(key, str) and key for key in characters):
        raise ValueError("Identifiant de personnage persisté invalide")
    for field, label in (
        ("inventory", "Inventaire"),
        ("gold", "Solde"),
        ("ready", "Disponibilité"),
    ):
        if not set(characters) <= set(party[field]):
            raise ValueError(f"{label} de personnage manquant")
    for player_id, character in characters.items():
        _validate_packed_character(character, player_id)


def _validate_party_resources(party):
    for player_id, amount in party["gold"].items():
        if (
            not isinstance(player_id, str)
            or not player_id
            or not _finite_number(amount)
            or amount < 0
        ):
            raise ValueError("Solde de personnage persisté invalide")
    for player_id, ready_at in party["ready"].items():
        if (
            not isinstance(player_id, str)
            or not player_id
            or not _finite_number(ready_at)
            or ready_at < 0
        ):
            raise ValueError("Disponibilité de personnage persistée invalide")
    if not all(
        isinstance(player_id, str) and player_id and isinstance(items, dict)
        for player_id, items in party["inventory"].items()
    ):
        raise ValueError("Inventaire de personnage persisté invalide")


def _validate_party_collections(party):
    for field in ("visited", "seen_mobs", "journey", "mobs"):
        if not isinstance(party[field], list):
            raise ValueError(f"Liste de tutoriel invalide : {field}")
    if not all(isinstance(item, str) and item for item in party["visited"]):
        raise ValueError("Historique des zones visitées invalide")
    if not all(isinstance(mob, dict) for mob in party["mobs"]):
        raise ValueError("Liste de monstres persistée invalide")
    for mob in party["mobs"]:
        _validate_packed_character(mob)
    if party["transit"] is not None and not isinstance(party["transit"], dict):
        raise ValueError("Transit persisté invalide")
    if party["mob"] is not None:
        _validate_packed_character(party["mob"])


def _validate_tutorial_data(party):
    if not isinstance(party, dict) or _PARTY_REQUIRED_FIELDS - party.keys():
        raise ValueError("Données de tutoriel incomplètes")
    _validate_finite_values(party)
    _validate_party_identity(party)
    _validate_party_members(party)
    _validate_party_resources(party)
    _validate_party_collections(party)
    return party


def _decode_tutorial_data(raw):
    if not isinstance(raw, str) or not raw:
        raise ValueError("Données de tutoriel absentes ou invalides")
    try:
        party = json.loads(
            raw,
            parse_constant=_reject_json_constant,
            object_pairs_hook=_unique_json_object,
        )
    except (json.JSONDecodeError, TypeError) as error:
        raise ValueError("Données JSON de tutoriel illisibles") from error
    return _validate_tutorial_data(party)


class SQLiteSimulationStore:
    def __init__(self, connection, *, strict_validation=False):
        self.connection = connection
        self.strict_validation = strict_validation

    def ensure_schema(self):
        if not self.strict_validation:
            return
        self.connection.execute(
            """
            CREATE TABLE IF NOT EXISTS p2p_tutorial_versions (
                session_id TEXT PRIMARY KEY
                    REFERENCES tutorials(session_id) ON DELETE CASCADE,
                format_version INTEGER NOT NULL CHECK (format_version >= 0)
            )
            """
        )
        columns = {
            row["name"]: row["type"].upper()
            for row in self.connection.execute(
                "PRAGMA table_info(p2p_tutorial_versions)"
            )
        }
        if columns != {"session_id": "TEXT", "format_version": "INTEGER"}:
            raise ValueError("Schéma de versionnement des snapshots P2P incompatible")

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
            "SELECT * FROM members WHERE session_id=? AND player_id<>? ORDER BY insertion_order LIMIT 1",
            (session_id, player_id),
        ).fetchone()
        return dict(row) if row is not None else None

    def count_sessions(self):
        return self.connection.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]

    def create_session(
        self, session_id, scope, owner, invite_hash, deadline, created_at
    ):
        self.connection.execute(
            "INSERT INTO sessions (id, scope, owner, invite_hash, state, revision, deadline, winner, created, insertion_order) "
            "VALUES (?, ?, ?, ?, 'lobby', 1, ?, NULL, ?, COALESCE((SELECT MAX(insertion_order) + 1 FROM sessions), 1))",
            (session_id, scope, owner, invite_hash, deadline, created_at),
        )

    def add_session_member(self, session_id, player_id, hp):
        self.connection.execute(
            "INSERT INTO members (session_id, player_id, hp, ready_at, insertion_order) "
            "VALUES (?, ?, ?, 0, COALESCE((SELECT MAX(insertion_order) + 1 FROM members WHERE session_id=?), 1))",
            (session_id, player_id, hp, session_id),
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
            "WHERE m.session_id=? ORDER BY m.insertion_order",
            (session_id,),
        ).fetchall()
        return tuple(dict(row) for row in rows)

    def create_tutorial(self, session_id, party):
        if self.strict_validation:
            _validate_tutorial_data(party)
            encoded = json.dumps(
                party, allow_nan=False, separators=(",", ":"), sort_keys=True
            )
            self.connection.execute(
                "INSERT INTO tutorials(session_id, data) VALUES (?, ?)",
                (session_id, encoded),
            )
            self._write_tutorial_version(session_id, TUTORIAL_FORMAT_VERSION)
        else:
            encoded = json.dumps(party)
            self.connection.execute(
                "INSERT INTO tutorials(session_id, data) VALUES (?, ?)",
                (session_id, encoded),
            )
        self.connection.execute(
            "UPDATE sessions SET state='running', revision=revision+1 WHERE id=?",
            (session_id,),
        )

    def find_active_session(self, player_id):
        row = self.connection.execute(
            """SELECT s.* FROM sessions s JOIN members m ON m.session_id=s.id
            WHERE m.player_id=? AND s.state IN ('lobby', 'running')
            ORDER BY s.insertion_order LIMIT 1""",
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
            ORDER BY s.created DESC, s.insertion_order DESC LIMIT 1""",
            (player_id,),
        ).fetchone()
        return dict(row) if row is not None else None

    def list_session_members(self, session_id):
        rows = self.connection.execute(
            """SELECT p.id, p.name, p.class_name, p.hp AS max_hp, p.damage,
            m.hp, m.ready_at FROM members m JOIN players p ON p.id=m.player_id
            WHERE m.session_id=? ORDER BY m.insertion_order""",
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
        query += " ORDER BY s.insertion_order"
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
        if not isinstance(session_id, str) or not session_id:
            raise ValueError("Identifiant de restauration invalide")
        if self.strict_validation:
            row = self.connection.execute(
                """
                SELECT s.revision, t.data, COALESCE(v.format_version, 0) AS format_version
                FROM sessions s
                LEFT JOIN tutorials t ON t.session_id=s.id
                LEFT JOIN p2p_tutorial_versions v ON v.session_id=t.session_id
                WHERE s.id=? AND s.state IN ('running', 'finished')
                """,
                (session_id,),
            ).fetchone()
        else:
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
        if self.strict_validation and row["data"] is None:
            raise ValueError("Snapshot de tutoriel absent pour cette session")
        if game_time is None:
            game_time = self.load_game_checkpoint() or 0.0
        if (
            type(game_time) not in (int, float)
            or not math.isfinite(game_time)
            or game_time < 0
        ):
            raise ValueError("Horloge de restauration invalide")
        revision = row["revision"]
        if type(revision) is not int or revision < 0:
            raise ValueError("Révision de restauration invalide")
        party = (
            self._load_tutorial_snapshot(session_id, row["data"], row["format_version"])
            if self.strict_validation
            else json.loads(row["data"])
        )
        return SimulationState(
            session_id=session_id,
            revision=revision,
            tick=revision,
            game_time=float(game_time),
            data={"party": party},
        )

    def _write_tutorial_version(self, session_id, version):
        self.connection.execute(
            """
            INSERT INTO p2p_tutorial_versions(session_id, format_version)
            VALUES (?, ?)
            ON CONFLICT(session_id) DO UPDATE
            SET format_version=excluded.format_version
            """,
            (session_id, version),
        )

    def _load_tutorial_snapshot(self, session_id, raw, format_version):
        if type(format_version) is not int or format_version not in (
            LEGACY_TUTORIAL_FORMAT_VERSION,
            TUTORIAL_FORMAT_VERSION,
        ):
            raise ValueError("Version de tutoriel inconnue ou incompatible")
        party = _decode_tutorial_data(raw)
        if format_version == LEGACY_TUTORIAL_FORMAT_VERSION:
            with self._atomic():
                stored = self.connection.execute(
                    "SELECT data FROM tutorials WHERE session_id=?",
                    (session_id,),
                ).fetchone()
                if stored is None or stored["data"] != raw:
                    raise RuntimeError("Snapshot modifié pendant sa migration")
                current = self.connection.execute(
                    "SELECT format_version FROM p2p_tutorial_versions "
                    "WHERE session_id=?",
                    (session_id,),
                ).fetchone()
                if current is None:
                    self._write_tutorial_version(session_id, TUTORIAL_FORMAT_VERSION)
                elif current["format_version"] == LEGACY_TUTORIAL_FORMAT_VERSION:
                    cursor = self.connection.execute(
                        "UPDATE p2p_tutorial_versions SET format_version=? "
                        "WHERE session_id=? AND format_version=?",
                        (
                            TUTORIAL_FORMAT_VERSION,
                            session_id,
                            LEGACY_TUTORIAL_FORMAT_VERSION,
                        ),
                    )
                    if cursor.rowcount != 1:
                        raise RuntimeError("Migration de tutoriel concurrente")
                elif current["format_version"] != TUTORIAL_FORMAT_VERSION:
                    raise ValueError("Version de tutoriel inconnue ou incompatible")
        return party

    def _validate_existing_tutorial_snapshot(self, session_id):
        row = self.connection.execute(
            "SELECT data FROM tutorials WHERE session_id=?",
            (session_id,),
        ).fetchone()
        if row is None:
            raise ValueError("Tutoriel introuvable")
        if self.strict_validation:
            version = self.connection.execute(
                "SELECT format_version FROM p2p_tutorial_versions WHERE session_id=?",
                (session_id,),
            ).fetchone()
            format_version = version["format_version"] if version is not None else 0
            self._load_tutorial_snapshot(session_id, row["data"], format_version)
        return row

    def save_state(self, state, *, validate=True):
        party = state.data.get("party")
        if not isinstance(party, dict):
            raise ValueError("État de groupe de simulation invalide")
        if self.strict_validation:
            if validate:
                _validate_tutorial_data(party)
            encoded = json.dumps(
                party, allow_nan=False, separators=(",", ":"), sort_keys=True
            )
            update_sql = """
                UPDATE tutorials SET data=?
                WHERE session_id=? AND EXISTS (
                    SELECT 1 FROM sessions
                    WHERE id=? AND revision=? AND state IN ('running', 'finished')
                )
            """
            parameters = (
                encoded,
                state.session_id,
                state.session_id,
                state.revision,
            )
        else:
            encoded = json.dumps(party)
            update_sql = """
                UPDATE tutorials SET data=?
                WHERE session_id=? AND EXISTS (
                    SELECT 1 FROM sessions
                    WHERE id=? AND revision=? AND state IN ('running', 'finished')
                )
            """
            parameters = (
                encoded,
                state.session_id,
                state.session_id,
                state.revision,
            )
        with self._atomic():
            cursor = self.connection.execute(update_sql, parameters)
            if cursor.rowcount != 1:
                raise RuntimeError("État de simulation périmé ou session inactive")
            if self.strict_validation:
                self._write_tutorial_version(state.session_id, TUTORIAL_FORMAT_VERSION)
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

    def save_transition(self, state, messages, *, validate=True):
        messages = tuple(messages)
        with self._atomic():
            saved_state = self.save_state(state, validate=validate)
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
        if self.strict_validation:
            row = self.connection.execute(
                "SELECT t.session_id, t.data, COALESCE(v.format_version, 0) AS format_version, s.revision "
                "FROM tutorials t JOIN members m ON m.session_id=t.session_id "
                "JOIN sessions s ON s.id=t.session_id "
                "LEFT JOIN p2p_tutorial_versions v ON v.session_id=t.session_id "
                "WHERE m.player_id=? ORDER BY s.created DESC, s.insertion_order DESC LIMIT 1",
                (player_id,),
            ).fetchone()
        else:
            row = self.connection.execute(
                "SELECT t.session_id, t.data, s.revision FROM tutorials t "
                "JOIN members m ON m.session_id=t.session_id "
                "JOIN sessions s ON s.id=t.session_id "
                "WHERE m.player_id=? ORDER BY s.created DESC, s.insertion_order DESC LIMIT 1",
                (player_id,),
            ).fetchone()
        if row is None:
            return None
        if type(row["revision"]) is not int or row["revision"] < 0:
            raise ValueError("Révision de restauration invalide")
        return {
            "session_id": row["session_id"],
            "revision": row["revision"],
            "data": (
                self._load_tutorial_snapshot(
                    row["session_id"], row["data"], row["format_version"]
                )
                if self.strict_validation
                else json.loads(row["data"])
            ),
        }

    def save_tutorial_pair(
        self, source_session_id, source_party, target_session_id, target_party
    ):
        if not isinstance(source_party, dict) or not isinstance(target_party, dict):
            raise ValueError("Données de tutoriel invalides")
        try:
            if self.strict_validation:
                _validate_tutorial_data(source_party)
                _validate_tutorial_data(target_party)
                source_data = json.dumps(
                    source_party, allow_nan=False, separators=(",", ":"), sort_keys=True
                )
                target_data = json.dumps(
                    target_party, allow_nan=False, separators=(",", ":"), sort_keys=True
                )
            else:
                source_data = json.dumps(source_party)
                target_data = json.dumps(target_party)
        except (TypeError, ValueError) as error:
            raise ValueError("Données de tutoriel invalides") from error
        with self._atomic():
            if self.strict_validation:
                self._validate_existing_tutorial_snapshot(source_session_id)
                self._validate_existing_tutorial_snapshot(target_session_id)
                source_update = self.connection.execute(
                    "UPDATE tutorials SET data=? WHERE session_id=?",
                    (source_data, source_session_id),
                )
                target_update = self.connection.execute(
                    "UPDATE tutorials SET data=? WHERE session_id=?",
                    (target_data, target_session_id),
                )
            else:
                source_update = self.connection.execute(
                    "UPDATE tutorials SET data=? WHERE session_id=?",
                    (source_data, source_session_id),
                )
                target_update = self.connection.execute(
                    "UPDATE tutorials SET data=? WHERE session_id=?",
                    (target_data, target_session_id),
                )
            if source_update.rowcount != 1 or target_update.rowcount != 1:
                raise ValueError("Tutoriel source ou cible introuvable")
            if self.strict_validation:
                self._write_tutorial_version(source_session_id, TUTORIAL_FORMAT_VERSION)
                self._write_tutorial_version(target_session_id, TUTORIAL_FORMAT_VERSION)
            self.connection.execute(
                "UPDATE sessions SET revision=revision+1 WHERE id IN (?,?)",
                (source_session_id, target_session_id),
            )

    def load_tutorial_data(self, session_id):
        if self.strict_validation:
            row = self.connection.execute(
                "SELECT data, COALESCE(v.format_version, 0) AS format_version "
                "FROM tutorials t LEFT JOIN p2p_tutorial_versions v "
                "ON v.session_id=t.session_id WHERE t.session_id=?",
                (session_id,),
            ).fetchone()
        else:
            row = self.connection.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()
        if row is None:
            return None
        return (
            self._load_tutorial_snapshot(session_id, row["data"], row["format_version"])
            if self.strict_validation
            else json.loads(row["data"])
        )

    def save_tutorial_data(self, session_id, party, *, expected_revision):
        if type(expected_revision) is not int or not isinstance(party, dict):
            raise ValueError("Transition de tutoriel invalide")
        try:
            if self.strict_validation:
                _validate_tutorial_data(party)
                serialized = json.dumps(
                    party, sort_keys=True, separators=(",", ":"), allow_nan=False
                )
            else:
                serialized = json.dumps(party)
        except (TypeError, ValueError) as error:
            raise ValueError("Données de tutoriel invalides") from error
        with self._atomic():
            session = self.connection.execute(
                "SELECT revision FROM sessions WHERE id=?", (session_id,)
            ).fetchone()
            if session is None or session["revision"] != expected_revision:
                raise ValueError("Révision de tutoriel obsolète")
            if self.strict_validation:
                self._validate_existing_tutorial_snapshot(session_id)
                cursor = self.connection.execute(
                    "UPDATE tutorials SET data=? WHERE session_id=?",
                    (serialized, session_id),
                )
            else:
                cursor = self.connection.execute(
                    "UPDATE tutorials SET data=? WHERE session_id=?",
                    (serialized, session_id),
                )
            if cursor.rowcount != 1:
                raise ValueError("Tutoriel introuvable")
            if self.strict_validation:
                self._write_tutorial_version(session_id, TUTORIAL_FORMAT_VERSION)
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
