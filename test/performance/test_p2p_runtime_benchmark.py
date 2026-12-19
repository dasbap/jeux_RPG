import hashlib
import json
import multiprocessing
import os
import pathlib
import shutil
import sys
import time
import tracemalloc
from contextlib import suppress

import pytest

from scripts.performance_metrics import (
    environment_metadata,
    outcome_counts,
    summarize_samples,
)

BENCHMARK_GAME_TIME = 1_800_000_000.0


class _ManualBenchmarkClock:
    def __init__(self, value=BENCHMARK_GAME_TIME):
        self.value = value

    def now(self):
        return self.value

    def advance(self, seconds):
        self.value += seconds


def _terminate_process(process):
    if process.is_alive():
        process.terminate()
        process.join(timeout=1)
    if process.is_alive() and hasattr(process, "kill"):
        process.kill()
        process.join(timeout=1)
    if process.is_alive():
        raise RuntimeError("Le processus benchmark enfant n'a pas pu être arrêté.")


def _native_tick_worker(
    connection,
    database_path,
    trace_memory=True,
    initial_game_time=BENCHMARK_GAME_TIME,
    measure_timing=True,
    session_ids=(),
):
    host = None
    try:
        from jeuxRPG.multiplayer import tutorial
        from jeuxRPG.multiplayer.p2p_host import P2PHostRuntime

        clock = _ManualBenchmarkClock(initial_game_time)
        host = P2PHostRuntime(
            clock=clock, database_path=database_path, living_world=True
        )
        if trace_memory:
            tracemalloc.start()
        connection.send(("ready",))
        tick_index = 0
        while True:
            command = connection.recv()
            if command[0] == "stop":
                break
            if command[0] != "tick":
                connection.send(("error", "ValueError", "Commande enfant invalide."))
                break
            cpu_clock = getattr(time, "thread_time", time.process_time)
            if measure_timing:
                wall_started = time.perf_counter()
                cpu_started = cpu_clock()
            else:
                wall_started = None
                cpu_started = None
            try:
                clock.advance(SCENARIO["tick_interval_ms"] / 1000)
                advanced = host.tick()
                if advanced is not True:
                    raise RuntimeError("host.tick() n'a pas avancé la simulation.")
            except BaseException as error:
                connection.send(("error", type(error).__name__, str(error)))
                break
            if measure_timing:
                wall_ms = (time.perf_counter() - wall_started) * 1000
                cpu_ms = (cpu_clock() - cpu_started) * 1000
                entity_counts = host.service.simulation_entity_counts()
                session_count = host.service.simulation_session_count()
                session_ids = host.service.simulation_store.list_running_sessions()
                party = host.service.simulation_store.load_tutorial_data(session_ids[0])
                diagnostics = {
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
                tick_index += 1
                cache_metrics = getattr(tutorial.blueprint, "cache_metrics", None)
                diagnostics["blueprint_cache"] = (
                    cache_metrics(include_memory=tick_index == SCENARIO["tick_count"])
                    if cache_metrics is not None
                    else None
                )
                if tick_index in (1, 10, 50, 100):
                    diagnostics["state_sha256"] = _simulation_snapshot_digest(
                        host, [{"session_id": session_id} for session_id in session_ids]
                    )
            else:
                wall_ms = None
                cpu_ms = None
                entity_counts = {}
                session_count = 0
                diagnostics = {}
            if trace_memory:
                memory_current, memory_peak = tracemalloc.get_traced_memory()
            else:
                memory_current = 0
                memory_peak = 0
            connection.send(
                (
                    "result",
                    advanced,
                    wall_ms,
                    cpu_ms,
                    memory_current,
                    memory_peak,
                    entity_counts,
                    session_count,
                    diagnostics,
                )
            )
    finally:
        try:
            if host is not None:
                host.close()
        finally:
            if trace_memory and tracemalloc.is_tracing():
                tracemalloc.stop()
            connection.close()


def _start_isolated_process(target, args):
    context = multiprocessing.get_context("spawn")
    parent_connection, child_connection = context.Pipe(duplex=True)
    process = context.Process(
        target=target,
        args=(child_connection, *args),
        name="p2p-native-benchmark",
    )
    process.start()
    child_connection.close()
    try:
        if not parent_connection.poll(10):
            raise TimeoutError("Le processus benchmark enfant n'a pas démarré.")
        try:
            message = parent_connection.recv()
        except EOFError as error:
            process.join(timeout=0.2)
            raise ChildProcessError(
                f"Le processus benchmark s'est arrêté au démarrage "
                f"(code {process.exitcode})."
            ) from error
        if message[0] == "error":
            raise RuntimeError(f"{message[1]}: {message[2]}")
        if message[0] != "ready":
            raise ChildProcessError(f"Protocole benchmark invalide : {message!r}")
        return process, parent_connection
    except BaseException:
        _terminate_process(process)
        parent_connection.close()
        process.close()
        raise


def _run_tick_with_timeout(process, connection, timeout_ms):
    try:
        connection.send(("tick",))
    except (BrokenPipeError, EOFError, OSError) as error:
        process.join(timeout=0.2)
        raise ChildProcessError(
            f"Le processus benchmark n'accepte plus de commandes "
            f"(code {process.exitcode})."
        ) from error
    if not connection.poll(timeout_ms / 1000):
        raise TimeoutError(f"host.tick() a dépassé le délai de {timeout_ms} ms.")
    try:
        message = connection.recv()
    except EOFError as error:
        process.join(timeout=0.2)
        raise ChildProcessError(
            f"Le processus benchmark s'est arrêté sans résultat "
            f"(code {process.exitcode})."
        ) from error
    if message[0] == "error":
        raise RuntimeError(f"{message[1]}: {message[2]}")
    if message[0] != "result":
        raise ChildProcessError(f"Résultat benchmark invalide : {message!r}")
    (
        _,
        advanced,
        wall_ms,
        cpu_ms,
        memory_current,
        memory_peak,
        entity_counts,
        session_count,
        diagnostics,
    ) = message
    if advanced is not True:
        raise RuntimeError("host.tick() n'a pas avancé la simulation.")
    if not process.is_alive() and process.exitcode != 0:
        raise ChildProcessError(
            f"Le processus benchmark s'est terminé avec le code {process.exitcode}."
        )
    return (
        wall_ms,
        cpu_ms,
        memory_current,
        memory_peak,
        entity_counts,
        session_count,
        diagnostics,
    )


def _stop_isolated_process(process, connection, check_exit=True):
    try:
        if process.is_alive():
            with suppress(BrokenPipeError, EOFError, OSError):
                connection.send(("stop",))
            process.join(timeout=2)
        if process.is_alive():
            _terminate_process(process)
        elif check_exit and process.exitcode not in (0, None):
            raise ChildProcessError(
                f"Le processus benchmark s'est terminé avec le code {process.exitcode}."
            )
    finally:
        connection.close()
        if process.is_alive():
            _terminate_process(process)
        process.close()


def _write_native_failure_report(output, tick_index, wall_samples, cpu_samples, error):
    attempts = tick_index + 1
    successful = len(wall_samples)
    timed_out = isinstance(error, TimeoutError) and attempts > successful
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
            timeouts=1 if timed_out and attempts > successful else 0,
        ),
        "tick_wall_metrics_ms": summarize_samples(wall_samples),
        "tick_cpu_metrics_ms": summarize_samples(cpu_samples),
        "tick_wall_samples_ms": wall_samples,
        "tick_cpu_samples_ms": cpu_samples,
        "runtime": "native-python",
        "scenario_id": SCENARIO["scenario_id"],
        "actions": SCENARIO["actions"],
        "random_seed": SCENARIO["random_seed"],
        "client_count": len(SCENARIO["clients"]),
        "comparison_valid": False,
        "error": {"type": type(error).__name__, "message": str(error)},
        "performance_budget": {
            "met": False,
            "violations": ["benchmark_incomplete"],
        },
    }
    report_path = pathlib.Path(output)
    temporary_path = report_path.with_name(f"{report_path.name}.{os.getpid()}.tmp")
    try:
        temporary_path.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        os.replace(temporary_path, report_path)
    finally:
        temporary_path.unlink(missing_ok=True)


SCENARIO = json.loads(
    (pathlib.Path(__file__).with_name("p2p_runtime_scenario.json")).read_text(
        encoding="utf-8"
    )
)


def _scenario_for_requested_client_count():
    requested_count = int(os.environ.get("P2P_BENCHMARK_CLIENT_COUNT", "2"))
    if requested_count < 2 or requested_count % 2:
        raise ValueError("P2P_BENCHMARK_CLIENT_COUNT doit être un nombre pair >= 2.")
    clients = []
    for index in range(requested_count):
        template = SCENARIO["clients"][index % len(SCENARIO["clients"])]
        client = dict(template)
        client.update(
            client_id=f"benchmark-client-{index + 1}",
            name=f"Client benchmark {index + 1}",
            resume_token=f"{index + 1:064x}",
            next_resume_token=f"{index + 101:064x}",
        )
        clients.append(client)
    scenario = dict(SCENARIO)
    scenario["clients"] = clients
    scenario["scenario_id"] = (
        SCENARIO["scenario_id"]
        if requested_count == len(SCENARIO["clients"])
        else f"p2p-{requested_count}-clients-field-simulation-100-manual-ticks-v4"
    )
    return scenario


# token, resume_token and invite are credentials, never simulation inputs.
# Their *_hash fields and digest values are authentication/integrity metadata.
# created_at, updated_at, last_seen_at and wall_time* are wall-clock metadata.
# expires and expiration fields control retention, not the simulated game clock.
_SIMULATION_HASH_EXCLUDED_FIELDS = frozenset(
    {
        "token",
        "resume_token",
        "invite",
        "token_hash",
        "resume_token_hash",
        "invite_hash",
        "digest",
        "created_at",
        "updated_at",
        "last_seen_at",
        "wall_time",
        "wall_timestamp",
        "expires",
        "expires_at",
        "expiration",
        "expiration_at",
    }
)


def _normalized_simulation_snapshot(host, session_pairs):
    store = host.service.simulation_store
    requested_sessions = {pair["session_id"] for pair in session_pairs}
    connection = getattr(store, "connection", None)
    if connection is not None:
        session_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(sessions)")
        }
        member_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(members)")
        }
        # The reference schema has no persistent sequence column: its benchmark
        # counterpart uses explicit rowid order, which matches its implicit scan order.
        # The optimized schema reads the persisted sequence backfilled from that rowid.
        session_order = (
            "s.insertion_order" if "insertion_order" in session_columns else "s.rowid"
        )
        member_order = (
            "m.insertion_order" if "insertion_order" in member_columns else "m.rowid"
        )
        ordered_sessions = tuple(
            row[0]
            for row in connection.execute(
                "SELECT t.session_id FROM tutorials t "
                "JOIN sessions s ON s.id=t.session_id "
                "WHERE s.state='running' ORDER BY " + session_order
            )
            if row[0] in requested_sessions
        )
    else:
        ordered_sessions = tuple(
            session_id
            for session_id in store.list_running_sessions()
            if session_id in requested_sessions
        )
    if len(ordered_sessions) != len(requested_sessions):
        raise AssertionError(
            "Session absente ou non ordonnée pendant le calcul du hash."
        )

    session_aliases = {}
    player_aliases = {}
    snapshots = {}
    for session_id in ordered_sessions:
        session_aliases[session_id] = f"session_{len(session_aliases) + 1}"
        if connection is not None:
            players = tuple(
                row[0]
                for row in connection.execute(
                    "SELECT p.id FROM players p JOIN members m ON m.player_id=p.id "
                    "WHERE m.session_id=? ORDER BY " + member_order,
                    (session_id,),
                )
            )
        else:
            players = tuple(
                player["id"] for player in store.list_session_players(session_id)
            )
        if not players:
            raise AssertionError("Session sans joueur pendant le calcul du hash.")
        for player_id in players:
            if player_id not in player_aliases:
                player_aliases[player_id] = f"player_{len(player_aliases) + 1}"
        snapshots[session_aliases[session_id]] = store.load_tutorial_data(session_id)

    aliases = {**session_aliases, **player_aliases}

    def normalize(value):
        if isinstance(value, dict):
            return {
                aliases.get(key, key): normalize(nested)
                for key, nested in value.items()
                if key not in _SIMULATION_HASH_EXCLUDED_FIELDS
            }
        if isinstance(value, list):
            return [normalize(nested) for nested in value]
        if isinstance(value, str):
            return aliases.get(value, value)
        return value

    return normalize(snapshots)


def _simulation_snapshot_digest(host, session_pairs):
    encoded = json.dumps(
        _normalized_simulation_snapshot(host, session_pairs),
        allow_nan=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


@pytest.mark.performance
def test_simulation_snapshot_digest_preserves_roles_and_detects_changes():
    def build_host(
        session_id,
        first_player_id,
        second_player_id,
        *,
        random_state=20261213,
        first_level=1,
        first_position=(1, 2),
        turn_order=None,
        missing_reference=None,
        excluded_values=None,
    ):
        players = [
            {"id": first_player_id},
            {"id": second_player_id},
        ]
        snapshot = {
            "characters": {
                first_player_id: {
                    "id": first_player_id,
                    "name": "First",
                    "level": first_level,
                    "position": list(first_position),
                },
                second_player_id: {
                    "id": second_player_id,
                    "name": "Second",
                    "level": 1,
                    "position": [3, 4],
                },
            },
            "turn_order": list(turn_order or (first_player_id, second_player_id)),
            "ready": {first_player_id: True, second_player_id: False},
            "mobs": [{"target": missing_reference or second_player_id}],
            "_simulation_rng": {
                "version": 1,
                "algorithm": "splitmix64",
                "state": random_state,
            },
        }
        snapshot.update(excluded_values or {})

        class Store:
            def list_running_sessions(self):
                return (session_id,)

            def list_session_players(self, requested_session_id):
                assert requested_session_id == session_id
                return players

            def load_tutorial_data(self, requested_session_id):
                assert requested_session_id == session_id
                return snapshot

        class Service:
            simulation_store = Store()

        class Host:
            service = Service()

        return Host(), [
            {
                "session_id": session_id,
                "first": {"client_id": "first"},
                "second": {"client_id": "second"},
            }
        ]

    first_host, first_pairs = build_host("session-z", "player-z", "player-a")
    second_host, second_pairs = build_host("session-a", "player-b", "player-m")
    first_normalized = _normalized_simulation_snapshot(first_host, first_pairs)
    second_normalized = _normalized_simulation_snapshot(second_host, second_pairs)
    assert first_normalized == second_normalized
    assert first_normalized["session_1"]["characters"]["player_1"]["name"] == "First"
    assert first_normalized["session_1"]["characters"]["player_2"]["name"] == "Second"
    baseline = _simulation_snapshot_digest(first_host, first_pairs)
    assert baseline == _simulation_snapshot_digest(second_host, second_pairs)

    changed_seed_host, changed_seed_pairs = build_host(
        "session-b", "player-c", "player-d", random_state=20261214
    )
    assert baseline != _simulation_snapshot_digest(
        changed_seed_host, changed_seed_pairs
    )

    missing_host, missing_pairs = build_host(
        "session-c",
        "player-e",
        "player-f",
        missing_reference="missing-player-reference",
    )
    assert baseline != _simulation_snapshot_digest(missing_host, missing_pairs)

    permuted_host, permuted_pairs = build_host(
        "session-d", "player-g", "player-h", turn_order=("player-h", "player-g")
    )
    assert baseline != _simulation_snapshot_digest(permuted_host, permuted_pairs)

    changed_level_host, changed_level_pairs = build_host(
        "session-e", "player-i", "player-j", first_level=2
    )
    assert baseline != _simulation_snapshot_digest(
        changed_level_host, changed_level_pairs
    )

    changed_position_host, changed_position_pairs = build_host(
        "session-f", "player-k", "player-l", first_position=(2, 2)
    )
    assert baseline != _simulation_snapshot_digest(
        changed_position_host, changed_position_pairs
    )

    excluded_host, excluded_pairs = build_host(
        "session-g",
        "player-n",
        "player-o",
        excluded_values={
            "token": "different-token",
            "token_hash": "different-token-digest",
            "resume_token": "different-resume-token",
            "resume_token_hash": "different-resume-digest",
            "invite": "different-invite",
            "invite_hash": "different-invite-digest",
            "digest": "different-state-digest",
            "created_at": 999999,
            "updated_at": 999999,
            "last_seen_at": 999999,
            "wall_time": 999999,
            "wall_timestamp": 999999,
            "expires": 999999,
            "expires_at": 999999,
            "expiration": 999999,
            "expiration_at": 999999,
        },
    )
    assert baseline == _simulation_snapshot_digest(excluded_host, excluded_pairs)


def _run_native_pass(
    database_path,
    trace_memory,
    initial_game_time,
    failure_wall_samples=None,
    failure_cpu_samples=None,
    session_ids=None,
):
    output = os.environ.get("P2P_BENCHMARK_OUTPUT")
    wall_samples = []
    cpu_samples = []
    memory_current = 0
    memory_peak = 0
    entity_counts = []
    session_counts = []
    simulation_diagnostics = []
    intermediate_state_sha256 = {}
    report_wall_samples = (
        failure_wall_samples if failure_wall_samples is not None else wall_samples
    )
    report_cpu_samples = (
        failure_cpu_samples if failure_cpu_samples is not None else cpu_samples
    )
    try:
        process, connection = _start_isolated_process(
            _native_tick_worker,
            (
                str(database_path),
                trace_memory,
                initial_game_time,
                not trace_memory,
                tuple(session_ids or ()),
            ),
        )
    except BaseException as error:
        if output:
            _write_native_failure_report(
                output,
                len(report_wall_samples),
                report_wall_samples,
                report_cpu_samples,
                error,
            )
        raise
    failure_report_written = False
    try:
        for _ in range(SCENARIO["tick_count"]):
            try:
                time.sleep(SCENARIO["tick_interval_ms"] / 1000)
                (
                    wall_ms,
                    cpu_ms,
                    current_memory,
                    peak_memory,
                    tick_entity_counts,
                    tick_session_count,
                    tick_diagnostics,
                ) = _run_tick_with_timeout(
                    process, connection, SCENARIO["measurement_timeout_ms"]
                )
            except BaseException as error:
                if output:
                    _write_native_failure_report(
                        output,
                        len(report_wall_samples),
                        report_wall_samples,
                        report_cpu_samples,
                        error,
                    )
                failure_report_written = True
                raise
            if trace_memory:
                memory_current = current_memory
                memory_peak = max(memory_peak, peak_memory)
            else:
                wall_samples.append(wall_ms)
                cpu_samples.append(cpu_ms)
                entity_counts.append(tick_entity_counts)
                session_counts.append(tick_session_count)
                simulation_diagnostics.append(tick_diagnostics)
                if "state_sha256" in tick_diagnostics:
                    tick_index = len(wall_samples)
                    intermediate_state_sha256[str(tick_index)] = tick_diagnostics[
                        "state_sha256"
                    ]
    finally:
        try:
            _stop_isolated_process(
                process, connection, check_exit=not failure_report_written
            )
        except BaseException as error:
            if output and not failure_report_written:
                _write_native_failure_report(
                    output,
                    len(report_wall_samples) - 1,
                    report_wall_samples,
                    report_cpu_samples,
                    error,
                )
            raise
    return {
        "wall_samples": wall_samples,
        "cpu_samples": cpu_samples,
        "memory_current": memory_current,
        "memory_peak": memory_peak,
        "entity_counts": entity_counts,
        "session_counts": session_counts,
        "simulation_diagnostics": simulation_diagnostics,
        "intermediate_state_sha256": intermediate_state_sha256,
    }


@pytest.mark.performance
def test_native_p2p_runtime_benchmark(record_property, tmp_path, monkeypatch):
    scenario = _scenario_for_requested_client_count()
    os.environ["RPG_MAPS_FILE"] = str(
        pathlib.Path(__file__).resolve().parents[2]
        / "test"
        / "fixtures"
        / "reference_world"
    )
    from jeuxRPG.multiplayer.p2p_host import P2PHostRuntime

    assert SCENARIO["actions"] == [
        "create:first",
        "join:second",
        "tutorial:first:field_mode=true",
    ]
    identity_counter = 0

    def deterministic_token_hex(nbytes=16):
        nonlocal identity_counter
        identity_counter += 1
        return f"{identity_counter:0{nbytes * 2}x}"

    monkeypatch.setattr(
        "jeuxRPG.multiplayer.service.secrets.token_hex", deterministic_token_hex
    )
    clients = scenario["clients"]
    session_pairs = []
    register_started = time.perf_counter()
    database_path = tmp_path / "p2p-host.sqlite3"
    benchmark_clock = _ManualBenchmarkClock()
    host = P2PHostRuntime(
        clock=benchmark_clock, database_path=database_path, living_world=True
    )
    try:
        for client in clients:
            host.register(
                client["client_id"],
                client["name"],
                client["class_name"],
                client["resume_token"],
            )
        register_latency_ms = (time.perf_counter() - register_started) * 1000
        create_latency_ms = 0.0
        for pair_index in range(0, len(clients), 2):
            first, second = clients[pair_index : pair_index + 2]
            create_started = time.perf_counter()
            created = host.command(
                first["client_id"], f"benchmark-create-{pair_index}", "create", {}
            )
            create_latency_ms = max(
                create_latency_ms, (time.perf_counter() - create_started) * 1000
            )
            session_id = created["session"]["id"]
            first_player_id = host.client_store.find(first["client_id"])["player_id"]
            second_player_id = host.client_store.find(second["client_id"])["player_id"]
            assert first_player_id < second_player_id
            joined = host.command(
                second["client_id"],
                f"benchmark-join-{pair_index}",
                "join",
                {"invite": created["invite"]},
            )
            assert len(joined["session"]["players"]) == 2
            started = host.command(
                first["client_id"],
                f"benchmark-tutorial-{pair_index}",
                "tutorial",
                {"field_mode": True},
            )
            assert started["session"]["state"] == "running"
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
            first_view = host.state(first["client_id"], session_id)
            second_view = host.state(second["client_id"], session_id)
            assert first_view["revision"] == second_view["revision"]
            assert first_view["revision"] == started["session"]["revision"] + 1
            session_pairs.append(
                {
                    "first": first,
                    "second": second,
                    "session_id": session_id,
                    "initial_revision": first_view["revision"],
                }
            )
        schema_columns = {
            row[1] for row in host.db.execute("PRAGMA table_info(sessions)")
        }
        if "insertion_order" not in schema_columns:
            implicit_sessions = tuple(
                row[0]
                for row in host.db.execute(
                    "SELECT t.session_id FROM tutorials t "
                    "JOIN sessions s ON s.id=t.session_id WHERE s.state='running'"
                )
            )
            rowid_sessions = tuple(
                row[0]
                for row in host.db.execute(
                    "SELECT t.session_id FROM tutorials t "
                    "JOIN sessions s ON s.id=t.session_id "
                    "WHERE s.state='running' ORDER BY s.rowid"
                )
            )
            assert implicit_sessions == rowid_sessions
            for pair in session_pairs:
                session_id = pair["session_id"]
                implicit_players = tuple(
                    row[0]
                    for row in host.db.execute(
                        "SELECT p.id FROM players p JOIN members m ON m.player_id=p.id "
                        "WHERE m.session_id=?",
                        (session_id,),
                    )
                )
                rowid_players = tuple(
                    row[0]
                    for row in host.db.execute(
                        "SELECT p.id FROM players p JOIN members m ON m.player_id=p.id "
                        "WHERE m.session_id=? ORDER BY m.rowid",
                        (session_id,),
                    )
                )
                identity_players = tuple(
                    row[0]
                    for row in host.db.execute(
                        "SELECT p.id FROM players p JOIN members m ON m.player_id=p.id "
                        "WHERE m.session_id=? ORDER BY p.id",
                        (session_id,),
                    )
                )
                assert implicit_players == rowid_players == identity_players
        initial_revision = session_pairs[0]["initial_revision"]
        client_registry = {
            client_id: dict(client) for client_id, client in host.clients.items()
        }
        initial_game_time = benchmark_clock.now()
        host.close()
        host = None
        timing_database_path = tmp_path / "p2p-host-timing.sqlite3"
        memory_database_path = tmp_path / "p2p-host-memory.sqlite3"
        shutil.copy2(database_path, timing_database_path)
        shutil.copy2(database_path, memory_database_path)
        session_ids = tuple(pair["session_id"] for pair in session_pairs)
        timing_pass = _run_native_pass(
            timing_database_path, False, initial_game_time, session_ids=session_ids
        )
        wall_samples = timing_pass["wall_samples"]
        cpu_samples = timing_pass["cpu_samples"]
        entity_counts = timing_pass["entity_counts"]
        session_counts = timing_pass["session_counts"]
        simulation_diagnostics = timing_pass["simulation_diagnostics"]
        intermediate_state_sha256 = timing_pass["intermediate_state_sha256"]
        memory_pass = _run_native_pass(
            memory_database_path,
            True,
            initial_game_time,
            wall_samples,
            cpu_samples,
            session_ids=session_ids,
        )
        memory_current = memory_pass["memory_current"]
        memory_peak = memory_pass["memory_peak"]
        final_game_time = initial_game_time + (
            SCENARIO["tick_count"] * SCENARIO["tick_interval_ms"] / 1000
        )
        final_clock = _ManualBenchmarkClock(final_game_time)
        host = P2PHostRuntime(
            clock=final_clock,
            database_path=timing_database_path,
            living_world=True,
        )
        memory_host = P2PHostRuntime(
            clock=_ManualBenchmarkClock(final_game_time),
            database_path=memory_database_path,
            living_world=True,
        )
        try:
            timing_state_digest = _simulation_snapshot_digest(host, session_pairs)
            memory_state_digest = _simulation_snapshot_digest(
                memory_host, session_pairs
            )
            assert timing_state_digest == memory_state_digest
            assert intermediate_state_sha256.get("100") == timing_state_digest
            assert set(intermediate_state_sha256) == {"1", "10", "50", "100"}
        finally:
            memory_host.close()
        host.clients.update(client_registry)
        entity_count = sum(entity_counts[0].values())
        session_count = session_counts[0]
        assert entity_count > 0
        assert session_count == len(clients) // 2
        assert len(set(session_counts)) == 1
        final_revisions = {
            pair["session_id"]: host.state(
                pair["first"]["client_id"], pair["session_id"]
            )["revision"]
            for pair in session_pairs
        }
        assert all(
            final_revisions[pair["session_id"]] > pair["initial_revision"]
            for pair in session_pairs
        )
        host.close()
        resume_started = time.perf_counter()
        host = P2PHostRuntime(
            clock=_ManualBenchmarkClock(final_game_time),
            database_path=timing_database_path,
            living_world=True,
        )
        for pair in session_pairs:
            resumed_first = host.resume(
                pair["first"]["client_id"],
                pair["first"]["resume_token"],
                pair["first"]["next_resume_token"],
                pair["session_id"],
            )
            resumed_second = host.resume(
                pair["second"]["client_id"],
                pair["second"]["resume_token"],
                pair["second"]["next_resume_token"],
                pair["session_id"],
            )
            assert (
                resumed_first["state"]["revision"]
                == resumed_second["state"]["revision"]
            )
            assert (
                resumed_first["state"]["revision"]
                == final_revisions[pair["session_id"]]
            )
            restored_first = host.state(pair["first"]["client_id"], pair["session_id"])
            restored_second = host.state(
                pair["second"]["client_id"], pair["session_id"]
            )
            assert restored_first["revision"] == restored_second["revision"]
            assert restored_first["revision"] == resumed_first["state"]["revision"]
        resume_latency_ms = (time.perf_counter() - resume_started) * 1000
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
        record_property("native_tick_state_digest", timing_state_digest)
        report = {
            "metadata": environment_metadata(
                scenario["scenario_id"],
                {
                    "random_seed": SCENARIO["random_seed"],
                    "actions": SCENARIO["actions"],
                    "client_count": len(scenario["clients"]),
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
            "blueprint_cache": simulation_diagnostics[-1]["blueprint_cache"],
            "initial_revision": initial_revision,
            "scenario_id": scenario["scenario_id"],
            "actions": SCENARIO["actions"],
            "client_count": len(scenario["clients"]),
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
            "simulation_state_sha256": timing_state_digest,
            "intermediate_state_sha256": intermediate_state_sha256,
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
        assert cpu_p95_ms < SCENARIO["max_tick_cpu_ms"], (
            f"Le CPU p95 ({cpu_p95_ms:.2f} ms) dépasse le budget "
            f"de {SCENARIO['max_tick_cpu_ms']} ms."
        )
        assert 0 < memory_current <= memory_peak < SCENARIO["max_python_memory_bytes"]
    finally:
        if host is not None:
            host.close()


def _blocking_tick_worker(connection, duration):
    connection.send(("ready",))
    while True:
        command = connection.recv()
        if command[0] == "stop":
            break
        time.sleep(duration)
        connection.send(("result", True, duration * 1000, 0.0, 0, 0, {}, 1, {}))
    connection.close()


def _normal_tick_worker(connection, duration):
    connection.send(("ready",))
    connection.recv()
    time.sleep(duration)
    connection.send(("result", True, duration * 1000, 0.0, 0, 0, {}, 1, {}))
    connection.close()


def _crashing_tick_worker(connection):
    connection.send(("ready",))
    connection.recv()
    os._exit(17)


def _error_tick_worker(connection):
    connection.send(("ready",))
    connection.recv()
    connection.send(("error", "ValueError", "tick failed"))
    connection.close()


@pytest.mark.performance
@pytest.mark.performance
def test_native_memory_pass_does_not_time_or_reload_simulation_state(monkeypatch):
    from jeuxRPG.multiplayer import p2p_host

    sent = []

    class Connection:
        commands = iter((("tick",), ("stop",)))

        def recv(self):
            return next(self.commands)

        def send(self, message):
            sent.append(message)

        def close(self):
            return None

    class ForbiddenService:
        def __getattr__(self, name):
            raise AssertionError(
                f"Lecture d'état interdite pendant la passe mémoire: {name}"
            )

    class FakeHost:
        def __init__(self, **kwargs):
            self.service = ForbiddenService()

        def tick(self):
            return True

        def close(self):
            return None

    def forbidden_timer(*args, **kwargs):
        raise AssertionError(
            "Aucun chronométrage n'est autorisé pendant la passe mémoire."
        )

    tracing = {"active": False, "starts": 0, "stops": 0}

    def start_tracing():
        tracing["active"] = True
        tracing["starts"] += 1

    def stop_tracing():
        tracing["active"] = False
        tracing["stops"] += 1

    def get_traced_memory():
        assert tracing["active"]
        return 17, 29

    monkeypatch.setattr(p2p_host, "P2PHostRuntime", FakeHost)
    monkeypatch.setattr(time, "perf_counter", forbidden_timer)
    monkeypatch.setattr(time, "process_time", forbidden_timer)
    monkeypatch.setattr(time, "thread_time", forbidden_timer)
    monkeypatch.setattr(tracemalloc, "start", start_tracing)
    monkeypatch.setattr(tracemalloc, "is_tracing", lambda: tracing["active"])
    monkeypatch.setattr(tracemalloc, "get_traced_memory", get_traced_memory)
    monkeypatch.setattr(tracemalloc, "stop", stop_tracing)

    _native_tick_worker(
        Connection(),
        "unused.sqlite3",
        trace_memory=True,
        initial_game_time=0.0,
        measure_timing=False,
    )

    assert sent[0] == ("ready",)
    result = sent[1]
    assert result[0] == "result"
    assert result[2] is None
    assert result[3] is None
    assert result[4:6] == (17, 29)
    assert result[-1] == {}
    assert tracing == {"active": False, "starts": 1, "stops": 1}


@pytest.mark.performance
def test_native_cpu_pass_never_uses_tracemalloc(monkeypatch):
    from jeuxRPG.multiplayer import fields, map_building, p2p_host

    sent = []

    class Connection:
        commands = iter((("tick",), ("stop",)))

        def recv(self):
            return next(self.commands)

        def send(self, message):
            sent.append(message)

        def close(self):
            return None

    class Store:
        def list_running_sessions(self):
            return ("session-1",)

        def load_tutorial_data(self, session_id):
            return {
                "position": "clearing",
                "step": "first_fight",
                "characters": {},
                "_simulation_rng": {"state": 1},
            }

    class Service:
        simulation_store = Store()

        def simulation_entity_counts(self):
            return {}

        def simulation_session_count(self):
            return 1

    class FakeHost:
        def __init__(self, **kwargs):
            self.service = Service()

        def tick(self):
            return True

        def close(self):
            return None

    def forbidden_tracemalloc(*args, **kwargs):
        raise AssertionError("La passe CPU ne doit jamais utiliser tracemalloc.")

    monkeypatch.setattr(p2p_host, "P2PHostRuntime", FakeHost)
    monkeypatch.setattr(map_building, "spawners", lambda _map: ())
    monkeypatch.setattr(fields, "MAPS", {"clearing": {}})
    monkeypatch.setattr(
        sys.modules[__name__],
        "_simulation_snapshot_digest",
        lambda _host, _sessions: "normalized-hash",
    )
    monkeypatch.setattr(tracemalloc, "start", forbidden_tracemalloc)
    monkeypatch.setattr(tracemalloc, "get_traced_memory", forbidden_tracemalloc)
    monkeypatch.setattr(tracemalloc, "stop", forbidden_tracemalloc)
    monkeypatch.setattr(tracemalloc, "is_tracing", lambda: False)

    _native_tick_worker(
        Connection(),
        "unused.sqlite3",
        trace_memory=False,
        initial_game_time=0.0,
        measure_timing=True,
    )

    assert sent[0] == ("ready",)
    result = sent[1]
    assert result[0] == "result"
    assert result[2] is not None
    assert result[3] is not None
    assert result[-1]["state_sha256"] == "normalized-hash"


def test_native_tick_watchdog_terminates_blocking_child():
    process, connection = _start_isolated_process(_blocking_tick_worker, (10,))
    try:
        with pytest.raises(TimeoutError, match="host.tick"):
            _run_tick_with_timeout(process, connection, 50)
    finally:
        _stop_isolated_process(process, connection)
    assert multiprocessing.active_children() == []


@pytest.mark.performance
def test_native_tick_child_normal_exit_is_reported():
    process, connection = _start_isolated_process(_normal_tick_worker, (0.01,))
    try:
        wall_ms, cpu_ms, memory_current, memory_peak, _, _, _ = _run_tick_with_timeout(
            process, connection, 1000
        )
        assert wall_ms == pytest.approx(10, abs=5)
        assert cpu_ms == 0
        assert memory_current == 0
        assert memory_peak == 0
    finally:
        _stop_isolated_process(process, connection)
    assert multiprocessing.active_children() == []


@pytest.mark.performance
def test_native_tick_exception_is_not_hidden():
    process, connection = _start_isolated_process(_error_tick_worker, ())
    try:
        with pytest.raises(RuntimeError, match="ValueError: tick failed"):
            _run_tick_with_timeout(process, connection, 1000)
    finally:
        _stop_isolated_process(process, connection)


@pytest.mark.performance
def test_native_tick_parent_interruption_stops_child(monkeypatch):
    process, connection = _start_isolated_process(_blocking_tick_worker, (10,))

    def interrupt_poll(self, timeout=None):
        raise KeyboardInterrupt()

    monkeypatch.setattr(type(connection), "poll", interrupt_poll)
    try:
        with pytest.raises(KeyboardInterrupt):
            _run_tick_with_timeout(process, connection, 1000)
    finally:
        _stop_isolated_process(process, connection)
    assert multiprocessing.active_children() == []


@pytest.mark.performance
def test_native_tick_forced_child_exit_is_reaped():
    process, connection = _start_isolated_process(_crashing_tick_worker, ())
    try:
        with pytest.raises(ChildProcessError):
            _run_tick_with_timeout(process, connection, 1000)
    finally:
        _stop_isolated_process(process, connection, check_exit=False)
    assert multiprocessing.active_children() == []


def test_native_tick_parent_interruption_report_keeps_failure(tmp_path):
    output = tmp_path / "native-interrupted.json"
    _write_native_failure_report(output, 2, [1.0, 2.0], [0.5, 1.0], KeyboardInterrupt())

    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["sample_outcomes"]["attempts"] == 3
    assert report["sample_outcomes"]["successful"] == 2
    assert report["sample_outcomes"]["failed"] == 1
    assert report["sample_outcomes"]["incomplete"] == 1
    assert report["sample_outcomes"]["timeouts"] == 0
    assert report["sample_count"] == 2
    assert report["tick_wall_samples_ms"] == [1.0, 2.0]
    assert report["tick_cpu_samples_ms"] == [0.5, 1.0]
    assert report["error"]["type"] == "KeyboardInterrupt"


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


@pytest.mark.performance
def test_native_tick_startup_timeout_report_has_no_fake_attempt(tmp_path):
    output = tmp_path / "native-startup-timeout.json"

    _write_native_failure_report(
        output, -1, [], [], TimeoutError("child startup timeout")
    )

    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["sample_outcomes"] == {
        "attempts": 0,
        "successful": 0,
        "failed": 0,
        "incomplete": 0,
        "timeouts": 0,
        "failure_rate": 0.0,
    }
    assert report["error"]["type"] == "TimeoutError"
