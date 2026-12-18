import copy
import json
import socket
import sys
from copy import deepcopy

import pytest

from jeuxRPG.multiplayer.living_world import LivingWorld, WorldSimulation
from jeuxRPG.multiplayer.living_world_catalog import DEFAULT_RULES, build_catalog
from jeuxRPG.multiplayer.living_world_persistence import SQLiteWorldStore


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("Ce test ne doit effectuer aucun accès réseau")

    monkeypatch.setattr(socket, "create_connection", blocked)
    monkeypatch.setattr(socket.socket, "connect", blocked)


def test_world_tick_uses_tree_cloning_without_deepcopy(monkeypatch, catalog):
    simulation = WorldSimulation(catalog)
    state = simulation.create(0)

    def forbidden_deepcopy(*args, **kwargs):
        raise AssertionError("Le tick du monde vivant ne doit pas appeler deepcopy.")

    def forbidden_copy(*args, **kwargs):
        raise AssertionError("Le tick du monde vivant ne doit pas appeler copy.copy.")

    original_deepcopy = copy.deepcopy
    original_copy = copy.copy
    with monkeypatch.context() as tick_patch:
        for loaded_module in tuple(sys.modules.values()):
            namespace = getattr(loaded_module, "__dict__", None)
            if namespace is None:
                continue
            for name, value in tuple(namespace.items()):
                if value is original_deepcopy:
                    tick_patch.setattr(loaded_module, name, forbidden_deepcopy)
                elif value is original_copy:
                    tick_patch.setattr(loaded_module, name, forbidden_copy)

        updated, count = simulation.advance(state, 20)

    assert count > 0
    assert state["processed"] == 0
    assert updated["processed"] == count


def test_month_offline_has_bounded_calendar_and_resumable_work():
    simulation = WorldSimulation(build_catalog())
    state = simulation.create(0)
    target = 30 * 86400
    batches = 0
    while simulation.catching_up(state, target):
        state, count = simulation.advance(state, target)
        assert 0 < count <= 128
        assert (
            len(state["queue"]) <= len(state["towns"]) * 4 + len(state["patrols"]) + 2
        )
        assert len(state["events"]) <= 40
        batches += 1
    assert batches > 1
    assert state["processed"] > 1000
    assert simulation.advance(json.loads(json.dumps(state)), target)[1] == 0


def test_saved_world_state_is_immediately_available_from_cache(catalog):
    class Store:
        def __init__(self):
            self.raw = None

        def load(self, realm):
            return self.raw

        def save(self, realm, raw):
            self.raw = raw

    store = Store()
    world = LivingWorld(catalog, store=store)
    state = world.advance(1, 0)
    updated = deepcopy(state)
    updated["events"].append(
        {"id": "cache-check", "at": 0, "kind": "test", "town": "a", "message": "test"}
    )
    world.save(1, updated)
    assert world.current(1, 0) is updated
    assert json.loads(store.raw) == updated


def test_town_stalls_never_occupy_an_exit_tile():
    from jeuxRPG.multiplayer import world

    catalog = build_catalog()
    for town in catalog["towns"]:
        definition = world.WORLD_MAP_DATA[town]
        x, y = catalog["maps"][town]["route"][0]
        assert 0 < x < definition["width"] - 1
        assert 0 < y < definition["height"] - 1
        assert [x, y] not in [gate["position"] for gate in definition.get("exits", [])]


@pytest.fixture
def catalog():
    maps = {
        "a": {
            "id": "a",
            "display_id": "field_a",
            "name": "Ville A",
            "zone": "za",
            "town": True,
            "route": [[1, 1], [2, 1], [3, 1], [4, 1]],
        },
        "b": {
            "id": "b",
            "display_id": "field_b",
            "name": "Ville B",
            "zone": "zb",
            "town": True,
            "route": [[1, 1], [1, 2], [1, 3]],
        },
        "woods": {
            "id": "woods",
            "display_id": "field_woods",
            "name": "Bois",
            "zone": "za",
            "town": False,
            "route": [[2, 1], [3, 1], [4, 1]],
        },
    }
    return {
        "version": 1,
        "seed": "test-world",
        "speed": 1,
        "rules": {
            **DEFAULT_RULES,
            "economy_period": 10,
            "patrol_period": 15,
            "raid_period": 50,
            "raid_warning": 5,
            "raid_duration": 10,
            "merchant_stay": 20,
            "npc_cycle": 120,
        },
        "maps": maps,
        "towns": {
            key: {"id": key, "name": maps[key]["name"], "zone": maps[key]["zone"]}
            for key in ("a", "b")
        },
        "journeys": {
            "a": {"b": {"duration": 5, "points": ["a", "b"]}},
            "b": {"a": {"duration": 5, "points": ["b", "a"]}},
        },
        "neighbours": {"a": ["woods"], "woods": ["a", "b"], "b": ["woods"]},
        "goods": {"wood": {"name": "Bois", "buy": 3, "sell": 1}},
    }


def finish(simulation, state, target, budget=128):
    while True:
        state, count = simulation.advance(state, target, budget)
        if not count:
            return state


def canonical(state):
    result = deepcopy(state)
    result["queue"].sort()
    return result


def test_residents_walk_at_a_visible_pace_on_short_routes(catalog):
    simulation = WorldSimulation(catalog)
    simulation.rules["npc_cycle"] = 3600
    state = simulation.create(0)
    positions = []
    # Real city schedule, short three-cell street: it must not take five minutes.
    for now in range(180):
        actors = simulation._nearby(state, now, "a", [], {})
        positions.append(
            next(a["position"] for a in actors if a["id"] == "resident:a:0")
        )
    steps = [abs(b[0] - a[0]) for a, b in zip(positions, positions[1:], strict=False)]
    moving = [step for step in steps if step > 0]
    assert moving and min(moving) >= 0.02
    assert 0.2 <= max(moving) <= 0.3  # 0.8 cells per real second / game ratio 3.
    assert max(p[0] for p in positions) - min(p[0] for p in positions) >= 2.9


def test_resident_snapshots_are_not_rounded_to_whole_real_seconds(catalog, monkeypatch):
    monkeypatch.setattr("jeuxRPG.multiplayer.living_world.roll", lambda *args: 0)
    simulation = WorldSimulation(catalog)
    state = simulation.create(0)
    samples = []
    for index in range(1, 25):
        scene = simulation.view(state, index * 0.3, "a")
        samples.append(
            next(a["position"] for a in scene["nearby"] if a["id"] == "resident:a:0")
        )
    assert len({tuple(p) for p in samples}) > 10


def test_residents_keep_the_same_speed_on_diagonal_streets(monkeypatch):
    import math

    from jeuxRPG.multiplayer.living_world import resident_position

    monkeypatch.setattr("jeuxRPG.multiplayer.living_world.roll", lambda *args: 0)
    position, _ = resident_position([[0, 0], [1, 1], [2, 2]], 3, "s", "resident", 3600)
    assert math.dist([0, 0], position) == pytest.approx(0.8, abs=0.001)


def test_catchup_matches_continuous_simulation_across_multiple_restarts(catalog):
    simulation = WorldSimulation(catalog)
    continuous = simulation.create(0)
    for target in range(1, 1001):
        continuous, _ = simulation.advance(continuous, target)
        if target % 79 == 0:
            continuous = json.loads(json.dumps(continuous))
    resumed = finish(
        simulation, json.loads(json.dumps(simulation.create(0))), 1000, budget=3
    )
    assert canonical(resumed) == canonical(continuous)
    assert len(resumed["events"]) <= catalog["rules"]["history_limit"]
    assert len({event["id"] for event in resumed["events"]}) == len(resumed["events"])
    assert len(resumed["queue"]) <= 20


def test_repeated_deadline_does_not_repeat_attacks_or_economic_effects(catalog):
    simulation = WorldSimulation(catalog)
    state = finish(simulation, simulation.create(0), 200)
    again, count = simulation.advance(state, 200)
    assert count == 0 and again == state
    backwards, count = simulation.advance(state, 100)
    assert count == 0 and backwards == state


def test_catchup_is_bounded_and_does_not_claim_the_future(catalog):
    simulation = WorldSimulation(catalog)
    state, count = simulation.advance(simulation.create(0), 100000, budget=2)
    assert count == 2
    assert state["processed"] == 2
    view = simulation.view(state, 100000, "a")
    assert view["catching_up"] and view["time"] < 100000
    assert view["time"] >= state["time"]


def test_city_attack_damage_resources_and_reconstruction_are_persistent(catalog):
    simulation = WorldSimulation(catalog)
    warning = finish(simulation, simulation.create(0), 50)
    assert warning["towns"]["a"]["raid"]["phase"] == "warning"
    siege = finish(simulation, warning, 55)
    assert siege["towns"]["a"]["raid"]["phase"] == "siege"
    assert any(
        actor["kind"] == "raiders"
        for actor in simulation.view(siege, 58, "a")["nearby"]
    )
    ended = finish(simulation, siege, 65)
    town = ended["towns"]["a"]
    assert town["raid"] is None and town["integrity"] < 100 and town["losses"] == 1
    recovered = finish(simulation, json.loads(json.dumps(ended)), 70)
    assert recovered["towns"]["a"]["integrity"] > town["integrity"]
    for value in recovered["towns"].values():
        assert all(0 <= value[key] <= 500 for key in ("food", "wood", "stone", "gold"))


def test_defenders_change_attack_outcome_deterministically(catalog):
    simulation = WorldSimulation(catalog)
    state = finish(simulation, simulation.create(0), 55)
    state["towns"]["a"]["raid"]["support"] = 100
    state = finish(simulation, state, 65)
    assert state["towns"]["a"]["integrity"] == 100
    assert state["towns"]["a"]["losses"] == 0


def test_caravan_waits_out_a_siege_and_arrives_exactly_once(catalog):
    catalog["rules"]["merchant_stay"] = 50
    simulation = WorldSimulation(catalog)
    state = finish(simulation, simulation.create(0), 55)
    assert state["merchant"]["phase"] == "waiting"
    assert state["merchant"]["visits"] == 0
    state = finish(simulation, json.loads(json.dumps(state)), 66)
    assert state["merchant"]["phase"] == "stationed"
    assert state["merchant"]["town"] == "b" and state["merchant"]["visits"] == 1
    same, count = simulation.advance(state, 66)
    assert count == 0 and same == state


@pytest.mark.parametrize(
    "town_gold,merchant_gold,stock,goods,quantity",
    [
        (499, 200, 5, 12, 4),
        (500, 200, 5, 12, 4),
        (80, 5, 5, 12, 1),
        (80, 0, 5, 12, 0),
        (80, 200, 29, 12, 1),
        (80, 200, 30, 12, 0),
        (80, 200, 5, 2, 2),
        (80, 200, 5, 0, 0),
    ],
)
def test_caravan_restock_conserves_money_and_goods(
    catalog, town_gold, merchant_gold, stock, goods, quantity
):
    catalog["rules"].update(economy_period=30, raid_period=1000)
    catalog["goods"]["wood"]["sell"] = 3
    simulation = WorldSimulation(catalog)
    state = simulation.create(0)
    state["towns"]["b"].update(gold=town_gold, goods={"wood": goods})
    state["merchant"].update(gold=merchant_gold, stock={"wood": stock})

    arrived = finish(simulation, json.loads(json.dumps(state)), 25)
    merchant, town = arrived["merchant"], arrived["towns"]["b"]
    assert merchant["town"] == "b" and merchant["visits"] == 1
    assert merchant["gold"] == merchant_gold - quantity * 3
    assert town["gold"] == town_gold + quantity * 3
    assert merchant["gold"] + town["gold"] == merchant_gold + town_gold
    assert merchant["stock"]["wood"] == stock + quantity
    assert town["goods"]["wood"] == goods - quantity
    assert merchant["stock"]["wood"] + town["goods"]["wood"] == stock + goods
    repeated, count = simulation.advance(arrived, 25)
    assert count == 0 and repeated == arrived

    resumed = finish(simulation, json.loads(json.dumps(arrived)), 30)
    expected = town["gold"] + min(3, max(0, 500 - town["gold"]))
    assert resumed["towns"]["b"]["gold"] == expected


def test_passive_treasury_income_stops_at_cap_without_removing_trade_income(catalog):
    simulation = WorldSimulation(catalog)
    town = simulation.create(0)["towns"]["a"]
    town["gold"] = 499
    simulation._economy(town)
    assert town["gold"] == 500
    town["gold"] = 512
    simulation._economy(town)
    assert town["gold"] == 512


def test_daytime_settlement_view_shows_moving_guard_patrols_and_residents(catalog):
    simulation = WorldSimulation(catalog)
    state = simulation.create(0)
    first = simulation.view(state, 1, "a")
    later = simulation.view(state, 2, "a")
    first_guards = [actor for actor in first["nearby"] if actor["kind"] == "guards"]
    later_guards = [actor for actor in later["nearby"] if actor["kind"] == "guards"]
    first_residents = [
        actor for actor in first["nearby"] if actor["kind"] == "resident"
    ]
    later_residents = [
        actor for actor in later["nearby"] if actor["kind"] == "resident"
    ]
    assert first_guards and later_guards
    assert first_residents and later_residents
    assert first_guards[0]["activity"] == "patrouille"
    assert first_guards[0]["position"] != later_guards[0]["position"]
    assert any(
        before["position"] != after["position"]
        for before, after in zip(first_residents, later_residents, strict=True)
    )


def test_active_positions_move_without_changing_the_dormant_simulation(catalog):
    simulation = WorldSimulation(catalog)
    state = simulation.create(0)
    before = canonical(state)
    first = simulation.view(state, 0, "a")
    later = simulation.view(state, 3, "a")
    assert first["nearby"] and first["nearby"] != later["nearby"]
    assert simulation.view(state, 3)["nearby"] == []
    assert canonical(state) == before
    assert any(actor["kind"] == "resident" for actor in first["nearby"])
    assert any(actor["kind"] == "merchant" for actor in first["nearby"])


def test_builder_catalogue_uses_only_authored_maps_and_traversable_paths():
    from jeuxRPG.multiplayer import tactics, world

    catalog = build_catalog()
    assert catalog["towns"]
    for key, definition in catalog["maps"].items():
        assert key in world.WORLD_MAP_DATA
        assert all(
            tactics.walkable(world.WORLD_MAP_DATA[key], point)
            for point in definition["route"]
        )
    for source, destinations in catalog["journeys"].items():
        for destination, route in destinations.items():
            assert world.path(source, destination, set(world.PLACES)) is not None
            assert route["duration"] > 0


def test_corrupted_or_changed_catalogue_is_not_silently_reset(catalog):
    simulation = WorldSimulation(catalog)
    state = simulation.create(0)
    different = deepcopy(catalog)
    different["seed"] = "changed"
    with pytest.raises(ValueError, match="migration"):
        WorldSimulation(different).advance(state, 100)
    with pytest.raises(ValueError, match="migration"):
        WorldSimulation(different).migrate_catalog(state)
    state["queue"].append(deepcopy(state["queue"][0]))
    with pytest.raises(ValueError, match="double"):
        simulation.advance(state, 100)


def test_unlisted_catalogue_migration_still_requires_compatible_solo_state(catalog):
    current = WorldSimulation(catalog)
    state = current.create(0)
    state["catalog"] = "older"
    future = {**state, "version": 2}
    with pytest.raises(ValueError, match="migration"):
        current.migrate_catalog(future, allow_unlisted=True)
    state["towns"]["obsolete"] = {}
    with pytest.raises(ValueError, match="remplacer les villes"):
        current.migrate_catalog(state, allow_unlisted=True)


def test_supported_catalogue_migration_rotates_caravan_goods_without_resetting_world(
    catalog,
):
    old_catalog = deepcopy(catalog)
    old_catalog["goods"]["retired"] = {"name": "Ancien chargement", "buy": 8, "sell": 2}
    old = WorldSimulation(old_catalog)
    state = old.create(0)
    before = deepcopy(state)
    new_catalog = deepcopy(catalog)
    new_catalog["goods"]["ore"] = {"name": "Minerai", "buy": 9, "sell": 3}
    new_catalog["previous_catalogs"] = [old.identity]
    new = WorldSimulation(new_catalog)
    migrated = new.migrate_catalog(state)
    assert migrated["merchant"]["stock"] == {"wood": 5, "ore": 0}
    assert migrated["merchant"]["gold"] == state["merchant"]["gold"]
    for key, town in migrated["towns"].items():
        assert town["goods"] == {"wood": 12, "ore": 0}
        assert town["gold"] == state["towns"][key]["gold"]
    assert sorted(migrated["queue"]) == sorted(state["queue"])
    assert new.view(migrated, 0, "a")["merchant"]["stock"]
    assert new.migrate_catalog(migrated) is migrated
    assert state == before


def test_persistent_calendar_is_atomic_and_recovers_after_transaction_rollback(
    catalog, tmp_path
):
    import sqlite3

    db = sqlite3.connect(tmp_path / "world.sqlite3", isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT)")
    world = LivingWorld(catalog, store=SQLiteWorldStore(db))
    db.execute("BEGIN")
    world.advance(1, 0)
    db.commit()
    before = db.execute("SELECT value FROM meta").fetchone()[0]
    db.execute("BEGIN")
    world.advance(1, 100)
    db.rollback()
    assert db.execute("SELECT value FROM meta").fetchone()[0] == before
    assert world.load(1, 100)["processed"] == 0
    db.execute("BEGIN")
    final = world.advance(1, 100)
    db.commit()
    db.close()
    db = sqlite3.connect(tmp_path / "world.sqlite3", isolation_level=None)
    db.row_factory = sqlite3.Row
    assert LivingWorld(catalog, store=SQLiteWorldStore(db)).load(1, 100) == final
    db.close()


@pytest.mark.parametrize(
    "budget,available,stock,raid,expected",
    [
        (20, 10, 0, False, 5),
        (2, 10, 0, False, 2),
        (20, 1, 0, False, 1),
        (20, 10, 5, False, 0),
        (20, 10, 8, False, 0),
        (0, 10, 0, False, 0),
        (20, 10, 0, True, 0),
    ],
)
def test_fixed_merchant_local_supply(
    catalog, monkeypatch, budget, available, stock, raid, expected
):
    from jeuxRPG.multiplayer import merchant_supply

    site = {
        "id": "shop",
        "merchant_economy": {"gold": 20, "stock": {"wood": 5}},
    }
    monkeypatch.setattr(merchant_supply, "local_merchants", lambda town: [site])
    simulation = WorldSimulation(catalog)
    state = simulation.create(0)
    town = state["towns"]["a"]
    town.update(gold=500, goods={"wood": available}, raid=raid)
    state["fixed_merchants"] = {
        "shop": {"gold": budget, "stock": {"wood": stock}, "equipment": []}
    }
    simulation._restock_fixed_merchants(state, "a")
    merchant = state["fixed_merchants"]["shop"]
    assert merchant["stock"]["wood"] == stock + expected
    assert merchant["gold"] == budget - expected
    assert town["goods"]["wood"] == available - expected
    assert town["gold"] == 500 + expected
    assert merchant["equipment"] == []


def test_fixed_merchant_supply_replays_through_existing_calendar(catalog, monkeypatch):
    from jeuxRPG.multiplayer import merchant_supply

    site = {"id": "shop", "merchant_economy": {"gold": 20, "stock": {"wood": 5}}}
    monkeypatch.setattr(
        merchant_supply, "local_merchants", lambda town: [site] if town == "a" else []
    )
    simulation = WorldSimulation(catalog)
    initial = simulation.create(0)
    initial["fixed_merchants"] = {"shop": {"gold": 20, "stock": {"wood": 0}}}
    continuous = finish(simulation, deepcopy(initial), 10)
    resumed = finish(simulation, json.loads(json.dumps(initial)), 10, budget=1)
    assert canonical(continuous) == canonical(resumed)
    assert resumed["fixed_merchants"]["shop"]["stock"]["wood"] == 5
    assert resumed["fixed_merchants"]["shop"]["gold"] == 15
    assert resumed["towns"]["a"]["gold"] == 88
    again, count = simulation.advance(resumed, 10)
    assert count == 0 and again == resumed


def test_locality_production_is_configurable_without_erasing_existing_stock(catalog):
    simulation = WorldSimulation(catalog)
    town = simulation.create(0)["towns"]["a"]
    town["wood"] = 510
    town["goods"]["imported"] = 4
    policy = {
        "production": {"food": 0, "wood": 4, "stone": 0, "gold": 0},
        "goods": ["wood"],
    }
    simulation._economy(town, policy)
    assert town["wood"] == 510
    assert town["stone"] == 30
    assert town["gold"] == 80
    assert town["goods"] == {"wood": 13, "imported": 4}
    assert town["food"] == 59


def test_locality_policy_is_validated():
    from jeuxRPG.multiplayer.locality_economy import validate

    policy = {
        "production": {"food": 0, "wood": 4, "stone": 0, "gold": 0},
        "goods": ["wood"],
    }
    validate({"biome": "village", "local_economy": policy})
    with pytest.raises(ValueError):
        validate({"biome": "forest", "local_economy": policy})
    policy["production"]["gold"] = -1
    with pytest.raises(ValueError):
        validate({"biome": "village", "local_economy": policy})


def test_public_news_travels_by_adventurer_and_caravan(catalog):
    from jeuxRPG.multiplayer import world_news

    catalog["rules"]["merchant_stay"] = 50
    simulation = WorldSimulation(catalog)
    state = simulation.create(0)
    state["events"].extend(
        [
            {
                "id": "public",
                "at": 1,
                "kind": "raid_end",
                "town": "a",
                "message": "Fin du raid",
            },
            {
                "id": "private",
                "at": 2,
                "kind": "quest",
                "town": "a",
                "message": "Secret",
            },
        ]
    )
    waiting = finish(simulation, state, 55)
    assert waiting["merchant"]["phase"] == "waiting"
    early_reports = world_news.local_reports(waiting, "b", 40)
    public = next(report for report in early_reports if report["id"] == "public")
    assert public["at"] == 1
    assert public["received_at"] == 55 and public["carrier"] == "adventurer"
    assert not any(report["id"] == "private" for report in early_reports)
    arrived = finish(simulation, json.loads(json.dumps(waiting)), 66)
    reports = world_news.local_reports(arrived, "b", 40)
    assert len([report for report in reports if report["id"] == "public"]) == 1
    assert not any(report["id"] == "private" for report in reports)
    again, count = simulation.advance(arrived, 66)
    assert count == 0 and again == arrived


def test_adventurer_relay_preserves_provenance_and_deduplicates_reports():
    from jeuxRPG.multiplayer import world_news

    state = {
        "events": [],
        "news": {
            "a": [
                {
                    "id": "raid-a",
                    "at": 10,
                    "kind": "raid_end",
                    "town": "a",
                    "message": "Le raid a pris fin.",
                    "source": "world",
                    "confidence": "observed",
                    "audience": "public",
                }
            ]
        },
    }
    world_news.relay_depart(state, "adventurer", "a", 20)
    delivered = world_news.relay_arrive(state, "adventurer", "b", 30, 20)
    assert delivered[0]["id"] == "raid-a"
    assert delivered[0]["origin"] == "a"
    assert delivered[0]["carrier"] == "adventurer"
    assert delivered[0]["received_at"] == 30
    world_news.relay_depart(state, "adventurer", "a", 20)
    assert world_news.relay_arrive(state, "adventurer", "b", 31, 20) == []
    assert len(world_news.local_reports(state, "b", 20)) == 1


def test_bard_repeats_public_news_without_turning_rumours_into_facts():
    from jeuxRPG.multiplayer import world_news

    state = {
        "events": [],
        "news": {
            "a": [
                {
                    "id": "rumour-1",
                    "at": 10,
                    "kind": "report",
                    "town": "a",
                    "message": "Un groupe aurait été aperçu près des marais.",
                    "source": "adventurer",
                    "confidence": "rumour",
                    "audience": "public",
                }
            ]
        },
    }
    songs = world_news.bard_tell(state, "a", 20, 20)
    assert songs[0]["source"] == "bard"
    assert songs[0]["confidence"] == "rumour"
    assert "aurait été aperçu" in songs[0]["message"]
    assert world_news.bard_tell(state, "a", 21, 20) == []


def test_private_and_team_news_never_enter_public_relay_or_bard_cargo():
    from jeuxRPG.multiplayer import world_news

    for audience in ("private", "team"):
        with pytest.raises(ValueError, match="Rapport public invalide"):
            world_news.publish(
                {"events": []},
                "a",
                {
                    "id": audience + "-publish",
                    "at": 1,
                    "town": "a",
                    "message": "Information non publique.",
                    "source": "world",
                    "confidence": "observed",
                    "audience": audience,
                },
            )

    state = {
        "events": [],
        "news": {
            "a": [
                {
                    "id": "public-observed",
                    "at": 1,
                    "kind": "raid_end",
                    "town": "a",
                    "message": "Le siège est terminé.",
                    "source": "world",
                    "confidence": "observed",
                    "audience": "public",
                },
                {
                    "id": "private-quest",
                    "at": 2,
                    "kind": "quest",
                    "town": "a",
                    "message": "Une quête privée est en cours.",
                    "source": "world",
                    "confidence": "observed",
                    "audience": "private",
                },
                {
                    "id": "team-report",
                    "at": 3,
                    "kind": "report",
                    "town": "a",
                    "message": "Un secret réservé à une équipe.",
                    "source": "adventurer",
                    "confidence": "reported",
                    "audience": "team",
                },
            ]
        },
    }

    local = world_news.local_reports(state, "a", 20)
    assert [report["id"] for report in local] == ["public-observed"]

    world_news.relay_depart(state, "adventurer", "a", 20)
    cargo = state["news_cargo"]["adventurer"]["reports"]
    assert [report["id"] for report in cargo] == ["public-observed"]

    delivered = world_news.relay_arrive(state, "adventurer", "b", 10, 20)
    assert [report["id"] for report in delivered] == ["public-observed"]
    assert delivered[0]["confidence"] == "observed"
    assert world_news.local_reports(state, "b", 20) == delivered

    songs = world_news.bard_tell(state, "a", 11, 20)
    assert [report["id"] for report in songs] == ["bard:public-observed"]
    assert songs[0]["confidence"] == "reported"
    assert world_news.local_reports(state, "a", 20) == [
        *local,
        *songs,
    ]


def test_caravan_relay_filters_private_news(catalog):
    from jeuxRPG.multiplayer import world_news

    simulation = WorldSimulation(catalog)
    state = simulation.create(0)
    state["events"].append(
        {
            "id": "raid-end-a",
            "at": 10,
            "kind": "raid_end",
            "town": "a",
            "message": "Le siège de Ville A est terminé.",
        }
    )
    state["news"] = {
        "a": [
            {
                "id": "private-quest",
                "at": 11,
                "kind": "quest",
                "town": "a",
                "message": "Une quête privée est en cours.",
                "source": "world",
                "confidence": "observed",
                "audience": "private",
            },
            {
                "id": "team-report",
                "at": 12,
                "kind": "report",
                "town": "a",
                "message": "Un rapport réservé à l'équipe.",
                "source": "adventurer",
                "confidence": "reported",
                "audience": "team",
            },
        ]
    }

    simulation._merchant(
        state, 20, "merchant:caravan:0", "merchant_depart", "caravan", 0
    )
    assert state["merchant"]["phase"] == "travelling"
    assert [item["id"] for item in state["merchant"]["news_cargo"]] == ["raid-end-a"]

    simulation._merchant(
        state, 25, "merchant:caravan:0", "merchant_arrive", "caravan", 0
    )

    delivered = [item for item in state["news"]["b"] if item["id"] == "raid-end-a"]
    assert len(delivered) == 1
    assert delivered[0]["origin"] == "a"
    assert delivered[0]["carrier"] == "caravan"
    assert delivered[0]["source"] == "world"
    assert delivered[0]["confidence"] == "observed"
    assert delivered[0]["received_at"] == 25
    assert not any(
        item["id"] in {"private-quest", "team-report"} for item in state["news"]["b"]
    )
    assert world_news.local_reports(state, "b", 40) == delivered


def test_publication_keeps_the_first_event_when_an_id_is_replayed():
    from jeuxRPG.multiplayer import world_news

    state = {"events": []}
    first = world_news.publish(
        state,
        "a",
        {
            "id": "same-event",
            "at": 10,
            "town": "a",
            "message": "Le pont est fermé.",
            "source": "world",
            "confidence": "observed",
            "audience": "public",
        },
    )
    replay = world_news.publish(
        state,
        "a",
        {
            "id": "same-event",
            "at": 12,
            "town": "a",
            "message": "Le pont est ouvert.",
            "source": "bard",
            "confidence": "rumour",
            "audience": "public",
        },
    )

    assert first["message"] == "Le pont est fermé."
    assert replay["message"] == "Le pont est ouvert."
    assert world_news.local_reports(state, "a", 20) == [first]


class MemoryWorldStore:
    def __init__(self):
        self.states = {}

    def load(self, realm):
        return self.states.get(realm)

    def save(self, realm, raw):
        self.states[realm] = raw


def test_living_world_uses_an_injected_persistence_port():
    store = MemoryWorldStore()
    catalog = build_catalog()
    world = LivingWorld(catalog, store=store)
    state = world.load(1, 0)

    assert 1 in store.states
    assert world.simulation.validate(state) is None

    restored = LivingWorld(catalog, store=store)
    assert restored.load(1, 0) == state


def test_active_guard_leases_skip_offscreen_copy_and_settlement(catalog, monkeypatch):
    from jeuxRPG.multiplayer import guard_patrols

    simulation = WorldSimulation(catalog)
    state = simulation.create(0)
    group = next(
        group for group in state["patrols"].values() if group["kind"] == "guards"
    )
    group["squad"] = {"mode": "combat", "lease_until": 100}

    def unexpected_settlement(*args, **kwargs):
        raise AssertionError(
            "Une patrouille réservée ne doit pas être copiée ni réglée"
        )

    monkeypatch.setattr(guard_patrols, "settle_offscreen", unexpected_settlement)

    advanced, processed = simulation.advance(state, 1)

    assert advanced is state
    assert processed == 0
