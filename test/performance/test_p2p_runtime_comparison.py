import json
import sys

import pytest

from scripts.compare_p2p_runtimes import compare_reports, main


@pytest.fixture
def scenario():
    return {
        "scenario_id": "shared",
        "random_seed": 20261213,
        "entity_count": 8,
        "actions": [
            "create:first",
            "join:second",
            "tutorial:first:field_mode=true",
        ],
        "clients": [{}, {}],
        "tick_count": 2,
        "tick_interval_ms": 200,
        "max_tick_cpu_ms": 100,
        "max_python_memory_bytes": 1024,
        "max_startup_ms": 1000,
        "max_create_ms": 200,
        "max_wasm_heap_bytes": 64 * 1024 * 1024,
    }


@pytest.fixture
def reports():
    return (
        {
            "runtime": "native-python",
            "scenario_id": "shared",
            "random_seed": 20261213,
            "entity_count": 8,
            "entity_counts": {"characters": 2, "mobs": 6},
            "session_count": 1,
            "simulation_diagnostics": {
                "position": "clearing",
                "step": "first_fight",
                "levels": [1, 1],
                "rng_state": 20261213,
                "spawner_count": 3,
            },
            "actions": [
                "create:first",
                "join:second",
                "tutorial:first:field_mode=true",
            ],
            "client_count": 2,
            "tick_count": 2,
            "tick_interval_ms": 200,
            "tick_wall_samples_ms": [10.0, 12.0],
            "tick_cpu_samples_ms": [2.0, 3.0],
            "cpu_clock": "thread_time",
            "python_memory_peak_bytes": 400,
            "initial_revision": 2,
            "final_revision": 4,
            "register_latency_ms": 10,
            "create_latency_ms": 2,
            "resume_latency_ms": 12,
        },
        {
            "runtime": "pyodide-sharedworker",
            "browser": "chromium",
            "scenarioId": "shared",
            "randomSeed": 20261213,
            "entityCount": 8,
            "entityCounts": {"characters": 2, "mobs": 6},
            "sessionCount": 1,
            "simulationDiagnostics": {
                "position": "clearing",
                "step": "first_fight",
                "levels": "[1, 1]",
                "rng_state": "20261213",
                "spawner_count": 3,
            },
            "actions": [
                "create:first",
                "join:second",
                "tutorial:first:field_mode=true",
            ],
            "clientCount": 2,
            "tickCount": 2,
            "tickIntervalMs": 200,
            "tickWallSamplesMs": [20.0, 22.0],
            "tickCpuSamplesMs": [4.0, 5.0],
            "cpuClock": "process_time",
            "pythonMemoryPeakBytes": 600,
            "initialRevision": 2,
            "finalRevision": 4,
            "registerLatencyMs": 20,
            "createLatencyMs": 3,
            "resumeLatencyMs": 30,
            "wasmHeapBytes": 32 * 1024 * 1024,
        },
    )


def test_runtime_comparison_requires_identical_scenario_and_reports_ratios(
    scenario, reports
):
    result = compare_reports(scenario, *reports)

    assert result["same_scenario"] is True
    assert result["native_python"]["tick_wall_p95_ms"] == 12
    assert result["pyodide_sharedworker"]["tick_wall_p95_ms"] == 22
    assert result["pyodide_over_native"]["tick_wall_p95_ratio"] == pytest.approx(
        22 / 12, rel=1e-4
    )
    assert result["pyodide_over_native"]["python_memory_peak_ratio"] == 1.5


def test_runtime_comparison_rejects_a_different_scenario(scenario, reports):
    reports[1]["scenarioId"] = "different"

    with pytest.raises(ValueError, match="scénario P2P partagé"):
        compare_reports(scenario, *reports)


def test_runtime_comparison_rejects_incomplete_tick_samples(scenario, reports):
    reports[0]["tick_wall_samples_ms"].pop()

    with pytest.raises(ValueError, match="Nombre d'échantillons incorrect"):
        compare_reports(scenario, *reports)


def test_runtime_comparison_enforces_the_cpu_budget(scenario, reports):
    reports[1]["tickCpuSamplesMs"] = [101.0, 102.0]

    with pytest.raises(ValueError, match="p95 CPU par session dépasse"):
        compare_reports(scenario, *reports)


def test_runtime_comparison_reports_wall_jitter_without_failing(scenario, reports):
    reports[1]["tickWallSamplesMs"] = [400.0, 450.0]

    result = compare_reports(scenario, *reports)

    assert result["pyodide_sharedworker"]["tick_wall_p95_ms"] == 450


def test_runtime_comparison_rejects_ticks_without_simulation_progress(
    scenario, reports
):
    reports[1]["finalRevision"] = reports[1]["initialRevision"]

    with pytest.raises(ValueError, match="même nombre de ticks"):
        compare_reports(scenario, *reports)


def test_runtime_comparison_enforces_startup_and_wasm_heap_budgets(scenario, reports):
    reports[1]["wasmHeapBytes"] = scenario["max_wasm_heap_bytes"]

    with pytest.raises(ValueError, match="tas WebAssembly"):
        compare_reports(scenario, *reports)


def test_runtime_comparison_enforces_the_startup_budget(scenario, reports):
    reports[1]["resumeLatencyMs"] = scenario["max_startup_ms"]

    with pytest.raises(ValueError, match="démarrage ou la reprise"):
        compare_reports(scenario, *reports)


def test_runtime_comparison_rejects_different_entity_counts(scenario, reports):
    reports[1]["entityCount"] += 1

    with pytest.raises(ValueError, match="nombre d'entités diffère"):
        compare_reports(scenario, *reports)


def test_runtime_comparison_rejects_different_session_counts(scenario, reports):
    reports[1]["sessionCount"] += 1

    with pytest.raises(ValueError, match="nombre de sessions diffère"):
        compare_reports(scenario, *reports)


def test_runtime_comparison_rejects_divergent_simulation_state(scenario, reports):
    reports[1]["simulationDiagnostics"]["step"] = "second_fight"

    with pytest.raises(ValueError, match="état de simulation diverge"):
        compare_reports(scenario, *reports)


def test_runtime_comparison_requires_simulation_diagnostics(scenario, reports):
    reports[1].pop("simulationDiagnostics")

    with pytest.raises(ValueError, match="Diagnostics de simulation absents"):
        compare_reports(scenario, *reports)


def test_runtime_comparison_writes_valid_json(tmp_path, scenario, reports, monkeypatch):
    scenario_path = tmp_path / "scenario.json"
    native_path = tmp_path / "native.json"
    pyodide_path = tmp_path / "pyodide.json"
    output_path = tmp_path / "comparison.json"
    scenario_path.write_text(json.dumps(scenario), encoding="utf-8")
    native_path.write_text(json.dumps(reports[0]), encoding="utf-8")
    pyodide_path.write_text(json.dumps(reports[1]), encoding="utf-8")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "compare_p2p_runtimes.py",
            "--native",
            str(native_path),
            "--pyodide",
            str(pyodide_path),
            "--scenario",
            str(scenario_path),
            "--output",
            str(output_path),
        ],
    )

    main()

    result = json.loads(output_path.read_text(encoding="utf-8"))
    assert result["same_simulation_diagnostics"] is True
