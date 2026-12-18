import json
from copy import deepcopy

import test_day_night

from jeuxRPG.multiplayer import (
    day_night,
    guard_patrols,
    lighting,
    progression,
    tactics,
    tutorial,
)

scene = test_day_night.scene


def torch_scene(data, preset):
    preset["decorations"] = [{"kind": "torch", "position": [12, 10]}]
    day_night.sync(data, 600 * progression.RATIO)
    return lighting.states(data, preset)


def test_only_a_guard_reaching_the_torch_can_light_it_and_turn_it_off(scene):
    data, preset = scene
    states = torch_scene(data, preset)
    data["mobs"] = []
    definition = {"name": "Veilleurs", "route": [[4, 10], [5, 10]]}
    squad = guard_patrols.create("guards:torch", definition, preset, 0)
    squad["route_definition"] = definition
    data["battle"]["guard_patrol"] = squad
    now = 600 * progression.RATIO
    assert not states["12,10"]["lit"]
    guard_patrols.prepare(data, {}, preset, now, lambda: 0.5, [])
    assert not states["12,10"]["lit"], "Distant guards cannot light a torch remotely"
    for step in range(1, 35):
        guard_patrols.prepare(data, {}, preset, now + step * 2, lambda: 0.5, [])
        if states["12,10"]["lit"]:
            break
    assert states["12,10"]["lit"]
    member = squad["members"][states["12,10"]["by"]]
    assert tactics.distance(member["position"], [12, 10]) <= 1.5
    restored = json.loads(json.dumps(data))
    assert restored["battle"]["torches"]["12,10"]["lit"]
    day_night.sync(data, 1200 * progression.RATIO)
    assert not any(s["kind"] == "torch" for s in lighting.sources(data, preset))
    for step in range(35):
        guard_patrols.prepare(
            data, {}, preset, 1200 * progression.RATIO + step * 2, lambda: 0.5, []
        )
        if not states["12,10"]["lit"]:
            break
    assert not states["12,10"]["lit"]


def test_light_reveals_targets_and_cells_beyond_night_vision_but_not_through_walls(
    scene,
):
    data, preset = scene
    states = torch_scene(data, preset)
    enemy = data["mobs"][0]
    assert not tactics.visible(data, "p", enemy)
    dark = deepcopy(tactics.vision_cells(data))
    states["12,10"].update(lit=True, by="guard")
    assert tactics.visible(data, "p", enemy)
    assert tactics.allowed(data, "p", enemy["combat_id"], 20)
    assert [13, 10] in tactics.vision_cells(data)
    assert tactics.vision_cells(data) != dark
    preset["cover"] = [[10, y] for y in range(preset["height"])]
    assert not tactics.visible(data, "p", enemy)
    assert [13, 10] not in tactics.vision_cells(data)
    preset["cover"] = []
    enemy["position"] = [19, 10]
    assert not tactics.visible(data, "p", enemy), (
        "A distant light is not shared omniscient vision"
    )


def test_a_goblin_torch_extends_night_perception_but_not_to_daytime_range(scene):
    data, preset = scene
    day_night.sync(data, 600 * progression.RATIO)
    base = tactics.AI_RULES["detection_range"]
    normal = day_night.radius(data, base, preset)
    goblin = {
        "combat_id": "guard",
        "class_name": "Goblin",
        "torch_bearer": True,
        "position": [5, 10],
        "stats": {"hp": {"current": 12}},
    }
    unit = {"position": [5 + normal + 1, 10]}
    assert tactics.sees(preset, goblin, unit, data)
    assert not tactics.sees(
        preset, {**goblin, "class_name": "Wolf", "torch_bearer": False}, unit, data
    )
    unit["position"] = [5 + base, 10]
    assert not tactics.sees(preset, goblin, unit, data)
    day_night.sync(data, 0)
    assert tactics.sees(preset, goblin, unit, data)
    assert not lighting.carried(data, preset, goblin)


def test_carried_light_follows_the_goblin_and_disappears_on_death(scene):
    data, preset = scene
    day_night.sync(data, 600 * progression.RATIO)
    goblin = data["mobs"][0]
    goblin["class_name"] = "Goblin"
    goblin["torch_bearer"] = True
    first = next(
        s
        for s in lighting.sources(data, preset)
        if s.get("carrier") == goblin["combat_id"]
    )
    goblin["position"] = [8, 10]
    second = next(
        s
        for s in lighting.sources(data, preset)
        if s.get("carrier") == goblin["combat_id"]
    )
    assert second["position"] != first["position"]
    goblin["stats"]["hp"]["current"] = 0
    assert not any(
        s.get("carrier") == goblin["combat_id"] for s in lighting.sources(data, preset)
    )


def test_public_lights_do_not_leak_a_hidden_torch_bearer(scene):
    data, preset = scene
    mob = data["mobs"][0]
    mob.update(torch_bearer=True, position=[28, 10])
    public = tutorial.view(data, "p", 600 * progression.RATIO)
    assert not public["mobs"]
    assert not any(
        source.get("carrier") == mob["combat_id"]
        for source in public["battle"]["light_sources"]
    )


def test_first_obstacles_are_visible_while_enemies_behind_them_remain_hidden(scene):
    data, preset = scene
    day_night.sync(data, 600 * progression.RATIO)
    preset["cover"] = [[7, y] for y in range(preset["height"])]
    assert [7, 10] in tactics.vision_cells(data), "The first wall must be drawn"
    assert [8, 10] not in tactics.vision_cells(data)
    enemy = data["mobs"][0]
    enemy["position"] = [8, 10]
    assert not tactics.visible(data, "p", enemy)


def test_torches_require_a_boolean_bearer_setting():
    import pytest

    from jeuxRPG.multiplayer import mob_rules
    from jeuxRPG.multiplayer.map_building import MOBS

    mobs = deepcopy(MOBS)
    mobs[next(iter(mobs))]["torch_bearer"] = "yes"
    with pytest.raises(ValueError, match="torche"):
        mob_rules.validate_mobs(mobs)
