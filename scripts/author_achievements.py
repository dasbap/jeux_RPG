"""Add scoped achievements without reassigning historical aggregate kills."""

from pathlib import Path

from jeuxRPG.multiplayer.controller_project import Project


def author(project):
    goals = {goal["id"]: goal for goal in project.content["achievements"]}
    goals["kills_1"]["name"] = "Vaincre une créature"
    # Keep the earned generic objective, but stop advertising a specific species.
    goals["kills_50"]["title"] = "Chasseur aguerri"
    species = {
        "rat_des_champs": ("rats des champs", "Veilleur des greniers"),
        "loup_gris": ("loups gris", "Pisteur des loups"),
        "scarabee_des_pres": ("scarabées des prés", "Sentinelle des prairies"),
        "slime_bleu": ("slimes bleus", "Gardien des eaux"),
        "garde_gobelin": ("gardes gobelins", "Briseur des patrouilles gobelines"),
        "golem_de_pierre": ("golems de pierre", "Tailleur de pierre"),
    }
    for target, (name, title) in species.items():
        for count in (5, 25):
            identifier = f"species_{target}_{count}"
            goals[identifier] = {
                "id": identifier,
                "name": f"Vaincre {count} {name}",
                "condition": "kills",
                "target": target,
                "threshold": count,
                "title": title + (" confirmé" if count == 25 else " novice"),
            }
    goals["goblin_woods_50"] = {
        "id": "goblin_woods_50",
        "name": "Vaincre 50 gobelins des bois",
        "condition": "kills",
        "target": "goblin",
        "threshold": 50,
        "title": "Fléau des gobelins des bois",
    }
    for map_id, title in (
        ("brume", "Hôte du port des Marées"),
        ("ravin_brume_grotte", "Explorateur de la Cascade"),
        ("brume_lac", "Promeneur des Reflets Salés"),
        ("brume_ile_phare", "Visiteur du Phare"),
    ):
        identifier = "discover_" + map_id
        goals[identifier] = {
            "id": identifier,
            "name": "Découvrir " + project.maps[map_id]["name"],
            "condition": "discover",
            "map": map_id,
            "threshold": 1,
            "title": title,
        }
    for identifier, condition, count, name, title, target in (
        (
            "brume_relief",
            "quests",
            1,
            "Achever La relève du littoral",
            "Compagnon du littoral",
            "brume_bilan_littoral",
        ),
        ("craft_10", "craft", 10, "Fabriquer dix objets", "Artisan patient", None),
        (
            "quests_5",
            "quests",
            5,
            "Terminer cinq quêtes différentes",
            "Voisin serviable",
            None,
        ),
    ):
        goals[identifier] = {
            "id": identifier,
            "condition": condition,
            "threshold": count,
            "name": name,
            "title": title,
            **({"target": target} if target else {}),
        }
    project.content["achievements"] = list(goals.values())
    project.validate()
    project.save()
    return len(goals)


if __name__ == "__main__":
    print(
        "Succès :",
        author(Project(Path(__file__).resolve().parents[1] / "projects/authored")),
    )
