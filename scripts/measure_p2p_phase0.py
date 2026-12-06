import argparse
import json
import statistics
import time
import tracemalloc
from pathlib import Path

from jeuxRPG.multiplayer import content, tutorial
from jeuxRPG.multiplayer.simulation_rng import SimulationRNG
from jeuxRPG.multiplayer.simulation_snapshot import encode_snapshot


def percentile(values, fraction):
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * fraction)))
    return ordered[index]


def measure(players, ticks):
    tracemalloc.start()
    max_party_size = content.DATA["gameplay"]["rules"]["social"]["team_capacity"]
    parties = []
    remaining = players
    player_index = 0
    session_index = 0
    while remaining:
        size = min(max_party_size, remaining)
        members = [
            {
                "id": f"player-{player_index + offset:02d}",
                "name": f"Bench {player_index + offset:02d}",
                "class_name": "Knight",
            }
            for offset in range(size)
        ]
        party = tutorial.new_party(members)
        tutorial.migrate(party, 0)
        session_id = f"phase-0-benchmark-{session_index}"
        rng = SimulationRNG.from_state(None, session_id)
        tutorial.spawn(party, 0, rng, [], origin="explore")
        party["_simulation_rng"] = rng.export_state()
        parties.append(
            {
                "session_id": session_id,
                "members": members,
                "party": party,
                "rng": rng,
            }
        )
        remaining -= size
        player_index += size
        session_index += 1

    durations = []
    cpu_times = []
    for index in range(ticks):
        now = (index + 1) * 0.2
        wall_started = time.perf_counter()
        cpu_started = time.process_time()
        for session in parties:
            tutorial.advance(session["party"], now, session["rng"])
            session["party"]["_simulation_rng"] = session["rng"].export_state()
        cpu_times.append(time.process_time() - cpu_started)
        durations.append(time.perf_counter() - wall_started)

    snapshot_wall_started = time.perf_counter()
    snapshot_cpu_started = time.process_time()
    snapshots = []
    states = []
    for session in parties:
        snapshot_state = {
            "session": {
                "id": session["session_id"],
                "state": "running",
                "revision": ticks,
            },
            "members": [
                {"player_id": member["id"]} for member in session["members"]
            ],
            "party": session["party"],
            "world_life": [],
        }
        snapshots.append(
            encode_snapshot(
                session["session_id"], ticks, ticks * 0.2, snapshot_state
            )
        )
        states.append(
            json.dumps(
                snapshot_state,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            )
        )
    snapshot_cpu_ms = (time.process_time() - snapshot_cpu_started) * 1000
    snapshot_wall_ms = (time.perf_counter() - snapshot_wall_started) * 1000
    _, peak_memory = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    snapshot_sizes = [len(snapshot.encode("utf-8")) for snapshot in snapshots]
    return {
        "players_total": players,
        "sessions": len(parties),
        "max_players_per_session": max_party_size,
        "ticks": ticks,
        "server_tick_wall_ms_p50": round(statistics.median(durations) * 1000, 4),
        "server_tick_wall_ms_p95": round(percentile(durations, 0.95) * 1000, 4),
        "server_tick_cpu_ms_p50": round(statistics.median(cpu_times) * 1000, 4),
        "server_tick_cpu_ms_p95": round(percentile(cpu_times, 0.95) * 1000, 4),
        "state_json_bytes_total": sum(len(state.encode("utf-8")) for state in states),
        "snapshot_json_bytes_total": sum(snapshot_sizes),
        "snapshot_json_bytes_per_session_avg": round(
            statistics.mean(snapshot_sizes), 2
        ),
        "snapshot_json_bytes_per_session_max": max(snapshot_sizes),
        "snapshot_encode_wall_ms": round(snapshot_wall_ms, 4),
        "snapshot_encode_cpu_ms": round(snapshot_cpu_ms, 4),
        "python_peak_traced_bytes": peak_memory,
        "scope": (
            "synthetic multi-session engine benchmark; "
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
