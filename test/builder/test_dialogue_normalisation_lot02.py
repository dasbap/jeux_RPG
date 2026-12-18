from copy import deepcopy

from jeuxRPG.multiplayer.controller_project import Project
from scripts.author_directions import author as author_directions
from scripts.brume_quest_catalog import QUESTS
from scripts.normalise_rpg_content import normalise


def test_dialogue_sources_keep_brume_hunts_in_character_and_in_scope():
    project = Project("projects/authored")
    quests = {quest["id"]: quest for quest in project.content["quests"]}
    authored = {quest["id"]: quest for quest in QUESTS}
    for key, place, count, spoken_count in (
        ("brume_scarabees_plage", "Plage des Coquillages", 3, "trois"),
        ("brume_slimes_lagune", "Lagune des Roseaux", 2, "deux"),
    ):
        quest = quests[key]
        assert quest["count"] == count
        assert authored[key]["map"] == quest["map"]
        for source in (quest, authored[key]):
            reply = source["dialogue"]["accept"]
            assert place in reply
            assert spoken_count in reply.casefold()
            assert "me faire votre rapport" in reply
            assert "revenez voir Élyne" not in reply
            assert "ne comptent pas" not in reply
        assert authored[key]["dialogue"]["accept"] == quest["dialogue"]["accept"]


def test_authored_dialogues_survive_normalisation_without_mechanical_changes():
    project = Project("projects/authored")
    before = deepcopy(project.content)
    normalise(project)
    expected = deepcopy(project.content)
    normalise(project)
    assert project.content == expected
    selected = {"prix_outil", "brume_scarabees_plage", "brume_slimes_lagune"}
    for old, new in zip(before["quests"], project.content["quests"], strict=True):
        if old["id"] in selected:
            assert old == new
    for npc_id in ("clearing:0", "forge", "neran", "rusk", "elyne"):
        assert (
            before["narrative"]["npcs"][npc_id]
            == project.content["narrative"]["npcs"][npc_id]
        )
    quests = {quest["id"]: quest for quest in project.content["quests"]}
    quest = quests["prix_outil"]
    assert quest["objectives"] == ["garrik_aveu"]
    assert "Toutes les réponses" not in quest["dialogue"]["accept"]
    assert "choisissez comment" not in quest["dialogue"]["accept"]
    npcs = project.content["narrative"]["npcs"]
    assert "Mira" in npcs["forge"]["greeting"]
    assert "autorisation" in npcs["forge"]["greeting"]
    assert "Protéger la lisière" not in npcs["forge"]["greeting"]
    confession = next(t for t in npcs["forge"]["topics"] if t["id"] == "aveu")
    assert len(confession["choices"]) == 3


def test_directions_keep_routes_and_in_world_service_prices():
    project = Project("projects/authored")
    npcs = project.content["narrative"]["npcs"]
    before = deepcopy(npcs)
    author_directions(project, save=False)
    assert npcs == before
    for npc_id in ("mira", "oriel"):
        topic = next(t for t in npcs[npc_id]["topics"] if t["id"] == "auberge")
        assert "15 bronze" in topic["text"]
        assert "sept jours" in topic["text"]
        assert "lune sur la carte" not in topic["text"]
    for npc_id, topic_id in (("forge", "carriere"), ("oriel", "plage")):
        topic = next(t for t in npcs[npc_id]["topics"] if t["id"] == topic_id)
        assert topic["reveals_maps"]
        assert all(map_id in project.maps for map_id in topic["reveals_maps"])
        assert "indiqués sur la carte" not in topic["text"]
