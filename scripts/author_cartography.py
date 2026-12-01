"""Enable personal charts and attach physical itineraries to NPC directions."""

from .author_directions import author as author_directions


def author(project):
    project.content["gameplay"]["rules"].setdefault("cartography", {"enabled": True})
    author_directions(project, save=False)


if __name__ == "__main__":
    from jeuxRPG.multiplayer.controller_project import Project

    project = Project("projects/authored")
    author(project)
    project.save()
    print("Découverte personnelle et renseignements cartographiques enregistrés.")
