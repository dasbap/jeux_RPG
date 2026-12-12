import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace

reference_world = (
    Path(__file__).resolve().parent.parent.parent
    / "test"
    / "fixtures"
    / "reference_world"
)
if os.environ.get("RPG_REQUIRE_INSTALLED") != "1":
    sys.path.insert(0, str(reference_world.parents[2]))
if reference_world.is_dir():
    os.environ.setdefault("RPG_MAPS_FILE", str(reference_world))


class TestClock:
    def __init__(self):
        self.start = time.monotonic()

    def now(self):
        return (time.monotonic() - self.start) * 60


def main():
    import jeuxRPG
    from jeuxRPG.multiplayer import server as server_module
    from jeuxRPG.multiplayer import tutorial
    from jeuxRPG.multiplayer.clock import GameClock
    from jeuxRPG.multiplayer.server import RPGServer
    from jeuxRPG.multiplayer.service import GameError, GameService

    if os.environ.get("RPG_REQUIRE_INSTALLED") == "1":
        assert "site-packages" in jeuxRPG.__file__, jeuxRPG.__file__
    root = Path(__file__).resolve().parent.parent.parent
    original_ratio = GameClock.ratio
    GameClock.ratio = 60
    original_time = server_module.time
    server_module.time = SimpleNamespace(monotonic=lambda: time.monotonic() * 100)
    try:
        with tempfile.TemporaryDirectory() as directory:
            draws = iter([0.5, 0.2, 0.05, 0.04, 0, 0.25, 0.5])
            service = GameService(
                Path(directory) / "test.sqlite3",
                TestClock(),
                random_source=lambda: next(draws, 0.5),
            )
            server = RPGServer(("127.0.0.1", 0), service)
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                modules = str(root / ".ui-test" / "node_modules")
                if os.environ.get("NODE_PATH"):
                    modules += os.pathsep + os.environ["NODE_PATH"]
                fixture = tutorial.new_party(
                    [{"id": "p0", "name": "Test", "class_name": "Knight"}]
                )
                tutorial.migrate(fixture, 0)
                tutorial.spawn(fixture, 0, lambda: 0, [], origin="explore")
                fixture["mobs"] = fixture["mobs"][:3]
                tutorial.sync_mobs(fixture)
                fixture["battle"]["players"]["p0"].update(position=[9, 5], hidden=False)
                for mob, position in zip(
                    fixture["mobs"], ([9, 4], [10, 5], [12, 5]), strict=False
                ):
                    mob["position"] = position
                fixture_path = Path(directory) / "ui-fixture.json"
                necromancer = tutorial.new_party(
                    [{"id": "p0", "name": "Nécromancien", "class_name": "Necromancien"}]
                )
                tutorial.migrate(necromancer, 0)
                tutorial.spawn(necromancer, 0, lambda: 0.5, [], origin="explore")
                initial_necromancer = tutorial.view(necromancer, "p0", 0)
                tutorial.execute(
                    necromancer,
                    "p0",
                    "skill",
                    {"skill_name": "Low Skull", "target": "p0"},
                    0,
                    GameError,
                    lambda: 0.5,
                )
                tutorial.tactics.complete_casts(necromancer, 6, lambda: 0.5)
                for energy in necromancer["characters"]["p0"]["energies"]:
                    energy["current"] = energy["max"]
                necromancer["battle"]["players"]["p0"]["position"] = [0, 9]
                necromancer["mobs"][0]["position"] = [12, 1]
                next(iter(necromancer["battle"]["summons"].values()))["position"] = [
                    10,
                    1,
                ]
                field_village = tutorial.new_party(
                    [{"id": "p0", "name": "Test", "class_name": "Knight"}]
                )
                next(
                    site
                    for site in tutorial.fields.MAPS["rosee"]["sites"]
                    if site["id"] == "mira"
                )["dialogue"] = "Bienvenue au village."
                next(
                    site
                    for site in tutorial.world.WORLD_MAP_DATA["rosee"]["sites"]
                    if site["id"] == "mira"
                )["dialogue"] = "Bienvenue au village."
                from jeuxRPG.multiplayer.world_topology import compile_world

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
                    compile_world(tutorial.world.WORLD_MAP_DATA),
                    strict=True,
                ):
                    setattr(tutorial.world, name, value)
                tutorial.fields.start(field_village, 0)
                field_village["step"] = "road"
                tutorial.fields.enter(field_village, "rosee", [32, 20], 0)
                fixture_path.write_text(
                    json.dumps(
                        {
                            "combat": tutorial.view(fixture, "p0", 0),
                            "necromancer": initial_necromancer,
                            "control": tutorial.view(necromancer, "p0", 6),
                            "field_village": tutorial.view(field_village, "p0", 0),
                        }
                    ),
                    encoding="utf-8",
                )
                from copy import deepcopy

                from jeuxRPG.multiplayer.fields import MAPS
                from jeuxRPG.multiplayer.map_preview import preview_html

                preview_maps = deepcopy(MAPS)
                preview_maps["clearing"]["bridge_rotations"] = [
                    {"position": preview_maps["clearing"]["bridges"][0], "rotation": 90}
                ]
                preview_path = Path(directory) / "preview.html"
                preview_path.write_text(
                    preview_html(preview_maps, "clearing"), encoding="utf-8"
                )
                failures = []
                checks = [
                    (
                        "aperçu de carte",
                        [
                            "node",
                            str(root / "test/e2e/ui/verify_map_preview.cjs"),
                            str(preview_path),
                        ],
                        30,
                    ),
                    (
                        "interface tactique",
                        [
                            "node",
                            str(root / "test/e2e/ui/verify_tactical_ui.cjs"),
                            str(fixture_path),
                        ],
                        30,
                    ),
                    (
                        "actualisation HUD",
                        [
                            "node",
                            str(root / "test/e2e/ui/verify_hud_updates.cjs"),
                            str(fixture_path),
                        ],
                        30,
                    ),
                    (
                        "chasse de démonstration",
                        ["node", str(root / "test/e2e/node/verify_demo_hunt.cjs")],
                        30,
                    ),
                    (
                        "pilote de démonstration",
                        [
                            "node",
                            str(root / "test/e2e/ui/verify_demo_driver.cjs"),
                            str(fixture_path),
                        ],
                        30,
                    ),
                    (
                        "interface multijoueur",
                        ["node", str(root / "test/e2e/ui/verify_ui.cjs")],
                        180,
                    ),
                    (
                        "interface sociale",
                        ["node", str(root / "test/e2e/ui/verify_social_ui.cjs")],
                        60,
                    ),
                ]
                if os.environ.get("RPG_VERIFY_HUD_LAYOUT") == "1":
                    checks.insert(
                        3,
                        (
                            "disposition HUD navigateur",
                            [
                                "node",
                                str(root / "test/e2e/browser/verify_hud_layout.cjs"),
                                str(fixture_path),
                            ],
                            90,
                        ),
                    )
                for name, command, timeout in checks:
                    try:
                        checked = subprocess.run(
                            command,
                            env={
                                **os.environ,
                                "NODE_PATH": modules,
                                "RPG_TEST_ORIGIN": f"http://127.0.0.1:{server.server_address[1]}",
                            },
                            timeout=timeout,
                        )
                    except subprocess.TimeoutExpired:
                        failures.append(f"{name}: délai dépassé ({timeout}s)")
                    else:
                        if checked.returncode:
                            failures.append(f"{name}: code {checked.returncode}")
                if failures:
                    print("Échecs UI: " + "; ".join(failures), file=sys.stderr)
                    return 1
            finally:
                server.shutdown()
                thread.join()
                server.server_close()
                service.close()
            return 1 if failures else 0
    finally:
        server_module.time = original_time
        GameClock.ratio = original_ratio


if __name__ == "__main__":
    raise SystemExit(main())
