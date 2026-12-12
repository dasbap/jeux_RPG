import copy
import json

import pytest

from jeuxRPG.multiplayer import tactics, tutorial
from jeuxRPG.multiplayer.p2p_host import P2PHostRuntime
from jeuxRPG.multiplayer.service import GameError


class Clock:
    def now(self):
        return 0.0


@pytest.mark.parametrize(
    ("action", "params"),
    [
        ("walk", {"x": 6, "y": 4, "path": [[5, 4], [6, 4]]}),
        ("move_axis", {"x": 1, "y": 0}),
        ("battle_move", {"x": 5, "y": 4, "path": [[5, 4]]}),
        ("stop_move", {}),
    ],
)
def test_p2p_tactical_movement_matches_direct_simulation(action, params, monkeypatch):
    preset = {
        "id": "p2p_parity",
        "name": "Arène P2P",
        "width": 20,
        "height": 20,
        "cover": [],
        "blocked": [],
        "water": [],
        "bridges": [],
        "exits": [],
        "sites": [],
    }
    monkeypatch.setitem(tactics.PRESETS, "p2p_parity", preset)
    host = P2PHostRuntime(clock=Clock())
    try:
        registered = host.register(
            "tactical-parity-client",
            "Parité tactique",
            "Knight",
            "a" * 64,
        )
        player_id = registered["player"]["id"]
        created = host.command(
            "tactical-parity-client",
            "tactical-parity-tutorial",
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
        tutorial.spawn(party, 0.0, lambda: 0.0, [], origin="explore")
        party["battle"]["preset"] = "p2p_parity"
        unit = party["battle"]["players"][player_id]
        unit.update(position=[4, 4], hidden=False)
        for mob in party["mobs"]:
            mob.update(
                position=[15, 15],
                next_attack=10000,
                next_move=10000,
                calling_until=None,
                needs_call=False,
            )
        if action == "stop_move":
            unit["route"] = [[5, 4]]
            unit["next_move"] = 1.0
            unit["motion_axis"] = [1, 0]
            unit["motion_at"] = 0.0
        host.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (json.dumps(party), session_id),
        )

        expected_party = copy.deepcopy(party)
        rng, persistent, initial_rng_state = host.service._session_random(
            expected_party,
            session_id,
        )
        expected_messages, _ = tutorial.execute(
            expected_party,
            player_id,
            action,
            params,
            0.0,
            GameError,
            rng,
        )
        host.service._save_session_random(
            expected_party,
            rng,
            persistent,
            initial_rng_state,
        )

        previous_events = host.db.execute(
            "SELECT COALESCE(MAX(sequence), 0) FROM events WHERE session_id=?",
            (session_id,),
        ).fetchone()[0]
        result = host.command(
            "tactical-parity-client",
            f"tactical-parity-{action}",
            action,
            {
                "session_id": session_id,
                "revision": created["session"]["revision"],
                **params,
            },
        )
        actual_party = json.loads(
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?",
                (session_id,),
            ).fetchone()["data"]
        )
        new_events = host.db.execute(
            "SELECT sequence, tick, event_type, game_time, message FROM events WHERE session_id=? AND sequence>? ORDER BY sequence",
            (session_id, previous_events),
        ).fetchall()

        expected_party["achievements"] = actual_party.get("achievements")
        assert actual_party == expected_party
        assert result["session"]["revision"] == created["session"]["revision"] + 1
        assert len(new_events) == len(expected_messages)
        assert [event["sequence"] for event in new_events] == list(
            range(previous_events + 1, previous_events + len(new_events) + 1)
        )
        assert [event["message"] for event in new_events] == expected_messages
        assert all(
            event["tick"] == result["session"]["revision"] for event in new_events
        )
        assert all(event["event_type"] == "message" for event in new_events)
        assert all(event["game_time"] == 0 for event in new_events)
        returned_events = [
            event
            for event in result["session"]["events"]
            if event["sequence"] > previous_events
        ]
        assert [
            (
                event["sequence"],
                event["tick"],
                event["event_type"],
                event["game_time"],
                event["message"],
            )
            for event in returned_events
        ] == [tuple(event) for event in new_events]
        assert actual_party.get("_simulation_rng") == expected_party.get(
            "_simulation_rng"
        )
        assert (
            host.state("tactical-parity-client", session_id)["revision"]
            == result["session"]["revision"]
        )
    finally:
        host.close()
