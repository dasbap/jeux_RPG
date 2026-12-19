import concurrent.futures
import copy
import json
import sqlite3
import threading
import time

import pytest

from jeuxRPG.multiplayer import carrying, forge, schema, tactics, tutorial
from jeuxRPG.multiplayer.p2p_host import (
    RESUME_TOKEN_TTL_SECONDS,
    P2PHostRuntime,
)
from jeuxRPG.multiplayer.service import GameError, digest
from jeuxRPG.multiplayer.simulation_rng import SimulationRNG


def test_host_runtime_close_is_idempotent():
    host = P2PHostRuntime()

    host.close()
    host.close()

    response = json.loads(host.handle({"type": "state", "client_id": "closed-client"}))

    assert response == {
        "status": 503,
        "body": {
            "error": "host_closed",
            "message": "L'hôte local est fermé.",
        },
    }


def test_host_runtime_handles_requests_before_close():
    host = P2PHostRuntime()

    try:
        registered = json.loads(
            host.handle(
                {
                    "type": "register",
                    "client_id": "lifecycle-client",
                    "name": "Joueur cycle de vie",
                    "class_name": "Knight",
                    "resume_token": "a" * 64,
                }
            )
        )

        assert registered["status"] == 200
        assert registered["body"]["player"]["name"] == "Joueur cycle de vie"
        assert "token" not in registered["body"]

        host.close()

        closed = json.loads(
            host.handle({"type": "state", "client_id": "lifecycle-client"})
        )
        assert closed["status"] == 503
        assert closed["body"]["error"] == "host_closed"
    finally:
        host.close()


def test_host_runtime_reopens_file_backed_database(tmp_path):
    database_path = tmp_path / "p2p-host.sqlite3"
    host = P2PHostRuntime(database_path=str(database_path))

    host.register(
        "persistent-client",
        "Joueur persistant",
        "Knight",
        "b" * 64,
    )
    created = host.command("persistent-client", "persistent-create", "create", {})
    session_id = created["session"]["id"]
    revision = created["session"]["revision"]
    host.close()

    restored = P2PHostRuntime(database_path=str(database_path))
    try:
        row = restored.db.execute(
            "SELECT revision FROM sessions WHERE id=?",
            (session_id,),
        ).fetchone()
        assert row is not None
        assert row["revision"] == revision

        resumed = restored.resume(
            "persistent-client",
            "b" * 64,
            "c" * 64,
            session_id,
        )
        assert resumed["state"]["revision"] == revision
        assert resumed["resume_token"] == "c" * 64
        assert "token" not in resumed
        assert restored.state("persistent-client", session_id)["revision"] == revision
    finally:
        restored.close()


def test_host_runtime_migrates_historical_file_backed_database(tmp_path):
    database_path = tmp_path / "p2p-host-historical.sqlite3"
    connection = sqlite3.connect(database_path)
    try:
        initial_migration = schema.MIGRATIONS / "0001_initial.sql"
        assert schema.current_version(connection) == 0
        connection.executescript(initial_migration.read_text(encoding="utf-8"))
        connection.execute("UPDATE schema_version SET version=1 WHERE id=1")
        connection.execute(
            "INSERT INTO players VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "legacy-player",
                digest("legacy-internal-token"),
                "local",
                None,
                "Joueur historique",
                "Knight",
                100,
                10,
            ),
        )
        connection.execute(
            "INSERT INTO receipts VALUES (?, ?, ?, ?)",
            (
                "legacy-player",
                "legacy-request",
                "legacy-fingerprint",
                '{"legacy":true}',
            ),
        )
        connection.commit()
    finally:
        connection.close()

    host = P2PHostRuntime(database_path=str(database_path))
    try:
        assert schema.current_version(host.db) == 5
        player = host.db.execute(
            "SELECT name, class_name, hp, damage FROM players WHERE id=?",
            ("legacy-player",),
        ).fetchone()
        assert tuple(player) == ("Joueur historique", "Knight", 100, 10)
        receipt = host.db.execute(
            "SELECT fingerprint, response FROM receipts WHERE player_id=? AND request_id=?",
            ("legacy-player", "legacy-request"),
        ).fetchone()
        assert tuple(receipt) == (
            "legacy-fingerprint",
            '{"legacy":true}',
        )
        expiry_count = host.db.execute(
            "SELECT COUNT(*) FROM receipt_expiry WHERE player_id=? AND request_id=?",
            ("legacy-player", "legacy-request"),
        ).fetchone()[0]
        assert expiry_count == 1
        p2p_clients_table = host.db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='p2p_clients'"
        ).fetchone()
        assert p2p_clients_table is not None
        columns = {row["name"] for row in host.db.execute("PRAGMA table_info(events)")}
        assert {"sequence", "tick", "event_type"} <= columns
    finally:
        host.close()


def test_resume_token_is_rotated_and_cannot_be_reused():
    host = P2PHostRuntime()
    try:
        host.register("rotate-client", "Joueur rotation", "Knight", "d" * 64)

        resumed = host.resume("rotate-client", "d" * 64, "e" * 64)

        assert resumed["resume_token"] == "e" * 64
        stored_hash = host.db.execute(
            "SELECT resume_token_hash FROM p2p_clients WHERE client_id=?",
            ("rotate-client",),
        ).fetchone()["resume_token_hash"]
        assert stored_hash == digest("e" * 64)
        assert stored_hash != "e" * 64
        response = json.loads(
            host.handle(
                {
                    "type": "resume",
                    "client_id": "rotate-client",
                    "resume_token": "d" * 64,
                    "next_resume_token": "f" * 64,
                }
            )
        )
        assert response["status"] == 401
    finally:
        host.close()


def test_resume_rejects_expired_and_revoked_tokens():
    host = P2PHostRuntime()
    try:
        host.register("expired-client", "Joueur expiré", "Knight", "1" * 64)
        host.db.execute(
            "UPDATE p2p_clients SET expires_at=? WHERE client_id=?",
            (time.time() - 1, "expired-client"),
        )
        expired = json.loads(
            host.handle(
                {
                    "type": "resume",
                    "client_id": "expired-client",
                    "resume_token": "1" * 64,
                    "next_resume_token": "2" * 64,
                }
            )
        )
        assert expired["status"] == 401

        host.register("revoked-client", "Joueur révoqué", "Knight", "3" * 64)
        host.revoke("revoked-client")
        revoked = json.loads(
            host.handle(
                {
                    "type": "resume",
                    "client_id": "revoked-client",
                    "resume_token": "3" * 64,
                    "next_resume_token": "4" * 64,
                }
            )
        )
        assert revoked["status"] == 401
    finally:
        host.close()


def test_resume_token_expiry_is_bounded():
    assert RESUME_TOKEN_TTL_SECONDS == 30 * 24 * 60 * 60


def test_host_rejects_untrusted_incoming_command_parameters():
    host = P2PHostRuntime()
    try:
        host.register("invalid-command-client", "Client invalide", "Knight", "6" * 64)
        session_count = host.service.simulation_store.count_sessions()
        for request_id, params in (
            ("invalid-command-01", []),
            ("invalid-command-02", {"unexpected": "forged-value"}),
            ("invalid-command-03", {"token": "forged-token"}),
            ("invalid-command-04", {"request_id": "forged-request"}),
            ("invalid-command-05", {"action": "create"}),
            ("invalid-command-06", {"_compact": True}),
        ):
            response = json.loads(
                host.handle(
                    {
                        "type": "command",
                        "client_id": "invalid-command-client",
                        "request_id": request_id,
                        "action": "tutorial",
                        "params": params,
                    }
                )
            )
            assert response["status"] == 400
            assert response["body"]["error"] == "invalid_command"
        assert host.service.simulation_store.count_sessions() == session_count
    finally:
        host.close()


def test_resume_rejects_malformed_or_unchanged_rotation_token():
    host = P2PHostRuntime()
    try:
        host.register("invalid-client", "Joueur invalide", "Knight", "5" * 64)

        for next_token in ("invalid", "5" * 64):
            response = json.loads(
                host.handle(
                    {
                        "type": "resume",
                        "client_id": "invalid-client",
                        "resume_token": "5" * 64,
                        "next_resume_token": next_token,
                    }
                )
            )
            assert response["status"] == 401
    finally:
        host.close()


def test_host_runtime_preserves_duel_replay_and_authorization_invariants():
    host = P2PHostRuntime()
    try:
        host.register("duel-first", "Premier joueur", "Knight", "a" * 64)
        host.register("duel-second", "Second joueur", "Mage", "b" * 64)
        created = host.command("duel-first", "p2p-create-01", "create", {})
        joined = host.command(
            "duel-second",
            "p2p-join-0001",
            "join",
            {"invite": created["invite"]},
        )
        session_id = joined["session"]["id"]
        started = host.command(
            "duel-first",
            "p2p-start-001",
            "start",
            {
                "session_id": session_id,
                "revision": joined["session"]["revision"],
            },
        )
        revision = started["session"]["revision"]
        params = {"session_id": session_id, "revision": revision}
        first = host.command("duel-first", "p2p-attack-01", "attack", params)
        replay = host.command("duel-first", "p2p-attack-01", "attack", params)

        assert replay == first
        assert first["session"]["revision"] == revision + 1

        with pytest.raises(GameError) as conflict:
            host.command("duel-first", "p2p-attack-01", "leave", params)
        assert conflict.value.code == "request_conflict"

        with pytest.raises(GameError) as unauthorized:
            host.command(
                "unknown-client",
                "p2p-attack-02",
                "attack",
                {
                    "session_id": session_id,
                    "revision": first["session"]["revision"],
                },
            )
        assert unauthorized.value.status == 401

        latest = host.state("duel-second", session_id)
        assert latest["revision"] == first["session"]["revision"]
        assert latest["events"][-1]["event_type"] == "message"
    finally:
        host.close()


def test_host_runtime_executes_movement_inventory_economy_and_equipment_commands(
    monkeypatch,
):
    host = P2PHostRuntime()
    try:
        registered = host.register(
            "adventure-client",
            "Aventurier P2P",
            "Knight",
            "c" * 64,
        )
        player_id = registered["player"]["id"]
        created = host.command("adventure-client", "p2p-tutorial-01", "tutorial", {})
        session_id = created["session"]["id"]
        party = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        party.update(
            step="travel",
            position="rosee",
            quest="completed",
            visited=["clearing", "rosee", "lisiere"],
        )
        party["inventory"][player_id]["peau"] = 2
        host.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (json.dumps(party), session_id),
        )

        moved = host.command(
            "adventure-client",
            "p2p-move-0001",
            "move",
            {
                "session_id": session_id,
                "revision": created["session"]["revision"],
                "destination": "brume",
            },
        )
        assert moved["session"]["tutorial"]["moving"]
        assert moved["session"]["tutorial"]["transit"]["destination"] == "rosee_brume"
        assert (
            moved["session"]["tutorial"]["travel_destination_name"]
            == "Route des Deux Villages"
        )

        discarded = host.command(
            "adventure-client",
            "p2p-discard-01",
            "discard",
            {
                "session_id": session_id,
                "revision": moved["session"]["revision"],
                "item": "peau",
                "quantity": 1,
            },
        )
        saved = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        assert saved["inventory"][player_id]["peau"] == 1
        assert discarded["session"]["revision"] == moved["session"]["revision"] + 1

        party = saved
        party["position"] = "forge"
        party["transit"] = None
        party["journey"] = []
        party["battle"] = None
        party["gold"][player_id] = 100
        host.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (json.dumps(party), session_id),
        )
        bought = host.command(
            "adventure-client",
            "p2p-buy-0001",
            "buy",
            {
                "session_id": session_id,
                "revision": discarded["session"]["revision"],
                "npc": "forge",
                "item": "peau",
                "quantity": 1,
            },
        )
        bought_party = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        assert bought_party["inventory"][player_id]["peau"] == 2
        assert bought_party["gold"][player_id] < 100

        sold = host.command(
            "adventure-client",
            "p2p-sell-0001",
            "sell",
            {
                "session_id": session_id,
                "revision": bought["session"]["revision"],
                "npc": "forge",
                "item": "peau",
                "quantity": 1,
            },
        )
        sold_party = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        assert sold_party["inventory"][player_id]["peau"] == 1
        assert sold_party["gold"][player_id] > bought_party["gold"][player_id]
        assert sold["session"]["revision"] == bought["session"]["revision"] + 1

        monkeypatch.setattr(forge, "rosee_unlocked", lambda *args: True)
        monkeypatch.setattr(carrying, "rules", lambda: None)
        recipe = forge.RECIPES["veste"]
        party = sold_party
        party.pop("field_map", None)
        party["position"] = "forge"
        party["battle"] = None
        party["transit"] = None
        party["inventory"][player_id] = dict.fromkeys(recipe["cost"], 10000)
        host.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (json.dumps(party), session_id),
        )
        crafted = host.command(
            "adventure-client",
            "p2p-craft-0001",
            "craft",
            {
                "session_id": session_id,
                "revision": sold["session"]["revision"],
                "recipe": "veste",
            },
        )
        crafted_party = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        assert "torso" in crafted_party["equipment"][player_id]

        removed = host.command(
            "adventure-client",
            "p2p-unequip-01",
            "unequip",
            {
                "session_id": session_id,
                "revision": crafted["session"]["revision"],
                "recipe": "veste",
            },
        )
        removed_party = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        assert "torso" not in removed_party["equipment"][player_id]
        assert "veste" in removed_party["stored_equipment"][player_id]

        equipped = host.command(
            "adventure-client",
            "p2p-equip-0001",
            "equip",
            {
                "session_id": session_id,
                "revision": removed["session"]["revision"],
                "recipe": "veste",
            },
        )
        equipped_party = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        assert "torso" in equipped_party["equipment"][player_id]
        assert equipped["session"]["revision"] == removed["session"]["revision"] + 1
    finally:
        host.close()


@pytest.mark.parametrize(
    ("action", "extra"),
    [
        ("walk", {"x": 1, "y": 0, "path": [[1, 0]]}),
        ("move_axis", {"x": 1, "y": 0}),
        ("battle_move", {"x": 1, "y": 0, "path": [[1, 0]]}),
        ("stop_move", {}),
    ],
)
def test_p2p_tactical_movement_rejects_commands_without_battle_without_mutation(
    action, extra
):
    host = P2PHostRuntime()
    try:
        host.register(
            "tactical-movement-client",
            "Déplacement P2P",
            "Knight",
            "c" * 64,
        )
        created = host.command(
            "tactical-movement-client",
            "tactical-movement-tutorial",
            "tutorial",
            {},
        )
        session_id = created["session"]["id"]
        before = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        with pytest.raises(GameError) as rejected:
            host.command(
                "tactical-movement-client",
                f"tactical-movement-{action}",
                action,
                {
                    "session_id": session_id,
                    "revision": created["session"]["revision"],
                    **extra,
                },
            )
        assert rejected.value.code == "not_fighting"
        after = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        assert after == before
        assert (
            host.state("tactical-movement-client", session_id)["revision"]
            == created["session"]["revision"]
        )
    finally:
        host.close()


def test_host_runtime_serializes_simultaneous_commands_without_lost_updates():
    host = P2PHostRuntime()
    try:
        host.register("parallel-first", "Premier parallèle", "Knight", "1" * 64)
        host.register("parallel-second", "Second parallèle", "Mage", "2" * 64)
        created = host.command("parallel-first", "parallel-create", "create", {})
        joined = host.command(
            "parallel-second",
            "parallel-join",
            "join",
            {"invite": created["invite"]},
        )
        session_id = joined["session"]["id"]
        started = host.command(
            "parallel-first",
            "parallel-start",
            "start",
            {
                "session_id": session_id,
                "revision": joined["session"]["revision"],
            },
        )
        revision = started["session"]["revision"]
        barrier = threading.Barrier(2)

        def attack(client_id, request_id):
            barrier.wait()
            return host.command(
                client_id,
                request_id,
                "attack",
                {"session_id": session_id, "revision": revision},
            )

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(attack, "parallel-first", "parallel-hit-1")
            second = executor.submit(attack, "parallel-second", "parallel-hit-2")
            results = (first.result(), second.result())

        assert all(result["session"]["revision"] > revision for result in results)
        latest = host.state("parallel-first", session_id)
        assert latest["revision"] == revision + 2
        assert (
            len(
                [
                    event
                    for event in latest["events"]
                    if "attaque" in event["message"].lower()
                ]
            )
            >= 2
        )
    finally:
        host.close()


def test_host_runtime_replay_of_a_concurrent_request_has_one_effect():
    host = P2PHostRuntime()
    try:
        host.register("replay-first", "Premier idempotent", "Knight", "3" * 64)
        host.register("replay-second", "Second idempotent", "Mage", "4" * 64)
        created = host.command("replay-first", "replay-create", "create", {})
        joined = host.command(
            "replay-second",
            "replay-join",
            "join",
            {"invite": created["invite"]},
        )
        session_id = joined["session"]["id"]
        started = host.command(
            "replay-first",
            "replay-start",
            "start",
            {"session_id": session_id, "revision": joined["session"]["revision"]},
        )
        params = {
            "session_id": session_id,
            "revision": started["session"]["revision"],
        }
        barrier = threading.Barrier(2)

        def issue():
            barrier.wait()
            return host.command(
                "replay-first",
                "replay-command-1",
                "attack",
                params,
            )

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(issue)
            second = executor.submit(issue)
            results = (first.result(), second.result())

        assert results[0] == results[1]
        assert (
            host.db.execute(
                "SELECT COUNT(*) FROM receipts WHERE request_id=?",
                ("replay-command-1",),
            ).fetchone()[0]
            == 1
        )
    finally:
        host.close()


def test_corrupt_session_storage_does_not_block_another_session():
    host = P2PHostRuntime()
    try:
        host.register("corrupt-client", "Session corrompue", "Knight", "5" * 64)
        host.register("healthy-client", "Session saine", "Mage", "6" * 64)
        corrupt = host.command("corrupt-client", "corrupt-tutorial", "tutorial", {})
        healthy = host.command("healthy-client", "healthy-tutorial", "tutorial", {})
        corrupt_id = corrupt["session"]["id"]
        healthy_id = healthy["session"]["id"]
        host.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            ("{", corrupt_id),
        )

        failed = json.loads(
            host.handle(
                {
                    "type": "state",
                    "client_id": "corrupt-client",
                    "session_id": corrupt_id,
                }
            )
        )
        restored = json.loads(
            host.handle(
                {
                    "type": "state",
                    "client_id": "healthy-client",
                    "session_id": healthy_id,
                }
            )
        )

        assert failed["status"] == 503
        assert failed["body"]["error"] == "host_storage_unavailable"
        assert restored["status"] == 200
        assert restored["body"]["id"] == healthy_id
    finally:
        host.close()


def test_host_runtime_p2p_strike_range_damage_and_persistence():
    host = P2PHostRuntime()
    try:
        registered = host.register(
            "tactical-client",
            "Combattant P2P",
            "Knight",
            "7" * 64,
        )
        player_id = registered["player"]["id"]
        created = host.command(
            "tactical-client",
            "tactical-tutorial",
            "tutorial",
            {},
        )
        session_id = created["session"]["id"]
        party = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        now = host.service.clock.now()
        tutorial.spawn(party, now, lambda: 0.0, [], origin="explore")
        party["battle"]["players"][player_id].update(
            position=[1, 6],
            hidden=False,
        )
        party["mobs"][0]["position"] = [9, 4]
        host.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (json.dumps(party), session_id),
        )

        revision = created["session"]["revision"]
        before = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        with pytest.raises(GameError) as out_of_range:
            host.command(
                "tactical-client",
                "tactical-strike-out-of-range",
                "strike",
                {
                    "session_id": session_id,
                    "revision": revision,
                    "target": "mob",
                },
            )
        assert out_of_range.value.code == "out_of_range"
        unchanged = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        assert unchanged == before
        assert host.state("tactical-client", session_id)["revision"] == revision

        party["battle"]["players"][player_id].update(position=[9, 5], hidden=False)
        party["mobs"][0]["position"] = [9, 4]
        host.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (json.dumps(party), session_id),
        )
        mob_hp = party["mobs"][0]["stats"]["hp"]["current"]
        struck = host.command(
            "tactical-client",
            "tactical-strike-in-range",
            "strike",
            {
                "session_id": session_id,
                "revision": revision,
                "target": "mob",
            },
        )
        saved = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        assert saved["mobs"][0]["stats"]["hp"]["current"] < mob_hp
        assert struck["session"]["revision"] == revision + 1
        assert struck["session"]["events"][-1]["event_type"] == "message"
        assert "attaque" in struck["session"]["events"][-1]["message"].lower()
        assert host.state("tactical-client", session_id)["revision"] == revision + 1
    finally:
        host.close()


class P2PClock:
    def __init__(self, value=0):
        self.value = value

    def now(self):
        return self.value


def test_p2p_trade_between_local_clients_is_explicitly_forbidden():
    host = P2PHostRuntime()
    try:
        host.register("trade-first", "Premier échange", "Knight", "8" * 64)
        host.register("trade-second", "Second échange", "Mage", "9" * 64)
        created = host.command("trade-first", "trade-create", "create", {})
        joined = host.command(
            "trade-second",
            "trade-join",
            "join",
            {"invite": created["invite"]},
        )
        session_id = joined["session"]["id"]
        target_id = host.service._authenticate(host._token("trade-second"))["id"]
        revision = host.state("trade-first", session_id)["revision"]

        with pytest.raises(GameError) as forbidden:
            host.command(
                "trade-first",
                "trade-local-accounts-forbidden",
                "trade",
                {
                    "session_id": session_id,
                    "revision": revision,
                    "target_player": target_id,
                    "item": "peau",
                    "quantity": 1,
                    "gold": 0,
                },
            )

        assert forbidden.value.code == "trade_forbidden"
        assert host.state("trade-first", session_id)["revision"] == revision
    finally:
        host.close()


def test_p2p_living_world_help_updates_shared_world_and_player_atomically():
    host = P2PHostRuntime(clock=P2PClock(), living_world=True)
    try:
        registered = host.register(
            "living-client",
            "Aventurier du monde",
            "Knight",
            "a" * 64,
        )
        player_id = registered["player"]["id"]
        created = host.command("living-client", "living-tutorial", "tutorial", {})
        session_id = created["session"]["id"]
        life = host.service.world_life
        town_id = sorted(life.simulation.catalog["towns"])[0]
        party = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        party.update(
            position=town_id,
            battle=None,
            mobs=[],
            mob=None,
            transit=None,
            journey=[],
            field_mode=False,
        )
        party.pop("field_map", None)
        party["gold"][player_id] = 100
        host.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (json.dumps(party), session_id),
        )
        state = life.advance(1, 0)
        state["towns"][town_id]["food"] = 0
        state["towns"][town_id]["wood"] = 0
        with host.service._transaction():
            life.save(1, state)

        result = host.command(
            "living-client",
            "living-help-supply",
            "world_help",
            {
                "session_id": session_id,
                "revision": created["session"]["revision"],
                "town": town_id,
                "kind": "supply",
            },
        )
        saved_party = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        saved_world = life.load(1, 0)
        town = saved_world["towns"][town_id]

        assert saved_party["gold"][player_id] == 90
        assert (
            saved_party["autosave_checkpoint"]
            == party.get("autosave_checkpoint", 0) + 1
        )
        assert town["food"] == 5
        assert town["wood"] == 3
        assert result["session"]["revision"] == created["session"]["revision"] + 1
        assert result["session"]["events"][-1]["event_type"] == "message"

        before_party = saved_party
        before_world = saved_world
        with pytest.raises(GameError) as rejected:
            host.command(
                "living-client",
                "living-help-invalid",
                "world_help",
                {
                    "session_id": session_id,
                    "revision": result["session"]["revision"],
                    "town": town_id,
                    "kind": "unknown",
                },
            )
        assert rejected.value.code == "invalid_world_action"
        assert (
            json.loads(
                host.db.execute(
                    "SELECT data FROM tutorials WHERE session_id=?",
                    (session_id,),
                ).fetchone()["data"]
            )
            == before_party
        )
        assert life.load(1, 0) == before_world
        assert (
            host.state("living-client", session_id)["revision"]
            == result["session"]["revision"]
        )
    finally:
        host.close()


def test_p2p_independent_sessions_progress_concurrently_without_cross_updates():
    host = P2PHostRuntime()
    try:
        clients = (
            ("session-a-owner", "A1", "b"),
            ("session-a-guest", "A2", "c"),
            ("session-b-owner", "B1", "d"),
            ("session-b-guest", "B2", "e"),
        )
        for client_id, name, token in clients:
            host.register(client_id, name, "Knight", token * 64)

        sessions = []
        for owner, guest, suffix in (
            ("session-a-owner", "session-a-guest", "a"),
            ("session-b-owner", "session-b-guest", "b"),
        ):
            created = host.command(owner, f"parallel-{suffix}-create", "create", {})
            joined = host.command(
                guest,
                f"parallel-{suffix}-join",
                "join",
                {"invite": created["invite"]},
            )
            started = host.command(
                owner,
                f"parallel-{suffix}-start",
                "start",
                {
                    "session_id": joined["session"]["id"],
                    "revision": joined["session"]["revision"],
                },
            )
            sessions.append(
                (owner, started["session"]["id"], started["session"]["revision"])
            )

        barrier = threading.Barrier(2)

        def progress(client_id, session_id, revision, request_id):
            barrier.wait()
            return host.command(
                client_id,
                request_id,
                "attack",
                {"session_id": session_id, "revision": revision},
            )

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            results = [
                executor.submit(
                    progress, owner, session_id, revision, f"parallel-hit-{index}"
                )
                for index, (owner, session_id, revision) in enumerate(sessions)
            ]
            completed = [future.result() for future in results]

        for (owner, session_id, revision), result in zip(
            sessions, completed, strict=True
        ):
            current = host.state(owner, session_id)
            assert result["session"]["revision"] == revision + 1
            assert current["revision"] == revision + 1
            assert any(event["event_type"] == "message" for event in current["events"])

        assert sessions[0][1] != sessions[1][1]
    finally:
        host.close()


def test_p2p_explore_matches_direct_rng_and_persists_rng_state():
    host = P2PHostRuntime(clock=P2PClock())
    try:
        registered = host.register(
            "rng-client",
            "Explorateur déterministe",
            "Knight",
            "f" * 64,
        )
        player_id = registered["player"]["id"]
        created = host.command("rng-client", "rng-tutorial", "tutorial", {})
        session_id = created["session"]["id"]
        row = host.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?",
            (session_id,),
        ).fetchone()
        party = json.loads(row["data"])
        party.update(
            position="clearing",
            battle=None,
            mobs=[],
            transit=None,
            journey=[],
        )
        initial_rng = SimulationRNG.from_state(None, "p2p-rng-parity").export_state()
        party["_simulation_rng"] = initial_rng
        host.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (json.dumps(party), session_id),
        )

        direct_party = copy.deepcopy(party)
        direct_rng = SimulationRNG.from_state(initial_rng, session_id)
        direct_messages, _ = tutorial.execute(
            direct_party,
            player_id,
            "explore",
            {},
            0,
            GameError,
            direct_rng,
        )
        direct_party["_simulation_rng"] = direct_rng.export_state()

        result = host.command(
            "rng-client",
            "rng-explore",
            "explore",
            {
                "session_id": session_id,
                "revision": created["session"]["revision"],
            },
        )
        saved_party = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        event_messages = [event["message"] for event in result["session"]["events"]]

        assert saved_party["_simulation_rng"] == direct_party["_simulation_rng"]
        assert saved_party["mobs"] == direct_party["mobs"]
        assert set(direct_messages).issubset(event_messages)
        assert result["session"]["revision"] == created["session"]["revision"] + 1

        committed = tuple(host.db.iterdump())
        replayed = host.command(
            "rng-client",
            "rng-explore",
            "explore",
            {
                "session_id": session_id,
                "revision": created["session"]["revision"],
            },
        )
        assert replayed == result
        assert tuple(host.db.iterdump()) == committed
    finally:
        host.close()


def test_p2p_living_world_caravan_buy_sell_and_rejections_are_persisted():
    host = P2PHostRuntime(clock=P2PClock(), living_world=True)
    try:
        registered = host.register(
            "caravan-client",
            "Marchand P2P",
            "Knight",
            "1" * 64,
        )
        player_id = registered["player"]["id"]
        created = host.command("caravan-client", "caravan-tutorial", "tutorial", {})
        session_id = created["session"]["id"]
        life = host.service.world_life
        town_id = sorted(life.simulation.catalog["towns"])[0]
        party = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        party.update(
            position=town_id,
            battle=None,
            mobs=[],
            mob=None,
            transit=None,
            journey=[],
            field_mode=False,
        )
        party.pop("field_map", None)
        party["gold"][player_id] = 1000
        host.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (json.dumps(party), session_id),
        )
        state = life.advance(1, 0)
        state["merchant"].update(
            town=town_id,
            destination=town_id,
            phase="stationed",
            since=0,
            arrives_at=0,
            stock=dict.fromkeys(life.simulation.catalog["goods"], 5),
            gold=200,
        )
        with host.service._transaction():
            life.save(1, state)

        offer = next(
            value
            for value in life.simulation.view(state, 0, town_id)["merchant"]["stock"]
            if value["sell_price"] > 0
        )
        item = offer["id"]
        revision = created["session"]["revision"]
        before = life.load(1, 0)

        with pytest.raises(GameError) as invalid_price:
            host.command(
                "caravan-client",
                "caravan-invalid-price",
                "world_buy",
                {
                    "session_id": session_id,
                    "revision": revision,
                    "item": item,
                    "quantity": 1,
                    "unit_price": offer["unit_price"] + 1,
                },
            )
        assert invalid_price.value.code == "world_price_changed"
        assert life.load(1, 0) == before

        bought = host.command(
            "caravan-client",
            "caravan-buy",
            "world_buy",
            {
                "session_id": session_id,
                "revision": revision,
                "item": item,
                "quantity": 1,
                "unit_price": offer["unit_price"],
            },
        )
        bought_party = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        bought_world = life.load(1, 0)
        assert bought_party["inventory"][player_id][item] == 1
        assert bought_party["gold"][player_id] == 1000 - offer["unit_price"]
        assert bought_world["merchant"]["stock"][item] == 4
        assert bought_world["merchant"]["gold"] == 200 + offer["unit_price"]
        assert (
            bought_party["autosave_checkpoint"]
            == party.get("autosave_checkpoint", 0) + 1
        )
        assert bought["session"]["revision"] == revision + 1
        assert bought["session"]["events"][-1]["event_type"] == "message"

        bought_offer = life.simulation.view(bought_world, 0, town_id)["merchant"][
            "stock"
        ]
        sell_offer = next(value for value in bought_offer if value["id"] == item)
        sold = host.command(
            "caravan-client",
            "caravan-sell",
            "world_sell",
            {
                "session_id": session_id,
                "revision": bought["session"]["revision"],
                "item": item,
                "quantity": 1,
                "unit_price": sell_offer["sell_price"],
            },
        )
        sold_party = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        sold_world = life.load(1, 0)
        assert sold_party["inventory"][player_id][item] == 0
        assert sold_party["gold"][player_id] == (
            1000 - offer["unit_price"] + sell_offer["sell_price"]
        )
        assert sold_world["merchant"]["stock"][item] == 5
        assert sold_world["merchant"]["gold"] == (
            200 + offer["unit_price"] - sell_offer["sell_price"]
        )
        assert sold["session"]["revision"] == bought["session"]["revision"] + 1
        assert sold["session"]["events"][-1]["event_type"] == "message"

        before_party = sold_party
        before_world = sold_world
        with pytest.raises(GameError) as missing_stock:
            host.command(
                "caravan-client",
                "caravan-buy-out-of-stock",
                "world_buy",
                {
                    "session_id": session_id,
                    "revision": sold["session"]["revision"],
                    "item": item,
                    "quantity": 11,
                    "unit_price": offer["unit_price"],
                },
            )
        assert missing_stock.value.code == "invalid_world_trade"
        assert (
            json.loads(
                host.db.execute(
                    "SELECT data FROM tutorials WHERE session_id=?",
                    (session_id,),
                ).fetchone()["data"]
            )
            == before_party
        )
        assert life.load(1, 0) == before_world
        assert (
            host.state("caravan-client", session_id)["revision"]
            == sold["session"]["revision"]
        )
    finally:
        host.close()


def test_p2p_host_handles_parallel_independent_session_load():
    host = P2PHostRuntime()
    try:
        sessions = []
        for index in range(4):
            owner = f"load-owner-{index}"
            guest = f"load-guest-{index}"
            host.register(owner, f"Joueur A{index}", "Knight", str(index + 1) * 64)
            host.register(guest, f"Joueur B{index}", "Mage", str(index + 5) * 64)
            created = host.command(owner, f"load-create-{index}", "create", {})
            joined = host.command(
                guest,
                f"load-join-{index}",
                "join",
                {"invite": created["invite"]},
            )
            started = host.command(
                owner,
                f"load-start-{index}",
                "start",
                {
                    "session_id": joined["session"]["id"],
                    "revision": joined["session"]["revision"],
                },
            )
            sessions.append(
                (owner, joined["session"]["id"], started["session"]["revision"])
            )

        barrier = threading.Barrier(len(sessions))

        def execute(index, session):
            owner, session_id, revision = session
            barrier.wait()
            return host.command(
                owner,
                f"load-attack-{index}",
                "attack",
                {"session_id": session_id, "revision": revision},
            )

        with concurrent.futures.ThreadPoolExecutor(
            max_workers=len(sessions)
        ) as executor:
            results = list(
                executor.map(
                    lambda item: execute(*item),
                    enumerate(sessions),
                )
            )

        for index, ((owner, session_id, revision), result) in enumerate(
            zip(sessions, results, strict=True)
        ):
            state = host.state(owner, session_id)
            assert result["session"]["revision"] == revision + 1
            assert state["revision"] == revision + 1
            assert any(event["event_type"] == "message" for event in state["events"])
            assert (
                host.db.execute(
                    "SELECT revision FROM sessions WHERE id=?",
                    (session_id,),
                ).fetchone()["revision"]
                == revision + 1
            )
            other_ids = {
                other_session_id
                for other_index, (_, other_session_id, _) in enumerate(sessions)
                if other_index != index
            }
            assert session_id not in other_ids
    finally:
        host.close()


def test_duplicate_client_registration_is_rejected_atomically():
    host = P2PHostRuntime()
    barrier = threading.Barrier(2)
    try:

        def register():
            barrier.wait()
            try:
                result = host.register(
                    "same-client-id",
                    "Client concurrent",
                    "Knight",
                    "a" * 64,
                )
                return ("registered", result)
            except GameError as error:
                return ("rejected", error.code)

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda _: register(), range(2)))

        assert sorted(result[0] for result in results) == ["registered", "rejected"]
        assert [result[1] for result in results if result[0] == "rejected"] == [
            "invalid_client"
        ]
        assert (
            host.db.execute(
                "SELECT COUNT(*) FROM p2p_clients WHERE client_id=?",
                ("same-client-id",),
            ).fetchone()[0]
            == 1
        )
        assert (
            host.db.execute(
                "SELECT COUNT(*) FROM players WHERE scope='local'"
            ).fetchone()[0]
            == 1
        )
    finally:
        host.close()


def test_corrupt_file_backed_host_database_is_rejected_without_reset(tmp_path):
    database_path = tmp_path / "corrupt-host.sqlite3"
    original = b"not-a-valid-sqlite-database"
    database_path.write_bytes(original)

    with pytest.raises(sqlite3.DatabaseError):
        P2PHostRuntime(database_path=str(database_path))

    assert database_path.read_bytes() == original


def test_token_precheck_avoids_duplicate_player_lookup_without_bypassing_auth(
    monkeypatch,
):
    host = P2PHostRuntime()
    try:
        host.register("token-cache-client", "Client authentifié", "Knight", "a" * 64)
        internal_token = host.clients["token-cache-client"]["token"]
        player_lookups = 0
        find_player = host.service.player_store.find_player_by_id

        def counted_player_lookup(player_id):
            nonlocal player_lookups
            player_lookups += 1
            return find_player(player_id)

        monkeypatch.setattr(
            host.service.player_store, "find_player_by_id", counted_player_lookup
        )

        assert host._token("token-cache-client") == internal_token
        assert player_lookups == 0

        player_id = host.client_store.find("token-cache-client")["player_id"]
        host.db.execute(
            "UPDATE players SET token_hash=? WHERE id=?",
            (digest("rotated-internal-token"), player_id),
        )

        with pytest.raises(GameError) as rejected:
            host.state("token-cache-client")

        assert rejected.value.code == "unauthorized"
        assert "token-cache-client" not in host.clients
        assert player_lookups == 0
    finally:
        host.close()


def test_token_precheck_still_rejects_expired_and_revoked_clients():
    host = P2PHostRuntime()
    try:
        host.register("expired-token-client", "Client expiré", "Knight", "b" * 64)
        host.db.execute(
            "UPDATE p2p_clients SET expires_at=? WHERE client_id=?",
            (time.time() - 1, "expired-token-client"),
        )

        with pytest.raises(GameError) as expired:
            host.state("expired-token-client")
        assert expired.value.code == "unauthorized"

        host.register("revoked-token-client", "Client révoqué", "Knight", "c" * 64)
        host.revoke("revoked-token-client")

        with pytest.raises(GameError) as revoked:
            host.state("revoked-token-client")
        assert revoked.value.code == "unauthorized"
    finally:
        host.close()


def test_revoke_invalidates_internal_runtime_authentication():
    host = P2PHostRuntime()
    try:
        host.register("revoke-client", "Client révoqué", "Knight", "b" * 64)
        internal_token = host._token("revoke-client")

        host.revoke("revoke-client")

        with pytest.raises(GameError) as rejected:
            host.service._authenticate(internal_token)

        assert rejected.value.code == "unauthorized"
        row = host.db.execute(
            "SELECT revoked FROM p2p_clients WHERE client_id=?",
            ("revoke-client",),
        ).fetchone()
        assert row["revoked"] == 1
    finally:
        host.close()


def test_host_handle_revokes_client_and_persists_revocation():
    host = P2PHostRuntime()
    try:
        registered = json.loads(
            host.handle(
                {
                    "type": "register",
                    "client_id": "handle-revoke-client",
                    "name": "Client à révoquer",
                    "class_name": "Knight",
                    "resume_token": "c" * 64,
                }
            )
        )
        assert registered["status"] == 200
        internal_token = host._token("handle-revoke-client")

        revoked = json.loads(
            host.handle(
                {
                    "type": "revoke",
                    "client_id": "handle-revoke-client",
                }
            )
        )
        assert revoked == {"status": 200, "body": {"revoked": True}}

        state = json.loads(
            host.handle(
                {
                    "type": "state",
                    "client_id": "handle-revoke-client",
                }
            )
        )
        assert state["status"] == 401
        with pytest.raises(GameError) as rejected:
            host.service._authenticate(internal_token)
        assert rejected.value.code == "unauthorized"

        resume = json.loads(
            host.handle(
                {
                    "type": "resume",
                    "client_id": "handle-revoke-client",
                    "resume_token": "c" * 64,
                    "next_resume_token": "d" * 64,
                }
            )
        )
        assert resume["status"] == 401
    finally:
        host.close()


def test_p2p_host_loads_multiple_shared_sessions_concurrently():
    host = P2PHostRuntime()
    pair_count = 6
    try:
        for index in range(pair_count * 2):
            host.register(
                f"load-client-{index:02d}",
                f"Client charge {index:02d}",
                "Knight" if index % 2 == 0 else "Mage",
                f"{index + 1:064x}",
            )

        def create_session(pair):
            client_id = f"load-client-{pair * 2:02d}"
            return host.command(
                client_id,
                f"load-create-{pair:02d}",
                "create",
                {},
            )

        with concurrent.futures.ThreadPoolExecutor(max_workers=pair_count) as pool:
            created = list(pool.map(create_session, range(pair_count)))

        def join_session(pair):
            return host.command(
                f"load-client-{pair * 2 + 1:02d}",
                f"load-join-{pair:02d}",
                "join",
                {"invite": created[pair]["invite"]},
            )

        with concurrent.futures.ThreadPoolExecutor(max_workers=pair_count) as pool:
            joined = list(pool.map(join_session, range(pair_count)))

        def start_session(pair):
            return host.command(
                f"load-client-{pair * 2:02d}",
                f"load-start-{pair:02d}",
                "start",
                {
                    "session_id": joined[pair]["session"]["id"],
                    "revision": joined[pair]["session"]["revision"],
                },
            )

        with concurrent.futures.ThreadPoolExecutor(max_workers=pair_count) as pool:
            started = list(pool.map(start_session, range(pair_count)))

        def attack_session(pair):
            return host.command(
                f"load-client-{pair * 2 + 1:02d}",
                f"load-attack-{pair:02d}",
                "attack",
                {
                    "session_id": started[pair]["session"]["id"],
                    "revision": started[pair]["session"]["revision"],
                },
            )

        with concurrent.futures.ThreadPoolExecutor(max_workers=pair_count) as pool:
            attacked = list(pool.map(attack_session, range(pair_count)))

        session_ids = [result["session"]["id"] for result in attacked]
        assert len(set(session_ids)) == pair_count
        for result in attacked:
            session_id = result["session"]["id"]
            state = host.state(
                f"load-client-{session_ids.index(session_id) * 2:02d}",
                session_id,
            )
            assert state["revision"] == result["session"]["revision"]
            assert state["events"]
    finally:
        host.close()


def test_p2p_tactical_unit_control_orders_and_skills_persist_authoritatively():
    clock = P2PClock()
    host = P2PHostRuntime(clock=clock)
    try:
        registered = host.register(
            "tactical-unit-client",
            "Commandant P2P",
            "Necromancien",
            "a" * 64,
        )
        player_id = registered["player"]["id"]
        created = host.command(
            "tactical-unit-client",
            "tactical-unit-tutorial",
            "tutorial",
            {},
        )
        session_id = created["session"]["id"]
        party = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        tutorial.spawn(party, 0, lambda: 0.5, [], origin="explore")
        tutorial.execute(
            party,
            player_id,
            "skill",
            {"skill_name": "Low Skull", "target": player_id},
            0,
            GameError,
            lambda: 0.5,
        )
        tactics.complete_casts(party, 6, lambda: 0.5)
        tactics.sync_summons(party, 6)
        for energy in party["characters"][player_id]["energies"]:
            energy["current"] = energy["max"]
        unit_id, unit = next(iter(party["battle"]["summons"].items()))
        initial_rng_state = copy.deepcopy(party.get("_simulation_rng"))
        unit["position"] = [9, 5]
        party["battle"]["players"][player_id]["position"] = [0, 9]
        party["mobs"][0]["position"] = [9, 4]
        host.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (json.dumps(party), session_id),
        )
        clock.value = 6

        before_invalid_control = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        with pytest.raises(GameError) as unknown_unit:
            host.command(
                "tactical-unit-client",
                "tactical-unit-invalid-control",
                "control_units",
                {
                    "session_id": session_id,
                    "revision": created["session"]["revision"],
                    "units": ["unknown-summon"],
                },
            )
        assert unknown_unit.value.code == "forbidden_unit"
        unchanged_control = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        assert unchanged_control == before_invalid_control
        assert (
            host.state("tactical-unit-client", session_id)["revision"]
            == created["session"]["revision"]
        )

        controlled = host.command(
            "tactical-unit-client",
            "tactical-unit-control",
            "control_units",
            {
                "session_id": session_id,
                "revision": created["session"]["revision"],
                "units": [unit_id],
            },
        )
        saved = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        controlled_unit = saved["battle"]["summons"][unit_id]
        assert controlled_unit["controlled"] is True
        assert controlled["session"]["revision"] == created["session"]["revision"] + 1
        assert controlled["session"]["events"][-1]["event_type"] == "message"

        ordered = host.command(
            "tactical-unit-client",
            "tactical-unit-move-order",
            "unit_order",
            {
                "session_id": session_id,
                "revision": controlled["session"]["revision"],
                "units": [unit_id],
                "order": "move",
                "target": [8, 5],
                "paths": {unit_id: [[8, 5]]},
            },
        )
        saved = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        ordered_unit = saved["battle"]["summons"][unit_id]
        assert ordered_unit["order"] == {"type": "move", "target": [8, 5]}
        assert ordered_unit["route"] == [[8, 5]]
        assert ordered["session"]["revision"] == controlled["session"]["revision"] + 1
        assert ordered["session"]["events"][-1]["message"].startswith("Ordre move")
        assert saved.get("_simulation_rng") == initial_rng_state

        rejected_state = copy.deepcopy(saved)
        rejected_revision = ordered["session"]["revision"]
        with pytest.raises(GameError) as invalid_path:
            host.command(
                "tactical-unit-client",
                "tactical-unit-invalid-move",
                "unit_order",
                {
                    "session_id": session_id,
                    "revision": rejected_revision,
                    "units": [unit_id],
                    "order": "move",
                    "target": [8, 6],
                    "paths": {unit_id: [[9, 6]]},
                },
            )
        assert invalid_path.value.code == "invalid_path"
        with pytest.raises(GameError) as invalid_hold:
            host.command(
                "tactical-unit-client",
                "tactical-unit-invalid-hold",
                "unit_order",
                {
                    "session_id": session_id,
                    "revision": rejected_revision,
                    "units": [unit_id],
                    "order": "hold",
                    "target": [8, 5],
                    "paths": {},
                },
            )
        assert invalid_hold.value.code == "invalid_order"
        unchanged = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        assert unchanged == rejected_state
        assert (
            host.state("tactical-unit-client", session_id)["revision"]
            == rejected_revision
        )

        energy_before = saved["characters"][player_id]["invocations"][0]["energies"][0][
            "current"
        ]
        before_unknown_skill = copy.deepcopy(saved)
        with pytest.raises(GameError) as unknown_skill:
            host.command(
                "tactical-unit-client",
                "tactical-unit-unknown-skill",
                "unit_skill",
                {
                    "session_id": session_id,
                    "revision": ordered["session"]["revision"],
                    "units": [unit_id],
                    "skill_name": "Unknown Skill",
                    "target": "mob",
                },
            )
        assert unknown_skill.value.code == "unknown_skill"
        unchanged_skill = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        assert unchanged_skill == before_unknown_skill
        assert (
            host.state("tactical-unit-client", session_id)["revision"]
            == ordered["session"]["revision"]
        )

        skilled = host.command(
            "tactical-unit-client",
            "tactical-unit-skill",
            "unit_skill",
            {
                "session_id": session_id,
                "revision": ordered["session"]["revision"],
                "units": [unit_id],
                "skill_name": "Sword Slash",
                "target": "mob",
            },
        )
        saved = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        skilled_unit = saved["battle"]["summons"][unit_id]
        energy_after = saved["characters"][player_id]["invocations"][0]["energies"][0][
            "current"
        ]
        assert energy_after < energy_before
        assert skilled_unit["casting"]["skill_name"] == "Sword Slash"
        assert skilled_unit["order"] == {"type": "hold"}
        assert skilled_unit["route"] == []
        assert skilled["session"]["revision"] == ordered["session"]["revision"] + 1
        assert skilled["session"]["events"][-1]["message"].startswith(
            "Squelette of Commandant P2P n°1 commence"
        )
        assert (
            host.state("tactical-unit-client", session_id)["revision"]
            == skilled["session"]["revision"]
        )
        assert saved.get("_simulation_rng") == initial_rng_state
        persisted_event = host.db.execute(
            """
            SELECT game_time, message, sequence, event_type
            FROM events
            WHERE session_id=?
            ORDER BY sequence DESC
            LIMIT 1
            """,
            (session_id,),
        ).fetchone()
        returned_event = skilled["session"]["events"][-1]
        assert persisted_event is not None
        assert persisted_event["message"] == returned_event["message"]
        assert persisted_event["sequence"] == returned_event["sequence"]
        assert persisted_event["event_type"] == returned_event["event_type"]
        assert persisted_event["game_time"] == returned_event["game_time"]

        party = copy.deepcopy(saved)
        party["mobs"][0]["position"] = [0, 0]
        unit_state = party["battle"]["summons"][unit_id]
        clock.value = (
            max(
                clock.value,
                party["ready"][player_id],
                unit_state.get("skill_ready", {}).get("Sword Slash", 0),
                (unit_state.get("casting") or {}).get("ends_at", 0),
            )
            + 1
        )
        host.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (json.dumps(party), session_id),
        )
        before_rejected = copy.deepcopy(party)
        revision = skilled["session"]["revision"]
        with pytest.raises(GameError) as out_of_range:
            host.command(
                "tactical-unit-client",
                "tactical-unit-skill-out-of-range",
                "unit_skill",
                {
                    "session_id": session_id,
                    "revision": revision,
                    "units": [unit_id],
                    "skill_name": "Sword Slash",
                    "target": "mob",
                },
            )
        assert out_of_range.value.code in {"skill_unavailable", "out_of_range"}
        after_rejected = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        assert after_rejected == before_rejected
        assert host.state("tactical-unit-client", session_id)["revision"] == revision

        host.service.tick(session_id=session_id, prepare_views=False)
        party = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        revision = host.state("tactical-unit-client", session_id)["revision"]
        party["mobs"][0]["position"] = [9, 4]
        host.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (json.dumps(party), session_id),
        )
        clock.value = max(clock.value, party["ready"][player_id]) + 1
        before_invalid_attack = copy.deepcopy(party)
        with pytest.raises(GameError) as invisible_target:
            host.command(
                "tactical-unit-client",
                "tactical-unit-invalid-attack-order",
                "unit_order",
                {
                    "session_id": session_id,
                    "revision": revision,
                    "units": [unit_id],
                    "order": "attack",
                    "target": "missing-combat-id",
                    "paths": {},
                },
            )
        assert invisible_target.value.code == "invisible_target"
        unchanged = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        assert unchanged == before_invalid_attack
        assert host.state("tactical-unit-client", session_id)["revision"] == revision
        attacked = host.command(
            "tactical-unit-client",
            "tactical-unit-attack-order",
            "unit_order",
            {
                "session_id": session_id,
                "revision": revision,
                "units": [unit_id],
                "order": "attack",
                "target": party["mobs"][0]["combat_id"],
                "paths": {},
            },
        )
        saved = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        assert saved["battle"]["summons"][unit_id]["order"] == {
            "type": "attack",
            "target": party["mobs"][0]["combat_id"],
        }
        assert attacked["session"]["revision"] == revision + 1
        assert attacked["session"]["events"][-1]["message"].startswith("Ordre attack")
        assert saved.get("_simulation_rng") == initial_rng_state
        attack_event = host.db.execute(
            """
            SELECT game_time, message, sequence, event_type
            FROM events
            WHERE session_id=?
            ORDER BY sequence DESC
            LIMIT 1
            """,
            (session_id,),
        ).fetchone()
        assert attack_event is not None
        assert attack_event["message"] == attacked["session"]["events"][-1]["message"]
        assert attack_event["sequence"] == attacked["session"]["events"][-1]["sequence"]
        assert (
            attack_event["event_type"]
            == attacked["session"]["events"][-1]["event_type"]
        )
        assert (
            attack_event["game_time"] == attacked["session"]["events"][-1]["game_time"]
        )

        clock.value = max(clock.value, saved["ready"][player_id]) + 1
        held = host.command(
            "tactical-unit-client",
            "tactical-unit-hold-order",
            "unit_order",
            {
                "session_id": session_id,
                "revision": attacked["session"]["revision"],
                "units": [unit_id],
                "order": "hold",
                "target": None,
                "paths": {},
            },
        )
        saved = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        assert saved["battle"]["summons"][unit_id]["order"] == {
            "type": "hold",
            "target": None,
        }
        assert held["session"]["revision"] == attacked["session"]["revision"] + 1
        assert held["session"]["events"][-1]["message"].startswith("Ordre hold")
        assert saved.get("_simulation_rng") == initial_rng_state
        hold_event = host.db.execute(
            """
            SELECT game_time, message, sequence, event_type
            FROM events
            WHERE session_id=?
            ORDER BY sequence DESC
            LIMIT 1
            """,
            (session_id,),
        ).fetchone()
        assert hold_event is not None
        assert hold_event["message"] == held["session"]["events"][-1]["message"]
        assert hold_event["sequence"] == held["session"]["events"][-1]["sequence"]
        assert hold_event["event_type"] == held["session"]["events"][-1]["event_type"]
        assert hold_event["game_time"] == held["session"]["events"][-1]["game_time"]
    finally:
        host.close()


def test_p2p_storage_failure_rolls_back_command_and_allows_idempotent_retry():
    host = P2PHostRuntime()
    try:
        host.register("storage-owner", "Propriétaire", "Knight", "a" * 64)
        host.register("storage-guest", "Invité", "Mage", "b" * 64)
        created = host.command("storage-owner", "storage-create-01", "create", {})
        joined = host.command(
            "storage-guest",
            "storage-join-01",
            "join",
            {"invite": created["invite"]},
        )
        session_id = joined["session"]["id"]
        revision = joined["session"]["revision"]
        before_events = host.db.execute(
            "SELECT COUNT(*) FROM events WHERE session_id=?",
            (session_id,),
        ).fetchone()[0]
        owner_id = host.db.execute(
            "SELECT player_id FROM p2p_clients WHERE client_id=?",
            ("storage-owner",),
        ).fetchone()["player_id"]

        host.db.execute(
            f"""
            CREATE TRIGGER reject_p2p_start_event
            BEFORE INSERT ON events
            WHEN NEW.session_id = '{session_id}'
            BEGIN
                SELECT RAISE(ABORT, 'injected P2P storage failure');
            END
            """
        )
        failed = json.loads(
            host.handle(
                {
                    "type": "command",
                    "client_id": "storage-owner",
                    "request_id": "storage-start-01",
                    "action": "start",
                    "params": {"session_id": session_id, "revision": revision},
                }
            )
        )
        assert failed["status"] == 503
        assert failed["body"]["error"] == "host_storage_unavailable"

        session = host.db.execute(
            "SELECT state, revision FROM sessions WHERE id=?",
            (session_id,),
        ).fetchone()
        assert tuple(session) == ("lobby", revision)
        assert (
            host.db.execute(
                "SELECT COUNT(*) FROM events WHERE session_id=?",
                (session_id,),
            ).fetchone()[0]
            == before_events
        )
        assert (
            host.db.execute(
                "SELECT COUNT(*) FROM receipts WHERE player_id=? AND request_id=?",
                (owner_id, "storage-start-01"),
            ).fetchone()[0]
            == 0
        )

        host.db.execute("DROP TRIGGER reject_p2p_start_event")
        retried = json.loads(
            host.handle(
                {
                    "type": "command",
                    "client_id": "storage-owner",
                    "request_id": "storage-start-01",
                    "action": "start",
                    "params": {"session_id": session_id, "revision": revision},
                }
            )
        )
        assert retried["status"] == 200
        assert retried["body"]["session"]["state"] == "running"
        assert retried["body"]["session"]["revision"] == revision + 1
        assert (
            host.db.execute(
                "SELECT COUNT(*) FROM receipts WHERE player_id=? AND request_id=?",
                (owner_id, "storage-start-01"),
            ).fetchone()[0]
            == 1
        )
        assert (
            host.db.execute(
                "SELECT COUNT(*) FROM events WHERE session_id=?",
                (session_id,),
            ).fetchone()[0]
            == before_events + 1
        )
    finally:
        host.close()


def _assert_p2p_mutation_failure_rolls_back_and_retries(
    host,
    client_id,
    session_id,
    request_id,
    action,
    params,
    world_state_reader=None,
):
    player_id = host.db.execute(
        "SELECT player_id FROM p2p_clients WHERE client_id=?",
        (client_id,),
    ).fetchone()["player_id"]
    before_party = host.db.execute(
        "SELECT data FROM tutorials WHERE session_id=?",
        (session_id,),
    ).fetchone()["data"]
    before_session = tuple(
        host.db.execute(
            "SELECT state, revision FROM sessions WHERE id=?",
            (session_id,),
        ).fetchone()
    )
    before_events = host.db.execute(
        "SELECT COUNT(*) FROM events WHERE session_id=?",
        (session_id,),
    ).fetchone()[0]
    before_receipts = host.db.execute(
        "SELECT COUNT(*) FROM receipts WHERE player_id=? AND request_id=?",
        (player_id, request_id),
    ).fetchone()[0]
    before_world = world_state_reader() if world_state_reader else None

    host.db.execute(
        f"""
        CREATE TRIGGER reject_p2p_mutation_event
        BEFORE INSERT ON events
        WHEN NEW.session_id = '{session_id}'
        BEGIN
            SELECT RAISE(ABORT, 'injected P2P mutation sync failure');
        END
        """
    )
    request = {
        "type": "command",
        "client_id": client_id,
        "request_id": request_id,
        "action": action,
        "params": params,
    }
    failed = json.loads(host.handle(request))

    assert failed["status"] == 503
    assert failed["body"]["error"] == "host_storage_unavailable"
    assert (
        host.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?",
            (session_id,),
        ).fetchone()["data"]
        == before_party
    )
    assert (
        tuple(
            host.db.execute(
                "SELECT state, revision FROM sessions WHERE id=?",
                (session_id,),
            ).fetchone()
        )
        == before_session
    )
    assert (
        host.db.execute(
            "SELECT COUNT(*) FROM events WHERE session_id=?",
            (session_id,),
        ).fetchone()[0]
        == before_events
    )
    assert (
        host.db.execute(
            "SELECT COUNT(*) FROM receipts WHERE player_id=? AND request_id=?",
            (player_id, request_id),
        ).fetchone()[0]
        == before_receipts
    )
    if world_state_reader:
        assert world_state_reader() == before_world

    host.db.execute("DROP TRIGGER reject_p2p_mutation_event")
    retried = json.loads(host.handle(request))

    assert retried["status"] == 200
    assert retried["body"]["session"]["revision"] == before_session[1] + 1
    assert (
        host.db.execute(
            "SELECT COUNT(*) FROM receipts WHERE player_id=? AND request_id=?",
            (player_id, request_id),
        ).fetchone()[0]
        == 1
    )
    assert (
        host.db.execute(
            "SELECT COUNT(*) FROM events WHERE session_id=?",
            (session_id,),
        ).fetchone()[0]
        == before_events + 1
    )

    replayed = json.loads(host.handle(request))
    assert replayed == retried
    assert (
        host.db.execute(
            "SELECT COUNT(*) FROM receipts WHERE player_id=? AND request_id=?",
            (player_id, request_id),
        ).fetchone()[0]
        == 1
    )
    assert (
        host.db.execute(
            "SELECT COUNT(*) FROM events WHERE session_id=?",
            (session_id,),
        ).fetchone()[0]
        == before_events + 1
    )
    return retried


def test_p2p_movement_failure_rolls_back_state_and_keeps_other_session_independent():
    host = P2PHostRuntime()
    try:
        host.register("atomic-move", "Déplacement atomique", "Knight", "c" * 64)
        host.register("atomic-healthy", "Session saine", "Mage", "d" * 64)
        failed_session = host.command(
            "atomic-move", "atomic-move-tutorial", "tutorial", {}
        )["session"]
        healthy_session = host.command(
            "atomic-healthy", "atomic-healthy-tutorial", "tutorial", {}
        )["session"]
        failed_id = failed_session["id"]
        healthy_id = healthy_session["id"]

        for session_id in (failed_id, healthy_id):
            party = json.loads(
                host.db.execute(
                    "SELECT data FROM tutorials WHERE session_id=?",
                    (session_id,),
                ).fetchone()["data"]
            )
            party.update(
                step="travel",
                position="rosee",
                quest="completed",
                visited=["clearing", "rosee", "lisiere"],
            )
            host.db.execute(
                "UPDATE tutorials SET data=? WHERE session_id=?",
                (json.dumps(party), session_id),
            )

        healthy_before = host.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?",
            (healthy_id,),
        ).fetchone()["data"]
        healthy_revision = healthy_session["revision"]
        retried = _assert_p2p_mutation_failure_rolls_back_and_retries(
            host,
            "atomic-move",
            failed_id,
            "atomic-move-fail",
            "move",
            {
                "session_id": failed_id,
                "revision": failed_session["revision"],
                "destination": "brume",
            },
        )

        assert retried["body"]["session"]["tutorial"]["moving"]
        assert (
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (healthy_id,),
            ).fetchone()["data"]
            == healthy_before
        )
        assert host.state("atomic-healthy", healthy_id)["revision"] == healthy_revision

        healthy_move = host.command(
            "atomic-healthy",
            "atomic-healthy-move",
            "move",
            {
                "session_id": healthy_id,
                "revision": healthy_revision,
                "destination": "brume",
            },
        )
        assert healthy_move["session"]["revision"] == healthy_revision + 1
    finally:
        host.close()


def test_p2p_combat_failure_rolls_back_damage_events_and_revision():
    host = P2PHostRuntime()
    try:
        registered = host.register(
            "atomic-combat",
            "Combat atomique",
            "Knight",
            "e" * 64,
        )
        created = host.command(
            "atomic-combat", "atomic-combat-tutorial", "tutorial", {}
        )["session"]
        session_id = created["id"]
        player_id = registered["player"]["id"]
        party = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        tutorial.spawn(
            party,
            host.service.clock.now(),
            lambda: 0.0,
            [],
            origin="explore",
        )
        party["battle"]["players"][player_id].update(
            position=[9, 5],
            hidden=False,
        )
        party["mobs"][0]["position"] = [9, 4]
        host.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (json.dumps(party), session_id),
        )
        before_hp = party["mobs"][0]["stats"]["hp"]["current"]

        retried = _assert_p2p_mutation_failure_rolls_back_and_retries(
            host,
            "atomic-combat",
            session_id,
            "atomic-combat-strike",
            "strike",
            {
                "session_id": session_id,
                "revision": created["revision"],
                "target": "mob",
            },
        )

        saved = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        assert saved["mobs"][0]["stats"]["hp"]["current"] < before_hp
        assert retried["body"]["session"]["revision"] == created["revision"] + 1
    finally:
        host.close()


def test_p2p_world_update_failure_rolls_back_world_player_and_revision():
    host = P2PHostRuntime(clock=P2PClock(), living_world=True)
    try:
        registered = host.register(
            "atomic-world",
            "Monde atomique",
            "Knight",
            "f" * 64,
        )
        created = host.command("atomic-world", "atomic-world-tutorial", "tutorial", {})[
            "session"
        ]
        session_id = created["id"]
        player_id = registered["player"]["id"]
        life = host.service.world_life
        town_id = sorted(life.simulation.catalog["towns"])[0]
        party = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        party.update(
            position=town_id,
            battle=None,
            mobs=[],
            mob=None,
            transit=None,
            journey=[],
            field_mode=False,
        )
        party.pop("field_map", None)
        party["gold"][player_id] = 100
        host.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (json.dumps(party), session_id),
        )
        state = life.advance(1, 0)
        state["towns"][town_id]["food"] = 0
        state["towns"][town_id]["wood"] = 0
        with host.service._transaction():
            life.save(1, state)
        before_gold = party["gold"][player_id]

        def world_state():
            return life.load(1, 0)

        retried = _assert_p2p_mutation_failure_rolls_back_and_retries(
            host,
            "atomic-world",
            session_id,
            "atomic-world-help",
            "world_help",
            {
                "session_id": session_id,
                "revision": created["revision"],
                "town": town_id,
                "kind": "supply",
            },
            world_state_reader=world_state,
        )

        saved_party = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        saved_world = life.load(1, 0)
        assert saved_party["gold"][player_id] == before_gold - 10
        assert saved_world["towns"][town_id]["food"] == 5
        assert saved_world["towns"][town_id]["wood"] == 3
        assert retried["body"]["session"]["revision"] == created["revision"] + 1
    finally:
        host.close()


def test_p2p_state_projects_only_the_requesting_players_private_npc_notebook():
    host = P2PHostRuntime()
    try:
        first = host.register("notebook-first", "Premier joueur", "Knight", "a" * 64)
        created = host.command("notebook-first", "notebook-create", "create", {})
        second = host.register("notebook-second", "Second joueur", "Knight", "b" * 64)
        host.command(
            "notebook-second",
            "notebook-join",
            "join",
            {"invite": created["invite"]},
        )
        session = host.command("notebook-first", "notebook-start", "tutorial", {})[
            "session"
        ]
        session_id = session["id"]
        first_id = first["player"]["id"]
        second_id = second["player"]["id"]
        party = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?", (session_id,)
            ).fetchone()["data"]
        )
        party["bank_permissions"] = {
            first_id: {"token": "private-bank-token-first", "expires_at": 10**12},
            second_id: {"token": "private-bank-token-second", "expires_at": 10**12},
        }
        party["bank_accounts"] = {
            first_id: {"funds": 17, "branches": {}},
            second_id: {"funds": 29, "branches": {}},
        }
        party["_simulation_rng"] = {
            "version": 1,
            "algorithm": "splitmix64",
            "state": 123,
        }
        party["npc_notes"] = {
            first_id: {
                "people": {"mira": {"id": "mira", "name": "Mira privée"}},
                "adventurers": {},
                "bards": {},
                "news": {
                    "first-private-news": {
                        "id": "first-private-news",
                        "message": "Information réservée au premier joueur",
                        "audience": "private",
                    }
                },
            },
            second_id: {
                "people": {"rusk": {"id": "rusk", "name": "Rusk privé"}},
                "adventurers": {},
                "bards": {},
                "news": {
                    "second-private-news": {
                        "id": "second-private-news",
                        "message": "Information réservée au second joueur",
                        "audience": "private",
                    }
                },
            },
        }
        host.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (json.dumps(party), session_id),
        )

        first_view = host.state("notebook-first", session_id)
        second_view = host.state("notebook-second", session_id)
        first_payload = json.dumps(first_view, ensure_ascii=False)
        second_payload = json.dumps(second_view, ensure_ascii=False)

        assert (
            first_view["tutorial"]["npc_notebook"]["people"][0]["name"] == "Mira privée"
        )
        assert (
            second_view["tutorial"]["npc_notebook"]["people"][0]["name"] == "Rusk privé"
        )
        assert "Rusk privé" not in first_payload
        assert "Mira privée" not in second_payload
        assert "Information réservée au premier joueur" in first_payload
        assert "Information réservée au second joueur" not in first_payload
        assert "Information réservée au second joueur" in second_payload
        assert "Information réservée au premier joueur" not in second_payload
        assert "npc_notes" not in first_payload
        assert "npc_notes" not in second_payload
        assert "private-bank-token-first" not in first_payload
        assert "private-bank-token-second" not in second_payload
        assert "splitmix64" not in first_payload
        assert "splitmix64" not in second_payload
        assert "bank_permission" not in first_view["tutorial"]
        assert "bank_permission" not in second_view["tutorial"]
        with pytest.raises(GameError, match="runtime serveur"):
            host.command("notebook-first", "notebook-bank", "bank", {})
        with pytest.raises(GameError, match="runtime serveur"):
            host.command(
                "notebook-first",
                "notebook-bank-authorized-buy",
                "buy",
                {"bank_permission": "private-bank-token-first"},
            )
    finally:
        host.close()


def test_p2p_commands_cannot_mutate_another_session():
    host = P2PHostRuntime()
    try:
        first = host.register("isolated-first", "Premier", "Knight", "a" * 64)
        second = host.register("isolated-second", "Second", "Knight", "b" * 64)
        first_session = host.command(
            "isolated-first", "isolated-first-tutorial", "tutorial", {}
        )["session"]
        second_session = host.command(
            "isolated-second", "isolated-second-tutorial", "tutorial", {}
        )["session"]
        assert first_session["id"] != second_session["id"]
        first_id = first["player"]["id"]
        second_id = second["player"]["id"]
        for session, player_id, quantity in (
            (first_session, first_id, 2),
            (second_session, second_id, 7),
        ):
            party = json.loads(
                host.db.execute(
                    "SELECT data FROM tutorials WHERE session_id=?",
                    (session["id"],),
                ).fetchone()["data"]
            )
            party["inventory"][player_id]["peau"] = quantity
            host.db.execute(
                "UPDATE tutorials SET data=? WHERE session_id=?",
                (json.dumps(party), session["id"]),
            )

        host.command(
            "isolated-first",
            "isolated-discard",
            "discard",
            {
                "session_id": first_session["id"],
                "revision": first_session["revision"],
                "item": "peau",
                "quantity": 1,
            },
        )

        first_party = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (first_session["id"],),
            ).fetchone()["data"]
        )
        second_party = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (second_session["id"],),
            ).fetchone()["data"]
        )
        second_revision = host.db.execute(
            "SELECT revision FROM sessions WHERE id=?",
            (second_session["id"],),
        ).fetchone()["revision"]
        assert first_party["inventory"][first_id]["peau"] == 1
        assert second_party["inventory"][second_id]["peau"] == 7
        assert second_revision == second_session["revision"]
    finally:
        host.close()


def test_npc_reports_only_propagate_public_news():
    from jeuxRPG.multiplayer import npc_notes

    party = {}
    npc_notes.hear(
        party,
        "player-one",
        {
            "id": "traveler-1",
            "kind": "bard",
            "name": "Barde",
            "news": [
                {
                    "id": "public-1",
                    "message": "Information publique",
                    "audience": "public",
                    "source": "place-a",
                    "confidence": "confirmed",
                    "at": 10,
                },
                {
                    "id": "private-1",
                    "message": "Information privée",
                    "audience": "private",
                },
                {
                    "id": "team-1",
                    "message": "Information d'équipe",
                    "audience": "team",
                },
                {"id": "missing-audience", "message": "Audience absente"},
            ],
        },
    )

    notebook = npc_notes.view(party, "player-one")
    assert [item["id"] for item in notebook["news"]] == ["public-1"]
    assert notebook["news"][0]["message"] == "Information publique"
    assert notebook["news"][0]["source"] == "place-a"
    assert notebook["news"][0]["confidence"] == "confirmed"
    assert npc_notes.view(party, "player-two")["news"] == []


def test_bard_and_adventurer_reports_filter_private_quest_news():
    from jeuxRPG.multiplayer import npc_notes

    party = {}
    for role in ("barde", "aventurier"):
        npc_notes.remember(
            party,
            "player-one",
            {
                "id": f"{role}-1",
                "name": "Voyageur",
                "interaction": "talk",
                "rp_profile": {"role": role, "affiliation": "guild"},
                "news": [
                    {
                        "id": f"{role}-public",
                        "message": "Nouvelle publique",
                        "audience": "public",
                    },
                    {
                        "id": f"{role}-private",
                        "message": "Nouvelle privée de quête",
                        "audience": "private",
                    },
                ],
            },
            "village",
            "Village",
        )

    news = npc_notes.view(party, "player-one")["news"]
    identifiers = {item["id"] for item in news}
    assert identifiers == {"barde-public", "aventurier-public"}
    assert all(item["message"] == "Nouvelle publique" for item in news)
    assert npc_notes.view(party, "player-two")["news"] == []


def test_resume_rejects_corrupt_snapshot_and_rolls_back_token_rotation():
    host = P2PHostRuntime()
    try:
        registered = host.register(
            "corrupt-snapshot-client",
            "Client snapshot corrompu",
            "Knight",
            "d" * 64,
        )
        created = host.command(
            "corrupt-snapshot-client",
            "corrupt-snapshot-tutorial",
            "tutorial",
            {"field_mode": True},
        )
        session_id = created["session"]["id"]
        player_id = registered["player"]["id"]
        original_client = host.client_store.find("corrupt-snapshot-client")
        original_player = host.service.player_store.find_player_by_id(player_id)
        original_snapshot = host.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?",
            (session_id,),
        ).fetchone()["data"]
        host.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            ("{invalid snapshot", session_id),
        )

        response = json.loads(
            host.handle(
                {
                    "type": "resume",
                    "client_id": "corrupt-snapshot-client",
                    "resume_token": "d" * 64,
                    "next_resume_token": "e" * 64,
                    "session_id": session_id,
                }
            )
        )

        assert response["status"] == 503
        assert response["body"]["error"] == "host_storage_unavailable"
        restored_client = host.client_store.find("corrupt-snapshot-client")
        restored_player = host.service.player_store.find_player_by_id(player_id)
        assert (
            restored_client["resume_token_hash"] == original_client["resume_token_hash"]
        )
        assert restored_client["revoked"] == original_client["revoked"]
        assert restored_player["token_hash"] == original_player["token_hash"]
        assert (
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
            == "{invalid snapshot"
        )

        host.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (original_snapshot, session_id),
        )
        recovered = json.loads(
            host.handle(
                {
                    "type": "resume",
                    "client_id": "corrupt-snapshot-client",
                    "resume_token": "d" * 64,
                    "next_resume_token": "f" * 64,
                    "session_id": session_id,
                }
            )
        )
        assert recovered["status"] == 200
        assert (
            host.client_store.find("corrupt-snapshot-client")["resume_token_hash"]
            != original_client["resume_token_hash"]
        )
    finally:
        host.close()


def test_p2p_host_initializes_version_sidecar_without_changing_tutorial_schema():
    host = P2PHostRuntime()
    try:
        columns = {
            row["name"] for row in host.db.execute("PRAGMA table_info(tutorials)")
        }
        assert columns == {"session_id", "data"}
        sidecar = host.db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='p2p_tutorial_versions'"
        ).fetchone()
        assert sidecar is not None
    finally:
        host.close()
