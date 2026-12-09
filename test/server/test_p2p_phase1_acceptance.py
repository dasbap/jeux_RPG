import concurrent.futures
import json
import sqlite3
import threading

import pytest

from jeuxRPG.multiplayer import tactics, tutorial
from jeuxRPG.multiplayer.p2p_host import P2PHostRuntime
from jeuxRPG.multiplayer.service import GameError, digest


class P2PClock:
    def __init__(self, value=0.0):
        self.value = value

    def now(self):
        return self.value


def create_battle_host():
    clock = P2PClock()
    host = P2PHostRuntime(clock=clock)
    registered = host.register(
        "phase1-tactical-client",
        "Commandant P2P",
        "Knight",
        "a" * 64,
    )
    player_id = registered["player"]["id"]
    created = host.command(
        "phase1-tactical-client",
        "phase1-tactical-tutorial",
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
    tutorial.spawn(party, clock.now(), lambda: 0.0, [], origin="explore")
    party["battle"]["players"][player_id].update(
        position=[1, 6],
        hidden=False,
    )
    host.db.execute(
        "UPDATE tutorials SET data=? WHERE session_id=?",
        (json.dumps(party), session_id),
    )
    return host, clock, player_id, session_id, created["session"]["revision"], party


def database_state(host, session_id):
    session = host.db.execute(
        "SELECT revision, state FROM sessions WHERE id=?",
        (session_id,),
    ).fetchone()
    party = host.db.execute(
        "SELECT data FROM tutorials WHERE session_id=?",
        (session_id,),
    ).fetchone()
    events = host.db.execute(
        "SELECT game_time, message, sequence, tick, event_type FROM events "
        "WHERE session_id=? ORDER BY sequence",
        (session_id,),
    ).fetchall()
    return (
        tuple(session),
        party["data"],
        tuple(tuple(event) for event in events),
        host.db.execute("SELECT COUNT(*) FROM receipts").fetchone()[0],
    )


def test_p2p_battle_move_persists_the_authoritative_route_and_event():
    host, _, player_id, session_id, revision, party = create_battle_host()
    try:
        from jeuxRPG.multiplayer.tactics import PRESETS

        unit = party["battle"]["players"][player_id]
        preset = PRESETS[party["battle"]["preset"]]
        source = unit["position"]
        destination_path = next(
            (
                route
                for y in range(preset["height"])
                for x in range(preset["width"])
                if (route := tactics.path(preset, source, [x, y]))
                and route[-1] != source
            ),
            None,
        )
        assert destination_path is not None
        destination = destination_path[-1]
        expected_route = (
            destination_path[destination_path.index(source) + 1 :]
            if source in destination_path
            else destination_path
        )

        result = host.command(
            "phase1-tactical-client",
            "phase1-battle-move",
            "battle_move",
            {
                "session_id": session_id,
                "revision": revision,
                "encounter": party["encounter_number"],
                "x": destination[0],
                "y": destination[1],
                "path": destination_path,
            },
        )

        persisted = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        assert (
            persisted["battle"]["players"][player_id]["route"] == expected_route
        )
        assert result["session"]["revision"] == revision + 1
        assert result["session"]["events"][-1]["message"].endswith(
            "se déplace sur le champ de bataille."
        )
        event = host.db.execute(
            "SELECT game_time, message, sequence, tick, event_type FROM events "
            "WHERE session_id=? ORDER BY sequence DESC LIMIT 1",
            (session_id,),
        ).fetchone()
        assert tuple(event) == (
            result["session"]["events"][-1]["game_time"],
            result["session"]["events"][-1]["message"],
            result["session"]["events"][-1]["sequence"],
            result["session"]["events"][-1]["tick"],
            result["session"]["events"][-1]["event_type"],
        )
        assert (
            host.state("phase1-tactical-client", session_id)["revision"]
            == revision + 1
        )
    finally:
        host.close()


@pytest.mark.parametrize(
    ("action", "extra"),
    [
        ("walk", {"x": 2, "y": 6, "path": [[2, 6]]}),
        ("battle_move", {"x": 2, "y": 6, "path": [[2, 6]]}),
        ("move_axis", {"x": 1, "y": 0}),
        ("stop_move", {}),
        (
            "unit_order",
            {
                "units": ["missing-unit"],
                "order": "hold",
                "target": None,
                "paths": {},
            },
        ),
        (
            "unit_skill",
            {
                "units": ["missing-unit"],
                "skill_name": "missing-skill",
                "target": "mob",
            },
        ),
    ],
)
def test_p2p_tactical_stale_encounter_rejections_match_service_and_are_atomic(
    action,
    extra,
):
    host, _, _, session_id, revision, party = create_battle_host()
    try:
        params = {
            "session_id": session_id,
            "revision": revision,
            "encounter": party["encounter_number"] + 1,
            **extra,
        }
        before = database_state(host, session_id)

        with pytest.raises(GameError) as transport_error:
            host.command(
                "phase1-tactical-client",
                f"phase1-stale-{action}",
                action,
                params,
            )

        with pytest.raises(GameError) as service_error:
            host.service.command(
                host._token("phase1-tactical-client"),
                f"phase1-stale-{action}",
                action,
                **params,
            )

        assert (
            transport_error.value.code,
            transport_error.value.status,
            str(transport_error.value),
        ) == (
            service_error.value.code,
            service_error.value.status,
            str(service_error.value),
        )
        assert transport_error.value.code == "stale_encounter"
        assert database_state(host, session_id) == before
    finally:
        host.close()


def test_p2p_battle_move_invalid_route_does_not_change_snapshot_events_or_revision():
    host, _, _, session_id, revision, party = create_battle_host()
    try:
        before = database_state(host, session_id)
        with pytest.raises(GameError) as rejected:
            host.command(
                "phase1-tactical-client",
                "phase1-invalid-battle-route",
                "battle_move",
                {
                    "session_id": session_id,
                    "revision": revision,
                    "encounter": party["encounter_number"],
                    "x": 999,
                    "y": 999,
                    "path": [[999, 999]],
                },
            )
        assert rejected.value.code == "invalid_path"
        assert database_state(host, session_id) == before
    finally:
        host.close()


def test_p2p_registration_rolls_back_player_when_client_record_cannot_be_written():
    host = P2PHostRuntime()
    try:
        host.db.execute(
            """
            CREATE TRIGGER reject_p2p_client_insert
            BEFORE INSERT ON p2p_clients
            BEGIN
                SELECT RAISE(ABORT, 'forced client persistence failure');
            END
            """
        )
        with pytest.raises(
            sqlite3.IntegrityError,
            match="forced client persistence failure",
        ):
            host.register(
                "atomic-registration-client",
                "Inscription atomique",
                "Knight",
                "b" * 64,
            )
        assert host.db.execute("SELECT COUNT(*) FROM players").fetchone()[0] == 0
        assert host.db.execute("SELECT COUNT(*) FROM p2p_clients").fetchone()[0] == 0
        assert "atomic-registration-client" not in host.clients
    finally:
        host.close()


def test_p2p_resume_token_rotation_is_atomic_under_concurrent_replay():
    host = P2PHostRuntime()
    try:
        host.register(
            "concurrent-resume-client",
            "Reprise concurrente",
            "Knight",
            "c" * 64,
        )
        barrier = threading.Barrier(2)

        def resume(next_token):
            barrier.wait(timeout=5)
            try:
                result = host.resume(
                    "concurrent-resume-client",
                    "c" * 64,
                    next_token,
                )
                return "accepted", result["resume_token"]
            except GameError as error:
                return "rejected", error.code

        tokens = ("d" * 64, "e" * 64)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(resume, tokens))

        accepted = [value for status, value in outcomes if status == "accepted"]
        rejected = [value for status, value in outcomes if status == "rejected"]
        assert len(accepted) == 1
        assert rejected == ["unauthorized"]
        stored = host.db.execute(
            "SELECT resume_token_hash, revoked FROM p2p_clients WHERE client_id=?",
            ("concurrent-resume-client",),
        ).fetchone()
        assert stored["resume_token_hash"] == digest(accepted[0])
        assert stored["revoked"] == 0
        assert accepted[0] in tokens
    finally:
        host.close()


@pytest.mark.parametrize(
    "action",
    ["walk", "battle_move", "move_axis", "stop_move"],
)
def test_p2p_tactical_movement_commands_have_nominal_persisted_effects(action):
    host, _, player_id, session_id, revision, party = create_battle_host()
    try:
        from jeuxRPG.multiplayer.tactics import PRESETS

        unit = party["battle"]["players"][player_id]
        preset = PRESETS[party["battle"]["preset"]]
        source = unit["position"]
        if action in ("walk", "battle_move"):
            route = next(
                (
                    candidate
                    for y in range(preset["height"])
                    for x in range(preset["width"])
                    if (candidate := tactics.path(preset, source, [x, y]))
                    and candidate[-1] != source
                ),
                None,
            )
            assert route is not None
            destination = route[-1]
        elif action == "stop_move":
            unit.update(
                free_motion=True,
                motion_axis=[1, 0],
                route=[[2, 6]],
            )
        host.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (json.dumps(party), session_id),
        )
        params = {
            "session_id": session_id,
            "revision": revision,
            "encounter": party["encounter_number"],
        }
        if action in ("walk", "battle_move"):
            params.update(
                x=destination[0],
                y=destination[1],
                path=route,
            )
        elif action == "move_axis":
            params.update(x=1, y=0)

        result = host.command(
            "phase1-tactical-client",
            f"phase1-movement-{action}",
            action,
            params,
        )
        saved = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        moved_unit = saved["battle"]["players"][player_id]

        assert result["session"]["revision"] == revision + 1
        assert (
            host.state("phase1-tactical-client", session_id)["revision"]
            == revision + 1
        )
        if action == "move_axis":
            assert moved_unit["free_motion"] is True
            assert moved_unit["motion_axis"] == [1, 0]
        elif action == "stop_move":
            assert moved_unit["route"] == []
            assert moved_unit["motion_axis"] == [0, 0]
        elif action == "walk":
            assert moved_unit["free_motion"] is True
            assert moved_unit["route"] == route
        else:
            expected_route = (
                route[route.index(source) + 1 :] if source in route else route
            )
            assert moved_unit["route"] == expected_route
            assert result["session"]["events"][-1]["message"].endswith(
                "se déplace sur le champ de bataille."
            )
    finally:
        host.close()
