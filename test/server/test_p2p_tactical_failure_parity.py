import json

import pytest

from jeuxRPG.multiplayer import tactics, tutorial
from jeuxRPG.multiplayer.p2p_host import P2PHostRuntime
from jeuxRPG.multiplayer.service import GameError


class Clock:
    def now(self):
        return 0.0


@pytest.fixture
def tactical_host(monkeypatch):
    preset = {
        "id": "p2p_failure_parity",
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
    monkeypatch.setitem(tactics.PRESETS, "p2p_failure_parity", preset)
    host = P2PHostRuntime(clock=Clock())
    host.register(
        "tactical-failure-client",
        "Refus tactique",
        "Knight",
        "a" * 64,
    )
    created = host.command(
        "tactical-failure-client",
        "tactical-failure-tutorial",
        "tutorial",
        {},
    )
    session_id = created["session"]["id"]
    player_id = host.db.execute(
        "SELECT player_id FROM p2p_clients WHERE client_id=?",
        ("tactical-failure-client",),
    ).fetchone()["player_id"]
    party = json.loads(
        host.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?",
            (session_id,),
        ).fetchone()["data"]
    )
    tutorial.spawn(party, 0.0, lambda: 0.0, [], origin="explore")
    party["battle"]["preset"] = "p2p_failure_parity"
    party["battle"]["players"][player_id].update(position=[4, 4], hidden=False)
    for mob in party["mobs"]:
        mob.update(
            position=[15, 15],
            next_attack=10000,
            next_move=10000,
            calling_until=None,
            needs_call=False,
        )
    host.db.execute(
        "UPDATE tutorials SET data=? WHERE session_id=?",
        (json.dumps(party), session_id),
    )
    yield host, session_id, player_id, created["session"]["revision"], party
    host.close()


@pytest.mark.parametrize(
    ("action", "params", "error_code"),
    [
        ("walk", {"x": 20, "y": 20, "path": [[20, 20]]}, "invalid_path"),
        ("battle_move", {"x": 20, "y": 20, "path": [[20, 20]]}, "invalid_path"),
        ("move_axis", {"x": 2, "y": 0}, "invalid_direction"),
        ("stop_move", {"position": [19.4, 4]}, "invalid_position"),
    ],
)
def test_p2p_tactical_rejections_match_direct_simulation_without_side_effects(
    tactical_host, action, params, error_code
):
    host, session_id, player_id, revision, party = tactical_host
    if action == "stop_move":
        party["battle"]["players"][player_id].update(
            position=[19, 4], position_budget=10, position_budget_at=0
        )
        host.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (json.dumps(party), session_id),
        )
    before_party = json.loads(
        host.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?",
            (session_id,),
        ).fetchone()["data"]
    )
    before_events = host.db.execute(
        "SELECT sequence, tick, event_type, game_time, message FROM events WHERE session_id=? ORDER BY sequence",
        (session_id,),
    ).fetchall()
    before_revision = host.db.execute(
        "SELECT revision FROM sessions WHERE id=?",
        (session_id,),
    ).fetchone()["revision"]
    direct_party = json.loads(json.dumps(party))
    direct_rng, direct_persistent, direct_initial = host.service._session_random(
        direct_party,
        session_id,
    )
    with pytest.raises(GameError) as direct_error:
        tutorial.execute(
            direct_party,
            player_id,
            action,
            params,
            0.0,
            GameError,
            direct_rng,
        )
    assert direct_error.value.code == error_code
    if direct_persistent:
        assert direct_rng.state == direct_initial

    with pytest.raises(GameError) as p2p_error:
        host.command(
            "tactical-failure-client",
            f"tactical-failure-{action}",
            action,
            {
                "session_id": session_id,
                "revision": revision,
                **params,
            },
        )

    assert p2p_error.value.code == direct_error.value.code
    after_party = json.loads(
        host.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?",
            (session_id,),
        ).fetchone()["data"]
    )
    after_events = host.db.execute(
        "SELECT sequence, tick, event_type, game_time, message FROM events WHERE session_id=? ORDER BY sequence",
        (session_id,),
    ).fetchall()
    after_revision = host.db.execute(
        "SELECT revision FROM sessions WHERE id=?",
        (session_id,),
    ).fetchone()["revision"]
    assert after_party == before_party
    assert [tuple(row) for row in after_events] == [tuple(row) for row in before_events]
    assert after_revision == before_revision
    assert host.state("tactical-failure-client", session_id)["revision"] == revision
