import json
import os
import pathlib
import signal
import time
import tracemalloc

import pytest

from scripts.performance_metrics import (
    environment_metadata,
    outcome_counts,
    summarize_samples,
)


def _run_tick_with_timeout(host, timeout_ms):
    if not hasattr(signal, "setitimer") or not hasattr(signal, "ITIMER_REAL"):
        raise RuntimeError("Le runner natif exige un watchdog SIGALRM disponible.")

    previous_handler = signal.getsignal(signal.SIGALRM)

    def timeout_handler(signum, frame):
        raise TimeoutError(f"host.tick() a dépassé {timeout_ms} ms.")

    previous_timer = signal.setitimer(signal.ITIMER_REAL, 0)
    signal.signal(signal.SIGALRM, timeout_handler)
    signal.setitimer(signal.ITIMER_REAL, timeout_ms / 1000)
    try:
        return host.tick()
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous_handler)
        if previous_timer[0] > 0:
            signal.setitimer(signal.ITIMER_REAL, *previous_timer)


def _write_native_failure_report(output, tick_index, wall_samples, cpu_samples, error):
    attempts = tick_index + 1
    successful = len(wall_samples)
    timed_out = isinstance(error, TimeoutError)
    report = {
        "metadata": environment_metadata(
            SCENARIO["scenario_id"],
            {
                "random_seed": SCENARIO["random_seed"],
                "actions": SCENARIO["actions"],
                "client_count": len(SCENARIO["clients"]),
                "tick_count": SCENARIO["tick_count"],
                "tick_interval_ms": SCENARIO["tick_interval_ms"],
                "measurement_timeout_ms": SCENARIO["measurement_timeout_ms"],
            },
            len(wall_samples),
        ),
        "sample_count": len(wall_samples),
        "sample_outcomes": outcome_counts(
            attempts,
            successful,
            attempts - successful,
            incomplete=0 if timed_out else attempts - successful,
            timeouts=1 if timed_out else 0,
        ),
        "tick_wall_metrics_ms": summarize_samples(wall_samples),
        "tick_cpu_metrics_ms": summarize_samples(cpu_samples),
        "runtime": "native-python",
        "scenario_id": SCENARIO["scenario_id"],
        "actions": SCENARIO["actions"],
        "random_seed": SCENARIO["random_seed"],
        "client_count": len(SCENARIO["clients"]),
        "tick_count": successful,
        "attempted_tick_count": attempts,
        "comparison_valid": False,
        "error": {"type": type(error).__name__, "message": str(error)},
        "performance_budget": {
            "met": False,
            "violations": ["benchmark_incomplete"],
        },
    }
    pathlib.Path(output).write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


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

    first, second = SCENARIO["clients"]
    assert SCENARIO["actions"] == [
        "create:first",
        "join:second",
        "tutorial:first:field_mode=true",
    ]
    register_started = time.perf_counter()
    database_path = tmp_path / "p2p-host.sqlite3"
    host = P2PHostRuntime(database_path=database_path, living_world=True)
    try:
        host.register(
            first["client_id"],
            first["name"],
            first["class_name"],
            first["resume_token"],
        )
        register_latency_ms = (time.perf_counter() - register_started) * 1000
        host.register(
            second["client_id"],
            second["name"],
            second["class_name"],
            second["resume_token"],
        )
        create_started = time.perf_counter()
        created = host.command(first["client_id"], "benchmark-create", "create", {})
        create_latency_ms = (time.perf_counter() - create_started) * 1000
        session_id = created["session"]["id"]
        joined = host.command(
            second["client_id"],
            "benchmark-join",
            "join",
            {"invite": created["invite"]},
        )
        assert len(joined["session"]["players"]) == 2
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
        second_view = host.state(second["client_id"], session_id)
        assert first_view["revision"] == second_view["revision"]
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
                try:
                    advanced = _run_tick_with_timeout(
                        host, SCENARIO["measurement_timeout_ms"]
                    )
                    if advanced is not True:
                        raise RuntimeError("host.tick() n'a pas avancé la simulation.")
                except Exception as error:
                    output = os.environ.get("P2P_BENCHMARK_OUTPUT")
                    if output:
                        _write_native_failure_report(
                            output, len(wall_samples), wall_samples, cpu_samples, error
                        )
                    raise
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
        resumed_second = host.resume(
            second["client_id"],
            second["resume_token"],
            second["next_resume_token"],
            session_id,
        )
        assert resumed_first["state"]["revision"] == resumed_second["state"]["revision"]
        assert resumed_first["state"]["revision"] == final_revision
        restored_first = host.state(first["client_id"], session_id)
        restored_second = host.state(second["client_id"], session_id)
        assert restored_first["revision"] == restored_second["revision"]
        assert restored_first["revision"] == resumed_first["state"]["revision"]
        wall_samples.sort()
        cpu_samples.sort()
        wall_metrics = summarize_samples(wall_samples)
        cpu_metrics = summarize_samples(cpu_samples)
        sample_outcomes = outcome_counts(
            SCENARIO["tick_count"],
            len(wall_samples),
            SCENARIO["tick_count"] - len(wall_samples),
        )
        wall_p95_ms = wall_metrics["p95"]
        cpu_p95_ms = cpu_metrics["p95"]
        record_property("native_register_latency_ms", round(register_latency_ms, 2))
        record_property("native_create_latency_ms", round(create_latency_ms, 2))
        record_property("native_resume_latency_ms", round(resume_latency_ms, 2))
        record_property("native_tick_wall_p95_ms", round(wall_p95_ms, 2))
        record_property("native_tick_cpu_p95_ms", round(cpu_p95_ms, 2))
        record_property("native_python_memory_current_bytes", memory_current)
        record_property("native_python_memory_peak_bytes", memory_peak)
        report = {
            "metadata": environment_metadata(
                SCENARIO["scenario_id"],
                {
                    "random_seed": SCENARIO["random_seed"],
                    "actions": SCENARIO["actions"],
                    "client_count": len(SCENARIO["clients"]),
                    "tick_count": SCENARIO["tick_count"],
                    "tick_interval_ms": SCENARIO["tick_interval_ms"],
                    "measurement_timeout_ms": SCENARIO["measurement_timeout_ms"],
                    "max_tick_cpu_ms": SCENARIO["max_tick_cpu_ms"],
                    "max_python_memory_bytes": SCENARIO["max_python_memory_bytes"],
                },
                len(wall_samples),
            ),
            "sample_outcomes": sample_outcomes,
            "sample_count": len(wall_samples),
            "tick_wall_metrics_ms": wall_metrics,
            "tick_cpu_metrics_ms": cpu_metrics,
            "performance_budget": {
                "metric": "tick_cpu_p95_ms",
                "value_ms": cpu_p95_ms,
                "limit_ms": SCENARIO["max_tick_cpu_ms"],
                "met": cpu_p95_ms < SCENARIO["max_tick_cpu_ms"],
            },
            "runtime": "native-python",
            "random_seed": SCENARIO["random_seed"],
            "entity_count": entity_count,
            "entity_counts": entity_counts[0],
            "session_count": session_count,
            "simulation_diagnostics": simulation_diagnostics[0],
            "initial_revision": initial_revision,
            "scenario_id": SCENARIO["scenario_id"],
            "actions": SCENARIO["actions"],
            "client_count": len(SCENARIO["clients"]),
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


@pytest.mark.performance
@pytest.mark.skipif(not hasattr(signal, "setitimer"), reason="SIGALRM indisponible")
def test_native_tick_watchdog_interrupts_a_blocking_tick():
    class BlockingHost:
        def tick(self):
            time.sleep(0.2)

    with pytest.raises(TimeoutError, match="host.tick"):
        _run_tick_with_timeout(BlockingHost(), 20)


@pytest.mark.performance
def test_native_tick_failure_writes_partial_json_with_counters(tmp_path):
    output = tmp_path / "native-partial.json"
    error = TimeoutError("tick timeout")

    _write_native_failure_report(output, 0, [], [], error)

    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["sample_outcomes"] == {
        "attempts": 1,
        "successful": 0,
        "failed": 1,
        "incomplete": 0,
        "timeouts": 1,
        "failure_rate": 1.0,
    }
    assert report["sample_count"] == 0
    assert report["tick_wall_metrics_ms"]["p95"] is None
    assert report["tick_cpu_metrics_ms"]["sample_count"] == 0
    assert report["performance_budget"]["met"] is False
    assert report["error"]["message"] == "tick timeout"
