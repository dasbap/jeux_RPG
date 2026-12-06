import argparse
import json
import statistics
import time
import tracemalloc
from pathlib import Path

from jeuxRPG.multiplayer import tutorial
from jeuxRPG.multiplayer.simulation_rng import SimulationRNG
from jeuxRPG.multiplayer.simulation_snapshot import encode_snapshot


def percentile(values, fraction):
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * fraction)))
    return ordered[index]


def measure(players, ticks):
    tracemalloc.start()
    members = [
        {
            "id": f"player-{index:02d}",
            "name": f"Bench {index:02d}",
            "class_name": "Knight",
        }
        for index in range(players)
    ]
    party = tutorial.new_party(members)
    tutorial.migrate(party, 0)
    rng = SimulationRNG.from_state(None, f"phase-0-{players}")
    tutorial.spawn(party, 0, rng, [], origin="explore")
    party["_simulation_rng"] = rng.export_state()
    durations = []
    cpu_times = []
    for index in range(ticks):
        now = (index + 1) * 0.2
        wall_started = time.perf_counter()
        cpu_started = time.process_time()
        tutorial.advance(party, now, rng)
        party["_simulation_rng"] = rng.export_state()
        cpu_times.append(time.process_time() - cpu_started)
        durations.append(time.perf_counter() - wall_started)
    _, peak_memory = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    snapshot_wall_started = time.perf_counter()
    snapshot_cpu_started = time.process_time()
    snapshot = encode_snapshot("phase-0-benchmark", ticks, ticks * 0.2, party)
    snapshot_cpu_ms = (time.process_time() - snapshot_cpu_started) * 1000
    snapshot_wall_ms = (time.perf_counter() - snapshot_wall_started) * 1000
    state = json.dumps(party, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return {
        "players_in_one_party": players,
        "ticks": ticks,
        "tick_wall_ms_p50": round(statistics.median(durations) * 1000, 4),
        "tick_wall_ms_p95": round(percentile(durations, 0.95) * 1000, 4),
        "tick_cpu_ms_p50": round(statistics.median(cpu_times) * 1000, 4),
        "tick_cpu_ms_p95": round(percentile(cpu_times, 0.95) * 1000, 4),
        "state_json_bytes": len(state.encode("utf-8")),
        "snapshot_json_bytes": len(snapshot.encode("utf-8")),
        "snapshot_encode_wall_ms": round(snapshot_wall_ms, 4),
        "snapshot_encode_cpu_ms": round(snapshot_cpu_ms, 4),
        "python_peak_traced_bytes": peak_memory,
        "scope": (
            "synthetic single-party engine benchmark; "
            "no network clients or remote database"
        ),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--players", type=int, nargs="+", default=[1, 4, 16, 40])
    parser.add_argument("--ticks", type=int, default=25)
    parser.add_argument("--output")
    args = parser.parse_args()
    if args.ticks < 1 or any(value < 1 or value > 40 for value in args.players):
        parser.error(
            "Les joueurs doivent être compris entre 1 et 40 et les ticks positifs"
        )
    report = {
        "benchmark": "p2p-phase-0",
        "rng": {"algorithm": SimulationRNG.ALGORITHM, "version": SimulationRNG.VERSION},
        "snapshot": {
            "format": "jeux-rpg-simulation",
            "version": 1,
            "scope": "backend_only",
        },
        "results": [measure(players, args.ticks) for players in args.players],
    }
    output = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        Path(args.output).write_text(output, encoding="utf-8")
    print(output, end="")


if __name__ == "__main__":
    main()
