"""Author RP dialogue and personal notes while preserving quest mechanics."""

from scripts.author_directions import author as author_directions


def normalise(project):
    author_directions(project, save=False)
    npcs = project.content["narrative"]["npcs"]
    greetings = {
        "forge": "Je peux examiner ton équipement. Notre charbon sert d’abord aux patrouilles. Demande à Mira l’autorisation d’en réserver pour tes commandes.",
        "neran": "Parle depuis ce côté de l’abri. Le gardien a déjà détruit deux brouettes.",
        "rusk": "Si tu viens pour le chef, je ne suis plus avec lui. Cette couverture est tout ce que je possède.",
    }
    for npc_id, greeting in greetings.items():
        npcs[npc_id]["greeting"] = greeting
    topic_replies = {
        ("clearing:0", "apres"): "J’ai terminé ma tournée sans oublier personne.",
        (
            "forge",
            "metier",
        ): "Le bruit du métal m’indique quand il risque de céder. Il faut écouter chaque coup et travailler avec soin.",
        (
            "elyne",
            "sanctuaire",
        ): "Le Seigneur gobelin veut imposer sa voix aux autres clans. Il profite d’une attache déjà rompue ; il n’a pas créé la catastrophe. Le chemin du Sanctuaire reste ouvert.",
    }
    for (npc_id, topic_id), reply in topic_replies.items():
        topic = next(t for t in npcs[npc_id]["topics"] if t["id"] == topic_id)
        topic["text"] = reply
    agreement = next(
        topic for topic in npcs["oriel"]["topics"] if topic["id"] == "accord"
    )
    agreement["text"] = (
        "Nous pouvons restaurer l’ancien accord ou organiser une relève différente. Les villages devront tenir parole dans les deux cas. Après avoir entendu Mira, Garrik et Élyne, quelle voie souhaitez-vous défendre ?"
    )
    for choice in agreement.get("choices", []):
        choice["label"] = {
            "restaurer": "Rétablissons l’ancien accord.",
            "partager": "Organisons une nouvelle relève commune.",
        }.get(choice["id"], choice["label"])
    replies = {
        "mira_hunt_1": "Les maraudeurs ordinaires menacent nos porteurs dans la Lisière. Repoussez-en quatre, puis venez me faire votre rapport. Je pourrai alors autoriser Garrik à réserver du charbon pour vos commandes.",
        "accord_vivants": "Recueillez les avis de Mira, Garrik et Élyne. Revenez ensuite me dire comment vous souhaitez organiser la relève de la Veille ; nous en parlerons ensemble.",
        "patrouille_veteran": "Des maraudeurs reviennent dans la Lisière. Si vous pouvez reprendre la patrouille, repoussez cinq gobelins ordinaires puis revenez me donner des nouvelles.",
        "brume_slimes_delta": "Trois slimes bleus obstruent notre chenal dans le Delta des Roseaux. Dégagez ce passage, puis venez me faire votre rapport au port de Brume.",
        "prix_outil": "Tu veux savoir qui a fabriqué cet outil ? Écoute ce que j’ai à te dire, puis dis-moi ce que tu en penses.",
        "brume_scarabees_plage": "Trois scarabées des prés encombrent les passages des porteurs sur la Plage des Coquillages. Repoussez-les, puis revenez me faire votre rapport.",
        "brume_slimes_lagune": "Je vous demande de repousser deux slimes bleus à la Lagune des Roseaux, dans les Rivages du Sud. C’est là que j’ai besoin de vous, et non dans le delta. Revenez me faire votre rapport.",
    }
    locations = {
        site["id"]: (key, site)
        for key, definition in project.maps.items()
        for site in definition.get("sites", [])
    }
    for quest in project.content["quests"]:
        if quest["id"] in replies:
            quest.setdefault("dialogue", {})["accept"] = replies[quest["id"]]
            quest["description"] = replies[quest["id"]]
        if quest["id"] in (
            "brume_slimes_delta",
            "brume_scarabees_plage",
            "brume_slimes_lagune",
        ):
            quest["dialogue"]["active"] = (
                "Dégagez le passage dont nous avons parlé, puis revenez me donner des nouvelles."
            )
        if not quest.get("journal_note"):
            quest["journal_note"] = journal_note(project, quest, locations)
    for definition in project.maps.values():
        for site in definition.get("sites", []):
            if site.get("inn"):
                site["dialogue"] = (
                    "Bienvenue. Une chambre coûte 15 bronze pour sept jours. Vous pourrez vous reposer ici et retrouver votre chambre à votre retour."
                )
            if site["id"] == "marchand_brume":
                site["dialogue"] = (
                    "Je rachète vos ressources et fournis les matériaux de forge. Dites-moi ce qu’il vous faut ; je vous montrerai mes marchandises."
                )
            if site["id"] == "forge":
                site["dialogue"] = (
                    "Je peux examiner votre équipement. Notre charbon sert d’abord aux patrouilles : demandez à Mira l’autorisation d’en réserver pour vos commandes."
                )
    project.validate()


def journal_note(project, quest, locations):
    from jeuxRPG.multiplayer.mob_rules import resolve

    giver = locations.get(quest["npc"], (None, {"name": "mon interlocuteur"}))[1][
        "name"
    ].split(" · ", 1)[0]
    where = project.maps.get(quest.get("map"), {}).get("name")
    region = f" dans {where}" if where else " dans les environs convenus"
    if quest["kind"] == "kill":
        species = resolve(project.mobs, quest["target"])["name"]
        note = f"Je me suis engagé à repousser {quest['count']} adversaires de l’espèce « {species} »{region}."
    elif quest["kind"] in ("craft", "upgrade"):
        recipe = project.content["gameplay"]["recipes"][quest["target"]]["name"]
        note = f"Je veux {'fabriquer' if quest['kind'] == 'craft' else 'perfectionner'} {recipe} pour tenir ma promesse."
    else:
        facts = project.content["narrative"]["facts"]
        objectives = [
            facts[key]["name"] for key in quest.get("objectives", []) if key in facts
        ]
        note = (
            "Je veux éclaircir cette affaire : " + "; ".join(objectives) + "."
            if objectives
            else "Je veux tenir l’engagement que j’ai pris."
        )
    if quest["id"] == "mira_hunt_1":
        note += " Mira pourra alors autoriser mes commandes à la forge de Rosée."
    return note + f" Je ferai ensuite le point avec {giver}."


if __name__ == "__main__":
    from jeuxRPG.multiplayer.controller_project import Project

    project = Project("projects/authored")
    normalise(project)
    project.save()
    print(
        "Dialogues RP et notes personnelles enregistrés ; identifiants et objectifs préservés."
    )
