import json
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.compare_p2p_runtimes import compare_reports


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
    assert result["native_python"]["tick_wall_metrics_ms"]["p50"] == 10
    assert result["native_python"]["tick_wall_metrics_ms"]["p99"] == 12
    assert result["native_python"]["tick_wall_metrics_ms"]["population_stddev"] == 1
    assert result["pyodide_sharedworker"]["tick_wall_metrics_ms"]["p50"] == 20
    assert result["pyodide_sharedworker"]["tick_wall_metrics_ms"]["p99"] == 22
    assert result["sample_outcomes"]["successful"] == 4
    assert result["sample_outcomes"]["failed"] == 0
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


def test_runtime_comparison_reports_cpu_budget_failure(scenario, reports):
    reports[1]["tickCpuSamplesMs"] = [101.0, 102.0]

    result = compare_reports(scenario, *reports)

    assert result["performance_budget"]["met"] is False
    assert "pyodide_tick_cpu_p95_ms" in result["performance_budget"]["violations"]
    assert result["pyodide_sharedworker"]["tick_cpu_p95_ms"] == 102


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


def test_runtime_comparison_reports_wasm_heap_budget_failure(scenario, reports):
    reports[1]["wasmHeapBytes"] = scenario["max_wasm_heap_bytes"]

    result = compare_reports(scenario, *reports)

    assert result["performance_budget"]["met"] is False
    assert "wasm_heap_bytes" in result["performance_budget"]["violations"]


def test_runtime_comparison_reports_startup_budget_failure(scenario, reports):
    reports[1]["resumeLatencyMs"] = scenario["max_startup_ms"]

    result = compare_reports(scenario, *reports)

    assert result["performance_budget"]["met"] is False
    assert "pyodide_resume_latency_ms" in result["performance_budget"]["violations"]


def test_runtime_comparison_rejects_different_entity_counts(scenario, reports):
    reports[1]["entityCount"] += 1

    with pytest.raises(ValueError, match="nombre d'entités diffère"):
        compare_reports(scenario, *reports)


def test_runtime_comparison_rejects_different_session_counts(scenario, reports):
    reports[1]["sessionCount"] += 1

    with pytest.raises(ValueError, match="nombre de sessions diffère"):
        compare_reports(scenario, *reports)


def test_comparison_cli_writes_parseable_json(tmp_path, scenario, reports):
    root = Path(__file__).resolve().parents[2]
    native_path = tmp_path / "native.json"
    pyodide_path = tmp_path / "pyodide.json"
    scenario_path = tmp_path / "scenario.json"
    output_path = tmp_path / "comparison.json"
    native_path.write_text(json.dumps(reports[0]), encoding="utf-8")
    pyodide_path.write_text(json.dumps(reports[1]), encoding="utf-8")
    scenario_path.write_text(json.dumps(scenario), encoding="utf-8")

    subprocess.run(
        [
            sys.executable,
            str(root / "scripts" / "compare_p2p_runtimes.py"),
            "--native",
            str(native_path),
            "--pyodide",
            str(pyodide_path),
            "--scenario",
            str(scenario_path),
            "--output",
            str(output_path),
        ],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )

    result = json.loads(output_path.read_text(encoding="utf-8"))
    assert result["same_scenario"] is True
    assert result["sample_outcomes"]["successful"] == 4
    assert result["performance_budget"]["met"] is True


def test_comparison_cli_keeps_json_when_budget_is_exceeded(tmp_path, scenario, reports):
    root = Path(__file__).resolve().parents[2]
    native_path = tmp_path / "native.json"
    pyodide_path = tmp_path / "pyodide.json"
    scenario_path = tmp_path / "scenario.json"
    output_path = tmp_path / "comparison.json"
    reports[1]["tickCpuSamplesMs"] = [101.0, 102.0]
    native_path.write_text(json.dumps(reports[0]), encoding="utf-8")
    pyodide_path.write_text(json.dumps(reports[1]), encoding="utf-8")
    scenario_path.write_text(json.dumps(scenario), encoding="utf-8")

    result = subprocess.run(
        [
            sys.executable,
            str(root / "scripts" / "compare_p2p_runtimes.py"),
            "--native",
            str(native_path),
            "--pyodide",
            str(pyodide_path),
            "--scenario",
            str(scenario_path),
            "--output",
            str(output_path),
        ],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )

    report = json.loads(output_path.read_text(encoding="utf-8"))
    assert result.returncode != 0
    assert report["performance_budget"]["met"] is False
    assert report["pyodide_sharedworker"]["tick_cpu_p95_ms"] == 102


@pytest.mark.performance
def test_comparison_cli_writes_partial_report_before_rejecting_incomplete_samples(
    tmp_path, scenario, reports
):
    root = Path(__file__).resolve().parents[2]
    native_path = tmp_path / "native.json"
    pyodide_path = tmp_path / "pyodide.json"
    scenario_path = tmp_path / "scenario.json"
    output_path = tmp_path / "comparison-partial.json"
    reports[0]["tick_wall_samples_ms"].pop()
    native_path.write_text(json.dumps(reports[0]), encoding="utf-8")
    pyodide_path.write_text(json.dumps(reports[1]), encoding="utf-8")
    scenario_path.write_text(json.dumps(scenario), encoding="utf-8")

    result = subprocess.run(
        [
            sys.executable,
            str(root / "scripts" / "compare_p2p_runtimes.py"),
            "--native",
            str(native_path),
            "--pyodide",
            str(pyodide_path),
            "--scenario",
            str(scenario_path),
            "--output",
            str(output_path),
        ],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )

    report = json.loads(output_path.read_text(encoding="utf-8"))
    assert result.returncode != 0
    assert report["comparison_valid"] is False
    assert report["performance_budget"]["met"] is False
    assert report["sample_outcomes"]["attempts"] == 4
    assert report["sample_outcomes"]["successful"] == 3
    assert report["sample_outcomes"]["failed"] == 1
    assert report["sample_outcomes"]["incomplete"] == 1
    assert report["sample_count"] == 3
    assert report["native_python"]["tick_wall_metrics_ms"]["sample_count"] == 1


@pytest.mark.performance
def test_comparison_cli_writes_null_statistics_when_no_samples_exist(
    tmp_path, scenario, reports
):
    root = Path(__file__).resolve().parents[2]
    native_path = tmp_path / "native.json"
    pyodide_path = tmp_path / "pyodide.json"
    scenario_path = tmp_path / "scenario.json"
    output_path = tmp_path / "comparison-empty.json"
    reports[0]["tick_wall_samples_ms"] = []
    reports[0]["tick_cpu_samples_ms"] = []
    reports[1]["tickWallSamplesMs"] = []
    reports[1]["tickCpuSamplesMs"] = []
    native_path.write_text(json.dumps(reports[0]), encoding="utf-8")
    pyodide_path.write_text(json.dumps(reports[1]), encoding="utf-8")
    scenario_path.write_text(json.dumps(scenario), encoding="utf-8")

    result = subprocess.run(
        [
            sys.executable,
            str(root / "scripts" / "compare_p2p_runtimes.py"),
            "--native",
            str(native_path),
            "--pyodide",
            str(pyodide_path),
            "--scenario",
            str(scenario_path),
            "--output",
            str(output_path),
        ],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )

    report = json.loads(output_path.read_text(encoding="utf-8"))
    assert result.returncode != 0
    assert report["sample_count"] == 0
    assert report["native_python"]["tick_wall_metrics_ms"]["p95"] is None
    assert report["pyodide_sharedworker"]["tick_cpu_metrics_ms"]["sample_count"] == 0
    assert report["performance_budget"]["met"] is False


@pytest.mark.performance
def test_comparison_cli_writes_diagnostic_when_a_source_report_is_missing(
    tmp_path, scenario, reports
):
    root = Path(__file__).resolve().parents[2]
    missing_native_path = tmp_path / "missing-native.json"
    pyodide_path = tmp_path / "pyodide.json"
    scenario_path = tmp_path / "scenario.json"
    output_path = tmp_path / "comparison-missing.json"
    pyodide_path.write_text(json.dumps(reports[1]), encoding="utf-8")
    scenario_path.write_text(json.dumps(scenario), encoding="utf-8")

    result = subprocess.run(
        [
            sys.executable,
            str(root / "scripts" / "compare_p2p_runtimes.py"),
            "--native",
            str(missing_native_path),
            "--pyodide",
            str(pyodide_path),
            "--scenario",
            str(scenario_path),
            "--output",
            str(output_path),
        ],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )

    report = json.loads(output_path.read_text(encoding="utf-8"))
    assert result.returncode != 0
    assert report["comparison_valid"] is False
    assert report["sample_outcomes"]["attempts"] == 4
    assert report["sample_outcomes"]["successful"] == 2
    assert report["sample_outcomes"]["failed"] == 2
    assert report["sample_outcomes"]["incomplete"] == 2
    assert "Rapport natif illisible" in report["error"]["message"]


@pytest.mark.performance
def test_runtime_comparison_rejects_reports_with_failed_tick_outcomes(
    scenario, reports
):
    reports[0]["sample_outcomes"] = {
        "attempts": 2,
        "successful": 1,
        "failed": 1,
        "incomplete": 1,
        "timeouts": 0,
    }

    with pytest.raises(ValueError, match="ticks échoués ou incomplets"):
        compare_reports(scenario, *reports)


@pytest.mark.performance
def test_comparison_cli_preserves_pyodide_timeout_counters(tmp_path, scenario, reports):
    root = Path(__file__).resolve().parents[2]
    native_path = tmp_path / "native.json"
    pyodide_path = tmp_path / "pyodide.json"
    scenario_path = tmp_path / "scenario.json"
    output_path = tmp_path / "comparison-timeout.json"
    reports[1]["tickWallSamplesMs"].pop()
    reports[1]["tickCpuSamplesMs"].pop()
    reports[1]["sample_outcomes"] = {
        "attempts": 2,
        "successful": 1,
        "failed": 1,
        "incomplete": 0,
        "timeouts": 1,
    }
    native_path.write_text(json.dumps(reports[0]), encoding="utf-8")
    pyodide_path.write_text(json.dumps(reports[1]), encoding="utf-8")
    scenario_path.write_text(json.dumps(scenario), encoding="utf-8")

    result = subprocess.run(
        [
            sys.executable,
            str(root / "scripts" / "compare_p2p_runtimes.py"),
            "--native",
            str(native_path),
            "--pyodide",
            str(pyodide_path),
            "--scenario",
            str(scenario_path),
            "--output",
            str(output_path),
        ],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )

    report = json.loads(output_path.read_text(encoding="utf-8"))
    assert result.returncode != 0
    assert report["sample_outcomes"]["attempts"] == 4
    assert report["sample_outcomes"]["successful"] == 3
    assert report["sample_outcomes"]["failed"] == 1
    assert report["sample_outcomes"]["timeouts"] == 1
    assert report["sample_outcomes"]["incomplete"] == 0
    assert report["performance_budget"]["met"] is False



@pytest.mark.performance
def test_runtime_comparison_rejects_source_reports_marked_invalid(
    scenario, reports
):
    reports[0]["comparison_valid"] = False
    reports[0]["error"] = {
        "type": "TimeoutError",
        "message": "le processus enfant n'a pas terminé",
    }

    with pytest.raises(ValueError, match="signale une erreur"):
        compare_reports(scenario, *reports)
