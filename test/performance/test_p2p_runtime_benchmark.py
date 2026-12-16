import json
import os
import pathlib
import time
import tracemalloc

import pytest

SCENARIO = json.loads(
    (pathlib.Path(__file__).with_name("p2p_runtime_scenario.json")).read_text(
        encoding="utf-8"
    )
)


@pytest.mark.performance
def test_native_p2p_runtime_benchmark(record_property, tmp_path):
    os.environ["RPG_MAPS_FILE"] = str(
        pathlib.Path(__file__).resolve().parents[2]
        / "test"
        / "fixtures"
        / "reference_world"
    )
    from jeuxRPG.multiplayer.p2p_host import P2PHostRuntime

    client_count = int(
        os.environ.get("P2P_BENCHMARK_CLIENT_COUNT", len(SCENARIO["clients"]))
    )
    if client_count < 2:
        raise ValueError("Le benchmark P2P exige au moins deux clients.")
    clients = [
        {
            "client_id": f"benchmark-client-{index + 1}",
            "name": f"Client benchmark {index + 1}",
            "class_name": "Knight" if index % 2 == 0 else "Mage",
            "resume_token": f"{index + 1:064x}",
            "next_resume_token": f"{index + 1001:064x}",
        }
        for index in range(client_count)
    ]
    first = clients[0]
    assert SCENARIO["actions"] == [
        "create:first",
        "join:second",
        "tutorial:first:field_mode=true",
    ]
    register_started = time.perf_counter()
    database_path = tmp_path / "p2p-host.sqlite3"
    host = P2PHostRuntime(database_path=database_path, living_world=True)
    try:
        for client in clients:
            host.register(
                client["client_id"],
                client["name"],
                client["class_name"],
                client["resume_token"],
            )
            if client is first:
                register_latency_ms = (time.perf_counter() - register_started) * 1000
        create_started = time.perf_counter()
        created = host.command(first["client_id"], "benchmark-create", "create", {})
        create_latency_ms = (time.perf_counter() - create_started) * 1000
        session_id = created["session"]["id"]
        for index, client in enumerate(clients[1:], start=1):
            joined = host.command(
                client["client_id"],
                f"benchmark-join-{index}",
                "join",
                {"invite": created["invite"]},
            )
            assert len(joined["session"]["players"]) == index + 1
        started = host.command(
            first["client_id"],
            "benchmark-tutorial",
            "tutorial",
            {"field_mode": True},
        )
        assert started["session"]["state"] == "running"
        party = host.service.simulation_store.load_tutorial_data(session_id)
        party["_simulation_rng"] = {
            "version": 1,
            "algorithm": "splitmix64",
            "state": SCENARIO["random_seed"],
        }
        expected_revision = host.state(first["client_id"], session_id)["revision"]
        host.service.simulation_store.save_tutorial_data(
            session_id,
            party,
            expected_revision=expected_revision,
        )
        initial_revision = host.state(first["client_id"], session_id)["revision"]
        first_view = host.state(first["client_id"], session_id)
        client_views = [
            host.state(client["client_id"], session_id) for client in clients
        ]
        assert all(view["revision"] == first_view["revision"] for view in client_views)
        assert first_view["revision"] == started["session"]["revision"] + 1
        wall_samples = []
        cpu_samples = []
        entity_counts = []
        session_counts = []
        simulation_diagnostics = []
        cpu_clock = getattr(time, "thread_time", time.process_time)
        tracemalloc.start()
        try:
            for _ in range(SCENARIO["tick_count"]):
                time.sleep(SCENARIO["tick_interval_ms"] / 1000)
                wall_started = time.perf_counter()
                cpu_started = cpu_clock()
                assert host.tick() is True
                cpu_samples.append((cpu_clock() - cpu_started) * 1000)
                wall_samples.append((time.perf_counter() - wall_started) * 1000)
                entity_counts.append(host.service.simulation_entity_counts())
                session_counts.append(host.service.simulation_session_count())
                party = host.service.simulation_store.load_tutorial_data(session_id)
                simulation_diagnostics.append(
                    {
                        "position": party.get("position"),
                        "step": party.get("step"),
                        "levels": sorted(
                            character.get("level")
                            for character in party.get("characters", {}).values()
                        ),
                        "rng_state": party.get("_simulation_rng", {}).get("state"),
                        "spawner_count": len(
                            __import__(
                                "jeuxRPG.multiplayer.map_building",
                                fromlist=["spawners"],
                            ).spawners(
                                __import__(
                                    "jeuxRPG.multiplayer.fields",
                                    fromlist=["MAPS"],
                                ).MAPS["clearing"]
                            )
                        ),
                        "rpg_maps_file": os.environ.get("RPG_MAPS_FILE"),
                    }
                )
            memory_current, memory_peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        entity_count = sum(entity_counts[0].values())
        session_count = session_counts[0]
        assert entity_count > 0
        assert session_count > 0
        assert len(set(session_counts)) == 1
        final_revision = host.state(first["client_id"], session_id)["revision"]
        assert final_revision > started["session"]["revision"]
        host.close()
        resume_started = time.perf_counter()
        host = P2PHostRuntime(database_path=database_path, living_world=True)
        resumed_first = host.resume(
            first["client_id"],
            first["resume_token"],
            first["next_resume_token"],
            session_id,
        )
        resume_latency_ms = (time.perf_counter() - resume_started) * 1000
        resumed_clients = [resumed_first]
        for client in clients[1:]:
            resumed_clients.append(
                host.resume(
                    client["client_id"],
                    client["resume_token"],
                    client["next_resume_token"],
                    session_id,
                )
            )
        assert all(
            resumed["state"]["revision"] == final_revision
            for resumed in resumed_clients
        )
        restored_first = host.state(first["client_id"], session_id)
        restored_clients = [
            host.state(client["client_id"], session_id) for client in clients
        ]
        assert all(
            restored["revision"] == restored_first["revision"]
            for restored in restored_clients
        )
        assert restored_first["revision"] == resumed_first["state"]["revision"]
        wall_samples.sort()
        cpu_samples.sort()
        p95_index = min(
            len(wall_samples) - 1,
            round((len(wall_samples) - 1) * 0.95),
        )
        wall_p95_ms = wall_samples[p95_index]
        cpu_p95_ms = cpu_samples[p95_index]
        record_property("native_register_latency_ms", round(register_latency_ms, 2))
        record_property("native_create_latency_ms", round(create_latency_ms, 2))
        record_property("native_resume_latency_ms", round(resume_latency_ms, 2))
        record_property("native_tick_wall_p95_ms", round(wall_p95_ms, 2))
        record_property("native_tick_cpu_p95_ms", round(cpu_p95_ms, 2))
        record_property("native_python_memory_current_bytes", memory_current)
        record_property("native_python_memory_peak_bytes", memory_peak)
        report = {
            "runtime": "native-python",
            "random_seed": SCENARIO["random_seed"],
            "entity_count": entity_count,
            "entity_counts": entity_counts[0],
            "session_count": session_count,
            "simulation_diagnostics": simulation_diagnostics[0],
            "initial_revision": initial_revision,
            "scenario_id": SCENARIO["scenario_id"],
            "actions": SCENARIO["actions"],
            "client_count": client_count,
            "tick_count": len(wall_samples),
            "tick_interval_ms": SCENARIO["tick_interval_ms"],
            "register_latency_ms": round(register_latency_ms, 2),
            "create_latency_ms": round(create_latency_ms, 2),
            "resume_latency_ms": round(resume_latency_ms, 2),
            "tick_wall_samples_ms": wall_samples,
            "tick_cpu_samples_ms": cpu_samples,
            "cpu_clock": "thread_time"
            if hasattr(time, "thread_time")
            else "process_time",
            "tick_wall_p95_ms": round(wall_p95_ms, 2),
            "tick_cpu_p95_ms": round(cpu_p95_ms, 2),
            "python_memory_current_bytes": memory_current,
            "python_memory_peak_bytes": memory_peak,
            "final_revision": restored_first["revision"],
        }
        output = os.environ.get("P2P_BENCHMARK_OUTPUT")
        if output:
            pathlib.Path(output).write_text(
                json.dumps(report, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
        assert cpu_p95_ms < SCENARIO["tick_interval_ms"], (
            "Le CPU p95 dépasse la cadence du tick."
        )
        assert 0 < memory_current <= memory_peak < SCENARIO["max_python_memory_bytes"]
    finally:
        host.close()
