from copy import deepcopy

import pytest
from test_tutorial import game as tutorial_game

from jeuxRPG.multiplayer import bestiary_notes, content

game = tutorial_game


@pytest.fixture
def notebook(monkeypatch):
    data = deepcopy(content.DATA)
    data["gameplay"]["rules"]["bestiary"] = {
        "first_kills": 1,
        "familiar_kills": 5,
        "expert_kills": 15,
        "guild_info_bronze": 40,
    }
    monkeypatch.setattr(content, "DATA", data)
    party = {
        "characters": {"p": {}, "q": {}},
        "narrative_state": {
            "p": {
                "history": {
                    "wolf": {"forest": {"path": 5}},
                    "golem": {"ravine": {"cave": 1}},
                }
            },
            "q": {"history": {}},
        },
    }
    row = {
        "id": "wolf",
        "name": "Loup",
        "rank": "D",
        "description": "Une créature des bois.",
        "hp": {"hunt": 20},
        "stats": {"force": 5},
        "weaknesses": ["MAGIC"],
        "resistances": [],
        "loot": [{"item": "peau"}],
        "rare_loot": [],
        "xp": {"hunt": 50},
        "abilities": [{"name": "Hurlement", "level": 1}],
        "attack_name": "Morsure",
        "attack_range": 1.5,
    }
    return party, row


def test_knowledge_counts_exact_species_and_keeps_players_separate(notebook):
    party, _ = notebook
    assert bestiary_notes.knowledge(party, "p", "wolf")["level"] == 2
    assert bestiary_notes.knowledge(party, "p", "golem")["level"] == 1
    assert bestiary_notes.knowledge(party, "q", "wolf")["level"] == 0


def test_first_sight_does_not_reveal_unobserved_capabilities_or_combat_stats(notebook):
    party, row = notebook
    view = bestiary_notes.filter_entry(party, "q", row)
    assert view["name"] == "Loup" and view["rank"] is None
    assert view["hp"]["hunt"] is None and view["stats"]["force"] is None
    assert view["abilities"] == [] and view["loot"] == []
    assert view["xp"]["hunt"] is None
    assert row["hp"]["hunt"] == 20, (
        "Filtering must not overwrite the canonical catalogue"
    )


def test_observed_ability_is_noted_immediately_without_raising_kill_knowledge(notebook):
    party, row = notebook
    bestiary_notes.remember_ability(party, "q", "wolf", "Hurlement")
    view = bestiary_notes.filter_entry(party, "q", row)
    assert view["abilities"] == row["abilities"]
    assert view["knowledge"]["kills"] == 0 and view["knowledge"]["level"] == 0
    assert bestiary_notes.filter_entry(party, "p", row)["abilities"] == []


def test_guild_notes_reveal_information_without_changing_hunting_knowledge(notebook):
    party, row = notebook
    party["bestiary_notes"] = {"q": {"wolf": {"purchased": True, "abilities": []}}}
    view = bestiary_notes.filter_entry(party, "q", row)
    assert view["hp"] == row["hp"] and view["abilities"] == row["abilities"]
    assert view["knowledge"]["purchased"]
    assert view["knowledge"]["level"] == 0 and view["knowledge"]["kills"] == 0


def test_only_a_living_observer_with_line_of_sight_records_the_ability(
    notebook, monkeypatch
):
    from jeuxRPG.multiplayer import tactics

    party, row = notebook
    party["characters"] = {p: {"stats": {"hp": {"current": 10}}} for p in ("p", "q")}
    monkeypatch.setattr(tactics, "visible", lambda party, player, mob: player == "p")
    bestiary_notes.observe(party, {"mob_id": "wolf"}, {"name": "Hurlement"})
    assert bestiary_notes.filter_entry(party, "p", row)["abilities"] == row["abilities"]
    assert bestiary_notes.filter_entry(party, "q", row)["abilities"] == []


def test_guild_purchase_is_personal_once_and_does_not_add_kills(notebook, monkeypatch):
    from jeuxRPG.multiplayer import tutorial
    from jeuxRPG.multiplayer.service import GameError

    party = tutorial.new_party([{"id": "p", "name": "Aelys", "class_name": "Knight"}])
    monkeypatch.setattr(
        bestiary_notes,
        "guilds_nearby",
        lambda *args: [{"id": "guild", "name": "Guilde"}],
    )
    price = bestiary_notes.lore_price("goblin")
    party["gold"]["p"] = price + 10
    before = bestiary_notes.knowledge(party, "p", "goblin")
    params = {"npc": "guild", "species": "goblin", "unit_price": price}
    bestiary_notes.command(party, "p", params, 0, GameError)
    assert party["gold"]["p"] == 10
    after = bestiary_notes.knowledge(party, "p", "goblin")
    assert (
        after["purchased"]
        and after["kills"] == before["kills"]
        and after["level"] == before["level"]
    )
    with pytest.raises(GameError) as error:
        bestiary_notes.command(party, "p", params, 0, GameError)
    assert error.value.code == "already_known" and party["gold"]["p"] == 10


def test_actual_enemy_cast_is_noted_before_it_finishes(notebook):
    from test_mob_rules import ability, battle_party

    from jeuxRPG.multiplayer import mob_abilities, tactics, tutorial

    party = battle_party()
    mob = party["mobs"][0]
    mob.update(mob_id="goblin", abilities=[ability()], next_attack=0, position=[9, 4])
    unit = party["battle"]["players"]["p"]
    unit.update(position=[9, 5], route=[])
    characters = {"p": tutorial.unpack(party["characters"]["p"])}
    assert mob_abilities.advance(
        party,
        mob,
        "p",
        characters,
        {"p": unit},
        tactics.PRESETS[party["battle"]["preset"]],
        0,
        [],
    )
    assert "Sort" in bestiary_notes.notes(party, "p")["goblin"]["abilities"]


def test_guild_command_persists_notes_and_replaying_receipt_does_not_pay_twice(
    game, notebook, monkeypatch
):
    import json
    import uuid

    from jeuxRPG.multiplayer import fields

    maps = deepcopy(fields.MAPS)
    next(site for site in maps["rosee"]["sites"] if site["id"] == "forge")[
        "lore_seller"
    ] = True
    monkeypatch.setattr(fields, "MAPS", maps)
    account = game.register("Chercheur", "Knight")
    token, player = account["token"], account["player"]["id"]
    session = game.command(token, uuid.uuid4().hex, "tutorial")["session"]
    party = json.loads(
        game.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?", (session["id"],)
        ).fetchone()[0]
    )
    party.update(position="forge", battle=None, mobs=[], mob=None, transit=None)
    party["gold"][player] = 1000
    game.db.execute(
        "UPDATE tutorials SET data=? WHERE session_id=?",
        (json.dumps(party), session["id"]),
    )
    price = bestiary_notes.lore_price("goblin")
    params = {
        "session_id": session["id"],
        "revision": session["revision"],
        "npc": "forge",
        "species": "goblin",
        "unit_price": price,
    }
    receipt = uuid.uuid4().hex
    game.command(token, receipt, "lore", **params)
    game.command(token, receipt, "lore", **params)
    saved = json.loads(
        game.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?", (session["id"],)
        ).fetchone()[0]
    )
    assert saved["gold"][player] == 1000 - price
    assert bestiary_notes.knowledge(saved, player, "goblin")["purchased"]
    assert bestiary_notes.knowledge(saved, player, "goblin")["kills"] == 0
    assert "bestiary_notes" not in game.state(token)["session"]["tutorial"]
