import cProfile
import hashlib
import importlib
import importlib.util
import io
import json
import os
import pathlib
import pstats
import shutil
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "test" / "performance"))
benchmark = importlib.import_module("test_p2p_runtime_benchmark")


def _initial_game_time():
    return float(os.environ["P2P_DIAGNOSTIC_GAME_TIME"])


def _traced_worker(connection, database_path):
    benchmark._native_tick_worker(connection, database_path, True, _initial_game_time())


def _untraced_worker(connection, database_path):
    benchmark._native_tick_worker(
        connection, database_path, False, _initial_game_time()
    )


def _profiled_worker(connection, database_path):
    from jeuxRPG.multiplayer.p2p_host import P2PHostRuntime

    profiler = cProfile.Profile()
    original_tick = P2PHostRuntime.tick

    def profiled_tick(instance, *args, **kwargs):
        return profiler.runcall(original_tick, instance, *args, **kwargs)

    P2PHostRuntime.tick = profiled_tick
    try:
        benchmark._native_tick_worker(
            connection, database_path, False, _initial_game_time()
        )
    finally:
        P2PHostRuntime.tick = original_tick
        profiler.dump_stats(os.environ["P2P_PROFILE_OUTPUT"])


def _prepare_database(database_path, scenario):
    from jeuxRPG.multiplayer.p2p_host import P2PHostRuntime

    clock = benchmark._ManualBenchmarkClock()
    host = P2PHostRuntime(clock=clock, database_path=database_path, living_world=True)
    clients = scenario["clients"]
    try:
        for client in clients:
            host.register(
                client["client_id"],
                client["name"],
                client["class_name"],
                client["resume_token"],
            )
        for pair_index in range(0, len(clients), 2):
            first, second = clients[pair_index : pair_index + 2]
            created = host.command(
                first["client_id"], f"benchmark-create-{pair_index}", "create", {}
            )
            session_id = created["session"]["id"]
            joined = host.command(
                second["client_id"],
                f"benchmark-join-{pair_index}",
                "join",
                {"invite": created["invite"]},
            )
            if len(joined["session"]["players"]) != 2:
                raise AssertionError(
                    "La session de diagnostic doit avoir deux joueurs."
                )
            started = host.command(
                first["client_id"],
                f"benchmark-tutorial-{pair_index}",
                "tutorial",
                {"field_mode": True},
            )
            if started["session"]["state"] != "running":
                raise AssertionError("La simulation de diagnostic n'a pas démarré.")
            party = host.service.simulation_store.load_tutorial_data(session_id)
            party["_simulation_rng"] = {
                "version": 1,
                "algorithm": "splitmix64",
                "state": scenario["random_seed"],
            }
            expected_revision = host.state(first["client_id"], session_id)["revision"]
            host.service.simulation_store.save_tutorial_data(
                session_id, party, expected_revision=expected_revision
            )
    finally:
        host.close()
    return clock.now()


def _state_digest(database_path, initial_game_time):
    from jeuxRPG.multiplayer.p2p_host import P2PHostRuntime

    final_game_time = (
        initial_game_time
        + benchmark.SCENARIO["tick_count"]
        * benchmark.SCENARIO["tick_interval_ms"]
        / 1000
    )
    host = P2PHostRuntime(
        clock=benchmark._ManualBenchmarkClock(final_game_time),
        database_path=database_path,
        living_world=True,
    )
    try:
        snapshots = {
            session_id: host.service.simulation_store.load_tutorial_data(session_id)
            for session_id in sorted(
                host.service.simulation_store.list_running_sessions()
            )
        }
        encoded = json.dumps(
            snapshots, allow_nan=False, separators=(",", ":"), sort_keys=True
        )
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()
    finally:
        host.close()


def _run_pass(target, database_path, tick_count, tick_interval_ms, timeout_ms):
    process, connection = benchmark._start_isolated_process(
        target, (str(database_path),)
    )
    wall_samples = []
    cpu_samples = []
    memory_current = 0
    memory_peak = 0
    try:
        for _ in range(tick_count):
            time.sleep(tick_interval_ms / 1000)
            (
                wall_ms,
                cpu_ms,
                current,
                peak,
                _,
                _,
                _,
            ) = benchmark._run_tick_with_timeout(process, connection, timeout_ms)
            wall_samples.append(wall_ms)
            cpu_samples.append(cpu_ms)
            memory_current = current
            memory_peak = max(memory_peak, peak)
    finally:
        benchmark._stop_isolated_process(process, connection)
    return {
        "tick_wall_metrics_ms": benchmark.summarize_samples(wall_samples),
        "tick_cpu_metrics_ms": benchmark.summarize_samples(cpu_samples),
        "tick_wall_samples_ms": wall_samples,
        "tick_cpu_samples_ms": cpu_samples,
        "python_memory_current_bytes": memory_current,
        "python_memory_peak_bytes": memory_peak,
    }


def _profile_report(profile_path):
    output = {}
    for sort_key in ("cumulative", "tottime"):
        stream = io.StringIO()
        pstats.Stats(str(profile_path), stream=stream).strip_dirs().sort_stats(
            sort_key
        ).print_stats(20)
        output[sort_key] = stream.getvalue()
    output["pyinstrument_available"] = (
        importlib.util.find_spec("pyinstrument") is not None
    )
    return output


def main():
    requested_trace = os.environ.get("P2P_TRACE_MEMORY", "both")
    if requested_trace not in {"0", "1", "both"}:
        raise ValueError("P2P_TRACE_MEMORY doit valoir 0, 1 ou both.")
    profile_enabled = os.environ.get("P2P_PROFILE", "0") == "1"
    scenario = benchmark._scenario_for_requested_client_count()
    os.environ["RPG_MAPS_FILE"] = str(ROOT / "test" / "fixtures" / "reference_world")
    tick_count = benchmark.SCENARIO["tick_count"]
    tick_interval_ms = benchmark.SCENARIO["tick_interval_ms"]
    timeout_ms = benchmark.SCENARIO["measurement_timeout_ms"]
    report = {
        "scenario_id": scenario["scenario_id"],
        "random_seed": scenario["random_seed"],
        "client_count": len(scenario["clients"]),
        "tick_count": tick_count,
        "tick_interval_ms": tick_interval_ms,
        "cpu_clock": "thread_time" if hasattr(time, "thread_time") else "process_time",
        "passes": {},
    }
    with tempfile.TemporaryDirectory(prefix="p2p-tracemalloc-diagnostic-") as temp:
        temp_dir = pathlib.Path(temp)
        base_database = temp_dir / "base.sqlite3"
        initial_game_time = _prepare_database(base_database, scenario)
        os.environ["P2P_DIAGNOSTIC_GAME_TIME"] = str(initial_game_time)
        targets = []
        if requested_trace in {"1", "both"}:
            targets.append(("tracemalloc_on", _traced_worker))
        if requested_trace in {"0", "both"}:
            targets.append(("tracemalloc_off", _untraced_worker))
        for name, target in targets:
            runs = []
            for iteration in range(1, 6):
                database_path = temp_dir / f"{name}-{iteration}.sqlite3"
                shutil.copy2(base_database, database_path)
                result = _run_pass(
                    target,
                    database_path,
                    tick_count,
                    tick_interval_ms,
                    timeout_ms,
                )
                result["simulation_state_sha256"] = _state_digest(
                    database_path, initial_game_time
                )
                result["iteration"] = iteration
                runs.append(result)
            hashes = {result["simulation_state_sha256"] for result in runs}
            if len(hashes) != 1:
                raise AssertionError(
                    f"Les cinq répétitions {name} n'ont pas le même état final."
                )
            cpu_samples = [
                sample
                for result in runs
                for sample in result["tick_cpu_samples_ms"]
            ]
            wall_samples = [
                sample
                for result in runs
                for sample in result["tick_wall_samples_ms"]
            ]
            report["passes"][name] = {
                "runs": runs,
                "aggregate": {
                    "run_count": len(runs),
                    "tick_cpu_metrics_ms": benchmark.summarize_samples(cpu_samples),
                    "tick_wall_metrics_ms": benchmark.summarize_samples(wall_samples),
                    "simulation_state_sha256": next(iter(hashes)),
                },
            }
        output = os.environ.get(
            "P2P_DIAGNOSTIC_OUTPUT", "p2p-native-tracemalloc-diagnostic.json"
        )
        pathlib.Path(output).write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        if profile_enabled:
            database_path = temp_dir / "profile.sqlite3"
            shutil.copy2(base_database, database_path)
            profile_path = temp_dir / "tick.prof"
            os.environ["P2P_PROFILE_OUTPUT"] = str(profile_path)
            _run_pass(
                _profiled_worker,
                database_path,
                tick_count,
                tick_interval_ms,
                timeout_ms,
            )
            report["profile_state_sha256"] = _state_digest(
                database_path, initial_game_time
            )
            report["cprofile"] = _profile_report(profile_path)
        state_hashes = [
            result["aggregate"]["simulation_state_sha256"]
            for result in report["passes"].values()
        ]
        if len(set(state_hashes)) > 1:
            raise AssertionError("Les passes de diagnostic ont divergé.")
        if profile_enabled and report["profile_state_sha256"] != state_hashes[0]:
            raise AssertionError("Le profilage a modifié l'état simulé.")
    output = os.environ.get(
        "P2P_DIAGNOSTIC_OUTPUT", "p2p-native-tracemalloc-diagnostic.json"
    )
    pathlib.Path(output).write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
