import argparse
import json
import sqlite3
import statistics
import tempfile
import time
import tracemalloc
from pathlib import Path

if __package__:
    from .performance_metrics import (
        environment_metadata,
        outcome_counts,
        summarize_samples,
    )
else:
    from performance_metrics import (
        environment_metadata,
        outcome_counts,
        summarize_samples,
    )

from jeuxRPG.multiplayer import content, tutorial
from jeuxRPG.multiplayer.realtime_store import RuntimeStore
from jeuxRPG.multiplayer.simulation_rng import SimulationRNG
from jeuxRPG.multiplayer.simulation_snapshot import decode_snapshot, encode_snapshot


class BenchmarkClock:
    ratio = 3

    def __init__(self, value):
        self.value = value

    def now(self):
        return self.value

    def restore(self, game_time):
        self.value = game_time


def simulation_entity_count(party):
    battle = party.get("battle") or {}
    guards = (battle.get("guard_patrol") or {}).get("members", {})
    return (
        len(party.get("characters", {}))
        + len(party.get("mobs", []))
        + len(battle.get("summons", {}))
        + len(guards)
    )


def measure_runtime_restore(sessions, ticks):
    wall_times = []
    cpu_times = []
    game_time = ticks * 0.2
    for index, benchmark_session in enumerate(sessions):
        store = RuntimeStore({}, clock=BenchmarkClock(game_time))
        try:
            player = store.service.register(f"Restore bench {index:02d}", "Knight")
            response = store.service.command(
                player["token"],
                f"phase0restore{index:08d}",
                "tutorial",
                field_mode=True,
            )
            session_id = response["session"]["id"]
            session = dict(
                store.db.execute(
                    "SELECT * FROM sessions WHERE id=?", (session_id,)
                ).fetchone()
            )
            members = [
                dict(row)
                for row in store.db.execute(
                    "SELECT * FROM members WHERE session_id=? ORDER BY player_id",
                    (session_id,),
                )
            ]
            world_life = [
                dict(row)
                for row in store.db.execute(
                    "SELECT key,value FROM meta "
                    "WHERE substr(key,1,11)='world_life:' ORDER BY key"
                )
            ]
            state = {
                "session": session,
                "members": members,
                "party": benchmark_session["party"],
                "world_life": world_life,
            }
            payload = encode_snapshot(
                session_id,
                session["revision"],
                game_time,
                state,
            )
            store.db.execute(
                "UPDATE tutorials SET data=? WHERE session_id=?",
                ('{"corrupt":true}', session_id),
            )
            store.db.commit()
            wall_started = time.perf_counter()
            cpu_started = time.process_time()
            store.restore_simulation_snapshot(payload)
            cpu_times.append((time.process_time() - cpu_started) * 1000)
            wall_times.append((time.perf_counter() - wall_started) * 1000)
            restored = decode_snapshot(
                store.simulation_snapshot(session_id),
                expected_session_id=session_id,
            )
            assert restored["state"]["party"] == benchmark_session["party"]
            assert restored["game_time"] == game_time
        finally:
            store.close()
    wall_metrics = summarize_samples(wall_times)
    cpu_metrics = summarize_samples(cpu_times)
    return {
        "snapshot_restore_outcomes": outcome_counts(
            len(wall_times), len(wall_times), 0
        ),
        "snapshot_restore_wall_metrics_ms": wall_metrics,
        "snapshot_restore_cpu_metrics_ms": cpu_metrics,
        **{
            f"snapshot_restore_wall_ms_{key}": value
            for key, value in wall_metrics.items()
        },
        **{
            f"snapshot_restore_cpu_ms_{key}": value
            for key, value in cpu_metrics.items()
        },
        "snapshot_restore_scope": (
            "RuntimeStore.restore_simulation_snapshot with an in-memory SQLite "
            "transaction; excludes remote persistence and network latency"
        ),
    }


def measure_local_sqlite_persistence(sessions, snapshots):
    rows = sorted(
        (session["session_id"], payload)
        for session, payload in zip(sessions, snapshots, strict=True)
    )
    with tempfile.TemporaryDirectory(prefix="p2p-phase0-") as directory:
        database_path = Path(directory) / "snapshots.sqlite3"
        connection = sqlite3.connect(database_path)
        connection.execute("PRAGMA journal_mode=DELETE")
        connection.execute("PRAGMA synchronous=FULL")
        connection.execute(
            "CREATE TABLE snapshots (session_id TEXT PRIMARY KEY, payload TEXT NOT NULL)"
        )
        write_wall_started = time.perf_counter()
        write_cpu_started = time.process_time()
        connection.executemany(
            "INSERT INTO snapshots(session_id,payload) VALUES (?,?)", rows
        )
        connection.commit()
        write_cpu_ms = (time.process_time() - write_cpu_started) * 1000
        write_wall_ms = (time.perf_counter() - write_wall_started) * 1000
        connection.close()
        database_bytes = database_path.stat().st_size

        connection = sqlite3.connect(database_path)
        read_wall_started = time.perf_counter()
        read_cpu_started = time.process_time()
        restored_rows = list(
            connection.execute(
                "SELECT session_id,payload FROM snapshots ORDER BY session_id"
            )
        )
        read_cpu_ms = (time.process_time() - read_cpu_started) * 1000
        read_wall_ms = (time.perf_counter() - read_wall_started) * 1000
        connection.close()
        assert restored_rows == rows

    return {
        "local_sqlite_persist_write_wall_ms": round(write_wall_ms, 4),
        "local_sqlite_persist_write_cpu_ms": round(write_cpu_ms, 4),
        "local_sqlite_persist_read_wall_ms": round(read_wall_ms, 4),
        "local_sqlite_persist_read_cpu_ms": round(read_cpu_ms, 4),
        "local_sqlite_database_bytes": database_bytes,
        "local_sqlite_persisted_sessions": len(rows),
        "persistence_scope": (
            "temporary local SQLite file with synchronous=FULL; no D1/Turso, "
            "remote database or network latency"
        ),
    }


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

    entities_per_session = [
        simulation_entity_count(session["party"]) for session in parties
    ]
    entities_total = sum(entities_per_session)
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
            "members": [{"player_id": member["id"]} for member in session["members"]],
            "party": session["party"],
            "world_life": [],
        }
        snapshots.append(
            encode_snapshot(session["session_id"], ticks, ticks * 0.2, snapshot_state)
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

    decode_wall_started = time.perf_counter()
    decode_cpu_started = time.process_time()
    for session, payload in zip(parties, snapshots, strict=True):
        decoded = decode_snapshot(
            payload,
            expected_session_id=session["session_id"],
        )
        assert decoded["revision"] == ticks
    decode_cpu_ms = (time.process_time() - decode_cpu_started) * 1000
    decode_wall_ms = (time.perf_counter() - decode_wall_started) * 1000

    restore_metrics = measure_runtime_restore(parties, ticks)
    persistence_metrics = measure_local_sqlite_persistence(parties, snapshots)
    _, peak_memory = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    snapshot_sizes = [len(snapshot.encode("utf-8")) for snapshot in snapshots]
    wall_metrics = summarize_samples([duration * 1000 for duration in durations])
    cpu_metrics = summarize_samples([duration * 1000 for duration in cpu_times])
    tick_outcomes = outcome_counts(ticks, len(durations), ticks - len(durations))
    return {
        "players_total": players,
        "tick_outcomes": tick_outcomes,
        "server_tick_wall_metrics_ms": wall_metrics,
        "server_tick_cpu_metrics_ms": cpu_metrics,
        **{f"server_tick_wall_ms_{key}": value for key, value in wall_metrics.items()},
        **{f"server_tick_cpu_ms_{key}": value for key, value in cpu_metrics.items()},
        "sessions": len(parties),
        "max_players_per_session": max_party_size,
        "simulation_entities_total": entities_total,
        "simulation_entities_per_session": entities_per_session,
        "ticks": ticks,
        "server_tick_cpu_ms_per_session_p50": round(
            cpu_metrics["p50"] / len(parties), 4
        ),
        "server_tick_cpu_ms_per_session_p95": round(
            cpu_metrics["p95"] / len(parties), 4
        ),
        "server_tick_cpu_ms_per_session_p99": round(
            cpu_metrics["p99"] / len(parties), 4
        ),
        "server_tick_cpu_ms_per_entity_p50": round(
            cpu_metrics["p50"] / entities_total, 6
        ),
        "server_tick_cpu_ms_per_entity_p95": round(
            cpu_metrics["p95"] / entities_total, 6
        ),
        "server_tick_cpu_ms_per_entity_p99": round(
            cpu_metrics["p99"] / entities_total, 6
        ),
        "state_json_bytes_total": sum(len(state.encode("utf-8")) for state in states),
        "snapshot_json_bytes_total": sum(snapshot_sizes),
        "snapshot_json_bytes_per_session_avg": round(
            statistics.mean(snapshot_sizes), 2
        ),
        "snapshot_json_bytes_per_session_max": max(snapshot_sizes),
        "snapshot_encode_wall_ms": round(snapshot_wall_ms, 4),
        "snapshot_encode_cpu_ms": round(snapshot_cpu_ms, 4),
        "snapshot_decode_validate_wall_ms": round(decode_wall_ms, 4),
        "snapshot_decode_validate_cpu_ms": round(decode_cpu_ms, 4),
        "python_peak_traced_bytes": peak_memory,
        **restore_metrics,
        **persistence_metrics,
        "scope": (
            "synthetic multi-session engine benchmark; no network clients or "
            "remote database; restore and persistence scopes are reported separately"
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
        "metadata": environment_metadata(
            "p2p-phase-0",
            {"players": args.players, "ticks": args.ticks},
            len(args.players) * args.ticks,
        ),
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
