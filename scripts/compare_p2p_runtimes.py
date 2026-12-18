import argparse
import json
import math
import os
from pathlib import Path

if __package__:
    from .performance_metrics import (
        environment_metadata,
        nearest_rank,
        outcome_counts,
        summarize_samples,
    )
else:
    from performance_metrics import (
        environment_metadata,
        nearest_rank,
        outcome_counts,
        summarize_samples,
    )


def _value(report, snake, camel=None):
    if snake in report:
        return report[snake]
    return report.get(camel or snake)


def _samples(report, snake, camel):
    values = _value(report, snake, camel)
    if not isinstance(values, list) or not values:
        raise ValueError(f"Mesures absentes : {snake}")
    if any(
        type(value) not in (int, float) or not math.isfinite(value) or value < 0
        for value in values
    ):
        raise ValueError(f"Mesures invalides : {snake}")
    return values


def _p95(values):
    return nearest_rank(values, 95)


def compare_reports(scenario, native, pyodide):
    expected = {
        "scenario_id": scenario["scenario_id"],
        "actions": scenario["actions"],
        "random_seed": scenario["random_seed"],
        "client_count": len(scenario["clients"]),
        "tick_count": scenario["tick_count"],
        "tick_interval_ms": scenario["tick_interval_ms"],
    }
    native_actual = {
        "scenario_id": native.get("scenario_id"),
        "actions": native.get("actions"),
        "random_seed": native.get("random_seed"),
        "client_count": native.get("client_count"),
        "tick_count": native.get("tick_count"),
        "tick_interval_ms": native.get("tick_interval_ms"),
    }
    pyodide_actual = {
        "scenario_id": pyodide.get("scenarioId"),
        "actions": pyodide.get("actions"),
        "random_seed": pyodide.get("randomSeed"),
        "client_count": pyodide.get("clientCount"),
        "tick_count": pyodide.get("tickCount"),
        "tick_interval_ms": pyodide.get("tickIntervalMs"),
    }
    if native_actual != expected or pyodide_actual != expected:
        raise ValueError(
            "Les deux mesures ne correspondent pas au scénario P2P partagé."
        )
    if (
        native.get("runtime") != "native-python"
        or pyodide.get("runtime") != "pyodide-sharedworker"
    ):
        raise ValueError("Identifiant de runtime invalide.")
    for label, report in (
        ("Python natif", native),
        ("Pyodide", pyodide),
    ):
        if report.get("comparison_valid") is False or report.get("error"):
            raise ValueError(
                f"Le rapport {label} signale une erreur ou une comparaison invalide."
            )
        outcomes = report.get("sample_outcomes")
        if outcomes is None:
            outcomes = report.get("sampleOutcomes")
        if outcomes is not None:
            if not isinstance(outcomes, dict):
                raise ValueError(f"Compteurs invalides : {label}")
            expected_outcomes = {
                "attempts": scenario["tick_count"],
                "successful": scenario["tick_count"],
                "failed": 0,
                "incomplete": 0,
                "timeouts": 0,
            }
            if any(
                outcomes.get(key) != value for key, value in expected_outcomes.items()
            ):
                raise ValueError(
                    f"Le rapport contient des ticks échoués ou incomplets : {label}"
                )
        declared_count = report.get("sample_count")
        if declared_count is not None and declared_count != scenario["tick_count"]:
            raise ValueError(f"sample_count incohérent : {label}")
    native_progress = (
        native.get("initial_revision"),
        native.get("final_revision"),
    )
    pyodide_progress = (
        pyodide.get("initialRevision"),
        pyodide.get("finalRevision"),
    )
    if any(type(value) is not int for value in (*native_progress, *pyodide_progress)):
        raise ValueError("Révisions de simulation absentes ou invalides.")
    if (
        native_progress[1] - native_progress[0] != scenario["tick_count"]
        or pyodide_progress[1] - pyodide_progress[0] != scenario["tick_count"]
    ):
        raise ValueError("Les runtimes n'ont pas exécuté le même nombre de ticks.")

    native_wall = _samples(native, "tick_wall_samples_ms", "tickWallSamplesMs")
    native_cpu = _samples(native, "tick_cpu_samples_ms", "tickCpuSamplesMs")
    pyodide_wall = _samples(pyodide, "tickWallSamplesMs", "tickWallSamplesMs")
    pyodide_cpu = _samples(pyodide, "tickCpuSamplesMs", "tickCpuSamplesMs")
    for label, values in (
        ("Python natif wall", native_wall),
        ("Python natif CPU", native_cpu),
        ("Pyodide wall", pyodide_wall),
        ("Pyodide CPU", pyodide_cpu),
    ):
        if len(values) != scenario["tick_count"]:
            raise ValueError(f"Nombre d'échantillons incorrect : {label}")

    native_startup = (
        native.get("register_latency_ms"),
        native.get("resume_latency_ms"),
    )
    pyodide_startup = (
        pyodide.get("registerLatencyMs"),
        pyodide.get("resumeLatencyMs"),
    )
    create_latencies = (
        native.get("create_latency_ms"),
        pyodide.get("createLatencyMs"),
    )
    startup_values = (*native_startup, *pyodide_startup, *create_latencies)
    if any(
        type(value) not in (int, float) or not math.isfinite(value) or value < 0
        for value in startup_values
    ):
        raise ValueError("Mesures de démarrage ou création absentes ou invalides.")
    wasm_heap = pyodide.get("wasmHeapBytes")
    if type(wasm_heap) is not int or wasm_heap <= 0:
        raise ValueError("Mesure du tas WebAssembly absente ou invalide.")

    native_entity_count = native.get("entity_count")
    pyodide_entity_count = pyodide.get("entityCount")
    native_entity_counts = native.get("entity_counts")
    pyodide_entity_counts = pyodide.get("entityCounts")
    if (
        not isinstance(native_entity_counts, dict)
        or not isinstance(pyodide_entity_counts, dict)
        or native_entity_counts != pyodide_entity_counts
    ):
        raise ValueError(
            "La répartition des entités diffère entre les runtimes : "
            f"{native_entity_counts!r} != {pyodide_entity_counts!r}"
        )
    if (
        type(native_entity_count) is not int
        or type(pyodide_entity_count) is not int
        or native_entity_count <= 0
        or pyodide_entity_count <= 0
        or native_entity_count != pyodide_entity_count
    ):
        raise ValueError("Le nombre d'entités diffère entre les runtimes.")
    native_session_count = native.get("session_count")
    pyodide_session_count = pyodide.get("sessionCount")
    if (
        type(native_session_count) is not int
        or type(pyodide_session_count) is not int
        or native_session_count <= 0
        or pyodide_session_count <= 0
        or native_session_count != pyodide_session_count
    ):
        raise ValueError("Le nombre de sessions diffère entre les runtimes.")
    native_memory = native.get("python_memory_peak_bytes")
    pyodide_memory = pyodide.get("pythonMemoryPeakBytes")
    if any(
        type(value) is not int or value <= 0
        for value in (native_memory, pyodide_memory)
    ):
        raise ValueError("Mesure mémoire Python absente ou invalide.")
    native_wall_metrics = summarize_samples(native_wall)
    native_cpu_metrics = summarize_samples(native_cpu)
    pyodide_wall_metrics = summarize_samples(pyodide_wall)
    pyodide_cpu_metrics = summarize_samples(pyodide_cpu)
    native_wall_p95 = native_wall_metrics["p95"]
    native_cpu_p95 = native_cpu_metrics["p95"]
    pyodide_wall_p95 = pyodide_wall_metrics["p95"]
    pyodide_cpu_p95 = pyodide_cpu_metrics["p95"]
    limits = {
        "tick_cpu_ms": scenario["max_tick_cpu_ms"],
        "python_memory_bytes": scenario["max_python_memory_bytes"],
        "startup_ms": scenario["max_startup_ms"],
        "create_ms": scenario["max_create_ms"],
        "wasm_heap_bytes": scenario["max_wasm_heap_bytes"],
    }
    measured = {
        "metadata": environment_metadata(
            scenario["scenario_id"],
            expected,
            len(native_wall) + len(pyodide_wall),
        ),
        "sample_outcomes": outcome_counts(
            len(native_wall) + len(pyodide_wall),
            len(native_wall) + len(pyodide_wall),
            0,
        ),
        "sample_count": len(native_wall) + len(pyodide_wall),
        "native_python": {
            "register_latency_ms": round(native_startup[0], 4),
            "create_latency_ms": round(create_latencies[0], 4),
            "resume_latency_ms": round(native_startup[1], 4),
            "session_count": native_session_count,
            "entity_count": native_entity_count,
            "tick_cpu_p95_per_session_ms": round(
                native_cpu_p95 / native_session_count, 4
            ),
            "tick_cpu_p95_per_entity_ms": round(
                native_cpu_p95 / native_entity_count, 4
            ),
            "initial_revision": native_progress[0],
            "final_revision": native_progress[1],
            "tick_wall_p95_ms": round(native_wall_p95, 4),
            "tick_cpu_p95_ms": round(native_cpu_p95, 4),
            "tick_wall_metrics_ms": native_wall_metrics,
            "tick_cpu_metrics_ms": native_cpu_metrics,
            "cpu_clock": native.get("cpu_clock"),
            "python_memory_peak_bytes": native_memory,
        },
        "pyodide_sharedworker": {
            "browser": pyodide.get("browser"),
            "register_latency_ms": round(pyodide_startup[0], 4),
            "create_latency_ms": round(create_latencies[1], 4),
            "resume_latency_ms": round(pyodide_startup[1], 4),
            "session_count": pyodide_session_count,
            "entity_count": pyodide_entity_count,
            "tick_cpu_p95_per_session_ms": round(
                pyodide_cpu_p95 / pyodide_session_count, 4
            ),
            "tick_cpu_p95_per_entity_ms": round(
                pyodide_cpu_p95 / pyodide_entity_count, 4
            ),
            "initial_revision": pyodide_progress[0],
            "final_revision": pyodide_progress[1],
            "tick_wall_p95_ms": round(pyodide_wall_p95, 4),
            "tick_cpu_p95_ms": round(pyodide_cpu_p95, 4),
            "tick_wall_metrics_ms": pyodide_wall_metrics,
            "tick_cpu_metrics_ms": pyodide_cpu_metrics,
            "cpu_clock": pyodide.get("cpuClock"),
            "python_memory_peak_bytes": pyodide_memory,
            "wasm_heap_bytes": wasm_heap,
        },
        "pyodide_over_native": {
            "tick_wall_p95_ratio": round(pyodide_wall_p95 / native_wall_p95, 4)
            if native_wall_p95
            else None,
            "tick_cpu_p95_ratio": round(pyodide_cpu_p95 / native_cpu_p95, 4)
            if native_cpu_p95
            else None,
            "python_memory_peak_ratio": round(pyodide_memory / native_memory, 4),
        },
        "limits": limits,
        "same_scenario": True,
    }
    budget_results = {
        "native_tick_cpu_p95_ms": {
            "value": native_cpu_p95,
            "limit": limits["tick_cpu_ms"],
            "met": native_cpu_p95 < limits["tick_cpu_ms"],
        },
        "pyodide_tick_cpu_p95_ms": {
            "value": pyodide_cpu_p95,
            "limit": limits["tick_cpu_ms"],
            "met": pyodide_cpu_p95 < limits["tick_cpu_ms"],
        },
        "native_python_memory_peak_bytes": {
            "value": native_memory,
            "limit": limits["python_memory_bytes"],
            "met": native_memory < limits["python_memory_bytes"],
        },
        "pyodide_python_memory_peak_bytes": {
            "value": pyodide_memory,
            "limit": limits["python_memory_bytes"],
            "met": pyodide_memory < limits["python_memory_bytes"],
        },
        "native_register_latency_ms": {
            "value": native_startup[0],
            "limit": limits["startup_ms"],
            "met": native_startup[0] < limits["startup_ms"],
        },
        "native_resume_latency_ms": {
            "value": native_startup[1],
            "limit": limits["startup_ms"],
            "met": native_startup[1] < limits["startup_ms"],
        },
        "pyodide_register_latency_ms": {
            "value": pyodide_startup[0],
            "limit": limits["startup_ms"],
            "met": pyodide_startup[0] < limits["startup_ms"],
        },
        "pyodide_resume_latency_ms": {
            "value": pyodide_startup[1],
            "limit": limits["startup_ms"],
            "met": pyodide_startup[1] < limits["startup_ms"],
        },
        "native_create_latency_ms": {
            "value": create_latencies[0],
            "limit": limits["create_ms"],
            "met": create_latencies[0] < limits["create_ms"],
        },
        "pyodide_create_latency_ms": {
            "value": create_latencies[1],
            "limit": limits["create_ms"],
            "met": create_latencies[1] < limits["create_ms"],
        },
        "wasm_heap_bytes": {
            "value": wasm_heap,
            "limit": limits["wasm_heap_bytes"],
            "met": wasm_heap < limits["wasm_heap_bytes"],
        },
    }
    violations = [name for name, result in budget_results.items() if not result["met"]]
    measured["performance_budget"] = {
        "met": not violations,
        "results": budget_results,
        "violations": violations,
    }
    return measured


def _partial_samples(report, snake, camel):
    values = _value(report, snake, camel)
    if not isinstance(values, list):
        return []
    return [
        value
        for value in values
        if type(value) in (int, float) and math.isfinite(value) and value >= 0
    ]


def _partial_outcomes(report, sample_count, expected_count):
    counts = report.get("sample_outcomes") or report.get("sampleOutcomes") or {}
    if not isinstance(counts, dict):
        counts = {}
    attempts = counts.get(
        "attempts", report.get("attempted_tick_count", expected_count)
    )
    successful = min(counts.get("successful", sample_count), sample_count)
    failed = counts.get("failed")
    incomplete = counts.get("incomplete")
    timeouts = counts.get("timeouts", 0)
    raw_values = (attempts, successful, timeouts)
    if any(type(value) is not int or value < 0 for value in raw_values):
        attempts = expected_count
        successful = min(sample_count, attempts)
        failed = attempts - successful
        incomplete = failed
        timeouts = 0
    else:
        attempts = max(attempts, successful)
        failed = max(
            counts.get("failed", 0)
            if type(counts.get("failed", 0)) is int and counts.get("failed", 0) >= 0
            else 0,
            attempts - successful,
        )
        incomplete = (
            incomplete
            if type(incomplete) is int and incomplete >= 0
            else max(0, failed - timeouts)
        )
        incomplete = min(incomplete, failed)
        timeouts = min(timeouts, failed - incomplete)
    return outcome_counts(attempts, successful, failed, incomplete, timeouts)


def incomplete_comparison_report(scenario, native, pyodide, error):
    native_wall = _partial_samples(native, "tick_wall_samples_ms", "tickWallSamplesMs")
    native_cpu = _partial_samples(native, "tick_cpu_samples_ms", "tickCpuSamplesMs")
    pyodide_wall = _partial_samples(pyodide, "tickWallSamplesMs", "tickWallSamplesMs")
    pyodide_cpu = _partial_samples(pyodide, "tickCpuSamplesMs", "tickCpuSamplesMs")
    native_count = min(len(native_wall), len(native_cpu))
    pyodide_count = min(len(pyodide_wall), len(pyodide_cpu))
    expected_count = scenario.get("tick_count", 0)
    native_outcomes = _partial_outcomes(native, native_count, expected_count)
    pyodide_outcomes = _partial_outcomes(pyodide, pyodide_count, expected_count)
    attempts = native_outcomes["attempts"] + pyodide_outcomes["attempts"]
    successful = native_outcomes["successful"] + pyodide_outcomes["successful"]
    failed = native_outcomes["failed"] + pyodide_outcomes["failed"]
    incomplete = native_outcomes["incomplete"] + pyodide_outcomes["incomplete"]
    timeouts = native_outcomes["timeouts"] + pyodide_outcomes["timeouts"]
    sample_count = native_count + pyodide_count
    return {
        "metadata": environment_metadata(
            scenario.get("scenario_id", "unknown"),
            {"expected_tick_count": scenario.get("tick_count")},
            sample_count,
        ),
        "sample_count": sample_count,
        "sample_outcomes": outcome_counts(
            attempts, successful, failed, incomplete=incomplete, timeouts=timeouts
        ),
        "native_python": {
            "tick_wall_metrics_ms": summarize_samples(native_wall),
            "tick_cpu_metrics_ms": summarize_samples(native_cpu),
        },
        "pyodide_sharedworker": {
            "tick_wall_metrics_ms": summarize_samples(pyodide_wall),
            "tick_cpu_metrics_ms": summarize_samples(pyodide_cpu),
        },
        "same_scenario": False,
        "comparison_valid": False,
        "error": {"type": type(error).__name__, "message": str(error)},
        "source_errors": {
            "native": native.get("error"),
            "pyodide": pyodide.get("error"),
        },
        "performance_budget": {
            "met": False,
            "violations": ["comparison_invalid_or_incomplete"],
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--native", required=True)
    parser.add_argument("--pyodide", required=True)
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    scenario = json.loads(Path(args.scenario).read_text(encoding="utf-8"))
    requested_count = int(os.environ.get("P2P_BENCHMARK_CLIENT_COUNT", "2"))
    if requested_count < 2 or requested_count % 2:
        raise ValueError("P2P_BENCHMARK_CLIENT_COUNT doit être un nombre pair >= 2.")
    scenario["clients"] = [
        scenario["clients"][index % len(scenario["clients"])]
        for index in range(requested_count)
    ]
    if requested_count != 2:
        scenario["scenario_id"] = (
            f"p2p-{requested_count}-clients-field-simulation-100-manual-ticks-v4"
        )
    native = {}
    pyodide = {}
    input_error = None
    try:
        loaded_native = json.loads(Path(args.native).read_text(encoding="utf-8"))
        if not isinstance(loaded_native, dict):
            raise ValueError("Le rapport natif doit être un objet JSON.")
        native = loaded_native
    except Exception as error:
        input_error = RuntimeError(
            f"Rapport natif illisible : {type(error).__name__}: {error}"
        )
    try:
        loaded_pyodide = json.loads(Path(args.pyodide).read_text(encoding="utf-8"))
        if not isinstance(loaded_pyodide, dict):
            raise ValueError("Le rapport Pyodide doit être un objet JSON.")
        pyodide = loaded_pyodide
    except Exception as error:
        if input_error is None:
            input_error = RuntimeError(
                f"Rapport Pyodide illisible : {type(error).__name__}: {error}"
            )
        else:
            input_error = RuntimeError(
                f"{input_error}; rapport Pyodide illisible : "
                f"{type(error).__name__}: {error}"
            )
    if input_error is not None:
        report = incomplete_comparison_report(scenario, native, pyodide, input_error)
        Path(args.output).write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        print(json.dumps(report, sort_keys=True))
        raise SystemExit(
            f"Comparaison P2P impossible ; rapport partiel écrit : {input_error}"
        )
    try:
        report = compare_reports(scenario, native, pyodide)
    except Exception as error:
        report = incomplete_comparison_report(scenario, native, pyodide, error)
        Path(args.output).write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        print(json.dumps(report, sort_keys=True))
        raise SystemExit(
            f"Comparaison P2P invalide ; rapport partiel écrit : "
            f"{type(error).__name__}: {error}"
        ) from error
    Path(args.output).write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, sort_keys=True))
    if not report["performance_budget"]["met"]:
        raise SystemExit(
            "Budgets de performance dépassés : "
            + ", ".join(report["performance_budget"]["violations"])
        )


if __name__ == "__main__":
    main()
