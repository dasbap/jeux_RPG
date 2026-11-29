from copy import deepcopy

from jeuxRPG.multiplayer.controller_project import Project
from scripts.author_cartography import author
from scripts.author_directions import ADVICE, route


def test_directions_reveal_exact_physical_route_and_are_repeatable():
    project = Project("projects/authored")
    terrain = deepcopy(project.maps)
    author(project)
    assert project.content["gameplay"]["rules"]["cartography"]["enabled"]
    sites = {
        site["id"]: key
        for key, definition in project.maps.items()
        for site in definition.get("sites", [])
    }
    for npc, identifier, _, destination, _ in ADVICE:
        topic = next(
            topic
            for topic in project.content["narrative"]["npcs"][npc]["topics"]
            if topic["id"] == identifier
        )
        assert topic["reveals_maps"] == route(project.maps, sites[npc], destination)
    first = deepcopy(project.content)
    author(project)
    assert project.content == first and project.maps == terrain
