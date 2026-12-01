import json
import uuid

import pytest
from test_tutorial import combat_fixture, win

from jeuxRPG.multiplayer import tutorial, world
from jeuxRPG.multiplayer.service import GameError, GameService


class Clock:
    value = 0

    def now(self):
        return self.value


def act(game, player, action, **params):
    state = game.state(player["token"])["session"]
    if state and action != "tutorial":
        params.update(session_id=state["id"], revision=state["revision"])
    return game.command(player["token"], uuid.uuid4().hex, action, **params)["session"]


@pytest.fixture
def game(tmp_path):
    service = GameService(
        tmp_path / "walking.sqlite3", Clock(), random_source=lambda: 0.999
    )
    yield service
    service.close()


def save_party(game, session_id, data):
    game.db.execute(
        "UPDATE tutorials SET data=? WHERE session_id=?", (json.dumps(data), session_id)
    )


def load_party(game, session_id):
    return json.loads(
        game.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?", (session_id,)
        ).fetchone()[0]
    )


def prepare(game, step="travel", position="rosee"):
    player = game.register("Marcheur", "Knight")
    session = act(game, player, "tutorial")
    party = load_party(game, session["id"])
    party.update(
        step=step,
        position=position,
        quest="completed" if step == "travel" else "active",
        visited=["clearing", "rosee", "lisiere"],
    )
    party["characters"][player["player"]["id"]]["level"] = 4
    save_party(game, session["id"], party)
    return player, session


def finish_trip(game, player):
    for _ in range(100):
        state = game.state(player["token"])["session"]
        party = state["tutorial"]
        if party["mob"]:
            win(game, player["token"])
        elif party["transit"]:
            game.clock.value = party["transit"]["ready_at"]
            game.tick()
        else:
            return state
    pytest.fail("Déplacement bloqué")


def test_one_kilometre_takes_ten_game_minutes_and_random_encounter_checks(game):
    player, _ = prepare(game)
    draws = []
    game.random = lambda: draws.append(game.clock.value) or 0.999
    state = act(game, player, "move", destination="brume")
    assert state["tutorial"]["position"] == "rosee_brume"
    assert state["tutorial"]["moving"]
    game.clock.value = 599
    game.tick()
    assert game.state(player["token"])["session"]["tutorial"]["position"] != "brume"
    state = finish_trip(game, player)
    assert len(draws) >= 4
    assert state["state"] == "running"
    assert state["tutorial"]["step"] == "complete"
    assert state["tutorial"]["position"] == "brume"
    assert (
        world.walking_seconds("rosee", "rosee_brume")
        + world.walking_seconds("rosee_brume", "brume")
        == 600
    )


def test_trip_finishes_at_distance_deadline_when_server_ticks_regularly(game):
    player, _ = prepare(game)
    act(game, player, "move", destination="brume")
    for instant in (150, 300, 450, 599):
        game.clock.value = instant
        game.tick()
    assert game.state(player["token"])["session"]["tutorial"]["moving"]
    game.clock.value = 600
    game.tick()
    assert game.state(player["token"])["session"]["state"] == "running"
    assert game.state(player["token"])["session"]["tutorial"]["step"] == "complete"


def test_three_goblins_share_one_combat_and_attack_without_player_action(game):
    player = game.register("Marcheur", "Knight")
    act(game, player, "tutorial")
    draws = iter([0.5, 0.2, 0.05, 0.04, 0, 0.25, 0.5])
    game.random = lambda: next(draws)
    state = act(game, player, "explore")
    assert state["tutorial"]["battle"]["hostiles_alive"] == 3
    assert state["tutorial"]["combat_size"] == 3
    for destination in ("rosee", "clearing_fight", "clearing"):
        with pytest.raises(GameError) as error:
            act(game, player, "move", destination=destination)
        assert error.value.code == "in_combat"
    party = combat_fixture(game, player["token"])
    party["battle"]["players"][player["player"]["id"]]["hidden"] = False
    for mob in party["mobs"]:
        mob["allies"] = []
    save_party(game, state["id"], party)
    game.random = lambda: 0.5
    game.clock.value = 20
    game.tick()
    game.clock.value = 22
    game.tick()
    state = game.state(player["token"])["session"]
    attacks = [e for e in state["events"] if "utilise Entaille" in e["message"]]
    assert len(attacks) == 3
    assert state["tutorial"]["encounter_number"] == 1
    assert state["tutorial"]["position"] == "clearing"


def test_combat_pauses_remaining_walk_and_blocks_local_interactions(game, monkeypatch):
    monkeypatch.setattr(tutorial, "TRAVEL_ENCOUNTER_CHANCE", 1)
    player, _ = prepare(game)
    act(game, player, "move", destination="brume")
    game.random = lambda: 0.5
    game.clock.value = 180
    game.tick()
    state = game.state(player["token"])["session"]
    assert state["tutorial"]["battle"]["hostiles_alive"]
    assert state["tutorial"]["transit"]["paused_at"] == 180
    remaining = state["tutorial"]["transit"]["remaining"]
    for instant in (181, 182):
        game.clock.value = instant
        game.tick()
        assert (
            game.state(player["token"])["session"]["tutorial"]["transit"]["remaining"]
            == remaining
        )
    for action, params in (
        ("move", {"destination": "forge"}),
        ("travel", {"destination": "brume"}),
    ):
        with pytest.raises(GameError) as error:
            act(game, player, action, **params)
        assert error.value.code == "in_combat"
    for point in state["tutorial"]["world"]["places"]:
        assert all(not p["can_interact"] for p in point["points"])
    game.random = lambda: 0.999
    win(game, player["token"])
    transit = game.state(player["token"])["session"]["tutorial"]["transit"]
    assert transit["ready_at"] > game.clock.value
    assert transit["remaining"] == remaining


def test_forge_can_be_visited_but_requires_its_unlock_quest(game):
    player, session = prepare(game, "hunt", "forge")
    state = game.state(player["token"])["session"]
    forge = next(
        p
        for place in state["tutorial"]["world"]["places"]
        for p in place["points"]
        if p["id"] == "forge"
    )
    assert forge["locked_reason"] is None
    assert forge["can_interact"]
    assert forge["action"] == "forge"
    with pytest.raises(GameError) as failure:
        act(game, player, "craft", recipe="veste")
    assert failure.value.code == "forge_locked"


def test_merchant_stays_eight_hours_and_is_absent_during_crossing():
    assert tutorial.npc(0)["location"] == "Rosée"
    assert tutorial.npc(28799)["location"] == "Rosée"
    assert tutorial.npc(28800)["travelling"]
    assert tutorial.npc(29399)["location"] is None
    assert tutorial.npc(29400)["location"] == "Brume"
    assert tutorial.npc(58199)["location"] == "Brume"
    assert tutorial.npc(58200)["travelling"]
    assert tutorial.npc(58800)["location"] == "Rosée"


def test_merchant_talk_is_checked_against_current_zone(game):
    player, _ = prepare(game, "hunt", "rosee")
    assert "Léon" in act(game, player, "talk", npc="leon")["events"][-1]["message"]
    game.clock.value = 28800
    with pytest.raises(GameError) as error:
        act(game, player, "talk", npc="leon")
    assert error.value.code == "invalid_npc"


def test_midway_return_uses_walked_distance_without_teleport(game):
    player, _ = prepare(game)
    act(game, player, "move", destination="brume")
    game.clock.value = 60
    state = act(game, player, "move", destination="rosee")
    transit = state["tutorial"]["transit"]
    assert transit["destination"] == "rosee"
    assert transit["remaining"] == pytest.approx(60)
    assert state["tutorial"]["position"] == "rosee_brume"
    game.clock.value = 119
    game.tick()
    assert game.state(player["token"])["session"]["tutorial"]["moving"]
    game.clock.value = 120
    game.tick()
    state = game.state(player["token"])["session"]
    assert state["tutorial"]["position"] == "rosee"
    assert not state["tutorial"]["moving"]


def test_midway_change_route_returns_to_junction_and_keeps_progress(game):
    player, _ = prepare(game)
    act(game, player, "move", destination="brume")
    game.clock.value = 60
    state = act(game, player, "move", destination="lisiere")
    assert state["tutorial"]["transit"]["destination"] == "rosee"
    assert state["tutorial"]["journey"] == ["rosee_lisiere", "lisiere"]
    game.clock.value = 80
    state = act(game, player, "move", destination="brume")
    assert state["tutorial"]["transit"]["remaining"] == pytest.approx(260)
    assert state["tutorial"]["journey"] == ["brume"]


def test_unknown_destination_during_travel_does_not_change_route(game):
    player, _ = prepare(game)
    act(game, player, "move", destination="brume")
    before = load_party(game, game.state(player["token"])["session"]["id"])["transit"]
    with pytest.raises(GameError) as failure:
        act(game, player, "move", destination="unknown")
    assert failure.value.code == "invalid_destination"
    after = load_party(game, game.state(player["token"])["session"]["id"])["transit"]
    assert after == before
