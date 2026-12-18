import json
from copy import copy, deepcopy
from pathlib import Path

import pytest

from jeuxRPG.multiplayer import (
    content,
    fields,
    forge,
    map_building,
    narrative,
    tactics,
    tutorial,
    world,
)
from jeuxRPG.multiplayer.controller_project import Project
from jeuxRPG.multiplayer.service import GameError
from jeuxRPG.multiplayer.world_topology import compile_world


@pytest.fixture(scope="module")
def story_base():
    return Project(Path(__file__).resolve().parents[2] / "projects/authored")


@pytest.fixture(scope="module")
def story_world(story_base):
    return compile_world(story_base.maps)


@pytest.fixture
def story(monkeypatch, story_base, story_world):
    project = copy(story_base)
    project.restore(story_base.snapshot)
    monkeypatch.setattr(content, "DATA", deepcopy(project.content))
    monkeypatch.setattr(fields, "MAPS", deepcopy(project.maps))
    monkeypatch.setattr(map_building, "MOBS", project.mobs)
    monkeypatch.setattr(forge, "GAMEPLAY", content.DATA["gameplay"])
    monkeypatch.setattr(forge, "RECIPES", content.DATA["gameplay"]["recipes"])
    monkeypatch.setattr(forge, "RULES", content.DATA["gameplay"]["rules"]["forge"])
    monkeypatch.setattr(world, "WORLD_MAP_DATA", fields.MAPS)
    for definition in fields.MAPS.values():
        monkeypatch.setitem(tactics.PRESETS, definition["id"], definition)
    for name, value in zip(
        (
            "PLACES",
            "VILLAGE_STREETS",
            "ROUTES",
            "LEVELS",
            "POINT_MAPS",
            "ZONE_ENTRIES",
            "EDGES",
        ),
        story_world,
        strict=True,
    ):
        monkeypatch.setattr(world, name, value)
    return project


def party(players=("p",)):
    result = tutorial.new_party(
        [{"id": key, "name": key, "class_name": "Knight"} for key in players]
    )
    fields.start(result, 0)
    return result


def visit(party, npc, player="p"):
    map_id, site = next(
        (key, site)
        for key, definition in fields.MAPS.items()
        for site in definition["sites"]
        if site["id"] == npc
    )
    fields.enter(party, map_id, site["position"], 0)
    # Keep other players from occupying the interaction cell in group tests.
    party["battle"]["players"][player]["position"] = site["position"][:]
    tutorial.execute(party, player, "talk", {"npc": npc}, 0, GameError, lambda: 1)


def choose(party, npc, key, player="p"):
    return tutorial.execute(
        party, player, "story", {"npc": npc, "choice": key}, 0, GameError, lambda: 1
    )


def accept(p, npc, quest, player="p"):
    visit(p, npc, player)
    choose(p, npc, "accept:" + quest, player)


def claim(p, npc, quest, player="p"):
    visit(p, npc, player)
    choose(p, npc, "claim:" + quest, player)


def read(p, npc, topic="lire", player="p"):
    visit(p, npc, player)
    choose(p, npc, "topic:" + topic, player)


def test_long_topic_waits_for_availability_before_revealing_text_or_facts(story):
    long_text = "Les guetteurs ont suivi les traces jusqu’au pont. " * 15
    content.DATA["narrative"]["npcs"]["mira"]["topics"].append(
        {
            "id": "long_briefing",
            "label": "Écouter le rapport",
            "text": long_text,
            "facts": ["mira_rusk"],
        }
    )
    p = party(("p", "q"))
    visit(p, "mira")
    choose(p, "mira", "topic:long_briefing")
    conversation = narrative.view(p, "p")["conversation"]
    assert conversation["text"] != long_text
    assert long_text not in json.dumps(conversation, ensure_ascii=False)
    assert {choice["id"] for choice in conversation["choices"]} == {"listen", "later"}
    assert "mira_rusk" not in narrative.state(p, "p")["facts"]
    choose(p, "mira", "answer:listen")
    assert narrative.view(p, "p")["conversation"]["text"] == long_text
    assert "mira_rusk" in narrative.state(p, "p")["facts"]
    assert "mira_rusk" not in narrative.state(p, "q")["facts"]


def test_npc_reactions_only_use_facts_heard_by_the_same_player(story):
    npc = content.DATA["narrative"]["npcs"]["mira"]
    npc["topics"].append(
        {
            "id": "private_report",
            "label": "Le rapport confidentiel",
            "text": "Le passage nord est surveillé.",
            "facts": ["north_passage_watched"],
        }
    )
    npc["greetings"].append(
        {
            "requires_facts": ["north_passage_watched"],
            "text": "Je vois que vous avez entendu mon rapport.",
        }
    )
    p = party(("p", "q"))
    baseline = narrative.greeting(p, "p", "mira")
    assert narrative.greeting(p, "q", "mira") == baseline

    read(p, "mira", "private_report")

    assert "north_passage_watched" in narrative.state(p, "p")["facts"]
    assert "north_passage_watched" not in narrative.state(p, "q")["facts"]
    assert (
        narrative.greeting(p, "p", "mira")
        == "Je vois que vous avez entendu mon rapport."
    )
    assert narrative.greeting(p, "q", "mira") == baseline


def test_declining_a_long_topic_does_not_advance_the_story(story):
    content.DATA["narrative"]["npcs"]["mira"]["topics"].append(
        {
            "id": "long_briefing",
            "label": "Écouter le rapport",
            "text": "Les guetteurs ont suivi les traces. " * 20,
            "facts": ["mira_rusk"],
        }
    )
    p = party()
    visit(p, "mira")
    choose(p, "mira", "topic:long_briefing")
    choose(p, "mira", "answer:later")
    assert "mira_rusk" not in narrative.state(p, "p")["facts"]
    assert not narrative.view(p, "p")["conversation"].get("pending_topic")


def test_cartographic_directions_are_learned_only_after_the_reply_is_heard(story):
    from jeuxRPG.multiplayer import cartography

    content.DATA["gameplay"]["rules"]["cartography"] = {"enabled": True}
    content.DATA["narrative"]["npcs"]["mira"]["topics"].append(
        {
            "id": "chart_brume",
            "label": "Le chemin du port",
            "text": "Les panneaux vous conduiront au port après les bois et le ravin. "
            * 12,
            "reveals_maps": ["brume"],
        }
    )
    p = party(("p", "q"))
    visit(p, "mira")
    choose(p, "mira", "topic:chart_brume")
    assert "brume" not in cartography.known_maps(p, "p")
    choose(p, "mira", "answer:later")
    assert "brume" not in cartography.known_maps(p, "p")
    choose(p, "mira", "topic:chart_brume")
    choose(p, "mira", "answer:listen")
    assert "brume" in cartography.known_maps(p, "p")
    assert "brume" not in cartography.explored_maps(p, "p")
    assert "brume" not in cartography.known_maps(p, "q")


def test_talking_never_accepts_quests_and_choices_are_personal(story):
    p = party(("p", "q"))
    visit(p, "mira")
    assert narrative.journal(p, "p") == []
    choose(p, "mira", "accept:mira_hunt_1")
    assert len(narrative.journal(p, "p")) == 1
    assert narrative.journal(p, "q") == []
    with pytest.raises(GameError, match="Ouvrez"):
        choose(p, "mira", "accept:mira_hunt_1", "q")
    fields.enter(p, "hunt", [2, 20], 0)
    for _ in range(4):
        content.quest_event(p, "kill", "goblin", "zone_lisiere")
    assert narrative.journal(p, "p")[0]["status"] == "ready"
    assert narrative.journal(p, "q") == []
    before_q = deepcopy(p["characters"]["q"])
    claim(p, "mira", "mira_hunt_1")
    assert forge.rosee_unlocked(p, "p") and not forge.rosee_unlocked(p, "q")
    assert p["characters"]["q"] == before_q
    before_p = deepcopy(p["characters"]["p"])
    with pytest.raises(GameError):
        choose(p, "mira", "claim:mira_hunt_1")
    assert p["characters"]["p"] == before_p


def test_completed_quests_disappear_from_npc_offers_but_remain_in_journal(story):
    p = party()
    visit(p, "mira")
    personal = narrative.state(p, "p")
    personal["quests"]["mira_hunt_1"] = {"status": "completed", "progress": 4}
    personal["quests"]["patrouille_veteran"] = {
        "status": "completed",
        "progress": 5,
        "completions": 1,
    }
    saved = deepcopy(personal["quests"])
    offers = narrative.view(p, "p")["conversation"]["quests"]
    assert not any(quest["id"] == "mira_hunt_1" for quest in offers)
    assert all(quest["status"] != "completed" for quest in offers)
    repeat = next(quest for quest in offers if quest["id"] == "patrouille_veteran")
    assert repeat["status"] == "available" and repeat["progress"] == 0
    assert repeat["repeat_offer"]
    journal = {quest["id"]: quest for quest in narrative.journal(p, "p")}
    assert journal["mira_hunt_1"]["status"] == "completed"
    assert journal["patrouille_veteran"]["status"] == "completed"
    assert personal["quests"] == saved


def test_npc_hides_quest_until_all_requirements_are_met(story):
    p = party()
    visit(p, "mira")
    quest = next(
        quest for quest in content.DATA["quests"] if quest["id"] == "mira_hunt_1"
    )
    quest["requirements"] = {"level": 5, "quests": ["derniere_borne"]}

    def offers():
        return narrative.view(p, "p")["conversation"]["quests"]

    assert not any(offer["id"] == quest["id"] for offer in offers())
    p["characters"]["p"]["level"] = 5
    assert not any(offer["id"] == quest["id"] for offer in offers())
    narrative.state(p, "p")["quests"]["derniere_borne"] = {
        "status": "completed",
        "progress": 1,
    }
    assert (
        next(offer for offer in offers() if offer["id"] == quest["id"])["status"]
        == "available"
    )


def test_inspecting_before_acceptance_is_remembered_and_local(story):
    p = party()
    with pytest.raises(GameError, match="Approchez"):
        tutorial.execute(
            p, "p", "talk", {"npc": "borne_veille"}, 0, GameError, lambda: 1
        )
    read(p, "borne_veille")
    assert narrative.journal(p, "p") == []
    accept(p, "clearing:0", "derniere_borne")
    assert narrative.journal(p, "p")[0]["status"] == "ready"
    claim(p, "clearing:0", "derniere_borne")
    assert narrative.completed(p, "p", "derniere_borne")
    # No automatic travel or regional prerequisite was added.
    assert not p["transit"] and p["journey"] == []
    assert world.path("clearing", "rosee", set(world.PLACES))


def test_forge_recognizes_existing_equipment_only_for_its_owner(story):
    p = party(("p", "q"))
    narrative.state(p, "p")["quests"]["mira_hunt_1"] = {
        "status": "completed",
        "progress": 4,
    }
    p["inventory"]["p"] = dict.fromkeys(content.DATA["gameplay"]["materials"], 1000)
    visit(p, "forge")
    assert (
        "Mira m’a parlé" in tutorial.view(p, "p", 0)["narrative"]["greetings"]["forge"]
    )
    tutorial.execute(
        p, "p", "craft", {"recipe": "bottes_lucioles"}, 0, GameError, lambda: 1
    )
    accept(p, "forge", "craft_bottes_lucioles")
    assert (
        next(
            q for q in narrative.journal(p, "p") if q["id"] == "craft_bottes_lucioles"
        )["status"]
        == "ready"
    )
    with pytest.raises(GameError, match="rendre"):
        choose(p, "forge", "accept:upgrade_bottes_lucioles")
    claim(p, "forge", "craft_bottes_lucioles")
    tutorial.execute(
        p,
        "p",
        "upgrade",
        {"recipe": "bottes_lucioles"},
        p["ready"]["p"],
        GameError,
        lambda: 1,
    )
    accept(p, "forge", "upgrade_bottes_lucioles")
    assert (
        next(
            q for q in narrative.journal(p, "p") if q["id"] == "upgrade_bottes_lucioles"
        )["status"]
        == "ready"
    )
    narrative.state(p, "q")["quests"]["mira_hunt_1"] = {
        "status": "completed",
        "progress": 4,
    }
    accept(p, "forge", "craft_bottes_lucioles", "q")
    assert narrative.journal(p, "q")[-1]["progress"] == 0


def test_old_quests_aliases_and_retired_deserter_migrate_once(story):
    p = party()
    p["custom_quests"] = {
        "mira_hunt": {"status": "completed", "progress": 10},
        "craft_bottes_lucioles": {"status": "completed", "progress": 1},
    }
    p["quest"] = "completed"
    before = deepcopy(p["characters"])
    assert forge.rosee_unlocked(p, "p")
    assert narrative.completed(p, "p", "craft_bottes_lucioles")
    assert narrative.state(p, "p")["quests"]["mira_hunt_1"]["status"] == "completed"
    p["mobs"].append(
        {**deepcopy(p["mobs"][0]), "name": "gobelin deserteur", "combat_id": "old-rusk"}
    )
    p["fields"]["clearing"] = {
        "mobs": deepcopy(p["mobs"]),
        "battle": deepcopy(p["battle"]),
    }
    fields.migrate_terrain(p)
    assert not any(m["name"] == "gobelin deserteur" for m in p["mobs"])
    assert not any(
        m["name"] == "gobelin deserteur" for m in p["fields"]["clearing"]["mobs"]
    )
    narrative.state(p, "p")
    assert p["characters"] == before
    view = tutorial.view(p, "p", 0)
    assert "narrative_state" not in view


def test_replaced_equipment_remains_recognized_before_accepting_its_quests(story):
    p = party()
    narrative.state(p, "p")["quests"]["mira_hunt_1"] = {
        "status": "completed",
        "progress": 4,
    }
    p["inventory"]["p"] = {}
    for costs in (
        forge.RECIPES["bottes_lucioles"]["cost"],
        forge.upgrade_cost("bottes_lucioles", 1),
        forge.RECIPES["bottes"]["cost"],
    ):
        for item, quantity in costs.items():
            p["inventory"]["p"][item] = p["inventory"]["p"].get(item, 0) + quantity
    visit(p, "forge")
    for action, recipe in [
        ("craft", "bottes_lucioles"),
        ("upgrade", "bottes_lucioles"),
        ("craft", "bottes"),
    ]:
        tutorial.execute(
            p, "p", action, {"recipe": recipe}, p["ready"]["p"], GameError, lambda: 1
        )
    assert p["equipment"]["p"]["feet"]["recipe"] == "bottes"
    accept(p, "forge", "craft_bottes_lucioles")
    claim(p, "forge", "craft_bottes_lucioles")
    accept(p, "forge", "upgrade_bottes_lucioles")
    assert (
        next(
            q for q in narrative.journal(p, "p") if q["id"] == "upgrade_bottes_lucioles"
        )["status"]
        == "ready"
    )


@pytest.mark.parametrize("ending", ["restaurer", "partager"])
def test_complete_brume_arc_in_any_region_order_and_restore_ending(story, ending):
    p = party(("p", "q"))
    # Legacy historical victory, before accepting the boss quest.
    p["achievements"]["counters"].setdefault("kills", {}).setdefault(
        "seigneur_gobelin", {}
    ).setdefault("zone_brume", {})["brume_sanctuaire"] = 1
    accept(p, "oriel", "noms_mousse")
    for site in ("stele_isel", "stele_aline", "stele_tovan"):
        read(p, site)
    claim(p, "oriel", "noms_mousse")
    accept(p, "elyne", "garde_sans_releve")
    read(p, "poste_veille")
    claim(p, "elyne", "garde_sans_releve")
    accept(p, "elyne", "voix_commande")
    assert (
        next(q for q in narrative.journal(p, "p") if q["id"] == "voix_commande")[
            "status"
        ]
        == "ready"
    )
    claim(p, "elyne", "voix_commande")
    accept(p, "oriel", "accord_vivants")
    read(p, "elyne", "accord")
    read(p, "forge", "accord")
    read(p, "mira", "accord")
    read(p, "oriel", "accord")
    choose(p, "oriel", "answer:" + ending)
    claim(p, "oriel", "accord_vivants")
    saved = json.loads(json.dumps(p))
    assert narrative.view(saved, "p")["ending"]["id"] == ending
    assert narrative.view(saved, "q")["ending"] is None
    assert (
        "Témoin de la Veille"
        in tutorial.view(saved, "p", 0)["achievements"]["unlocked_titles"]
    )
    before = deepcopy(saved["characters"])
    read(saved, "oriel", "accord")
    with pytest.raises(GameError, match="déjà"):
        choose(
            saved,
            "oriel",
            "answer:" + ("partager" if ending == "restaurer" else "restaurer"),
        )
    assert saved["characters"] == before


def test_repeatable_patrol_requires_new_acceptance_and_new_kills(story):
    p = party()
    accept(p, "mira", "patrouille_veteran")
    fields.enter(p, "hunt", [2, 20], 0)
    for _ in range(5):
        content.quest_event(p, "kill", "goblin", "zone_lisiere")
    claim(p, "mira", "patrouille_veteran")
    choose(p, "mira", "accept:patrouille_veteran")
    assert narrative.state(p, "p")["quests"]["patrouille_veteran"]["progress"] == 0
    with pytest.raises(GameError):
        choose(p, "mira", "claim:patrouille_veteran")


def test_rusk_and_carrier_branches_have_real_local_objectives(story):
    p = party()
    accept(p, "rusk", "rusk_rencontre")
    read(p, "rusk", "partir")
    read(p, "mira", "rusk")
    claim(p, "rusk", "rusk_rencontre")
    accept(p, "rusk", "rusk_temoin")
    read(p, "ancien_chargement")
    read(p, "oriel", "rusk")
    claim(p, "rusk", "rusk_temoin")
    accept(p, "neran", "trois_silences")
    read(p, "inscription_veille")
    read(p, "forge", "inscription")
    claim(p, "neran", "trois_silences")
    accept(p, "forge", "prix_outil")
    read(p, "forge", "aveu")
    choose(p, "forge", "answer:reparer")
    claim(p, "forge", "prix_outil")
    assert not forge.rosee_unlocked(p, "p"), (
        "L’histoire de Garrik se découvre même sans déblocage de la forge"
    )
    assert all(
        narrative.completed(p, "p", q)
        for q in ("rusk_rencontre", "rusk_temoin", "trois_silences", "prix_outil")
    )


def test_veilleur_memorial_does_not_require_another_hunt(story):
    p = party()
    personal = narrative.state(p, "p")
    personal["quests"].update(
        {
            key: {"status": "completed", "progress": 3}
            for key in ("noms_mousse", "garde_sans_releve", "hunt_veilleur_des_brumes")
        }
    )
    accept(p, "elyne", "ceux_qu_on_garde")
    read(p, "oriel", "noms")
    claim(p, "elyne", "ceux_qu_on_garde")
    assert "Porte-mémoire" in narrative.view(p, "p")["titles"]


def test_catalogue_rejects_missing_facts_and_unplaced_npcs(story):
    bad = deepcopy(story.content)
    bad["narrative"]["npcs"]["oriel"]["topics"][0]["facts"] = ["missing"]
    with pytest.raises(ValueError):
        content.validate_content(bad)
    bad = deepcopy(story.content)
    bad["narrative"]["facts"]["borne_lue"]["npc"] = "not_placed"
    with pytest.raises(ValueError):
        content.validate_references(bad, story.mobs, story.maps)
    bad = deepcopy(story.content)
    next(
        topic
        for topic in bad["narrative"]["npcs"]["borne_veille"]["topics"]
        if topic["id"] == "lire"
    )["requires"] = ["derniere_borne"]
    with pytest.raises(ValueError, match="boucle"):
        content.validate_content(bad)


def test_enemy_speech_is_authored_and_does_not_interrupt_combat(story):
    p = party()
    fields.enter(p, "brume_sanctuaire", [2, 12], 0)
    boss = next(m for m in p["mobs"] if m["mob_id"] == "seigneur_gobelin")
    assert narrative.combat_messages(p) == []
    boss["alerted"] = True
    messages = narrative.combat_messages(p)
    assert len(messages) == 1 and "La mienne" in messages[0]
    assert narrative.combat_messages(p) == []
    assert p["battle"] is not None and not narrative.view(p, "p")["conversation"]


@pytest.mark.usefixtures("gui_display")
def test_builder_widgets_edit_narrative_and_multiline_fields(story, monkeypatch):
    import tkinter as tk
    from tkinter import ttk

    from jeuxRPG.multiplayer.controller import Controller

    root = tk.Tk()
    root.withdraw()
    try:
        controller = Controller(root, story)
        table = controller.tables["narrative"]
        assert table.exists("topic|oriel|veille")
        table.selection_set("topic|oriel|veille")
        original_form = controller.form
        monkeypatch.setattr(
            controller,
            "form",
            lambda title, values, choices=None: {
                **values,
                "text": "Dialogue édité par le Builder.",
            },
        )
        controller.edit("narrative")
        assert (
            story.content["narrative"]["npcs"]["oriel"]["topics"][0]["text"]
            == "Dialogue édité par le Builder."
        )
        monkeypatch.setattr(controller, "form", original_form)

        def widgets(widget):
            return [
                child
                for direct in widget.winfo_children()
                for child in [direct, *widgets(direct)]
            ]

        def apply_form():
            dialog = next(
                child
                for child in root.winfo_children()
                if isinstance(child, tk.Toplevel)
            )
            dialog.withdraw()
            texts = [
                widget for widget in widgets(dialog) if isinstance(widget, tk.Text)
            ]
            for widget, value in zip(
                texts, ["Réplique modifiée.", '["borne_lue"]'], strict=True
            ):
                widget.delete("1.0", "end")
                widget.insert("1.0", value)
            next(
                widget
                for widget in widgets(dialog)
                if isinstance(widget, ttk.Button) and widget.cget("text") == "Appliquer"
            ).invoke()

        root.after(30, apply_form)
        root.after(
            5000,
            lambda: [
                child.destroy()
                for child in root.winfo_children()
                if isinstance(child, tk.Toplevel)
            ],
        )
        result = controller.form(
            "Texte et indices", {"text": "Texte initial.", "facts": ["borne_lue"]}
        )
        assert result == {"text": "Réplique modifiée.", "facts": ["borne_lue"]}
    finally:
        root.destroy()


def test_builder_can_edit_dialogue_and_preserve_quest_references(story, tmp_path):
    from jeuxRPG.multiplayer.controller_narrative import locate, rows

    assert any(row[0] == "topic|oriel|accord" for row in rows(story))
    container, key = locate(story.content["narrative"], "topic|oriel|veille")
    container[key]["text"] = "Texte de vérification du Builder."
    story.rename("quests", "voix_commande", "cloche_retrouvee")
    assert (
        "cloche_retrouvee"
        in next(
            t
            for t in story.content["narrative"]["npcs"]["oriel"]["topics"]
            if t["id"] == "accord"
        )["requires"]
    )
    exported = Project(tmp_path / "story")
    exported.restore(story.state())
    exported.save()
    reopened = Project(exported.directory)
    assert (
        locate(reopened.content["narrative"], "topic|oriel|veille")[0][0]["text"]
        == "Texte de vérification du Builder."
    )


@pytest.mark.parametrize("funded", [True, False])
def test_configured_npc_funds_quest_reward(story, monkeypatch, funded):
    from jeuxRPG.multiplayer import npc_wealth

    p = party()
    quest = next(
        entry for entry in content.DATA["quests"] if entry["id"] == "mira_hunt_1"
    )
    quest["reward_bronze"] = 10
    monkeypatch.setattr(
        npc_wealth,
        "configuration",
        lambda npc: {"gold": 10 if funded else 0, "stock": {"peau": 5}},
    )
    p["_merchant_ledger"] = {}
    accept(p, "mira", "mira_hunt_1")
    fields.enter(p, "hunt", [2, 20], 0)
    for _ in range(4):
        content.quest_event(p, "kill", "goblin", "zone_lisiere")
    visit(p, "mira")
    balance = p["gold"]["p"]
    if not funded:
        with pytest.raises(GameError) as failure:
            choose(p, "mira", "claim:mira_hunt_1")
        assert failure.value.code == "npc_funds"
        assert p["gold"]["p"] == balance
        assert p["_merchant_ledger"] == {}
        assert not narrative.completed(p, "p", "mira_hunt_1")
        return
    choose(p, "mira", "claim:mira_hunt_1")
    assert p["gold"]["p"] == balance + 10
    assert p["_merchant_ledger"]["mira"] == {"gold": 0, "stock": {"peau": 5}}
    assert narrative.completed(p, "p", "mira_hunt_1")


@pytest.mark.parametrize("authorized,budget", [(True, 10), (False, 10), (True, 9)])
def test_npc_sponsorship_requires_exact_agreement(
    story, monkeypatch, authorized, budget
):
    from jeuxRPG.multiplayer import npc_wealth

    p = party()
    p["_merchant_ledger"] = {}
    accounts = {
        "mira": {"gold": 0, "stock": {"peau": 5}},
        "sponsor": {"gold": budget, "stock": {}},
    }
    monkeypatch.setattr(npc_wealth, "configuration", accounts.get)
    monkeypatch.setattr(
        npc_wealth,
        "sponsors",
        lambda npc, quest, amount: ["sponsor"] if authorized else [],
    )
    if not authorized or budget < 10:
        with pytest.raises(GameError) as failure:
            npc_wealth.fund_reward(
                p, "mira", 10, GameError, player="p", quest="mira_hunt_1"
            )
        assert failure.value.code == "npc_funds"
        assert p["_merchant_ledger"] == {}
        return
    npc_wealth.fund_reward(p, "mira", 10, GameError, player="p", quest="mira_hunt_1")
    assert p["_merchant_ledger"]["sponsor"]["gold"] == 0
    assert "mira" not in p["_merchant_ledger"]
    before = deepcopy(p)
    with pytest.raises(GameError):
        npc_wealth.fund_reward(
            p, "mira", 10, GameError, player="p", quest="mira_hunt_1"
        )
    assert p == before


def test_npc_greeting_recognizes_only_the_returning_character(story):
    p = party(("p", "q"))
    visit(p, "mira")
    first = narrative.view(p, "p")["conversation"]
    assert not first["recognition"]["recognized"]
    visit(p, "mira")
    second = narrative.view(p, "p")["conversation"]
    assert second["recognition"]["recognized"]
    assert second["text"].startswith("Nous nous sommes déjà rencontrés.")
    visit(p, "mira", "q")
    assert not narrative.view(p, "q")["conversation"]["recognition"]["recognized"]


def test_trust_milestone_submitted_by_another_player_stays_personal(story):
    from jeuxRPG.multiplayer import social_memory

    p = party(("p", "q"))
    accept(p, "mira", "mira_hunt_1", "q")
    fields.enter(p, "hunt", [2, 20], 0)
    for _ in range(4):
        content.quest_event(p, "kill", "goblin", "zone_lisiere", player="q")

    assert narrative.journal(p, "q")[0]["status"] == "ready"
    claim(p, "mira", "mira_hunt_1", "q")

    assert social_memory.recognition(p, "q", "mira")["trusted"]
    assert not social_memory.recognition(p, "p", "mira")["trusted"]
    assert narrative.journal(p, "p") == []

    visit(p, "mira", "p")
    other_player_greeting = narrative.state(p, "p")["conversation"]["text"]
    assert "compter sur vous" not in other_player_greeting
    assert "souviens de votre aide" not in other_player_greeting

    visit(p, "mira", "q")
    submitting_player_greeting = narrative.state(p, "q")["conversation"]["text"]
    assert "compter sur vous" in submitting_player_greeting


@pytest.mark.parametrize(
    "quest_id",
    [
        "mira_hunt_1",
        "trois_silences",
        "prix_outil",
        "rusk_temoin",
        "ceux_qu_on_garde",
        "accord_vivants",
    ],
)
def test_each_authored_trust_milestone_requires_its_own_completed_quest(
    story, quest_id
):
    from jeuxRPG.multiplayer import social_memory

    p = party()
    quest = next(item for item in content.DATA["quests"] if item["id"] == quest_id)
    personal = narrative.state(p, "p")
    for prerequisite in quest.get("requirements", {}).get("quests", []):
        personal["quests"][prerequisite] = {"status": "completed", "progress": 1}
    character = tutorial.pack(tutorial.blueprint("Knight", 20))
    character["id"] = "p"
    character["name"] = "p"
    p["characters"]["p"] = character
    p["_merchant_ledger"] = {quest["npc"]: {"gold": 100000, "stock": {}}}

    accept(p, quest["npc"], quest_id)

    if quest["kind"] == "kill":
        fields.enter(p, "hunt", [2, 20], 0)
        for _ in range(quest["count"]):
            content.quest_event(
                p,
                "kill",
                quest["target"],
                quest["zone"],
                player="p",
            )
    else:
        topics = content.DATA["narrative"]["npcs"][quest["npc"]]["topics"]
        for index, objective in enumerate(quest["objectives"]):
            topic_id = f"test_trust_{quest_id}_{index}"
            topics.append(
                {
                    "id": topic_id,
                    "label": "Écouter le témoignage",
                    "text": "Le témoignage est maintenant connu.",
                    "facts": [objective],
                }
            )
            read(p, quest["npc"], topic_id)

    assert (
        narrative.progress(p, "p", quest, personal["quests"][quest_id])
        == quest["count"]
    )
    assert not social_memory.recognition(p, "p", quest["npc"])["trusted"]

    claim(p, quest["npc"], quest_id)

    assert personal["quests"][quest_id]["status"] == "completed"
    assert social_memory.recognition(p, "p", quest["npc"])["trusted"]

    restored = json.loads(json.dumps(p))
    restored_quest = next(
        entry for entry in narrative.journal(restored, "p") if entry["id"] == quest_id
    )
    assert restored_quest["status"] == "completed"
    assert social_memory.recognition(restored, "p", quest["npc"])["trusted"]


def test_personal_dialogue_knowledge_and_reactions_survive_restore_without_leaking(
    story,
):
    npc = content.DATA["narrative"]["npcs"]["mira"]
    npc["topics"].append(
        {
            "id": "private_report",
            "label": "Le rapport confidentiel",
            "text": "Le passage nord est surveillé.",
            "facts": ["north_passage_watched"],
        }
    )
    npc["greetings"].append(
        {
            "requires_facts": ["north_passage_watched"],
            "text": "Je vois que vous avez entendu mon rapport.",
        }
    )
    p = party(("p", "q"))
    baseline = narrative.greeting(p, "q", "mira")

    read(p, "mira", "private_report")
    restored = json.loads(json.dumps(p))

    assert narrative.greeting(restored, "p", "mira") == (
        "Je vois que vous avez entendu mon rapport."
    )
    assert narrative.greeting(restored, "q", "mira") == baseline
    assert "north_passage_watched" in narrative.state(restored, "p")["facts"]
    assert "north_passage_watched" not in narrative.state(restored, "q")["facts"]


def test_dialogue_projects_personal_faction_discovery_after_restore(story):
    from jeuxRPG.multiplayer import npc_notes

    p = party(("p", "q"))
    guild_records = next(
        site
        for site in fields.MAPS["rosee"]["sites"]
        if site["id"] == "guild_records_rosee"
    )
    npc_notes.remember(p, "p", guild_records, "rosee", "Rosée")
    visit(p, "mira")

    restored = json.loads(json.dumps(p))
    relations = narrative.view(restored, "p")["conversation"]["faction_relations"]

    assert relations == [
        {
            "faction": "Guilde des aventuriers de Rosée",
            "relation": "neutral",
        }
    ]
    assert narrative.view(restored, "q")["conversation"] is None


@pytest.mark.parametrize(
    ("quest_id", "npc", "prerequisites"),
    [
        ("mira_hunt_1", "mira", ()),
        ("trois_silences", "neran", ()),
        ("prix_outil", "forge", ("trois_silences",)),
        ("rusk_temoin", "rusk", ("rusk_rencontre",)),
        (
            "ceux_qu_on_garde",
            "elyne",
            ("garde_sans_releve", "hunt_veilleur_des_brumes"),
        ),
        ("accord_vivants", "oriel", ("voix_commande",)),
    ],
)
def test_each_authored_trust_milestone_completes_the_personal_journey(
    story, quest_id, npc, prerequisites
):
    from jeuxRPG.multiplayer import social_memory

    p = party(("p", "q"))
    for player in ("p", "q"):
        personal = narrative.state(p, player)
        for prerequisite in prerequisites:
            personal["quests"][prerequisite] = {
                "status": "completed",
                "progress": 1,
            }

    accept(p, npc, quest_id)

    if quest_id == "mira_hunt_1":
        fields.enter(p, "hunt", [2, 20], 0)
        for _ in range(4):
            narrative.event(p, "kill", "goblin", "zone_lisiere", player="p")
    elif quest_id == "trois_silences":
        read(p, "inscription_veille", "lire")
        read(p, "forge", "inscription")
    elif quest_id == "prix_outil":
        read(p, "forge", "aveu")
        choose(p, "forge", "answer:colere")
    elif quest_id == "rusk_temoin":
        read(p, "ancien_chargement", "lire")
        read(p, "oriel", "rusk")
    elif quest_id == "ceux_qu_on_garde":
        read(p, "oriel", "noms")
    else:
        read(p, "mira", "accord")
        read(p, "forge", "accord")
        read(p, "elyne", "accord")
        read(p, "oriel", "accord")
        choose(p, "oriel", "answer:restaurer")

    saved = narrative.state(p, "p")["quests"][quest_id]
    definition = next(
        quest for quest in content.DATA["quests"] if quest["id"] == quest_id
    )
    assert narrative.progress(p, "p", definition, saved) == definition["count"]

    claim(p, npc, quest_id)

    assert saved["status"] == "completed"
    assert social_memory.recognition(p, "p", npc)["trusted"]
    assert not social_memory.recognition(p, "q", npc)["trusted"]
    with pytest.raises(GameError, match="n’est pas prête"):
        claim(p, npc, quest_id, "q")

    visit(p, npc)
    assert (
        "Je sais que je peux compter sur vous."
        in narrative.view(p, "p")["conversation"]["text"]
    )


def test_faction_relations_remain_personal_in_dialogue_after_snapshot_restore(story):
    from jeuxRPG.multiplayer import npc_notes
    from jeuxRPG.multiplayer.simulation_snapshot import decode_snapshot, encode_snapshot

    p = party(("p", "q"))
    guild = next(
        site
        for definition in fields.MAPS.values()
        for site in definition["sites"]
        if site["id"] == "guild_records_rosee"
    )
    npc_notes.remember(p, "p", guild, "rosee", "Rosée")

    visit(p, "mira")
    expected = [{"faction": "Guilde des aventuriers de Rosée", "relation": "neutral"}]
    assert narrative.view(p, "p")["conversation"]["faction_relations"] == expected

    visit(p, "mira", "q")
    assert narrative.view(p, "q")["conversation"]["faction_relations"] == []

    restored = decode_snapshot(
        encode_snapshot("faction-dialogue", 3, 12.0, {"party": p}),
        expected_session_id="faction-dialogue",
    )["state"]["party"]
    visit(restored, "mira")
    assert (
        narrative.view(restored, "p")["conversation"]["faction_relations"] == expected
    )
    visit(restored, "mira", "q")
    assert narrative.view(restored, "q")["conversation"]["faction_relations"] == []
