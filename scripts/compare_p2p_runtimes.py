import argparse
import json
import math
from pathlib import Path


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
    ordered = sorted(values)
    index = min(len(ordered) - 1, round((len(ordered) - 1) * 0.95))
    return ordered[index]


def _simulation_diagnostics(report, snake, camel):
    value = _value(report, snake, camel)
    if not isinstance(value, dict):
        raise ValueError("Diagnostics de simulation absents ou invalides.")
    levels = value.get("levels")
    if isinstance(levels, str):
        try:
            levels = json.loads(levels)
        except json.JSONDecodeError as error:
            raise ValueError("Niveaux de simulation invalides.") from error
    rng_state = value.get("rng_state")
    if isinstance(rng_state, str) and rng_state.isdecimal():
        rng_state = int(rng_state)
    position = value.get("position")
    step = value.get("step")
    spawner_count = value.get("spawner_count")
    if (
        not isinstance(position, str)
        or not position
        or not isinstance(step, str)
        or not step
        or not isinstance(levels, list)
        or any(type(level) is not int or level < 0 for level in levels)
        or type(rng_state) is not int
        or rng_state < 0
        or type(spawner_count) is not int
        or spawner_count < 0
    ):
        raise ValueError("Diagnostics de simulation invalides.")
    return {
        "position": position,
        "step": step,
        "levels": sorted(levels),
        "rng_state": rng_state,
        "spawner_count": spawner_count,
    }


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
    native_diagnostics = _simulation_diagnostics(
        native, "simulation_diagnostics", "simulationDiagnostics"
    )
    pyodide_diagnostics = _simulation_diagnostics(
        pyodide, "simulationDiagnostics", "simulationDiagnostics"
    )
    if native_diagnostics != pyodide_diagnostics:
        raise ValueError(
            "L'état de simulation diverge entre Python natif et Pyodide : "
            f"{native_diagnostics!r} != {pyodide_diagnostics!r}"
        )
    native_memory = native.get("python_memory_peak_bytes")
    pyodide_memory = pyodide.get("pythonMemoryPeakBytes")
    if any(
        type(value) is not int or value <= 0
        for value in (native_memory, pyodide_memory)
    ):
        raise ValueError("Mesure mémoire Python absente ou invalide.")
    native_wall_p95 = _p95(native_wall)
    native_cpu_p95 = _p95(native_cpu)
    pyodide_wall_p95 = _p95(pyodide_wall)
    pyodide_cpu_p95 = _p95(pyodide_cpu)
    limits = {
        "tick_cpu_ms": scenario["max_tick_cpu_ms"],
        "python_memory_bytes": scenario["max_python_memory_bytes"],
        "startup_ms": scenario["max_startup_ms"],
        "create_ms": scenario["max_create_ms"],
        "wasm_heap_bytes": scenario["max_wasm_heap_bytes"],
    }
    measured = {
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
        "same_simulation_diagnostics": True,
        "simulation_diagnostics": native_diagnostics,
    }
    if (
        native_cpu_p95 / native_session_count >= limits["tick_cpu_ms"]
        or pyodide_cpu_p95 / pyodide_session_count >= limits["tick_cpu_ms"]
    ):
        raise ValueError("Le p95 CPU par session dépasse le budget partagé.")
    if (
        native_memory >= limits["python_memory_bytes"]
        or pyodide_memory >= limits["python_memory_bytes"]
    ):
        raise ValueError("Le pic mémoire Python dépasse le budget partagé.")
    if max(*native_startup, *pyodide_startup) >= limits["startup_ms"]:
        raise ValueError("Le démarrage ou la reprise dépasse le budget partagé.")
    if max(create_latencies) >= limits["create_ms"]:
        raise ValueError("La création de session dépasse le budget partagé.")
    if wasm_heap >= limits["wasm_heap_bytes"]:
        raise ValueError("Le tas WebAssembly dépasse le budget partagé.")
    return measured


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--native", required=True)
    parser.add_argument("--pyodide", required=True)
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--client-count", type=int)
    args = parser.parse_args()
    scenario = json.loads(Path(args.scenario).read_text(encoding="utf-8"))
    if args.client_count is not None:
        if args.client_count < 2:
            parser.error("--client-count doit être supérieur ou égal à 2.")
        scenario["clients"] = [{} for _ in range(args.client_count)]
    native = json.loads(Path(args.native).read_text(encoding="utf-8"))
    pyodide = json.loads(Path(args.pyodide).read_text(encoding="utf-8"))
    report = compare_reports(scenario, native, pyodide)
    Path(args.output).write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\\n", encoding="utf-8"
    )
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
