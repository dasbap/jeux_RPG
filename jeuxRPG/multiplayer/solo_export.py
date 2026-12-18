"""One-way, account-authenticated copies into an independent solo database."""

import base64
import json
import time

from .clock import GameClock

# Explicitly copy gameplay data, never online authentication or social records.
PARTY_KEYS = frozenset(
    [
        "characters",
        "inventory",
        "bags",
        "gold",
        "equipment",
        "stored_equipment",
        "known_equipment",
        "bank_accounts",
        "bestiary_notes",
        "cartography",
        "equipment_set_bonuses",
        "narrative_state",
        "inns",
        "achievements",
        "custom_quests",
        "endgame",
        "quest",
        "kills",
        "zone_kills",
        "step",
        "combat_step",
        "position",
        "visited",
        "seen_mobs",
        "seen_spawnpoints",
        "encounter_number",
        "ready",
        "effect_at",
        "skill_ready",
        "resource_at",
        "hp_regen",
        "regen_fraction",
        "fatigue",
        "rules_version",
        "battle",
        "mobs",
        "mob",
        "fields",
        "field_map",
        "field_mode",
        "field_now",
        "field_return_entry",
        "field_return_from",
        "linked_companions",
        "spawn_timers",
        "environment",
        "transit",
        "journey",
        "training",
        "combat_size",
        "control_credit",
    ]
)
TRANSIENT_KEYS = {"visual_events", "rendezvous", "chat", "messages", "log"}
OMIT = object()


def _foreign(identifier, others):
    return isinstance(identifier, str) and any(other in identifier for other in others)


def _player_ids(value):
    """Include departed group members still referenced by saved map snapshots."""
    result = set()
    if isinstance(value, dict):
        for key in ("players", "characters"):
            if isinstance(value.get(key), dict):
                result.update(value[key])
        for item in value.values():
            result.update(_player_ids(item))
    elif isinstance(value, list):
        for item in value:
            result.update(_player_ids(item))
    return result


def _personal(value, original, local, others):
    if isinstance(value, dict):
        if _foreign(value.get("owner"), others):
            return OMIT
        result = {}
        for key, item in value.items():
            if key in TRANSIENT_KEYS or _foreign(key, others):
                continue
            copied = _personal(item, original, local, others)
            if copied is not OMIT:
                result[key.replace(original, local)] = copied
        return result
    if isinstance(value, list):
        items = [
            _personal(item, original, local, others)
            for item in value
            if not _foreign(item, others)
        ]
        return [item for item in items if item is not OMIT]
    if isinstance(value, str):
        # A mob may have been targeting another group member at snapshot time.
        return None if _foreign(value, others) else value.replace(original, local)
    return value


def _copy_adventure(game, player, party, now):
    original, local = player["id"], game.characters()["selected"]
    others = _player_ids(party) - {original}
    copied = _personal(
        {key: value for key, value in party.items() if key in PARTY_KEYS},
        original,
        local,
        others,
    )
    actor = game.service._authenticate(game.selected_token())
    result = game.service._execute_create(actor, "create", {}, now, False)
    room = result["session"]["id"]
    game.db.execute(
        "UPDATE sessions SET state='running', revision=1 WHERE id=?", (room,)
    )
    game.db.execute("INSERT INTO tutorials VALUES(?,?)", (room, json.dumps(copied)))
    game.db.execute("DELETE FROM events WHERE session_id=?", (room,))


def export_solo(service, token):
    from .browser_solo import MAX_SAVE_BYTES, SoloGame
    from .service import GameError

    with service._lock:
        # Legacy/local tokens are deliberately insufficient for online export.
        service.account_identity(token)
        player = dict(service._authenticate(token))
        row = service.db.execute(
            """SELECT t.data FROM tutorials t JOIN members m ON m.session_id=t.session_id
            JOIN sessions s ON s.id=t.session_id WHERE m.player_id=?
            ORDER BY s.created DESC LIMIT 1""",
            (player["id"],),
        ).fetchone()
        party = json.loads(row[0]) if row else None
        now = service.clock.now()
    game = SoloGame()
    try:
        game.service.clock = GameClock(time.time(), epoch_game=now, minimum_game=now)
        for key, value in {
            "epoch_wall": time.time(),
            "epoch_game": now,
            "last_game": now,
            "clock_ratio": GameClock.ratio,
        }.items():
            game.db.execute(
                "INSERT OR REPLACE INTO meta VALUES(?,?)", (key, str(value))
            )
        game.choose(
            {
                "action": "create",
                "name": player["name"],
                "class_name": player["class_name"],
            }
        )
        if party:
            _copy_adventure(game, player, party, now)
        saved = game.save()
        if len(saved) > MAX_SAVE_BYTES:
            raise GameError(
                "save_too_large", "Copie solo trop volumineuse (maximum 32 Mo).", 413
            )
        return {
            "filename": "jeux-rpg-online-vers-solo.sqlite3",
            "data": base64.b64encode(saved).decode("ascii"),
        }
    finally:
        game.close()
