import concurrent.futures
import json
from copy import deepcopy

import pytest

from jeuxRPG.multiplayer.p2p_host import P2PHostRuntime
from jeuxRPG.multiplayer.service import GameError


def test_p2p_host_owns_tick_scheduling_and_skips_idle_sessions(monkeypatch):
    host = P2PHostRuntime()
    calls = []
    active_checks = []
    has_active_sessions = host.service.simulation_store.has_active_sessions
    monkeypatch.setattr(
        host.service.simulation_store,
        "has_active_sessions",
        lambda: active_checks.append(has_active_sessions()) or active_checks[-1],
    )
    monkeypatch.setattr(host.service, "tick", lambda **kwargs: calls.append(kwargs))
    try:
        assert host.tick() is False
        assert calls == []

        host.register("tick-first", "Premier tick", "Knight", "a" * 64)
        host.register("tick-second", "Second tick", "Mage", "b" * 64)
        created = host.command("tick-first", "tick-create", "create", {})
        assert host.tick() is True

        joined = host.command(
            "tick-second",
            "tick-join",
            "join",
            {"invite": created["invite"]},
        )
        started = host.command(
            "tick-first",
            "tick-start",
            "start",
            {
                "session_id": joined["session"]["id"],
                "revision": joined["session"]["revision"],
            },
        )
        assert started["session"]["state"] == "running"
        assert host.tick() is True
        assert active_checks == [False, True, True]
        assert calls == [
            {"prepare_views": False},
            {"prepare_views": False},
        ]
    finally:
        host.close()


def test_p2p_tick_loads_and_validates_once_per_session(monkeypatch):
    import copy
    from types import SimpleNamespace

    from jeuxRPG._class import character as character_module
    from jeuxRPG._class.skills import skill as skill_module
    from jeuxRPG.multiplayer import (
        fields,
        free_movement,
        map_building,
        merchant_supply,
        mob_abilities,
        mob_rules,
        simulation_engine,
        simulation_persistence,
        tactics,
        tutorial,
        world_news,
    )

    host = P2PHostRuntime()
    try:
        clients = (
            ("tick-count-a1", "tick-count-a2"),
            ("tick-count-b1", "tick-count-b2"),
        )
        sessions = []
        for index, pair in enumerate(clients):
            first, second = pair
            host.register(first, f"Joueur {first}", "Knight", f"{index + 1:064x}")
            host.register(second, f"Joueur {second}", "Mage", f"{index + 3:064x}")
            created = host.command(first, f"tick-count-create-{index}", "create", {})
            joined = host.command(
                second,
                f"tick-count-join-{index}",
                "join",
                {"invite": created["invite"]},
            )
            session_id = joined["session"]["id"]
            started = host.command(
                first,
                f"tick-count-tutorial-{index}",
                "tutorial",
                {"field_mode": True},
            )
            assert started["session"]["state"] == "running"
            sessions.append(session_id)

        store_type = type(host.service.simulation_store)
        original_load_state = store_type.load_state
        original_load_snapshot = store_type._load_tutorial_snapshot
        original_validate = simulation_persistence._validate_tutorial_data

        load_counts = {}
        snapshot_counts = {}
        validation_count = {"value": 0}

        def count_load_state(store, session_id, game_time=None):
            load_counts[session_id] = load_counts.get(session_id, 0) + 1
            return original_load_state(store, session_id, game_time=game_time)

        def count_load_snapshot(store, session_id, raw, format_version):
            snapshot_counts[session_id] = snapshot_counts.get(session_id, 0) + 1
            return original_load_snapshot(store, session_id, raw, format_version)

        def count_validation(party):
            validation_count["value"] += 1
            return original_validate(party)

        def forbidden_deepcopy(*args, **kwargs):
            raise AssertionError("Le tick P2P ne doit pas appeler deepcopy.")

        monkeypatch.setattr(
            simulation_engine, "deepcopy", forbidden_deepcopy, raising=False
        )
        monkeypatch.setattr(tutorial, "deepcopy", forbidden_deepcopy, raising=False)
        monkeypatch.setattr(tactics, "deepcopy", forbidden_deepcopy, raising=False)
        monkeypatch.setattr(fields, "deepcopy", forbidden_deepcopy, raising=False)
        monkeypatch.setattr(
            free_movement, "deepcopy", forbidden_deepcopy, raising=False
        )
        monkeypatch.setattr(
            map_building, "deepcopy", forbidden_deepcopy, raising=False
        )
        monkeypatch.setattr(mob_rules, "deepcopy", forbidden_deepcopy, raising=False)
        monkeypatch.setattr(
            mob_abilities, "deepcopy", forbidden_deepcopy, raising=False
        )
        monkeypatch.setattr(
            merchant_supply, "deepcopy", forbidden_deepcopy, raising=False
        )
        monkeypatch.setattr(world_news, "deepcopy", forbidden_deepcopy, raising=False)
        monkeypatch.setattr(
            character_module, "deepcopy", forbidden_deepcopy, raising=False
        )
        monkeypatch.setattr(
            skill_module,
            "copy",
            SimpleNamespace(copy=copy.copy, deepcopy=forbidden_deepcopy),
        )
        monkeypatch.setattr(store_type, "load_state", count_load_state)
        monkeypatch.setattr(store_type, "_load_tutorial_snapshot", count_load_snapshot)
        monkeypatch.setattr(
            simulation_persistence, "_validate_tutorial_data", count_validation
        )

        for _ in range(3):
            load_counts.clear()
            snapshot_counts.clear()
            validation_count["value"] = 0
            assert host.tick() is True
            assert load_counts == dict.fromkeys(sessions, 1)
            assert snapshot_counts == dict.fromkeys(sessions, 1)
            assert validation_count["value"] == len(sessions)
    finally:
        host.close()


def test_p2p_host_tick_rejects_a_closed_runtime():
    host = P2PHostRuntime()
    host.close()

    with pytest.raises(GameError) as rejected:
        host.tick()

    assert rejected.value.code == "host_closed"
    assert rejected.value.status == 503


def test_p2p_host_close_is_safe_under_concurrent_calls():
    host = P2PHostRuntime()

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        futures = [executor.submit(host.close) for _ in range(16)]
        for future in futures:
            future.result()

    assert host.closed is True


def test_projection_preparation_does_not_mutate_authoritative_state():
    host = P2PHostRuntime()
    try:
        host.register("projection-first", "Premier joueur", "Knight", "c" * 64)
        created = host.command(
            "projection-first",
            "projection-tutorial",
            "tutorial",
            {"field_mode": True},
        )
        session_id = created["session"]["id"]
        tick_delta = host.service.prepare_tick()
        candidates = host.service.tick_authoritative(
            session_id=session_id,
            tick_delta=tick_delta,
        )
        assert len(candidates) == 1
        before = (
            host.db.execute(
                "SELECT revision FROM sessions WHERE id=?", (session_id,)
            ).fetchone()["revision"],
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?", (session_id,)
            ).fetchone()["data"],
            tuple(
                tuple(row)
                for row in host.db.execute(
                    "SELECT sequence, tick, event_type, message FROM events WHERE session_id=? ORDER BY sequence",
                    (session_id,),
                )
            ),
        )
        host.service.prepare_views(candidates)
        after = (
            host.db.execute(
                "SELECT revision FROM sessions WHERE id=?", (session_id,)
            ).fetchone()["revision"],
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?", (session_id,)
            ).fetchone()["data"],
            tuple(
                tuple(row)
                for row in host.db.execute(
                    "SELECT sequence, tick, event_type, message FROM events WHERE session_id=? ORDER BY sequence",
                    (session_id,),
                )
            ),
        )
        assert after == before
        assert any(key[0] == session_id for key in host.service._prepared_views)
    finally:
        host.close()


def test_projection_preparation_uses_an_isolated_party_copy(monkeypatch):
    host = P2PHostRuntime()
    projected_parties = []

    def mutating_view(party, player_id, now):
        projected_parties.append(party)
        party["_projection_probe"] = player_id
        return {"player_id": player_id}

    try:
        host.register(
            "projection-isolation",
            "Projection isolation",
            "Knight",
            "d" * 64,
        )
        created = host.command(
            "projection-isolation",
            "projection-isolation-tutorial",
            "tutorial",
            {"field_mode": True},
        )
        session_id = created["session"]["id"]
        tick_delta = host.service.prepare_tick()
        candidates = host.service.tick_authoritative(
            session_id=session_id,
            tick_delta=tick_delta,
        )
        assert len(candidates) == 1
        monkeypatch.setattr(
            "jeuxRPG.multiplayer.service.tutorial.view",
            mutating_view,
        )
        candidate_party = candidates[0][1]
        candidate_before = deepcopy(candidate_party)
        persisted_before = host.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?",
            (session_id,),
        ).fetchone()["data"]

        host.service.prepare_views(candidates)

        assert len(projected_parties) == 1
        assert projected_parties[0] is not candidate_party
        assert projected_parties[0]["_projection_probe"] == next(
            iter(candidate_party["characters"])
        )
        assert "_projection_probe" not in candidate_party
        assert candidate_party == candidate_before
        persisted_after = host.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?",
            (session_id,),
        ).fetchone()["data"]
        assert persisted_after == persisted_before
        cached = host.service._prepared_views[
            (session_id, next(iter(candidate_party["characters"])))
        ]
        assert json.loads(cached[2])["player_id"] == next(
            iter(candidate_party["characters"])
        )
    finally:
        host.close()


def test_p2p_host_uses_portable_journal_with_full_synchronous_durability(tmp_path):
    host = P2PHostRuntime(database_path=tmp_path / "host-wal.sqlite3")
    try:
        assert host.db.execute("PRAGMA journal_mode").fetchone()[0] == "delete"
        assert host.db.execute("PRAGMA synchronous").fetchone()[0] == 2
    finally:
        host.close()


def test_projection_sanitizes_private_fields_at_every_nested_level():
    projection = {
        "tutorial": {
            "bank_permission": ["withdraw"],
            "characters": {
                "first": {
                    "npc_notes": {"guard": "secret"},
                    "social_memory": {"merchant": "secret"},
                }
            },
            "battle": [
                {"_simulation_rng": {"state": 42}},
                {"bank_accounts": [{"balance": 500}]},
                {"bank_permissions": {"vault": True}},
            ],
        },
        "state": {
            "session": {
                "players": [
                    {
                        "tutorial": {
                            "npc_notes": {"smith": "private"},
                            "public_progress": 3,
                        }
                    }
                ]
            }
        },
        "public": {"name": "Alice"},
    }

    original = deepcopy(projection)
    sanitized = P2PHostRuntime._sanitize_projection(projection)

    assert projection == original
    assert sanitized["tutorial"] == {
        "characters": {"first": {}},
        "battle": [{}, {}, {}],
    }
    assert sanitized["state"]["session"]["players"] == [
        {"tutorial": {"public_progress": 3}}
    ]
    assert sanitized["public"] == {"name": "Alice"}
