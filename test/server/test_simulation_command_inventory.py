import ast
import inspect
import json
import re
import textwrap
from pathlib import Path

import pytest

from jeuxRPG.multiplayer.p2p_host import P2PHostRuntime
from jeuxRPG.multiplayer.service import GameError, GameService


def test_phase_0_matrix_covers_every_command_and_declared_parameter():
    method = ast.parse(textwrap.dedent(inspect.getsource(GameService.command))).body[0]
    assignments = {
        target.id: node.value
        for node in ast.walk(method)
        if isinstance(node, ast.Assign)
        for target in node.targets
        if isinstance(target, ast.Name)
    }
    allowed = assignments["allowed"]
    actions = {}
    for key, value in zip(allowed.keys, allowed.values, strict=True):
        action = ast.literal_eval(key)
        if isinstance(value, ast.Call) and isinstance(value.func, ast.Name):
            parameters = set()
        else:
            parameters = {ast.literal_eval(item) for item in value.elts}
        actions[action] = parameters

    tactical_actions = ast.literal_eval(assignments["tactical_actions"])
    documentation = (
        Path(__file__).resolve().parents[2] / "docs" / "P2P_HYBRID_AUDIT_CHECKLIST.md"
    ).read_text(encoding="utf-8")
    command_matrix = documentation.split("### B2.1", 1)[1].split("### B3", 1)[0]
    mutation_matrix = documentation.split("### B3", 1)[1].split("## C.", 1)[0]

    rows = {}
    for line in command_matrix.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 3:
            continue
        for action in re.findall(r"`([^`]+)`", cells[0]):
            rows[action] = set(re.findall(r"`([^`]+)`", cells[1]))

    assert set(rows) == set(actions)
    assert tactical_actions <= set(actions)

    compatibility = command_matrix.split("Compatibilités explicitement admises", 1)[1]
    optional = {action: set() for action in actions}

    def add_compatibility(parameter, line):
        for action in re.findall(r"`([^`]+)`", line):
            if action in actions:
                optional[action].add(parameter)

    position_line = next(
        line for line in compatibility.splitlines() if line.startswith("- `position`")
    )
    position_actions = re.findall(r"`([^`]+)`", position_line)[1:]
    add_compatibility("position", position_line)
    for action in position_actions:
        optional[action].add("position_seq")

    encounter_line = next(
        line for line in compatibility.splitlines() if line.startswith("- `encounter`")
    )
    add_compatibility("encounter", encounter_line)
    assert {
        action for action in actions if "encounter" in optional[action]
    } == tactical_actions

    paths_line = next(
        line for line in compatibility.splitlines() if line.startswith("- `paths`")
    )
    add_compatibility("paths", paths_line)
    world_line = next(
        line
        for line in compatibility.splitlines()
        if line.startswith("- `world_context`")
    )
    add_compatibility("world_context", world_line)

    pricing_line = next(
        line for line in compatibility.splitlines() if line.startswith("- `unit_price`")
    )
    for parameter, action_text in (
        ("unit_price", pricing_line.split(";", 1)[0]),
        ("bank_permission", pricing_line.split(";", 1)[1]),
    ):
        add_compatibility(parameter, action_text)
    optional["attack"].add("target")

    for action, parameters in actions.items():
        expected = parameters - {"session_id", "revision"}
        documented = rows[action] | optional[action]
        assert documented == expected | optional[action], (
            action,
            sorted(expected | optional[action]),
            sorted(documented),
        )
        assert f"`{action}`" in mutation_matrix


def test_p2p_host_authenticates_every_declared_command_before_execution():
    method = ast.parse(textwrap.dedent(inspect.getsource(GameService.command))).body[0]
    assignments = {
        target.id: node.value
        for node in ast.walk(method)
        if isinstance(node, ast.Assign)
        for target in node.targets
        if isinstance(target, ast.Name)
    }
    allowed = assignments["allowed"]
    actions = {
        ast.literal_eval(key): {ast.literal_eval(item) for item in value.elts}
        if isinstance(value, ast.Set)
        else set()
        for key, value in zip(allowed.keys, allowed.values, strict=True)
    }
    integer_parameters = {
        "revision",
        "encounter",
        "x",
        "y",
        "quantity",
        "gold",
        "unit_price",
        "expected_cost",
    }
    boolean_parameters = {"field_mode"}
    sequence_parameters = {"path", "paths", "units"}
    host = P2PHostRuntime()
    try:
        for index, (action, names) in enumerate(actions.items()):
            params = {
                name: (
                    1
                    if name in integer_parameters
                    else False
                    if name in boolean_parameters
                    else []
                    if name in sequence_parameters
                    else "authentication-probe"
                )
                for name in names
            }
            with pytest.raises(GameError) as unauthorized:
                host.command(
                    "unregistered-client",
                    f"auth-gate-{index:02d}",
                    action,
                    params,
                )
            assert unauthorized.value.code == "unauthorized"
            assert unauthorized.value.status == 401
    finally:
        host.close()


def test_p2p_host_forwards_every_declared_command_without_changing_parameters(
    monkeypatch,
):
    method = ast.parse(textwrap.dedent(inspect.getsource(GameService.command))).body[0]
    assignments = {
        target.id: node.value
        for node in ast.walk(method)
        if isinstance(node, ast.Assign)
        for target in node.targets
        if isinstance(target, ast.Name)
    }
    allowed = assignments["allowed"]
    tactical_actions = ast.literal_eval(assignments["tactical_actions"])
    integer_parameters = {
        "revision",
        "encounter",
        "x",
        "y",
        "quantity",
        "gold",
        "unit_price",
        "expected_cost",
    }
    boolean_parameters = {"field_mode"}
    sequence_parameters = {"path", "paths", "units"}
    host = P2PHostRuntime()
    host.clients["inventory-client"] = {"token": "internal-token"}
    received = []

    def capture(token, request_id, action, **params):
        result = {
            "token": token,
            "request_id": request_id,
            "action": action,
            "params": params,
        }
        received.append(result)
        return result

    monkeypatch.setattr(host.service, "command", capture)
    try:
        for index, (key, value) in enumerate(
            zip(allowed.keys, allowed.values, strict=True)
        ):
            action = ast.literal_eval(key)
            if action == "bank":
                with pytest.raises(GameError) as forbidden:
                    host.command("inventory-client", f"auth-bank-{index}", action, {})
                assert forbidden.value.code == "server_authority_required"
                continue
            names = (
                {ast.literal_eval(item) for item in value.elts}
                if isinstance(value, ast.Set)
                else set()
            )
            if action in tactical_actions:
                names.add("encounter")
            params = {
                name: (
                    1
                    if name in integer_parameters
                    else False
                    if name in boolean_parameters
                    else {}
                    if name == "paths"
                    else []
                    if name in sequence_parameters
                    else "forwarding-probe"
                )
                for name in names
            }
            request_id = f"inventory-{index:02d}"
            result = host.command(
                "inventory-client",
                request_id,
                action,
                params,
            )
            assert result == {
                "token": "internal-token",
                "request_id": request_id,
                "action": action,
                "params": params,
            }

        expected_actions = [
            ast.literal_eval(key)
            for key in allowed.keys
            if ast.literal_eval(key) != "bank"
        ]
        assert len(received) == len(expected_actions)
        assert [entry["action"] for entry in received] == expected_actions
    finally:
        host.close()


def test_phase_0_mutation_matrix_maps_every_command_to_handler_state_and_tests():
    method = ast.parse(textwrap.dedent(inspect.getsource(GameService.command))).body[0]
    assignments = {
        target.id: node.value
        for node in ast.walk(method)
        if isinstance(node, ast.Assign)
        for target in node.targets
        if isinstance(target, ast.Name)
    }
    allowed = assignments["allowed"]
    actions = {ast.literal_eval(key) for key in allowed.keys}

    documentation = (
        Path(__file__).resolve().parents[2] / "docs" / "P2P_HYBRID_AUDIT_CHECKLIST.md"
    ).read_text(encoding="utf-8")
    mutation_matrix = documentation.split("### B3. Mutations et dépendances métier", 1)[
        1
    ].split("## C.", 1)[0]

    rows = []
    for line in mutation_matrix.splitlines():
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 5 or cells[0].startswith("---"):
            continue
        if cells[0] == "Mutation / famille":
            continue
        rows.append(cells)

    mapped_actions = {
        action for row in rows for action in re.findall(r"\x60([^\x60]+)\x60", row[1])
    }

    assert mapped_actions == actions
    assert rows
    for family, covered, handlers, state, references in rows:
        assert family
        assert covered
        assert handlers
        assert state
        assert references


def test_phase_0_timer_inventory_tracks_authoritative_timer_fields():
    root = Path(__file__).resolve().parents[2]
    inventory = (root / "docs" / "P2P_HYBRID_TIMER_INVENTORY.md").read_text(
        encoding="utf-8"
    )
    sources = {
        "jeuxRPG/multiplayer/local_state.py": ("time.monotonic",),
        "jeuxRPG/multiplayer/service.py": (
            "deadline",
            "ready_at",
            "RETENTION_SECONDS",
            "time.time()",
            "time.monotonic()",
        ),
        "jeuxRPG/multiplayer/tutorial.py": (
            "effect_at",
            "skill_ready",
            "ends_at",
            "paused_at",
            "next_encounter",
        ),
        "jeuxRPG/multiplayer/tactics.py": (
            "next_move",
            "next_attack",
            "control_at",
            "ends_at",
        ),
        "jeuxRPG/multiplayer/fields.py": (
            "saved_at",
            "arrive_at",
            "spawn_manifest",
            "spawn_sequence",
        ),
        "jeuxRPG/multiplayer/progression.py": (
            "hp_regen",
            "resource_at",
            "regen_fraction",
        ),
        "jeuxRPG/multiplayer/fatigue.py": (
            "pace_ready_at",
            "inn_until",
            "started_at",
            "ready_at",
        ),
        "jeuxRPG/multiplayer/bleeding.py": ("next",),
        "jeuxRPG/multiplayer/guard_patrols.py": (
            "next_step",
            "next_heal",
            "lease_until",
            "fallback_at",
        ),
        "jeuxRPG/multiplayer/living_world.py": (
            "queue",
            "arrives_at",
            "starts_at",
            "ends_at",
        ),
    }

    for relative_path, fields in sources.items():
        source = (root / relative_path).read_text(encoding="utf-8")
        for field in fields:
            assert field in source, (relative_path, field)
            assert field in inventory, (relative_path, field)

    assert "GameClock.restore()" in inventory
    assert "temps mural" in inventory
    assert "secondes de jeu" in inventory
    assert "paused_at" in inventory


def test_simulation_modules_do_not_import_global_entropy_or_wall_clocks():
    root = Path(__file__).resolve().parents[2]
    modules = (
        "tutorial.py",
        "tactics.py",
        "fields.py",
        "progression.py",
        "fatigue.py",
        "bleeding.py",
        "mob_rules.py",
        "guard_patrols.py",
        "world.py",
        "living_world.py",
        "living_world_service.py",
        "living_world_catalog.py",
        "simulation_engine.py",
        "simulation_contracts.py",
        "simulation_rng.py",
        "narrative.py",
        "npc_notes.py",
        "carrying.py",
        "achievements.py",
        "day_night.py",
        "encounters.py",
    )
    forbidden = {"random", "secrets", "uuid", "time", "datetime"}

    for module in modules:
        source = (root / "jeuxRPG" / "multiplayer" / module).read_text(encoding="utf-8")
        tree = ast.parse(source)
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".", 1)[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".", 1)[0])
        assert not imported & forbidden, (module, sorted(imported & forbidden))

    rng_inventory = (root / "docs" / "P2P_HYBRID_RNG_INVENTORY.md").read_text(
        encoding="utf-8"
    )
    assert "SimulationRNG" in rng_inventory
    assert "secrets.token_urlsafe()" in rng_inventory
    for module in modules:
        assert f"jeuxRPG/multiplayer/{module}" in rng_inventory, module


def test_state_projection_does_not_persist_view_only_mutations(tmp_path):
    service = GameService(
        tmp_path / "projection.sqlite3",
        random_source=lambda: 0.5,
        log_directory=tmp_path,
    )
    try:
        player = service.register("Projection", "Knight")
        session = service.command(player["token"], "projection-tutorial", "tutorial")[
            "session"
        ]
        session_id = session["id"]
        party = json.loads(
            service.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?", (session_id,)
            ).fetchone()[0]
        )
        party["_simulation_rng"] = {
            "version": 1,
            "algorithm": "splitmix64",
            "state": 456,
        }
        service.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (json.dumps(party), session_id),
        )
        before_party = service.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?", (session_id,)
        ).fetchone()[0]
        before_revision = service.db.execute(
            "SELECT revision FROM sessions WHERE id=?", (session_id,)
        ).fetchone()[0]

        projected = service.state(player["token"])["session"]["tutorial"]

        after_party = service.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?", (session_id,)
        ).fetchone()[0]
        after_revision = service.db.execute(
            "SELECT revision FROM sessions WHERE id=?", (session_id,)
        ).fetchone()[0]
        assert projected["players"]
        assert "_simulation_rng" not in projected
        assert "splitmix64" not in json.dumps(projected)
        assert after_party == before_party
        assert after_revision == before_revision
    finally:
        service.close()


def test_tick_mutation_inventory_tracks_mutated_aggregate_roots():
    root = Path(__file__).resolve().parents[2]
    documentation = (root / "docs" / "P2P_HYBRID_AUDIT_CHECKLIST.md").read_text(
        encoding="utf-8"
    )
    section = documentation.split("### B3.1. Racines d'état mutées", 1)[1].split(
        "**Limite de l'inventaire :**", 1
    )[0]
    expected = {
        "tutorial.py": (
            "rules_version",
            "characters",
            "mobs",
            "skill_ready",
            "ready",
            "effect_at",
            "combat_step",
            "position",
            "autosave_checkpoint",
            "visited",
            "step",
            "journey",
            "field_now",
            "transit",
            "field_mode",
            "fields",
            "encounter_number",
            "combat_size",
            "seen_spawnpoints",
            "training",
            "rendezvous",
        ),
        "fields.py": (
            "field_mode",
            "fields",
            "position",
            "field_map",
            "step",
            "visited",
            "encounter_number",
            "training",
            "mobs",
            "battle",
            "hp_regen",
            "combat_step",
            "linked_companions",
            "seen_mobs",
            "seen_spawnpoints",
            "transit",
            "field_return_from",
            "field_return_entry",
            "spawn_sequence",
        ),
        "tactics.py": (
            "ready",
            "battle",
            "characters",
            "control_credit",
            "step",
            "kills",
            "zone_kills",
            "fields",
            "field_map",
        ),
        "bleeding.py": ("battle",),
        "guard_patrols.py": (
            "characters",
            "autosave_checkpoint",
            "battle",
            "effect_at",
        ),
        "forge.py": (
            "equipment",
            "stored_equipment",
            "equipment_set_bonuses",
            "known_equipment",
        ),
        "bestiary_notes.py": ("bestiary_notes",),
        "cartography.py": ("cartography",),
        "content.py": ("custom_quests", "endgame"),
        "inns.py": ("inns",),
        "kill_experience.py": ("kill_experience",),
        "spawn_cycles.py": ("spawn_timers",),
        "progression.py": (
            "hp_regen",
            "mob",
            "resource_at",
            "regen_fraction",
            "characters",
        ),
        "fatigue.py": ("fatigue", "autosave_checkpoint", "ready"),
        "narrative.py": ("narrative_state", "characters"),
        "npc_notes.py": ("npc_notes",),
        "carrying.py": ("gold", "bags"),
        "achievements.py": ("achievements", "battle", "characters"),
        "day_night.py": ("environment",),
        "world.py": ("visited", "seen_mobs", "position"),
    }

    for module, fields in expected.items():
        row = next(
            line for line in section.splitlines() if line.startswith(f"| `{module}` |")
        )
        source = (root / "jeuxRPG" / "multiplayer" / module).read_text(encoding="utf-8")
        for field in fields:
            assert f"`{field}`" in row, (module, field)
            pattern = (
                rf'party(?:\s*\[\s*["\']{re.escape(field)}["\']\s*\]'
                rf'|\s*\.\s*(?:get|setdefault|pop)\s*\(\s*["\']{re.escape(field)}["\'])'
            )
            assert re.search(pattern, source), (module, field)


def _tick_import_aliases(package, tree, trees, functions):
    aliases = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for item in node.names:
                target = item.name
                if target in trees:
                    aliases[item.asname or item.name.split(".")[-1]] = (
                        "module",
                        target,
                        None,
                    )
        elif isinstance(node, ast.ImportFrom):
            base = (
                f"{package}.{node.module}"
                if node.level and node.module
                else (package if node.level else node.module or "")
            )
            for item in node.names:
                if item.name == "*":
                    continue
                target_module = (
                    f"{base}.{item.name}" if node.level and not node.module else base
                )
                if node.level and not node.module and target_module in trees:
                    aliases[item.asname or item.name] = ("module", target_module, None)
                elif item.name in functions.get(base, set()):
                    aliases[item.asname or item.name] = ("function", base, item.name)
                elif f"{base}.{item.name}" in trees:
                    aliases[item.asname or item.name] = (
                        "module",
                        f"{base}.{item.name}",
                        None,
                    )
                elif base in trees:
                    aliases[item.asname or item.name] = ("module", base, None)
    return aliases


def _tick_call_target(call, module, aliases, functions):
    if isinstance(call.func, ast.Name):
        if call.func.id in functions.get(module, set()):
            return module, call.func.id
        imported = aliases.get(call.func.id)
        if imported and imported[0] == "function":
            return imported[1], imported[2]
    if isinstance(call.func, ast.Attribute) and isinstance(call.func.value, ast.Name):
        imported = aliases.get(call.func.value.id)
        if imported and imported[0] == "module":
            return imported[1], call.func.attr
    return None


def _tick_reachable_functions(root):
    package = "jeuxRPG.multiplayer"
    directory = root / "jeuxRPG" / "multiplayer"
    trees = {}
    functions = {}
    for path in directory.rglob("*.py"):
        module = ".".join(path.relative_to(root).with_suffix("").parts)
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        trees[module] = tree
        functions[module] = {
            node.name
            for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        }

    pending = [(f"{package}.tutorial", "advance")]
    visited = set()
    reachable_modules = set()
    while pending:
        module, function = pending.pop()
        identity = (module, function)
        if identity in visited or function not in functions.get(module, set()):
            continue
        visited.add(identity)
        reachable_modules.add(module)
        tree = trees[module]
        definition = next(
            node
            for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == function
        )
        aliases = _tick_import_aliases(package, tree, trees, functions)
        for node in ast.walk(definition):
            if isinstance(node, ast.Call):
                target = _tick_call_target(node, module, aliases, functions)
                if target and target[1] in functions.get(target[0], set()):
                    pending.append(target)
    return visited, reachable_modules


def test_tick_call_graph_covers_transitive_python_helpers_and_rng_boundaries():
    root = Path(__file__).resolve().parents[2]
    functions, modules = _tick_reachable_functions(root)
    expected_modules = {
        "jeuxRPG.multiplayer.tutorial",
        "jeuxRPG.multiplayer.fields",
        "jeuxRPG.multiplayer.tactics",
        "jeuxRPG.multiplayer.bleeding",
        "jeuxRPG.multiplayer.achievements",
        "jeuxRPG.multiplayer.carrying",
        "jeuxRPG.multiplayer.narrative",
        "jeuxRPG.multiplayer.npc_notes",
    }
    assert expected_modules <= modules
    assert ("jeuxRPG.multiplayer.tutorial", "advance") in functions

    forbidden = {"random", "secrets", "uuid", "time", "datetime"}
    for module in modules:
        path = root.joinpath(*module.split(".")).with_suffix(".py")
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".", 1)[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".", 1)[0])
        assert not imported & forbidden, (module, sorted(imported & forbidden))


class _PartyMutationInventory(ast.NodeVisitor):
    def __init__(self):
        self.aliases = {}
        self.paths = set()

    def path(self, node):
        if isinstance(node, ast.Name):
            if node.id == "party":
                return ()
            return self.aliases.get(node.id)
        if isinstance(node, ast.Subscript):
            parent = self.path(node.value)
            if parent is None:
                return None
            key = (
                ast.literal_eval(node.slice)
                if isinstance(node.slice, ast.Constant)
                else "*"
            )
            return (*parent, str(key))
        if isinstance(node, ast.Attribute):
            parent = self.path(node.value)
            return (*parent, node.attr) if parent is not None else None
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in {"get", "pop", "setdefault"}
        ):
            parent = self.path(node.func.value)
            if parent is None:
                return None
            if node.args:
                try:
                    key = ast.literal_eval(node.args[0])
                except (ValueError, TypeError):
                    key = "*"
                return (*parent, str(key))
            return parent
        return None

    def visit_Assign(self, node):
        self.visit(node.value)
        value_path = self.path(node.value)
        for target in node.targets:
            if isinstance(target, ast.Name):
                if value_path is None:
                    self.aliases.pop(target.id, None)
                else:
                    self.aliases[target.id] = value_path
            else:
                target_path = self.path(target)
                if target_path:
                    self.paths.add(target_path)
                self.visit(target)

    def visit_AnnAssign(self, node):
        if node.value is not None:
            self.visit(node.value)
        value_path = self.path(node.value) if node.value is not None else None
        if isinstance(node.target, ast.Name):
            if value_path is None:
                self.aliases.pop(node.target.id, None)
            else:
                self.aliases[node.target.id] = value_path
        else:
            target_path = self.path(node.target)
            if target_path:
                self.paths.add(target_path)
            self.visit(node.target)

    def visit_AugAssign(self, node):
        target_path = self.path(node.target)
        if target_path:
            self.paths.add(target_path)
        self.visit(node.value)

    def visit_Delete(self, node):
        for target in node.targets:
            target_path = self.path(target)
            if target_path:
                self.paths.add(target_path)
            self.visit(target)

    def visit_Call(self, node):
        if isinstance(node.func, ast.Attribute) and node.func.attr in {
            "append",
            "clear",
            "extend",
            "insert",
            "pop",
            "remove",
            "setdefault",
            "update",
        }:
            target_path = (
                self.path(node)
                if node.func.attr in {"pop", "setdefault"}
                else self.path(node.func.value)
            )
            if target_path:
                self.paths.add(target_path)
        self.generic_visit(node)


def test_tick_mutation_inventory_follows_nested_aliases_and_mutating_methods():
    source = """
def advance(party, player_id):
    battle = party["battle"]
    players = battle["players"]
    character = players[player_id]
    character["hp"] -= 1
    party["events"].append({"kind": "damage"})
    party["environment"].update({"weather": "rain"})
    nested = party["narrative_state"]
    nested[player_id]["chapter"] = "next"
"""
    function = ast.parse(source).body[0]
    inventory = _PartyMutationInventory()
    inventory.visit(function)

    assert {
        ("battle", "players", "*", "hp"),
        ("events",),
        ("environment",),
        ("narrative_state", "*", "chapter"),
    } <= inventory.paths
    assert {path[0] for path in inventory.paths} == {
        "battle",
        "events",
        "environment",
        "narrative_state",
    }


def test_tick_mutation_inventory_does_not_confuse_rebound_aliases():
    source = """
def advance(party):
    battle = party["battle"]
    battle = {}
    battle["local_only"] = True
    party["battle"]["ready"] = True
"""
    function = ast.parse(source).body[0]
    inventory = _PartyMutationInventory()
    inventory.visit(function)

    assert ("battle", "ready") in inventory.paths
    assert ("battle", "local_only") not in inventory.paths


def test_reachable_tick_mutations_are_classified_in_the_b31_matrix():
    root = Path(__file__).resolve().parents[2]
    reachable, _ = _tick_reachable_functions(root)
    documentation = (root / "docs" / "P2P_HYBRID_AUDIT_CHECKLIST.md").read_text(
        encoding="utf-8"
    )
    section = documentation.split("### B3.1. Racines d'état mutées", 1)[1].split(
        "**Limite de l'inventaire :**", 1
    )[0]
    documented = set()
    for line in section.splitlines():
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and cells[0].startswith("`"):
            documented.update(re.findall(r"`([^`]+)`", cells[1]))

    discovered = set()
    for module, function in reachable:
        path = root.joinpath(*module.split(".")).with_suffix(".py")
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        definition = next(
            node
            for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == function
        )
        arguments = {
            argument.arg
            for argument in (
                *definition.args.posonlyargs,
                *definition.args.args,
                *definition.args.kwonlyargs,
            )
        }
        if "party" not in arguments:
            continue
        inventory = _PartyMutationInventory()
        inventory.visit(definition)
        discovered.update(item[0] for item in inventory.paths if item)

    assert discovered
    assert discovered <= documented, sorted(discovered - documented)
