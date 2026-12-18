"""Seed editable descriptions and acknowledged-service renown."""

import math

DESCRIPTIONS = {
    "Knight": "Le chevalier protège ses compagnons à l’épée et au bouclier. Son aura soutient sa résistance et ses techniques de combat ; avec l’expérience, ses souvenirs peuvent aussi le rapprocher de la foi.",
    "Mage": "Le mage canalise le mana pour façonner des sorts. Il doit choisir sa position et préparer ses incantations avec soin ; la maîtrise de la magie demande du savoir et de la pratique.",
    "Archer": "L’archer observe le terrain et frappe à distance avec son arc. Il mise sur la précision, le placement et l’anticipation des mouvements de sa proie.",
    "Priest": "Le prêtre puise dans sa foi pour soigner et soutenir ses compagnons. Sa pratique et son engagement spirituel nourrissent les pouvoirs de son Église.",
    "Necromancien": "Le nécromancien anime des serviteurs et les dirige au combat. Il partage son attention entre ses incantations, ses ressources et la protection de ses invocations.",
}


def author(project):
    for model in project.content["templates"]["classes"]:
        if model["playable"]:
            model.setdefault(
                "description",
                DESCRIPTIONS.get(
                    model["id"],
                    f"{model['name']} développe ses techniques par l’entraînement et l’expérience des terres qu’il parcourt.",
                ),
            )
    for quest in project.content["quests"]:
        quest.setdefault(
            "reward_renown", max(1, math.ceil(math.sqrt(quest["reward_xp"] / 20)))
        )
    project.validate()


if __name__ == "__main__":
    from jeuxRPG.multiplayer.controller_project import Project

    project = Project("projects/authored")
    author(project)
    project.save()
    print("Descriptions des classes et renommée des services enregistrées.")
