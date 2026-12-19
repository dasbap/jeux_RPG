import hashlib
import json
import logging
import math
import os
import re
import secrets
import sqlite3
import threading
import time
import unicodedata
import uuid
from collections import OrderedDict, deque
from contextlib import contextmanager
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path

from jeuxRPG._class.character import Character
from jeuxRPG._class.res.character.class_models import playable

from . import money, tutorial
from .accounts import AccountMixin
from .clock import GameClock
from .command_journal import (
    RETENTION_SECONDS,
    compact_receipt,
    decode_receipt,
    encode_receipt,
    prune_receipts,
)
from .living_world_service import LivingWorldMixin
from .local_state import PresenceRegistry
from .network_log import create_chat_logger
from .simulation_contracts import (
    Command,
    PersistencePort,
    SimulationState,
    TickContext,
)
from .simulation_engine import SimulationEngine
from .simulation_persistence import SQLiteSimulationStore


class GameError(Exception):
    """Erreur métier HTTP avec code applicatif et statut de réponse."""

    def __init__(self, code, message, status=400):
        super().__init__(message)
        self.code = code
        self.status = status


def digest(value):
    """Calcule l'empreinte SHA-256 d'une chaîne pour les comparaisons sécurisées."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def world_context(party):
    """Produit une empreinte des éléments de contexte spatial et narratif du groupe."""
    return digest(
        json.dumps(
            [
                party.get("position"),
                party.get("step"),
                party.get("quest"),
                party.get("encounter_number", 0),
                bool(party.get("battle")),
                (party.get("transit") or {}).get("destination"),
                party.get("journey", []),
            ]
        )
    )


class GameService(AccountMixin, LivingWorldMixin):
    """Façade métier du jeu multijoueur et propriétaire de son état persistant.

    Le service coordonne comptes, sessions, commandes, simulation, présence,
    journalisation et vues destinées aux clients.
    """

    from jeuxRPG._class.res.character.class_models import playable

    classes = tuple(playable())
    cooldown = 3.6
    match_duration = 3 * 300.0
    lobby_duration = GameClock.ratio * 1800.0

    def __init__(
        self,
        database=".data/multiplayer.sqlite3",
        clock=None,
        random_source=None,
        log_directory=None,
        connection=None,
        initialize_schema=True,
        presence_registry=None,
        living_world=None,
        world_speed=1,
        world_seed="jeux-rpg-living-world-v1",
        compact_receipts=False,
        allow_unlisted_world_catalog=False,
        simulation_rules=None,
        simulation_store: PersistencePort | None = None,
        world_store=None,
    ):
        from .content import DATA, validate_references
        from .fields import MAPS
        from .map_building import MOBS
        from .skill_catalog import install

        validate_references(DATA, MOBS, MAPS)
        extra_classes = install(DATA, MOBS)
        self.classes = (*playable(DATA.get("templates")), *extra_classes)
        self._tick_errors = {}
        self.compact_receipts = compact_receipts
        self._prepared_views = OrderedDict()
        self._view_errors = {}
        self.random_source = random_source
        self.random = (
            random_source
            if random_source is not None
            else secrets.SystemRandom().random
        )
        path = Path(database)
        if connection is None:
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if connection is None and path.is_symlink():
            raise ValueError("La base ne peut pas être un lien symbolique")
        self._lock = threading.RLock()
        self._chat_connections = {}
        self._chat_sent = {}
        self._chat_cleanup_at = 0
        self.runtime_presence = (
            presence_registry if presence_registry is not None else PresenceRegistry()
        )
        self.rallies = {}
        self.location_cache = {}
        self.dirty_sessions = set()
        self.checkpoint_sessions = set()
        self.realm_count = max(
            1, min(3, int(os.environ.get("RPG_RUNTIME_REALMS", "1")))
        )
        self.persistent_social_changed = False
        self.legacy_auth = True
        self.chat_log = create_chat_logger(log_directory or path.parent / ".logs")
        if connection is None:
            self.db = sqlite3.connect(
                path, check_same_thread=False, isolation_level=None, timeout=10
            )
            os.chmod(path, 0o600)
            self.db.row_factory = sqlite3.Row
            self.db.execute("PRAGMA foreign_keys=ON")
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA synchronous=FULL")
        else:
            self.db = connection
        from .schema import initialize

        if initialize_schema:
            initialize(self.db)
        self.simulation_store = simulation_store or SQLiteSimulationStore(self.db)
        self._initialize_clock(clock)
        self.simulation_engine = SimulationEngine(simulation_rules)
        self.world_life = None
        enabled = (
            living_world
            if living_world is not None
            else os.environ.get("RPG_LIVING_WORLD") == "1"
        )
        if enabled:
            from .living_world import LivingWorld
            from .living_world_catalog import build_catalog
            from .living_world_persistence import SQLiteWorldStore

            self.world_life = LivingWorld(
                build_catalog(world_seed, world_speed),
                allow_unlisted_catalog=allow_unlisted_world_catalog,
                store=world_store or SQLiteWorldStore(self.db),
            )
        if connection is None:
            with self._transaction():
                for row in self.db.execute(
                    "SELECT id,scope,player_id,name,message,sent FROM chat WHERE session_id IS NULL"
                ):
                    self._log_global_chat(dict(row), "legacy_global_chat")
                self.db.execute("DELETE FROM chat WHERE session_id IS NULL")

    def _initialize_clock(self, clock):
        with self._transaction():
            metadata = self.simulation_store.load_clock_metadata()
            epoch = float(metadata.get("epoch_wall", time.time()))
            if "epoch_wall" not in metadata:
                self.simulation_store.save_clock_metadata(epoch_wall=epoch)
            checkpoint = self.simulation_store.load_game_checkpoint()
            anchor = float(metadata.get("epoch_game", 0))
            ratio = metadata.get("clock_ratio")
            if checkpoint is not None and (
                ratio is None or float(ratio) != GameClock.ratio
            ):
                epoch = time.time()
                anchor = checkpoint
                self.simulation_store.save_clock_metadata(
                    epoch_wall=epoch,
                    epoch_game=anchor,
                )
            self.simulation_store.save_clock_metadata(clock_ratio=GameClock.ratio)
            self.clock = clock or GameClock(
                epoch,
                epoch_game=anchor,
                minimum_game=checkpoint or 0,
            )
            self._last_game = checkpoint or 0

    def close(self):
        with self._lock:
            self.db.close()
            for handler in self.chat_log.handlers:
                handler.close()

    def _session_random(self, party, session_id):
        if self.random_source is not None:
            return self.random, False, None
        from .simulation_rng import SimulationRNG

        rng = SimulationRNG.from_state(party.get("_simulation_rng"), session_id)
        return rng, True, rng.state

    @staticmethod
    def _save_session_random(party, rng, persistent, initial_state):
        if persistent and rng.state != initial_state:
            party["_simulation_rng"] = rng.export_state()

    def _apply_simulation_transition(
        self, transition, rng, persistent_rng, initial_rng_state
    ):
        party = transition.state.data["party"]
        self._save_session_random(party, rng, persistent_rng, initial_rng_state)
        return party, list(transition.messages)

    def simulation_entity_counts(self):
        counts = {"characters": 0, "mobs": 0}
        for session_id in self.simulation_store.list_running_sessions():
            state = self.simulation_store.load_state(session_id)
            if state is None:
                continue
            party = state.data.get("party", {})
            counts["characters"] += len(party.get("characters", {}))
            counts["mobs"] += len(party.get("mobs", ()))
        return counts

    def simulation_entity_count(self):
        counts = self.simulation_entity_counts()
        return sum(counts.values())

    def simulation_session_count(self):
        return len(self.simulation_store.list_running_sessions())

    def tick(self, session_id=None, prepare_views=True, active_players=None):
        """Exécute un cycle complet : temps du monde, simulation puis vues optionnelles."""
        tick_delta = self.prepare_tick()
        candidates = self.tick_authoritative(
            session_id=session_id,
            active_players=active_players,
            tick_delta=tick_delta,
        )
        if prepare_views:
            self.prepare_views(candidates)
        return candidates

    def prepare_tick(self):
        """Avance l'horloge persistante, expire les états et retourne le delta écoulé."""
        with self._transaction():
            previous_game_time = self._last_game
            now = self._now()
            tick_delta = max(0.0, now - previous_game_time)
            self._advance_world(now)
            self._expire(now)
        return tick_delta

    def tick_authoritative(self, session_id=None, active_players=None, tick_delta=0.0):
        """Fait progresser les sessions sélectionnées et persiste leurs transitions.

        Retourne les candidats de vue produits par les sessions traitées. Les
        erreurs de chargement, de simulation ou de commit des patrouilles sont
        journalisées et isolées pour la session concernée. Les erreurs des étapes
        de persistance et d'enregistrement des positions qui suivent ce bloc ne
        sont pas absorbées par cette isolation.
        """
        with self._transaction():
            now = self._now()
            sessions = self.simulation_store.list_running_sessions(
                session_id=session_id,
                active_players=active_players,
            )
            rows = tuple({"session_id": identifier} for identifier in sessions)
            active = set(sessions)
            self._tick_errors = {
                key: value for key, value in self._tick_errors.items() if key in active
            }
            self._view_errors = {
                key: value
                for key, value in self._view_errors.items()
                if key[0] in active
            }
        view_candidates = []
        for row in rows:
            with self._transaction():
                try:
                    state = self.simulation_store.load_state(
                        row["session_id"], game_time=now
                    )
                    if state is None:
                        continue
                    party = state.data["party"]
                    before = json.dumps(party, sort_keys=True)
                    from . import guard_patrols

                    guard_context = guard_patrols.attach(
                        self, party, row["session_id"], now
                    )
                    rng, persistent_rng, initial_rng_state = self._session_random(
                        party, row["session_id"]
                    )
                    transition = self.simulation_engine.advance(
                        state,
                        TickContext(
                            state.tick + 1,
                            now,
                            tick_delta,
                            rng,
                        ),
                    )
                    party, messages = self._apply_simulation_transition(
                        transition, rng, persistent_rng, initial_rng_state
                    )
                    guard_patrols.commit(
                        self, party, guard_context, row["session_id"], now
                    )
                except Exception:
                    last = self._tick_errors.get(row["session_id"], -60)
                    if time.monotonic() - last >= 60:
                        logging.getLogger(__name__).exception(
                            "Simulation interrompue pour la session %s ; les autres sessions restent actives.",
                            row["session_id"],
                        )
                        self._tick_errors[row["session_id"]] = time.monotonic()
                    continue
                self._tick_errors.pop(row["session_id"], None)
                if json.dumps(party, sort_keys=True) != before:
                    saved_state = self.simulation_store.save_transition(
                        transition.state, messages
                    )
                    self.dirty_sessions.add(row["session_id"])
                    self.checkpoint_sessions.add(row["session_id"])
                else:
                    saved_state = state
                self.record_party_locations(party)
                revision = saved_state.revision
                if self.world_life is None:
                    view_candidates.append((row["session_id"], party, revision, now))
            time.sleep(0)
        return tuple(view_candidates)

    def prepare_views(self, candidates):
        """Prépare et met en cache les vues par joueur à partir des états simulés."""
        with self._lock:
            for session_id, party, revision, now in candidates:
                for player_id in party["characters"]:
                    key = (session_id, player_id)
                    try:
                        view_party = deepcopy(party)
                        view = tutorial.view(view_party, player_id, now)
                    except Exception:
                        self._prepared_views.pop(key, None)
                        if time.monotonic() - self._view_errors.get(key, -60) >= 60:
                            logging.getLogger(__name__).exception(
                                "Préparation de vue interrompue pour la session %s ; les autres vues restent actives.",
                                session_id,
                            )
                            self._view_errors[key] = time.monotonic()
                        continue
                    self._view_errors.pop(key, None)
                    view["world_context"] = world_context(party)
                    self._prepared_views[key] = (
                        revision,
                        now,
                        json.dumps(view, ensure_ascii=False, separators=(",", ":")),
                    )
                    self._prepared_views.move_to_end(key)
                while len(self._prepared_views) > 256:
                    self._prepared_views.popitem(last=False)

    @contextmanager
    def _transaction(self):
        with self._lock:
            nested = self.db.in_transaction
            self.db.execute("SAVEPOINT rpg_command" if nested else "BEGIN IMMEDIATE")
            try:
                yield
                self.db.execute("RELEASE SAVEPOINT rpg_command" if nested else "COMMIT")
            except BaseException:
                if nested:
                    self.db.execute("ROLLBACK TO SAVEPOINT rpg_command")
                    self.db.execute("RELEASE SAVEPOINT rpg_command")
                else:
                    self.db.execute("ROLLBACK")
                raise

    def _now(self, persist=True):
        now = self.clock.now()
        if not math.isfinite(now) or now < 0:
            raise RuntimeError("Horloge invalide")
        checkpoint = self.simulation_store.load_game_checkpoint()
        now = max(now, self._last_game, checkpoint or 0)
        self._last_game = now
        if persist:
            self.simulation_store.save_game_checkpoint(now)
        return now

    @staticmethod
    def _name(value):
        if not isinstance(value, str):
            raise GameError("invalid_name", "Le nom doit être un texte.")
        name = unicodedata.normalize("NFC", value).strip()
        if not 1 <= len(name) <= 32 or any(
            unicodedata.category(c).startswith("C") for c in name
        ):
            raise GameError(
                "invalid_name",
                "Le nom doit contenir 1 à 32 caractères sans caractères de contrôle.",
            )
        return name

    def _register(self, name, class_name, scope, external_id=None):
        name = self._name(name)
        if class_name not in self.classes:
            raise GameError("invalid_class", "Choisissez une classe jouable.")
        if self.db.execute("SELECT COUNT(*) FROM players").fetchone()[0] >= 1000:
            raise GameError("capacity", "Capacité du POC atteinte.", 429)
        player_id = secrets.token_hex(16)
        token = secrets.token_urlsafe(32)
        character = Character.create(class_name, player_id, name)
        damage = max(
            8,
            min(
                25,
                8
                + max(
                    character.force.value,
                    character.intelligence.value,
                    character.sagesse.value,
                )
                // 4,
            ),
        )
        hp = max(80, min(150, character.hp.value))
        self.db.execute(
            "INSERT INTO players VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                player_id,
                digest(token),
                scope,
                external_id,
                name,
                class_name,
                hp,
                damage,
            ),
        )
        return {
            "token": token,
            "player": {
                "id": player_id,
                "name": name,
                "class_name": class_name,
                "max_hp": hp,
                "damage": damage,
            },
        }

    def register(self, name, class_name):
        """Crée un joueur local et retourne ses informations d'accès."""
        with self._transaction():
            return self._register(name, class_name, "local")

    def export_solo(self, token):
        """Exporte les données accessibles au joueur authentifié vers le mode solo."""
        from .solo_export import export_solo

        return export_solo(self, token)

    def _authenticate(self, token):
        if not isinstance(token, str) or not 32 <= len(token) <= 128:
            raise GameError("unauthorized", "Identité invalide.", 401)
        account_session = self.db.execute(
            "SELECT player_id FROM account_sessions WHERE token_hash=?",
            (digest(token),),
        ).fetchone()
        if account_session:
            account = self.account_identity(token)
            if not account["player_id"]:
                raise GameError("character_required", "Choisissez un personnage.", 409)
            player = self.db.execute(
                "SELECT p.*,COALESCE(a.suspended,0) AS suspended FROM players p LEFT JOIN account_status a ON a.player_id=p.id WHERE p.id=?",
                (account["player_id"],),
            ).fetchone()
        elif self.legacy_auth:
            player = self.db.execute(
                "SELECT p.*,COALESCE(a.suspended,0) AS suspended FROM players p LEFT JOIN account_status a ON a.player_id=p.id WHERE p.token_hash=?",
                (digest(token),),
            ).fetchone()
        else:
            player = None
        if player is None:
            raise GameError("unauthorized", "Identité invalide.", 401)
        if player["suspended"]:
            raise GameError("account_suspended", "Compte suspendu.", 403)
        return player

    def _active(self, player_id):
        return self.db.execute(
            """SELECT s.* FROM sessions s JOIN members m ON m.session_id=s.id
            WHERE m.player_id=? AND s.state IN ('lobby', 'running')""",
            (player_id,),
        ).fetchone()

    def _event(self, session_id, now, message):
        self.simulation_store.append_message_event(session_id, now, message)

    def _expire(self, now):
        return self.simulation_store.expire_sessions(now)

    def _session(self, player, session_id):
        if not isinstance(session_id, str) or not re.fullmatch(
            r"[a-f0-9]{32}", session_id
        ):
            raise GameError("not_found", "Session introuvable.", 404)
        session = self.db.execute(
            """SELECT s.* FROM sessions s JOIN members m ON m.session_id=s.id
            WHERE s.id=? AND s.scope=? AND m.player_id=?""",
            (session_id, player["scope"], player["id"]),
        ).fetchone()
        if session is None:
            raise GameError("not_found", "Session introuvable.", 404)
        return session

    def _service_sponsorship_view(self, adventure, player, now):
        from . import inns, npc_wealth

        realm = self.runtime_presence.get(player, {}).get("realm", 1)
        ledger = self.world_life.load(realm, now).get("fixed_merchants", {})
        for stop in adventure.get("coaches", {}).get("nearby", []):
            for route in stop["routes"]:
                payer = npc_wealth.service_sponsor(
                    ledger,
                    stop["id"],
                    "coach:" + route["id"],
                    route["fare_bronze"],
                    player,
                )
                if payer is not None:
                    route["sponsored"] = True
        for inn in adventure.get("inns", {}).get("nearby", []):
            payer = npc_wealth.service_sponsor(
                ledger, inn["id"], "inn:" + inn["id"], inns.PRICE, player
            )
            if payer is not None:
                inn["sponsored"] = True

    def _snapshot(self, player, session, now, prepared=False, compact=False):
        if compact:
            return {
                "id": session["id"],
                "state": session["state"],
                "revision": session["revision"],
                "owner": session["owner"],
                "me": player["id"],
                "acknowledged": True,
            }
        members = self.db.execute(
            """SELECT p.id, p.name, p.class_name, p.hp AS max_hp, p.damage,
            m.hp, m.ready_at FROM members m JOIN players p ON p.id=m.player_id
            WHERE m.session_id=? ORDER BY p.id""",
            (session["id"],),
        ).fetchall()
        result = {
            "id": session["id"],
            "state": session["state"],
            "revision": session["revision"],
            "owner": session["owner"],
            "winner": session["winner"],
            "me": player["id"],
            "game_time": now,
            "ratio": GameClock.ratio,
            "remaining_real_seconds": max(0, session["deadline"] - now)
            / GameClock.ratio,
            "players": [
                {
                    **dict(m),
                    "cooldown_real_seconds": max(0, m["ready_at"] - now)
                    / GameClock.ratio,
                }
                for m in members
            ],
            "events": [
                dict(e)
                for e in self.db.execute(
                    "SELECT id, sequence, tick, event_type, game_time, message FROM events WHERE session_id=? ORDER BY sequence",
                    (session["id"],),
                )
            ],
        }
        adventure = self.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?", (session["id"],)
        ).fetchone()
        if adventure:
            cached = (
                self._prepared_views.get((session["id"], player["id"]))
                if prepared
                else None
            )
            if (
                cached
                and self.world_life is None
                and cached[0] == session["revision"]
                and 0 <= now - cached[1] <= 0.6
            ):
                result["tutorial"] = json.loads(cached[2])
            else:
                party = json.loads(adventure[0])
                self.record_party_locations(party)
                life = self._living_view(player, party, now)
                result["tutorial"] = tutorial.view(
                    party,
                    player["id"],
                    now,
                    traveller=life["merchant"] if life else None,
                )
                if life:
                    self._service_sponsorship_view(
                        result["tutorial"], player["id"], now
                    )
                    merchant = result["tutorial"].get("merchant")
                    if merchant:
                        from . import economy, fields

                        site = next(
                            (
                                site
                                for definition in fields.MAPS.values()
                                for site in definition.get("sites", [])
                                if site["id"] == merchant["id"] and site.get("merchant")
                            ),
                            {},
                        )
                        realm = self.runtime_presence.get(player["id"], {}).get(
                            "realm", 1
                        )
                        ledger = self.world_life.load(realm, now).get(
                            "fixed_merchants", {}
                        )
                        availability = economy.merchant_availability(site, ledger)
                        if availability is not None:
                            account = ledger.get(site["id"], site["merchant_economy"])
                            customer = next(
                                entry
                                for entry in result["tutorial"]["players"]
                                if entry["id"] == player["id"]
                            )
                            availability["equipment_buyback"] = {
                                piece["recipe"]: piece["sell"] <= account["gold"]
                                for piece in customer.get("gear_market", [])
                            }
                            merchant["availability"] = availability
                    if party.get("field_map"):
                        explored = {
                            tuple(point)
                            for point in (result["tutorial"].get("battle") or {}).get(
                                "explored", []
                            )
                        }
                        life["nearby"] = [
                            actor
                            for actor in life["nearby"]
                            if tuple(
                                round(coordinate) for coordinate in actor["position"]
                            )
                            in explored
                        ]
                    result["tutorial"]["living_world"] = life
                result["tutorial"]["world_context"] = world_context(party)
        return result

    def state(self, token, session_id=None, prepared=False, chat_connection=None):
        """Construit l'état visible par un joueur authentifié.

        Peut cibler une session précise et réutiliser une vue préparée lorsque
        l'appelant le demande. Dans une transaction, l'appel authentifie le
        joueur, actualise son activité de chat et sa présence, puis expire les
        états arrivés à échéance avant de construire la vue.
        """
        with self._transaction():
            player = self._authenticate(token)
            if self.db.execute(
                "SELECT 1 FROM account_characters WHERE player_id=?", (player["id"],)
            ).fetchone():
                self._admit(player["id"])
            now = self._now(persist=False)
            self._touch_chat(player, now, chat_connection)
            self._expire(now)
            seen = self.db.execute(
                "SELECT seen FROM presence WHERE player_id=?", (player["id"],)
            ).fetchone()
            if seen is None or now - seen[0] >= 10 * GameClock.ratio:
                self.db.execute(
                    "INSERT INTO presence VALUES(?,?) ON CONFLICT(player_id) DO UPDATE SET seen=excluded.seen",
                    (player["id"], now),
                )
            if session_id is not None:
                return self._snapshot(
                    player, self._session(player, session_id), now, prepared
                )
            session = self._active(player["id"])
            if session is None:
                session = self.db.execute(
                    """SELECT s.* FROM sessions s JOIN members m ON m.session_id=s.id
                    JOIN tutorials t ON t.session_id=s.id WHERE m.player_id=?
                    ORDER BY s.created DESC LIMIT 1""",
                    (player["id"],),
                ).fetchone()
            return {
                "player": {
                    "id": player["id"],
                    "name": player["name"],
                    "class_name": player["class_name"],
                },
                "game_time": now,
                "ratio": GameClock.ratio,
                "chat": self.chat_view(
                    player, now, session["id"] if session else None, chat_connection
                ),
                "session": self._snapshot(player, session, now, prepared)
                if session
                else None,
                "presence": self.world_presence(player),
                "social": self.social_view(token)
                if self.db.execute(
                    "SELECT 1 FROM account_sessions WHERE token_hash=?",
                    (digest(token),),
                ).fetchone()
                else None,
            }

    def configure_chat_log(self, directory):
        with self._lock:
            destination = Path(directory).resolve() / "chat.log"
            if Path(self.chat_log.handlers[0].baseFilename) != destination:
                for handler in self.chat_log.handlers:
                    handler.close()
                self.chat_log = create_chat_logger(directory)

    def _log_global_chat(self, item, event="global_chat"):
        self.chat_log.info(
            json.dumps(
                {
                    "time": datetime.now(UTC).isoformat(),
                    "event": event,
                    **item,
                },
                ensure_ascii=False,
            )
        )

    def _touch_chat(self, player, now, connection=None):
        if connection is not None and (
            not isinstance(connection, str)
            or not re.fullmatch(r"[A-Za-z0-9_-]{8,80}", connection)
        ):
            raise GameError("invalid_chat_connection", "Connexion de chat invalide.")
        if now >= self._chat_cleanup_at:
            self._chat_connections = {
                key: value
                for key, value in self._chat_connections.items()
                if now - value["seen"] < 60 * GameClock.ratio
            }
            self._chat_sent = {
                key: value
                for key, value in self._chat_sent.items()
                if now - value < 60 * GameClock.ratio
            }
            self._chat_cleanup_at = now + GameClock.ratio
        key = (player["id"], connection or "default")
        stream = self._chat_connections.get(key)
        if stream is None or now - stream["seen"] >= 60 * GameClock.ratio:
            owned = [key for key in self._chat_connections if key[0] == player["id"]]
            if len(owned) >= 8:
                oldest = min(owned, key=lambda key: self._chat_connections[key]["seen"])
                del self._chat_connections[oldest]
            if (
                key not in self._chat_connections
                and len(self._chat_connections) >= 2048
            ):
                raise GameError(
                    "chat_capacity", "Trop de connexions de chat actives.", 429
                )
            stream = {
                "scope": player["scope"],
                "seen": now,
                "messages": deque(maxlen=50),
            }
            self._chat_connections[key] = stream
        stream["seen"] = now
        return stream

    def chat_view(self, player, now, session_id=None, chat_connection=None):
        stream = self._touch_chat(player, now, chat_connection)
        session_id = self._chat_team_session(player, session_id)
        online = [
            dict(row)
            for row in self.db.execute(
                "SELECT p.id,p.name FROM players p JOIN presence o ON o.player_id=p.id WHERE p.scope=? AND o.seen>=? ORDER BY p.name",
                (player["scope"], now - 60 * GameClock.ratio),
            )
        ]
        group = (
            [
                dict(row)
                for row in reversed(
                    self.db.execute(
                        "SELECT id,name,message FROM chat WHERE scope=? AND session_id=? ORDER BY id DESC LIMIT 50",
                        (player["scope"], session_id),
                    ).fetchall()
                )
            ]
            if session_id
            else []
        )
        return {
            "online": online,
            "global": [dict(item) for item in stream["messages"]],
            "group": group,
        }

    def send_chat(self, token, channel, message, session_id=None, chat_connection=None):
        """Valide et enregistre un message, puis retourne la vue du canal."""
        if (
            channel not in ("global", "group")
            or not isinstance(message, str)
            or not 1 <= len(message.strip()) <= 400
            or any(ord(c) < 32 and c not in "\n\t" for c in message)
        ):
            raise GameError("invalid_chat", "Message invalide (1 à 400 caractères).")
        with self._transaction():
            player = self._authenticate(token)
            now = self._now(persist=False)
            if channel == "group":
                if not isinstance(session_id, str):
                    raise GameError(
                        "not_in_group", "Rejoignez un groupe avant de discuter.", 409
                    )
                linked = self.db.execute(
                    "SELECT account_id FROM account_characters WHERE player_id=?",
                    (player["id"],),
                ).fetchone()
                team = self._team(linked[0]) if linked else None
                if team:
                    session_id = "team:" + team["id"]
                else:
                    self._session(player, session_id)
            else:
                session_id = None
            self._touch_chat(player, now, chat_connection)
            saved = self.db.execute(
                "SELECT sent FROM chat WHERE player_id=? ORDER BY id DESC LIMIT 1",
                (player["id"],),
            ).fetchone()
            last = max(
                self._chat_sent.get(player["id"], -math.inf),
                saved[0] if saved else -math.inf,
            )
            if now - last < GameClock.ratio:
                raise GameError(
                    "chat_rate_limit", "Attendez une seconde entre deux messages.", 429
                )
            if channel == "global":
                item = {
                    "id": uuid.uuid4().hex,
                    "name": player["name"],
                    "message": message.strip(),
                }
                self._log_global_chat(
                    {**item, "scope": player["scope"], "player_id": player["id"]}
                )
                for stream in self._chat_connections.values():
                    if (
                        stream["scope"] == player["scope"]
                        and now - stream["seen"] < 60 * GameClock.ratio
                    ):
                        stream["messages"].append(item)
            else:
                self.db.execute(
                    "INSERT INTO chat(scope,session_id,player_id,name,message,sent) VALUES(?,?,?,?,?,?)",
                    (
                        player["scope"],
                        session_id,
                        player["id"],
                        player["name"],
                        message.strip(),
                        now,
                    ),
                )
                self.db.execute(
                    "DELETE FROM chat WHERE id NOT IN (SELECT id FROM chat WHERE scope=? AND session_id=? ORDER BY id DESC LIMIT 200) AND scope=? AND session_id=?",
                    (player["scope"], session_id, player["scope"], session_id),
                )
            self._chat_sent[player["id"]] = now
            return self.chat_view(player, now, session_id, chat_connection)

    def command(self, token, request_id, action, _compact=False, **params):
        """Valide et exécute une commande de jeu pour le joueur authentifié.

        Raises:
            GameError: Si l'identifiant, l'action, les paramètres, l'authentification
                ou la réutilisation d'un identifiant de requête sont invalides.

        `request_id` doit contenir 8 à 80 caractères autorisés. Une répétition
        avec le même identifiant et la même commande renvoie le reçu enregistré ;
        le même identifiant associé à une autre commande provoque un conflit.
        Les paramètres autorisés dépendent de l'action. L'exécution et le reçu
        sont enregistrés dans une transaction.
        """
        if not isinstance(request_id, str) or not re.fullmatch(
            r"[A-Za-z0-9_-]{8,80}", request_id
        ):
            raise GameError("invalid_request", "Identifiant de commande invalide.")
        allowed = {
            "create": set(),
            "join": {"invite"},
            "start": {"session_id", "revision"},
            "attack": {"session_id", "revision"},
            "leave": {"session_id", "revision"},
            "tutorial": {"field_mode"},
            "enter_zone": {"session_id", "revision"},
            "explore": {"session_id", "revision", "world_context"},
            "strike": {"session_id", "revision", "target"},
            "rest": {"session_id", "revision"},
            "recovery": {"session_id", "revision", "mode"},
            "pace": {"session_id", "revision", "pace"},
            "religion": {"session_id", "revision", "operation", "deity", "church"},
            "skill": {"session_id", "revision", "skill_name", "target"},
            "coach": {
                "session_id",
                "revision",
                "station",
                "destination",
                "expected_cost",
            },
            "inn": {
                "session_id",
                "revision",
                "inn",
                "operation",
                "payment",
                "expected_cost",
            },
            "travel": {"session_id", "revision", "destination", "world_context"},
            "move": {"session_id", "revision", "destination", "world_context"},
            "talk": {"session_id", "revision", "npc", "world_context"},
            "story": {"session_id", "revision", "npc", "choice"},
            "craft": {"session_id", "revision", "recipe"},
            "upgrade": {"session_id", "revision", "recipe"},
            "equip": {"session_id", "revision", "recipe"},
            "unequip": {"session_id", "revision", "recipe"},
            "endgame_claim": {"session_id", "revision", "challenge"},
            "buy": {"session_id", "revision", "npc", "item", "quantity"},
            "sell": {"session_id", "revision", "npc", "item", "quantity"},
            "bag_upgrade": {"session_id", "revision", "npc", "unit_price"},
            "bank": {
                "session_id",
                "revision",
                "npc",
                "operation",
                "item",
                "quantity",
                "branch",
                "unit_price",
            },
            "lore": {"session_id", "revision", "npc", "species", "unit_price"},
            "discard": {"session_id", "revision", "item", "quantity"},
            "trade": {
                "session_id",
                "revision",
                "target_player",
                "item",
                "quantity",
                "gold",
            },
            "world_help": {"session_id", "revision", "town", "kind"},
            "world_buy": {"session_id", "revision", "item", "quantity", "unit_price"},
            "world_sell": {"session_id", "revision", "item", "quantity", "unit_price"},
            "battle_move": {"session_id", "revision", "encounter", "x", "y", "path"},
            "walk": {"session_id", "revision", "encounter", "x", "y", "path"},
            "move_axis": {"session_id", "revision", "encounter", "x", "y"},
            "stop_move": {"session_id", "revision", "encounter"},
            "hide": {"session_id", "revision"},
            "harvest": {"session_id", "revision", "target"},
            "control_units": {"session_id", "revision", "units"},
            "unit_skill": {"session_id", "revision", "units", "skill_name", "target"},
            "unit_order": {
                "session_id",
                "revision",
                "encounter",
                "units",
                "order",
                "target",
                "paths",
            },
            "leave_battle": {"session_id", "revision"},
        }
        tactical_actions = {
            "pace",
            "lore",
            "bank",
            "bag_upgrade",
            "buy",
            "sell",
            "inn",
            "walk",
            "move_axis",
            "battle_move",
            "stop_move",
            "unit_order",
            "strike",
            "skill",
            "hide",
            "harvest",
            "control_units",
            "unit_skill",
            "leave_battle",
        }
        for tactical_action in tactical_actions:
            allowed[tactical_action].add("encounter")
        allowed["buy"].update(params.keys() & {"unit_price"})
        allowed["sell"].update(params.keys() & {"unit_price"})
        for purchase in ("buy", "bag_upgrade"):
            allowed[purchase].update(params.keys() & {"bank_permission"})
        if (
            not isinstance(action, str)
            or action not in allowed
            or (
                set(params) != allowed[action]
                and not (
                    action in tactical_actions
                    and set(params) == allowed[action] - {"encounter"}
                )
                and not (
                    action
                    in (
                        "move_axis",
                        "stop_move",
                        "pace",
                        "strike",
                        "skill",
                        "harvest",
                        "inn",
                        "buy",
                        "sell",
                        "bag_upgrade",
                        "bank",
                        "lore",
                    )
                    and set(params)
                    in (
                        allowed[action] | {"position"},
                        (allowed[action] - {"encounter"}) | {"position"},
                        allowed[action] | {"position", "position_seq"},
                        (allowed[action] - {"encounter"})
                        | {"position", "position_seq"},
                    )
                )
                and not (
                    action in ("move", "travel")
                    and set(params)
                    in (
                        allowed[action] | {"paths"},
                        (allowed[action] - {"world_context"}) | {"paths"},
                    )
                )
                and not (
                    action in ("move", "travel", "explore", "talk")
                    and set(params) == allowed[action] - {"world_context"}
                )
                and not (action == "tutorial" and not params)
                and not (
                    action == "attack" and set(params) == allowed[action] | {"target"}
                )
            )
        ):
            raise GameError("invalid_command", "Commande ou paramètres invalides.")
        if "field_mode" in params and type(params["field_mode"]) is not bool:
            raise GameError("invalid_command", "Mode de zone invalide.")
        if "encounter" in params and (
            type(params["encounter"]) is not int or params["encounter"] < 1
        ):
            raise GameError("invalid_encounter", "Combat invalide.")
        if "revision" in params and (
            type(params["revision"]) is not int or params["revision"] < 0
        ):
            raise GameError("invalid_revision", "Version invalide.")
        try:
            fingerprint = digest(
                json.dumps(
                    [action, params, "compact"] if _compact else [action, params],
                    sort_keys=True,
                    allow_nan=False,
                )
            )
        except (TypeError, ValueError):
            raise GameError("invalid_command", "Paramètres invalides.") from None
        with self._transaction():
            player = self._authenticate(token)
            command = Command(request_id, player["id"], action, params)
            if self.db.execute(
                "SELECT 1 FROM account_characters WHERE player_id=?", (player["id"],)
            ).fetchone():
                self._admit(player["id"])
            wall = time.time()
            prune_receipts(self.db, wall)
            old = self.db.execute(
                "SELECT * FROM receipts WHERE player_id=? AND request_id=?",
                (player["id"], request_id),
            ).fetchone()
            if old:
                if old["fingerprint"] != fingerprint:
                    raise GameError(
                        "request_conflict",
                        "Cet identifiant correspond à une autre commande.",
                        409,
                    )
                return decode_receipt(old["response"])
            now = self._now()
            self._expire(now)
            command_params = dict(command.parameters)
            result = (
                self._execute(
                    player,
                    command.action,
                    command_params,
                    now,
                    compact=True,
                    command=command,
                )
                if _compact
                else self._execute(
                    player, command.action, command_params, now, command=command
                )
            )
            self.dirty_sessions.add(result["session"]["id"])
            self.db.execute(
                "INSERT INTO receipts VALUES (?, ?, ?, ?)",
                (
                    player["id"],
                    request_id,
                    fingerprint,
                    encode_receipt(
                        compact_receipt(result) if self.compact_receipts else result
                    ),
                ),
            )
            self.db.execute(
                "INSERT INTO receipt_expiry VALUES(?,?,?)",
                (player["id"], request_id, wall + RETENTION_SECONDS),
            )
            return result

    def _bind_discord(self, guild_id, user_id, name, class_name):
        if not all(
            isinstance(v, str) and re.fullmatch(r"[0-9]{1,20}", v)
            for v in (guild_id, user_id)
        ):
            raise GameError("invalid_identity", "Identité Discord invalide.")
        scope = f"discord:{guild_id}"
        with self._transaction():
            existing = self.db.execute(
                "SELECT id FROM players WHERE scope=? AND external_id=?",
                (scope, user_id),
            ).fetchone()
            if existing is None:
                return self._register(name, class_name, scope, user_id)["token"]
            token = secrets.token_urlsafe(32)
            self.db.execute(
                "UPDATE players SET token_hash=? WHERE id=?",
                (digest(token), existing["id"]),
            )
            return token

    def _execute(self, player, action, params, now, compact=False, command=None):
        player_id = player["id"]
        from .content import WORLD

        account_character = self.db.execute(
            "SELECT 1 FROM account_characters WHERE player_id=?", (player_id,)
        ).fetchone()
        pvp_enabled = bool(WORLD.get("pvp_enabled", False))
        if action in ("start", "attack") and account_character and not pvp_enabled:
            raise GameError(
                "pvp_disabled",
                "Le PvP optionnel est désactivé dans le Controller.",
                403,
            )
        if action == "join" and not self.legacy_auth and not pvp_enabled:
            raise GameError(
                "social_required",
                "Rejoignez une équipe depuis Social ; le PvP optionnel est désactivé.",
                410,
            )
        if action == "tutorial":
            return self._execute_tutorial(player, action, params, now, compact)
        if action == "trade":
            return self._execute_trade(player, action, params, now, compact)
        if action in ("world_help", "world_buy", "world_sell"):
            return self._execute_living_world(player, action, params, now, compact)
        if action in (
            "coach",
            "inn",
            "enter_zone",
            "explore",
            "strike",
            "skill",
            "rest",
            "recovery",
            "pace",
            "religion",
            "travel",
            "move",
            "talk",
            "story",
            "craft",
            "upgrade",
            "equip",
            "unequip",
            "discard",
            "bag_upgrade",
            "bank",
            "lore",
            "endgame_claim",
            "buy",
            "sell",
            "walk",
            "move_axis",
            "battle_move",
            "stop_move",
            "hide",
            "harvest",
            "leave_battle",
            "control_units",
            "unit_order",
            "unit_skill",
        ):
            # Directions and free paths share the existing authenticated adventure flow.
            return self._execute_adventure(
                player, action, params, now, compact, command
            )
        if action in ("create", "join") and self._active(player_id):
            raise GameError(
                "already_active",
                "Quittez votre session actuelle avant d'en rejoindre une autre.",
                409,
            )
        if action == "create":
            return self._execute_create(player, action, params, now, compact)
        if action == "join":
            return self._execute_join(player, action, params, now, compact)
        else:
            return self._execute_duel(player, action, params, now, compact)

    def _execute_tutorial(self, player, action, params, now, compact):
        player_id = player["id"]
        session = self._active(player_id)
        if session is None:
            created = self._execute(player, "create", {}, now)
            session = self._session(player, created["session"]["id"])
        if session["state"] != "lobby" or session["owner"] != player_id:
            raise GameError(
                "not_ready",
                "Le créateur peut commencer le tutoriel depuis son salon.",
                409,
            )
        players = self.db.execute(
            "SELECT p.* FROM players p JOIN members m ON m.player_id=p.id WHERE m.session_id=?",
            (session["id"],),
        ).fetchall()
        party = tutorial.new_party(players)
        if params.get("field_mode"):
            tutorial.fields.start(party, now)
        self.db.execute(
            "INSERT INTO tutorials VALUES (?, ?)",
            (session["id"], json.dumps(party)),
        )
        self.db.execute(
            "UPDATE sessions SET state='running', revision=revision+1 WHERE id=?",
            (session["id"],),
        )
        self._event(
            session["id"],
            now,
            "Bienvenue dans la clairière. Le tutoriel peut se jouer seul ou avec un compagnon.",
        )
        return {
            "session": self._snapshot(
                player, self._session(player, session["id"]), now, compact=compact
            )
        }

    def _execute_trade(self, player, action, params, now, compact):
        player_id = player["id"]
        from . import content, economy, tactics

        session = self._session(player, params["session_id"])
        if params["revision"] > session["revision"]:
            raise GameError(
                "stale_revision",
                "La version demandée est plus récente que l'état serveur.",
                409,
            )
        target_id = params["target_player"]
        item, quantity, gold = params["item"], params["quantity"], params["gold"]
        if (
            not isinstance(target_id, str)
            or target_id == player_id
            or not isinstance(item, str)
            or type(quantity) is not int
            or type(gold) is not int
            or quantity < 0
            or gold < 0
            or quantity > content.WORLD["trade_max_quantity"]
            or gold > content.WORLD["trade_max_gold"]
            or not quantity
            and not gold
            or quantity
            and item not in economy.prices()
        ):
            raise GameError("invalid_trade", "Échange invalide.")
        source_account = self.db.execute(
            "SELECT account_id FROM account_characters WHERE player_id=?",
            (player_id,),
        ).fetchone()
        target_account = self.db.execute(
            "SELECT account_id FROM account_characters WHERE player_id=?",
            (target_id,),
        ).fetchone()
        if not source_account or not target_account:
            raise GameError(
                "trade_forbidden", "Les échanges exigent deux comptes joueurs.", 403
            )
        source_team, target_team = (
            self._team(source_account[0]),
            self._team(target_account[0]),
        )
        if not source_team or not target_team or source_team["id"] != target_team["id"]:
            raise GameError(
                "trade_forbidden",
                "Les échanges sont réservés aux alliés de la même équipe.",
                403,
            )
        source_location, target_location = (
            self._character_location(player_id),
            self._character_location(target_id),
        )
        same_location = source_location.get("zone") is not None and source_location.get(
            "zone"
        ) == target_location.get("zone")
        if source_location.get("map") or target_location.get("map"):
            same_location = same_location and source_location.get(
                "map"
            ) == target_location.get("map")
            a, b = source_location.get("position"), target_location.get("position")
            same_location = (
                same_location
                and isinstance(a, list)
                and isinstance(b, list)
                and tactics.distance(a, b) <= 1.5
            )
        else:
            same_location = same_location and source_location.get(
                "point"
            ) == target_location.get("point")
        if not same_location:
            raise GameError(
                "trade_distance",
                "Rapprochez-vous de votre allié pour échanger.",
                409,
            )
        source_row = self.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?", (session["id"],)
        ).fetchone()
        target_row = self.db.execute(
            """SELECT t.session_id,t.data FROM tutorials t JOIN members m ON m.session_id=t.session_id
            JOIN sessions s ON s.id=t.session_id WHERE m.player_id=? ORDER BY s.created DESC LIMIT 1""",
            (target_id,),
        ).fetchone()
        if source_row is None or target_row is None:
            raise GameError("not_tutorial", "Aventure introuvable.", 409)
        source_party = json.loads(source_row[0])
        target_party = (
            source_party
            if target_row["session_id"] == session["id"]
            else json.loads(target_row["data"])
        )
        economy.migrate(source_party)
        economy.migrate(target_party)
        if economy.lock_reason(source_party, player_id) or economy.lock_reason(
            target_party, target_id
        ):
            raise GameError(
                "trade_busy",
                "Impossible d’échanger pendant un combat ou un trajet.",
                409,
            )
        if quantity:
            source_inventory = source_party["inventory"][player_id]
            if source_inventory.get(item, 0) < quantity:
                raise GameError("missing_materials", "Matériaux insuffisants.", 409)
            from . import carrying

            carrying.ensure_fits(target_party, target_id, {item: quantity}, GameError)
            source_inventory[item] -= quantity
            target_inventory = target_party["inventory"][target_id]
            target_inventory[item] = target_inventory.get(item, 0) + quantity
        if gold:
            if source_party["gold"][player_id] < gold:
                raise GameError("missing_gold", "Monnaie insuffisante.", 409)
            source_party["gold"][player_id] -= gold
            target_party["gold"][target_id] += gold
        from . import carrying

        carrying.sync(source_party, now)
        carrying.sync(target_party, now)
        self.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (json.dumps(source_party), session["id"]),
        )
        self.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (json.dumps(target_party), target_row["session_id"]),
        )
        self.db.execute(
            "UPDATE sessions SET revision=revision+1 WHERE id IN (?,?)",
            (session["id"], target_row["session_id"]),
        )
        self.dirty_sessions.add(target_row["session_id"])
        label = economy.prices().get(item, {}).get("name", item) if quantity else ""
        self._event(
            session["id"],
            now,
            f"Échange vers un allié : {quantity} {label}".strip()
            + (f" · {money.label(gold)}" if gold else ""),
        )
        return {
            "session": self._snapshot(
                player, self._session(player, session["id"]), now, compact=compact
            )
        }

    def _execute_adventure(self, player, action, params, now, compact, command=None):
        player_id = player["id"]
        session = self._session(player, params["session_id"])
        if session["state"] != "running" and not (
            session["state"] == "finished"
            and self.db.execute(
                "SELECT 1 FROM tutorials WHERE session_id=?", (session["id"],)
            ).fetchone()
        ):
            raise GameError("not_running", "Le tutoriel n'est pas en cours.", 409)
        row = self.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?", (session["id"],)
        ).fetchone()
        if row is None:
            raise GameError("not_tutorial", "Cette session n'est pas un tutoriel.", 409)
        party = json.loads(row[0])
        same_encounter = (
            type(params.get("encounter")) is int
            and params["encounter"] == party.get("encounter_number")
            and party.get("battle")
        )
        if params["revision"] > session["revision"]:
            raise GameError(
                "stale_revision",
                "La version demandée est plus récente que l'état serveur.",
                409,
            )
        if "encounter" in params and not same_encounter:
            raise GameError("stale_encounter", "Ce combat n’est plus actif.", 409)
        merchant_state = None
        if (
            action in ("buy", "sell", "story", "coach", "inn")
            and self.world_life is not None
        ):
            realm = self.runtime_presence.get(player_id, {}).get("realm", 1)
            merchant_state = deepcopy(self.world_life.load(realm, now))
            party["_merchant_ledger"] = deepcopy(
                merchant_state.get("fixed_merchants", {})
            )
        battle_before = party.get("battle") or {}
        positions_before = {
            key: tuple(unit.get("position", ()))
            for key, unit in battle_before.get("players", {}).items()
        }
        rng, persistent_rng, initial_rng_state = self._session_random(
            party, session["id"]
        )
        command = command or Command("internal-command", player_id, action, params)
        state = SimulationState(
            session_id=session["id"],
            revision=session["revision"],
            tick=session["revision"],
            game_time=now,
            data={"party": party},
        )
        transition = self.simulation_engine.execute_command(
            state,
            command,
            TickContext(state.tick, now, 0.0, rng),
            GameError,
        )
        party, messages = self._apply_simulation_transition(
            transition, rng, persistent_rng, initial_rng_state
        )
        if merchant_state is not None:
            ledger = party.pop("_merchant_ledger")
            if ledger != merchant_state.get("fixed_merchants", {}):
                merchant_state["fixed_merchants"] = ledger
                self.world_life.save(realm, merchant_state)
                party["autosave_checkpoint"] = party.get("autosave_checkpoint", 0) + 1
        from . import achievements, carrying, fields, tactics

        messages.extend(achievements.settle(party))
        carrying.sync(party, now)
        vision = None
        battle_after = party.get("battle") or {}
        positions_after = {
            key: tuple(unit.get("position", ()))
            for key, unit in battle_after.get("players", {}).items()
        }
        movement_actions = ("walk", "battle_move", "move_axis", "stop_move")
        position_changed = positions_before != positions_after
        if party.get("battle") and (action in movement_actions or position_changed):
            battle = party["battle"]
            fields.reveal(party)
            if party.get("environment", {}).get("enabled"):
                tactics.vision_cells(party)
            if compact:
                vision = {
                    "encounter": party["encounter_number"],
                    "map": tactics.PRESETS[battle["preset"]]["id"],
                }
                if party.get("field_map"):
                    vision["explored"] = battle.get("explored", [])
                if party.get("environment", {}).get("enabled"):
                    vision["visible_cells"] = battle.get("visible_cells", [])
        self.record_party_locations(party)
        self.simulation_store.save_state(transition.state)
        for message in messages:
            self._event(session["id"], now, message)
        result = {
            "session": self._snapshot(
                player, self._session(player, session["id"]), now, compact=compact
            )
        }
        if vision is not None:
            result["vision"] = vision
        return result

    def _execute_create(self, player, action, params, now, compact):
        player_id = player["id"]
        if self.db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] >= 2000:
            raise GameError("capacity", "Capacité des sessions atteinte.", 429)
        session_id = secrets.token_hex(16)
        invite = secrets.token_urlsafe(16)
        self.db.execute(
            "INSERT INTO sessions VALUES (?, ?, ?, ?, 'lobby', 1, ?, NULL, ?)",
            (
                session_id,
                player["scope"],
                player_id,
                digest(invite),
                now + self.lobby_duration,
                now,
            ),
        )
        self.db.execute(
            "INSERT INTO members VALUES (?, ?, ?, 0)",
            (session_id, player_id, player["hp"]),
        )
        self._event(
            session_id,
            now,
            "Salon créé. Partagez l'invitation avec le second joueur.",
        )
        session = self._session(player, session_id)
        return {
            "session": self._snapshot(player, session, now, compact=compact),
            "invite": invite,
        }

    def _execute_join(self, player, action, params, now, compact):
        player_id = player["id"]
        invite = params["invite"]
        if not isinstance(invite, str) or not 16 <= len(invite) <= 64:
            raise GameError("invalid_invite", "Invitation invalide.", 404)
        session = self.db.execute(
            "SELECT * FROM sessions WHERE invite_hash=? AND scope=? AND state='lobby'",
            (digest(invite), player["scope"]),
        ).fetchone()
        if session is None:
            raise GameError("invalid_invite", "Invitation invalide ou expirée.", 404)
        count = self.db.execute(
            "SELECT COUNT(*) FROM members WHERE session_id=?", (session["id"],)
        ).fetchone()[0]
        limit = (
            tutorial.content.DATA["gameplay"]["rules"]["social"]["team_capacity"]
            if self.db.execute(
                "SELECT 1 FROM account_characters WHERE player_id=?", (player_id,)
            ).fetchone()
            else 2
        )
        if count >= limit:
            raise GameError("full", f"Le salon contient déjà {limit} joueurs.", 409)
        self.db.execute(
            "INSERT INTO members VALUES (?, ?, ?, 0)",
            (session["id"], player_id, player["hp"]),
        )
        self.db.execute(
            "UPDATE sessions SET revision=revision+1 WHERE id=?", (session["id"],)
        )
        self._event(session["id"], now, f"{player['name']} a rejoint le salon.")
        session = self._session(player, session["id"])
        return {"session": self._snapshot(player, session, now, compact=compact)}

    def _execute_duel(self, player, action, params, now, compact):
        player_id = player["id"]
        session = self._session(player, params["session_id"])
        if (
            action in ("attack", "start")
            and self.db.execute(
                "SELECT 1 FROM tutorials WHERE session_id=?", (session["id"],)
            ).fetchone()
        ):
            raise GameError("not_duel", "Utilisez les actions du tutoriel.", 409)
        if session["state"] == "finished":
            raise GameError("finished", "La session est terminée.", 409)
        if params["revision"] > session["revision"]:
            raise GameError(
                "stale_revision",
                "La version demandée est plus récente que l'état serveur.",
                409,
            )
        if action == "start":
            if session["owner"] != player_id:
                raise GameError(
                    "forbidden", "Seul le créateur peut démarrer le duel.", 403
                )
            count = self.db.execute(
                "SELECT COUNT(*) FROM members WHERE session_id=?", (session["id"],)
            ).fetchone()[0]
            if session["state"] != "lobby" or count != 2:
                raise GameError(
                    "not_ready", "Deux joueurs doivent rejoindre le salon.", 409
                )
            self.db.execute(
                "UPDATE sessions SET state='running', deadline=?, revision=revision+1 WHERE id=?",
                (now + self.match_duration, session["id"]),
            )
            self._event(
                session["id"],
                now,
                "Le duel commence. Une action toutes les 1,2 seconde réelle.",
            )
        elif action == "leave":
            opponent = self.db.execute(
                "SELECT player_id FROM members WHERE session_id=? AND player_id<>?",
                (session["id"], player_id),
            ).fetchone()
            winner = opponent[0] if session["state"] == "running" and opponent else None
            self.db.execute(
                "UPDATE sessions SET state='finished', winner=?, revision=revision+1 WHERE id=?",
                (winner, session["id"]),
            )
            self._event(session["id"], now, f"{player['name']} quitte la session.")
        elif action == "attack":
            if session["state"] != "running":
                raise GameError("not_running", "Le duel n'a pas commencé.", 409)
            actor = self.db.execute(
                "SELECT * FROM members WHERE session_id=? AND player_id=?",
                (session["id"], player_id),
            ).fetchone()
            target = self.db.execute(
                "SELECT * FROM members WHERE session_id=? AND player_id<>?",
                (session["id"], player_id),
            ).fetchone()
            if actor["hp"] <= 0 or not target or target["hp"] <= 0:
                raise GameError("invalid_target", "Aucune cible vivante.", 409)
            if "target" in params and params["target"] != target["player_id"]:
                raise GameError(
                    "invalid_target",
                    "Cet adversaire n'est pas une cible valide de votre duel.",
                )
            if actor["ready_at"] > now:
                raise GameError(
                    "cooldown", "Votre attaque n'est pas encore disponible.", 409
                )
            hp = max(0, target["hp"] - player["damage"])
            self.db.execute(
                "UPDATE members SET hp=? WHERE session_id=? AND player_id=?",
                (hp, session["id"], target["player_id"]),
            )
            self.db.execute(
                "UPDATE members SET ready_at=? WHERE session_id=? AND player_id=?",
                (now + self.cooldown, session["id"], player_id),
            )
            self.db.execute(
                "UPDATE sessions SET revision=revision+1 WHERE id=?",
                (session["id"],),
            )
            self._event(
                session["id"],
                now,
                f"{player['name']} attaque : {min(player['damage'], target['hp'])} dégâts.",
            )
            if hp == 0:
                self.db.execute(
                    "UPDATE sessions SET state='finished', winner=? WHERE id=?",
                    (player_id, session["id"]),
                )
                self._event(session["id"], now, f"{player['name']} remporte le duel.")
        session = self._session(player, session["id"])
        return {"session": self._snapshot(player, session, now, compact=compact)}

    def _chat_team_session(self, player, session_id):
        linked = self.db.execute(
            "SELECT account_id FROM account_characters WHERE player_id=?",
            (player["id"],),
        ).fetchone()
        team = self._team(linked[0]) if linked else None
        if team:
            session_id = "team:" + team["id"]
        return session_id
