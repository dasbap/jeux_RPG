import json
from copy import deepcopy

import pytest
from test_living_world import no_network  # noqa: F401
from test_living_world_service import Clock, game, party_of, prepare  # noqa: F401
from test_single_runtime import d1  # noqa: F401
from test_tactics import party

from jeuxRPG.multiplayer import (
    fields,
    guard_patrols,
    living_world_catalog,
    progression,
    tactics,
    tutorial,
)


@pytest.fixture
def arena(monkeypatch):
    data = party()
    preset = {
        "id": "guard_arena",
        "name": "Village test",
        "width": 28,
        "height": 18,
        "cover": [],
        "blocked": [],
        "water": [],
        "paths": [],
        "exits": [],
        "sites": [],
    }
    monkeypatch.setitem(tactics.PRESETS, "guard_arena", preset)
    data["battle"]["preset"] = "guard_arena"
    data["battle"]["next_brain"] = 0
    data["battle"]["players"]["p0"]["position"] = [25, 14]
    definition = {"name": "Village test", "route": [[3, 5], [3, 6], [3, 7], [4, 7]]}
    squad = guard_patrols.create("guards:test", definition, preset, 0)
    squad["route_definition"] = {"route": definition["route"]}
    for index, member in enumerate(squad["members"].values()):
        member["position"] = [[5, 5], [5, 6], [6, 5]][index]
        member["home"] = [3, 5 + index]
    mob = data["mobs"][0]
    mob.update(
        position=[6, 6],
        hostile=True,
        next_attack=10000,
        next_move=10000,
        calling_until=None,
        needs_call=False,
        state="chase",
        target=None,
    )
    mob["stats"]["hp"] = {"max": 100, "current": 100}
    mob["stats"]["endurance"] = {"max": 0, "current": 0}
    data["battle"]["guard_patrol"] = squad
    return data, squad, preset


def test_guard_patrol_attachment_clones_state_without_deepcopy(monkeypatch):
    class Simulation:
        catalog = {"maps": {"test_map": {"route": [[1, 1], [2, 1]]}}}

        def catching_up(self, state, game_time):
            return False

    source_squad = {
        "mode": "patrol",
        "owner": None,
        "lease_until": 0,
        "patrol_route_initialized": True,
        "members": {
            "guard-1": {
                "id": "guard-1",
                "position": [1, 1],
                "home": [1, 1],
            }
        },
    }
    source_group = {
        "kind": "guards",
        "map": "test_map",
        "squad": source_squad,
    }
    source_state = {"patrols": {"guards:test": source_group}, "towns": {}}

    class World:
        speed = 1
        simulation = Simulation()

        def current(self, realm, now):
            return source_state

    def forbidden_deepcopy(*args, **kwargs):
        raise AssertionError("Le tick des patrouilles ne doit pas appeler deepcopy.")

    monkeypatch.setattr(guard_patrols, "deepcopy", forbidden_deepcopy, raising=False)
    monkeypatch.setattr(guard_patrols, "_repair_positions", lambda squad, preset: None)
    monkeypatch.setattr(fields, "MAPS", {"test_map": {}})

    party = {
        "field_map": "test_map",
        "characters": {"player-1": {}},
        "battle": {"active": True},
        "mobs": [],
    }
    context = guard_patrols.attach(
        World(),
        {"player-1": {"realm": 1}},
        party,
        "session-1",
        10,
        world_advanced=True,
    )

    assert context is not None
    assert context["squad"] is not source_squad
    assert context["state"] is not source_state
    assert source_squad["owner"] is None
    assert context["squad"]["owner"] == "session-1"
    assert party["battle"]["guard_patrol"] is context["squad"]


def test_guards_attack_nearby_hostiles_without_player_orders(arena):
    data, squad, _ = arena
    before = data["mobs"][0]["stats"]["hp"]["current"]
    messages = tactics.advance(data, 0, lambda: 0.5)
    assert data["mobs"][0]["stats"]["hp"]["current"] < before
    assert squad["mode"] == "combat"
    assert any("Garde" in message and "attaque" in message for message in messages)
    assert set(data["characters"]) == {"p0"}


def test_neutral_mobs_and_monsters_behind_cover_are_not_attacked(arena):
    data, squad, preset = arena
    mob = data["mobs"][0]
    mob["hostile"] = False
    tactics.advance(data, 0, lambda: 0.5)
    assert mob["stats"]["hp"]["current"] == 100
    assert squad["mode"] == "patrol"
    mob["hostile"] = True
    mob["position"] = [12, 6]
    preset["cover"] = [[9, y] for y in range(18)]
    before = mob["stats"]["hp"]["current"]
    tactics.advance(data, 1, lambda: 0.5)
    assert mob["stats"]["hp"]["current"] == before


def test_monsters_retaliate_against_guards_and_do_not_hurt_player_achievements(arena):
    data, squad, _ = arena
    for member in squad["members"].values():
        member["next_attack"] = 10000
    first = next(iter(squad["members"]))
    mob = data["mobs"][0]
    mob.update(
        target=first, windup_until=0, next_attack=0, attack_damage=20, needs_call=False
    )
    player = deepcopy(data["characters"]["p0"])
    tactics.advance(data, 0, lambda: 0.5)
    assert (
        min(
            guard_patrols.health(member)["current"]
            for member in squad["members"].values()
        )
        < 45
    )
    assert data["characters"]["p0"]["stats"]["hp"] == player["stats"]["hp"]
    assert not data["battle"]["damage_received"]


def test_one_wounded_guard_triggers_group_retreat_and_stops_all_attacks(arena):
    data, squad, _ = arena
    next(iter(squad["members"].values()))["character"]["stats"]["hp"]["current"] = 13
    before = data["mobs"][0]["stats"]["hp"]["current"]
    messages = tactics.advance(data, 0, lambda: 0.5)
    assert squad["mode"] == "retreat"
    assert data["mobs"][0]["stats"]["hp"]["current"] == before
    assert any("toute la patrouille se replie" in message for message in messages)
    for step in range(1, 35):
        tactics.advance(data, step * 0.6, lambda: 0.5)
        members = list(squad["members"].values())
        assert (
            max(
                tactics.distance(a["position"], b["position"])
                for a in members
                for b in members
            )
            <= guard_patrols.COHESION
        )
    assert squad["mode"] == "recover"


def test_regrouped_guards_heal_and_wait_until_every_soldier_is_ready(arena):
    data, squad, _ = arena
    data["mobs"] = []
    for member in squad["members"].values():
        member["position"] = member["home"][:]
    next(iter(squad["members"].values()))["character"]["stats"]["hp"]["current"] = 13
    squad["mode"] = "retreat"
    tactics.advance(data, 0, lambda: 0.5)
    assert squad["mode"] == "recover"
    for instant in range(3, 24, 3):
        tactics.advance(data, instant, lambda: 0.5)
        assert squad["mode"] == "recover"
    tactics.advance(data, 24, lambda: 0.5)
    assert squad["mode"] == "patrol"
    assert (
        min(
            guard_patrols.health(member)["current"]
            for member in squad["members"].values()
        )
        >= 36
    )


@pytest.mark.parametrize("assisted", [False, True])
def test_guard_kills_only_reward_players_who_participated(arena, assisted):
    data, squad, _ = arena
    mob = data["mobs"][0]
    mob["stats"]["hp"]["current"] = 1
    mob["player_assisted"] = assisted
    before = data["characters"]["p0"]["exp"]
    tactics.advance(data, 0, lambda: 0.5)
    assert not data["mobs"]
    if assisted:
        assert data["characters"]["p0"]["exp"] > before
    else:
        assert data["characters"]["p0"]["exp"] == before
        assert data["battle"]["corpses"][-1]["loot"] == {}


def town_party(game, name="Alice"):  # noqa: F811
    player, session, town = prepare(game, name)
    data = party_of(game, session)
    anchor = game.world_life.simulation.catalog["maps"][town]["route"][
        len(game.world_life.simulation.catalog["maps"][town]["route"]) // 2
    ]
    fields.enter(data, town, anchor, 0)
    data["mobs"] = []
    data["mob"] = None
    game.db.execute(
        "UPDATE tutorials SET data=? WHERE session_id=?",
        (json.dumps(data), session["id"]),
    )
    return player, session, town


def test_shared_guard_state_is_persisted_and_private_context_is_not_saved(game):  # noqa: F811
    player, session, town = town_party(game)
    game.tick()
    state = game.world_life.load(1, 0)
    group = next(
        group
        for group in state["patrols"].values()
        if group["kind"] == "guards" and group["map"] == town
    )
    assert len(group["squad"]["members"]) == 3
    assert "route_definition" not in group["squad"]
    assert "guard_patrol" not in party_of(game, session)["battle"]
    snapshot = game.state(player["token"])["session"]["tutorial"]["living_world"]
    guards = [actor for actor in snapshot["nearby"] if actor["kind"] == "guards"]
    assert all(actor["max_hp"] == 45 for actor in guards)
    assert all("squad" not in patrol for patrol in snapshot["patrols"])


def test_another_session_cannot_double_tick_an_engaged_patrol(game):  # noqa: F811
    _, session, town = town_party(game)
    data = party_of(game, session)
    with game._transaction():
        first = guard_patrols.attach(
            game.world_life, game.runtime_presence, data, session["id"], 0
        )
        first["squad"]["mode"] = "combat"
        guard_patrols.commit(game.world_life, data, first, session["id"], 0)
    _, other, _ = town_party(game, "Bob")
    with game._transaction():
        assert (
            guard_patrols.attach(
                game.world_life,
                game.runtime_presence,
                party_of(game, other),
                other["id"],
                0,
            )
            is None
        )


def test_attach_reuses_world_already_advanced_for_tick(game, monkeypatch):  # noqa: F811
    _, session, _ = town_party(game)
    game.tick()
    data = party_of(game, session)
    world = game.world_life
    monkeypatch.setattr(
        world,
        "advance",
        lambda *args: pytest.fail("Le monde ne doit pas être avancé une seconde fois."),
    )
    with game._transaction():
        context = guard_patrols.attach(
            world,
            game.runtime_presence,
            data,
            session["id"],
            0,
            world_advanced=True,
        )
        assert context is not None
        guard_patrols.commit(world, data, context, session["id"], 0)


def test_offscreen_recovery_is_bounded_and_idempotent(arena):
    _, squad, _ = arena
    squad.pop("route_definition", None)
    squad.update(mode="retreat", owner=None, lease_until=0, fallback_at=180)
    first = next(iter(squad["members"].values()))
    first["character"]["stats"]["hp"]["current"] = 5
    group = {"squad": squad}
    assert not guard_patrols.settle_offscreen(group, 179)
    assert guard_patrols.settle_offscreen(group, 180)
    assert first["character"]["stats"]["hp"]["current"] == 45
    assert not guard_patrols.settle_offscreen(group, 180)


def test_offscreen_patrols_move_and_light_torches_without_a_tactical_session(
    arena, monkeypatch
):
    _, squad, preset = arena
    route = [[8, 10], [9, 10], [10, 10], [11, 10], [12, 10], [13, 10]]
    preset["decorations"] = [{"kind": "torch", "position": [12, 10]}]
    for index, member in enumerate(squad["members"].values()):
        member["position"] = [8, 10 + index]
        member["home"] = member["position"][:]
        member["next_move"] = 0
    squad.update(route_index=2, direction=1, next_step=0, owner=None, lease_until=0)
    group = {"map": "guard_arena", "squad": squad}
    before = {key: member["position"][:] for key, member in squad["members"].items()}
    from jeuxRPG.multiplayer.content import DATA

    cycle = 86400
    monkeypatch.setitem(DATA["world"], "day_cycle_real_seconds", cycle)
    now = cycle * 9 / 24 * progression.RATIO

    for step in range(1, 45):
        guard_patrols.settle_offscreen(
            group, now + step * guard_patrols.STEP, route, preset
        )

    assert any(
        member["position"] != before[key] for key, member in squad["members"].items()
    )
    assert squad["torches"]["12,10"]["lit"]
    assert squad["torches"]["12,10"]["by"] in squad["members"]


@pytest.mark.parametrize("raid", [False, True])
def test_damage_during_a_monster_turn_only_orders_retreat_outside_raids(arena, raid):
    data, squad, _ = arena
    squad["defending_raid"] = raid
    for member in squad["members"].values():
        member["next_attack"] = 10000
    first = next(iter(squad["members"]))
    mob = data["mobs"][0]
    mob.update(
        target=first, windup_until=0, next_attack=0, attack_damage=40, needs_call=False
    )
    tactics.advance(data, 0, lambda: 0.5)
    assert squad["mode"] == ("combat" if raid else "retreat")
    assert (
        min(
            guard_patrols.health(member)["current"]
            for member in squad["members"].values()
        )
        <= 13
    )


def test_guards_do_not_heal_with_hostiles_still_nearby(arena):
    data, squad, _ = arena
    squad.update(mode="recover", next_heal=0)
    first = next(iter(squad["members"].values()))
    first["character"]["stats"]["hp"]["current"] = 13
    for instant in (0, 3, 6, 9):
        tactics.advance(data, instant, lambda: 0.5)
    assert guard_patrols.health(first)["current"] == 13
    assert squad["mode"] == "recover"


def test_same_timestamp_cannot_duplicate_guard_attacks(arena):
    data, _, _ = arena
    tactics.advance(data, 0, lambda: 0.5)
    remaining = data["mobs"][0]["stats"]["hp"]["current"]
    for _ in range(10):
        tactics.advance(data, 0, lambda: 0.5)
    assert data["mobs"][0]["stats"]["hp"]["current"] == remaining


@pytest.mark.parametrize("mode", ["patrol", "retreat", "recover"])
def test_raid_defenders_keep_fighting_even_when_wounded(arena, mode):
    data, squad, _ = arena
    squad.update(defending_raid=True, mode=mode, origin=[25, 17])
    first = next(iter(squad["members"].values()))
    guard_patrols.health(first)["current"] = 5
    tactics.advance(data, 0, lambda: 0.5)
    assert squad["mode"] == "combat"
    assert data["mobs"][0]["stats"]["hp"]["current"] < 100
    assert guard_patrols.health(first)["current"] == 5
    squad["defending_raid"] = False
    tactics.advance(data, 1, lambda: 0.5)
    assert squad["mode"] in ("retreat", "recover")


def test_raid_does_not_make_fallen_guards_keep_fighting(arena):
    data, squad, _ = arena
    squad["defending_raid"] = True
    for member in squad["members"].values():
        guard_patrols.health(member)["current"] = 0
    tactics.advance(data, 0, lambda: 0.5)
    assert squad["mode"] == "down"
    assert data["mobs"][0]["stats"]["hp"]["current"] == 100


@pytest.mark.parametrize(
    "phase, expected", [("warning", False), ("siege", True), (None, False)]
)
def test_only_active_raid_in_the_patrol_village_disables_retreat(game, phase, expected):  # noqa: F811
    _, session, town = town_party(game)
    with game._transaction():
        state = deepcopy(game.world_life.load(1, 0))
        state["towns"][town]["raid"] = {"phase": phase} if phase else None
        game.world_life.save(1, state)
        data = party_of(game, session)
        context = guard_patrols.attach(
            game.world_life, game.runtime_presence, data, session["id"], 0
        )
        assert context["squad"]["defending_raid"] is expected
        guard_patrols.commit(game.world_life, data, context, session["id"], 0)


def test_guards_and_adventure_checkpoint_use_the_same_durable_batch(d1):  # noqa: F811
    from jeuxRPG.multiplayer.realtime_store import RuntimeStore

    store = RuntimeStore(
        {
            "RPG_RUNTIME_MODE": "single",
            "RPG_DATABASE_BACKEND": "d1",
            "RPG_D1_WORKER_URL": "https://isolated.invalid",
            "RPG_D1_SERVICE_TOKEN": "local-test-token-" * 3,
            "RPG_LIVING_WORLD": "1",
        },
        clock=Clock(),
    )
    try:
        store.service.legacy_auth = True
        _, session, town = town_party(store.service)
        store.tick()
        store.saved(store.pending_batch())
        with store.service._transaction():
            state = deepcopy(store.service.world_life.load(1, 0))
            group = next(
                group
                for group in state["patrols"].values()
                if group["kind"] == "guards" and group["map"] == town
            )
            next(iter(group["squad"]["members"].values()))["character"]["stats"]["hp"][
                "current"
            ] = 5
            store.service.world_life.save(1, state)
        store.service.clock.value = 0.6
        store.tick()
        batch = store.pending_batch()
        assert ("meta", ("world_life:1",)) in batch
        assert ("tutorials", (session["id"],)) in batch
        assert (
            "guard_patrol"
            not in json.loads(batch[("tutorials", (session["id"],))]["data"])["battle"]
        )
    finally:
        store.close()


def test_guard_health_is_separate_for_each_realm(game):  # noqa: F811
    player, _, town = town_party(game)
    game.realm_count = 2
    game.runtime_presence[player["player"]["id"]] = {"realm": 2, "seen": 0}
    game.tick()
    first = game.world_life.load(1, 0)
    second = game.world_life.load(2, 0)
    assert not any("squad" in group for group in first["patrols"].values())
    assert any(
        "squad" in group for group in second["patrols"].values() if group["map"] == town
    )


def test_guard_patrol_tick_replays_from_checkpoint():
    from jeuxRPG.multiplayer.realtime_store import RuntimeStore

    environment = {"RPG_LIVING_WORLD": "1"}
    initial_clock = Clock()
    initial_clock.value = 0
    source = RuntimeStore(environment, clock=initial_clock)
    try:
        source.service.legacy_auth = True
        _, session, _ = town_party(source.service)
        source.tick()
        checkpoint = json.loads(source.snapshot())
    finally:
        source.close()

    outcomes = []
    for _ in range(2):
        clock = Clock()
        clock.value = 0.6
        resumed = RuntimeStore(environment, checkpoint, clock=clock)
        try:
            resumed.tick()
            party = party_of(resumed.service, session)
            with resumed.service._transaction():
                world = deepcopy(resumed.service.world_life.load(1, clock.now()))
            revision = resumed.db.execute(
                "SELECT revision FROM sessions WHERE id=?", (session["id"],)
            ).fetchone()["revision"]
            outcomes.append((party, world, revision))
        finally:
            resumed.close()

    assert outcomes[0] == outcomes[1]


def test_guard_attack_cooldown_uses_the_shared_game_time_scale(arena):
    data, squad, _ = arena
    archer = next(
        member for member in squad["members"].values() if member["role"] == "archer"
    )

    tactics.advance(data, 0, lambda: 0.5)

    assert archer["next_attack"] == pytest.approx(4.5 * progression.RATIO)


def test_guards_resume_patrol_and_move_after_the_last_hostile_dies(arena):
    data, squad, _ = arena
    data["mobs"][0]["stats"]["hp"]["current"] = 1
    before = {key: member["position"][:] for key, member in squad["members"].items()}

    tactics.advance(data, 0, lambda: 0.5)

    assert not data["mobs"]
    assert squad["mode"] == "patrol"
    assert squad.get("target") is None
    assert all(member.get("aim") is None for member in squad["members"].values())
    assert any(
        member["position"] != before[key] for key, member in squad["members"].items()
    )


def test_rosee_guards_start_patrolling_from_their_rally_point():
    route = living_world_catalog.build_catalog()["maps"]["rosee"]["route"]
    preset = fields.MAPS["rosee"]
    squad = guard_patrols.create(
        "guards:rosee", {"name": "Rosée", "route": route}, preset, 0
    )
    actors = {
        key: tutorial.unpack(member["character"])
        for key, member in squad["members"].items()
    }
    before = {key: member["position"][:] for key, member in squad["members"].items()}

    assert squad["route_index"] == len(route) // 2
    assert squad["rally"] == route[squad["route_index"]]

    guard_patrols._patrol(squad, {"route": route}, actors, preset, 0)

    assert squad["route_index"] == len(route) // 2 + 1
    assert any(
        member["position"] != before[key] for key, member in squad["members"].items()
    )


def test_attach_and_commit_do_not_mutate_the_cached_world_state(game):  # noqa: F811
    _, session, town = town_party(game)
    source = game.world_life.advance(1, 0)
    before = deepcopy(source)
    data = party_of(game, session)

    with game._transaction():
        context = guard_patrols.attach(
            game.world_life, game.runtime_presence, data, session["id"], 0
        )
        assert context is not None
        context["squad"]["mode"] = "combat"
        guard_patrols.commit(game.world_life, data, context, session["id"], 0)

    assert source == before
