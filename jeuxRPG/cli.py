import argparse
import json
import shlex
import signal
import time


def show(value):
    """Affiche une valeur sous forme de JSON lisible dans le terminal."""
    print(json.dumps(value, ensure_ascii=True, indent=2))


def _inventory_summary(session):
    """Construit le résumé textuel des matériaux, objets et équipements."""
    from jeuxRPG.adventure.equipment import material_name

    return {
        "materiaux": {
            material_name(key, session.catalog): count
            for key, count in session.inventory.materials.items()
        },
        "objets": {key: gear.name for key, gear in session.inventory.items.items()},
        "equipes": session.status()["equipped"],
    }


def _recipe_summary(session):
    """Décrit les recettes découvertes et compare ingrédients requis et stock."""
    from jeuxRPG.adventure.equipment import material_name, parse_recipe

    return {
        key: {
            "nom": parse_recipe(key, session.catalog).name,
            "ingredients": {
                material_name(material, session.catalog): {
                    "requis": amount,
                    "disponible": session.inventory.materials.get(material, 0),
                }
                for material, amount in parse_recipe(
                    key, session.catalog
                ).ingredients.items()
            },
        }
        for key in session.inventory.recipes()
    }


def _rest_command(operation, when):
    """Valide le choix jour/nuit puis exécute l'opération de repos."""
    if when not in {"jour", "nuit"}:
        raise ValueError("Choisissez jour ou nuit")
    show(operation({"jour": "day", "nuit": "night"}[when]))


def _observe(session):
    """Affiche l'observation courante et sauvegarde la session."""
    show(session.observe())
    session.save()


def _equip_command(session, identifier):
    """Équipe l'objet désigné dans la session CLI."""
    session.equip(identifier)
    print("Objet équipé.")


def _unequip_command(session, slot):
    """Retire l'objet porté dans l'emplacement demandé."""
    session.unequip(slot)
    print("Objet retiré.")


def _interactive_command(session, action, arguments):
    """Résout une commande interactive et vérifie son nombre d'arguments."""
    handlers = {
        "combat": (0, lambda: show(session.encounter())),
        "carte": (0, lambda: show(session.world_map())),
        "chemins": (0, lambda: show(session.available_paths())),
        "voyager": (1, lambda key: show(session.travel(key))),
        "auberge": (1, lambda when: _rest_command(session.rest_at_inn, when)),
        "observer": (0, lambda: _observe(session)),
        "explorer": (1, lambda key: show(session.explore(key))),
        "dormir": (1, lambda when: _rest_command(session.rest_at_camp, when)),
        "recolter": (0, lambda: show(session.gather())),
        "recruter": (1, lambda key: show({"workers": session.hire(key)})),
        "fonder": (0, lambda: show(session.upgrade_village())),
        "relier": (1, lambda key: show(session.connect_village(key))),
        "relais": (1, lambda key: show(session.build_relay(key))),
        "halte": (1, lambda key: show(session.travel(key, stop_at_relay=True))),
        "attendre": (1, lambda hours: show(session.advance_world(int(hours)))),
        "personnage": (0, lambda: show(session.status())),
        "inventaire": (0, lambda: show(_inventory_summary(session))),
        "recettes": (0, lambda: show(_recipe_summary(session))),
        "craft": (1, lambda key: print(f"Objet fabriqué : {session.craft(key)}")),
        "equiper": (1, lambda key: _equip_command(session, key)),
        "retirer": (1, lambda slot: _unequip_command(session, slot)),
    }
    if action == "camp" and arguments:
        show(session.establish_camp(" ".join(arguments)))
    elif action in handlers and len(arguments) == handlers[action][0]:
        handlers[action][1](*arguments)
    else:
        print("Commande inconnue ou arguments incorrects.")


def interactive(session):
    """Exécute la boucle de commandes jusqu'à quitter ou atteindre EOF."""
    print(
        "Commandes : combat, personnage, inventaire, recettes, craft <recette>, equiper <objet>, retirer <slot>, carte, chemins, voyager <chemin>, auberge <jour|nuit>, observer, explorer <repere>, recolter, dormir <jour|nuit>, recruter <pnj>, camp <nom>, fonder, relier <zone>, relais <chemin>, halte <chemin>, attendre <heures>, quitter"
    )
    while True:
        try:
            command = shlex.split(input("rpg> "))
        except EOFError:
            return
        except ValueError:
            print("Commande mal formée.")
            continue
        if not command:
            continue
        action, *arguments = command
        if action == "quitter":
            return
        try:
            _interactive_command(session, action, arguments)
        except ValueError as error:
            print(str(error))


def _cli_mode(args, parser):
    """Valide les options numériques et détermine le mode CLI effectif."""
    if args.ticks is not None and args.ticks < 1:
        parser.error("--ticks doit être positif")
    if args.floors is not None and args.floors < 1:
        parser.error("--floors doit être positif")
    if args.battles is not None and args.battles < 1:
        parser.error("--battles doit être positif")
    if not 0 <= args.interval <= 60:
        parser.error("--interval doit être compris entre 0 et 60")
    if not args.name.strip():
        parser.error("--name ne peut pas être vide")
    mode = args.mode or ("simulation" if args.floors is not None else "adventure")
    return mode


def main():
    """Configure les arguments et lance le mode CLI sélectionné."""
    parser = argparse.ArgumentParser(description="Arène RPG persistante et craft")
    parser.add_argument("--class", dest="class_name", default="Knight")
    parser.add_argument("--name", default="Héros")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--mode", choices=["adventure", "simulation", "world"])
    parser.add_argument("--floors", type=int)
    parser.add_argument("--world-save", help="État partagé de la simulation du monde")
    parser.add_argument(
        "--ticks", type=int, help="Nombre d’heures à simuler sans joueur"
    )
    parser.add_argument("--resources", help="Fichier ou dossier de ressources JSON")
    parser.add_argument("--save", default=".data/adventure/player.json")
    parser.add_argument("--battles", type=int)
    parser.add_argument("--interval", type=float, default=0.5)
    parser.add_argument("--interactive", action="store_true")
    parser.add_argument("--no-auto-craft", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    mode = _cli_mode(args, parser)
    if mode == "world":
        from jeuxRPG.adventure.catalog import load_catalog
        from jeuxRPG.adventure.frontier import WorldSimulation

        world_path = args.world_save or ".data/world/world.json"
        try:
            simulation = WorldSimulation.load(world_path, load_catalog(args.resources))
            count = 0
            while args.ticks is None or count < args.ticks:
                show(WorldSimulation.tick_file(world_path, simulation.catalog, 1))
                count += 1
                if args.ticks is None or count < args.ticks:
                    time.sleep(args.interval)
        except KeyboardInterrupt:
            print("Simulation interrompue ; état du monde sauvegardé.")
        except (ValueError, OSError) as error:
            parser.error(f"Simulation impossible : {error}")
        return
    if mode == "simulation":
        from jeuxRPG._balance.simulator import simulate_tower

        show(
            simulate_tower(
                class_name=args.class_name,
                difficulty="easy",
                floors=args.floors or 2,
                start_floor=1,
                enemies_per_floor=1,
                seed=args.seed,
                resolution="reward_curve",
            )
        )
        return
    from jeuxRPG.adventure import Adventure

    try:
        session = Adventure(
            args.save,
            args.class_name,
            args.name,
            args.seed,
            resources=args.resources,
            world_save=args.world_save,
        )
    except (ValueError, OSError) as error:
        parser.error(f"Chargement impossible : {error}")
    session.save()
    stopped = False
    previous_handler = None
    if not args.interactive:

        def stop(signum, frame):
            nonlocal stopped
            stopped = True

        previous_handler = signal.signal(signal.SIGINT, stop)
    try:
        if args.interactive:
            interactive(session)
            return
        count = 0
        while not stopped and (args.battles is None or count < args.battles):
            result = session.encounter(auto_craft=not args.no_auto_craft)
            if args.json:
                show(result)
            else:
                outcome = {
                    "victory": "victoire",
                    "defeat": "défaite",
                    "draw": "match nul",
                }[result["outcome"]]
                print(
                    f"Combat {result['battle']} — {result['enemy']} niveau {result['enemy_level']} : {outcome}, {result['rounds']} rounds. Niveau {result['level']}.",
                    flush=True,
                )
                if result["loot"]:
                    from jeuxRPG.adventure.equipment import material_name

                    for material, amount in result["loot"]["materials"].items():
                        print(
                            f"Butin : {amount} {material_name(material, session.catalog)}.",
                            flush=True,
                        )
                for identifier in result["crafted"]:
                    print(
                        f"Fabriqué et équipé : {session.inventory.items[identifier].name} ({identifier}).",
                        flush=True,
                    )
            count += 1
            if not stopped and (args.battles is None or count < args.battles):
                time.sleep(args.interval)
        if stopped:
            print("Aventure interrompue ; progression sauvegardée.")
    except KeyboardInterrupt:
        print("\nAventure interrompue ; progression sauvegardée.")
    finally:
        if previous_handler is not None:
            signal.signal(signal.SIGINT, previous_handler)
        session.save()
