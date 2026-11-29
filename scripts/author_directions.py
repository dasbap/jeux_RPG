"""Write NPC travel advice from actual directed map exits, keeping dialogue IDs."""

from collections import deque
from pathlib import Path

from jeuxRPG.multiplayer.controller_project import Project

# NPC, topic, label, destination, extra local advice.
ADVICE = [
    (
        "clearing:0",
        "routes",
        "Comment rejoindre Rosée ?",
        "rosee",
        "Suis le chemin jusqu’aux maisons. La route de Brume commence ensuite au sud de Rosée, dans le quartier des maisons.",
    ),
    (
        "mira",
        "routes",
        "Comment rejoindre le port de Brume ?",
        "brume",
        "Au Ravin des Cascades, reste sur la corniche pour continuer vers Brume. L’escalier descend au fond du ravin, où s’ouvre une grotte. Tu peux aussi garder le chemin du port.",
    ),
    (
        "mira",
        "camp",
        "Où est le campement gobelin ?",
        "hunt",
        "Le camp est après l’Entrée de la lisière. Il ne se trouve pas sur la route côtière de Brume.",
    ),
    (
        "forge",
        "carriere",
        "Où trouver Néran et la carrière ?",
        "rosee_carriere",
        "Néran se tient près de l’abri du chantier. Le trajet reste accessible sans accepter son enquête.",
    ),
    (
        "seve",
        "verger",
        "Où sont le verger et les prairies ?",
        "rosee_verger",
        "Traverse les Prairies des Lucioles avant d’entrer dans le verger. Les panneaux des sorties reprennent ces noms.",
    ),
    (
        "neran",
        "rosee",
        "Comment revenir à Rosée ?",
        "rosee",
        "Mira est sur la place, à l’intérieur des remparts. Garrik travaille à la forge, au nord-est de cette place.",
    ),
    (
        "rusk",
        "rosee",
        "Comment rejoindre Mira ?",
        "rosee",
        "Parle à Mira sur la place. Tu n’as pas besoin de traverser la Grotte des Oubliés pour atteindre le village.",
    ),
    (
        "oriel",
        "lac",
        "Comment rejoindre le lac et le delta ?",
        "brume_lac",
        "Depuis les rives du lac, le sentier de l’est mène au Delta des Roseaux. Suis les panneaux portant ces noms.",
    ),
    (
        "oriel",
        "plage",
        "Où est la plage ?",
        "brume_plage",
        "La plage donne ensuite accès à l’Océan de Brume. Suis les pontons et les embarcadères indiqués sur la carte.",
    ),
    (
        "oriel",
        "phare",
        "Comment rejoindre l’île du Phare ?",
        "brume_ile_phare",
        "Sur l’archipel, reste sur les passages praticables entre les îles. Le carnet et la balise sont sur l’Île du Phare.",
    ),
    (
        "oriel",
        "auberge",
        "Où se reposer au port ?",
        "brume",
        "L’Auberge de l’Ancre Dorée se trouve au sud du Relais de Brume. Sa lune sur la carte distingue l’auberge du cheval des diligences. Une chambre coûte 15 bronze pour sept jours du monde.",
    ),
    (
        "elyne",
        "chemin_sanctuaire",
        "Quel chemin mène au Sanctuaire ?",
        "brume_sanctuaire",
        "Le Ravin des Cendres est après les ruines. Ne le confonds pas avec le Ravin des Cascades sur la route de Rosée.",
    ),
    (
        "elyne",
        "descente_ravin",
        "Comment explorer le Ravin des Cascades ?",
        "ravin_brume_descente",
        "Sur la corniche, prends l’escalier vers le fond. En bas, le passage est mène à la Grotte de la Cascade, puis à la Galerie des Sources. Reviens par l’escalier pour reprendre la route des villes.",
    ),
]


def route(maps, source, target):
    queue, seen = deque([[source]]), set()
    while queue:
        path = queue.popleft()
        current = path[-1]
        if current == target:
            return path
        if current in seen:
            continue
        seen.add(current)
        for gate in maps[current].get("exits", []):
            destination = gate["destination"]
            if (
                destination in maps
                and destination not in seen
                and not gate.get("world_exit")
            ):
                queue.append([*path, destination])
    raise ValueError(f"Aucun chemin physique de {source} à {target}.")


def travel_text(maps, source, target):
    path = route(maps, source, target)
    if len(path) == 1:
        return "Tu es déjà à " + maps[source]["name"] + "."
    definition = maps[source]
    gate = next(g for g in definition["exits"] if g["destination"] == path[1])
    x, y = gate["position"]
    direction = min(
        [
            (x, "ouest"),
            (definition["width"] - 1 - x, "est"),
            (y, "nord"),
            (definition["height"] - 1 - y, "sud"),
        ]
    )[1]
    text = f"Depuis {definition['name']}, prends la sortie {direction} « {gate.get('name', maps[path[1]]['name'])} »."
    if len(path) > 2:
        text += (
            " Suis ensuite les panneaux : "
            + " → ".join(maps[key]["name"] for key in path[2:])
            + "."
        )
    return text


def updates(project):
    locations = {
        site["id"]: key
        for key, data in project.maps.items()
        for site in data.get("sites", [])
    }
    return [
        (
            npc,
            identifier,
            label,
            travel_text(project.maps, locations[npc], target) + " " + extra,
        )
        for npc, identifier, label, target, extra in ADVICE
    ]


def author(project, *, save=True):
    npcs = project.content["narrative"]["npcs"]
    locations = {
        site["id"]: key
        for key, definition in project.maps.items()
        for site in definition.get("sites", [])
    }
    targets = {(npc, identifier): target for npc, identifier, _, target, _ in ADVICE}
    for npc, identifier, label, text in updates(project):
        topic = next((t for t in npcs[npc]["topics"] if t["id"] == identifier), None)
        if topic is None:
            topic = {"id": identifier}
            npcs[npc]["topics"].append(topic)
        topic.update(
            label=label,
            text=text,
            reveals_maps=route(project.maps, locations[npc], targets[npc, identifier]),
        )
    mira = next(t for t in npcs["mira"]["topics"] if t["id"] == "forge")
    mira["text"] = (
        "Garrik travaille au nord-est de cette place. Son charbon sert d’abord aux réparations des patrouilles. Aide-nous à protéger les porteurs dans la lisière, puis viens me faire ton rapport : je pourrai autoriser Garrik à réserver du charbon pour tes commandes."
    )
    topics = npcs["mira"]["topics"]
    topics[:] = [topic for topic in topics if topic["id"] != "auberge"]
    topics.append(
        {
            "id": "auberge",
            "label": "Où trouver une chambre ?",
            "text": "L’Auberge des Premières Lueurs se trouve au sud de la place, près de la route du quartier des maisons. Repère sa lune sur la carte. Une chambre coûte 15 bronze pour sept jours ; l’aubergiste pourra te garder un point de chute pour tes retours.",
        }
    )
    project.validate()
    if save:
        project.save()


if __name__ == "__main__":
    author(Project(Path(__file__).resolve().parents[1] / "projects/authored"))
    print("Directions des villageois : mises à jour depuis les passages physiques.")
