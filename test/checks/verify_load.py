# ruff: noqa: E402
import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))

import argparse
import http.client
import json
import multiprocessing
import socket
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import suppress
from pathlib import Path

from jeuxRPG.multiplayer import tactics, tutorial
from jeuxRPG.multiplayer.server import RPGServer
from jeuxRPG.multiplayer.service import GameService
from scripts.performance_metrics import (
    environment_metadata,
    outcome_counts,
    summarize_samples,
)


def serve_load(database, tokens, connection):
    service = GameService(database, random_source=lambda: 0.5)
    server = RPGServer(
        ("127.0.0.1", 0), service, log_directory=Path(database).parent / ".logs"
    )
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    cpu_started = time.process_time()
    connection.send(server.server_address[1])
    try:
        while connection.recv() != "stop":
            cpu_seconds = time.process_time() - cpu_started
            try:
                import resource

                peak_rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
            except ImportError:
                peak_rss = None
            connection.send(
                {
                    "server_alive": thread.is_alive(),
                    "ticker_alive": server._ticker.is_alive(),
                    "active_combats": sum(
                        bool(service.state(token)["session"]["tutorial"]["battle"])
                        for token in tokens
                    ),
                    "server_cpu_seconds": round(cpu_seconds, 4),
                    "server_peak_rss_bytes": peak_rss,
                    "realms": service.realm_count,
                }
            )
    finally:
        server.shutdown()
        thread.join()
        server.server_close()
        service.close()
        connection.close()


def _prepare_clients(database, users, combat_users, fixed_zones):
    service = GameService(database, random_source=lambda: 0.5)
    clients = []
    for index in range(users):
        token = service.register(f"Charge{index}", "Knight")["token"]
        session = service.command(token, uuid.uuid4().hex, "tutorial")["session"]
        party = json.loads(
            service.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?", (session["id"],)
            ).fetchone()[0]
        )
        tutorial.migrate(party, service._now())
        combat = index < combat_users
        if fixed_zones:
            tutorial.fields.start(party, service._now())
            if not combat:
                party["step"] = "village"
            tutorial.fields.enter(
                party,
                "hunt" if combat else "rosee",
                [1, 8] if combat else [32, 20],
                service._now(),
            )
        if combat and not fixed_zones:
            tutorial.spawn(party, service._now(), lambda: 0.2, [], origin="explore")
        if combat:
            for character in party["characters"].values():
                character["stats"]["hp"].update(max=10000, current=10000)
            if fixed_zones:
                for mob, position in zip(
                    party["mobs"], ([4, 8], [5, 9], [6, 8]), strict=False
                ):
                    mob.update(
                        position=list(position), home=list(position), alerted=True
                    )
        elif not fixed_zones:
            party.update(
                step="village", position="rosee", visited=["clearing", "rosee"]
            )
        service.db.execute(
            "UPDATE tutorials SET data=? WHERE session_id=?",
            (json.dumps(party), session["id"]),
        )
        clients.append((token, combat))
    service.close()
    return clients


def run(
    seconds=30,
    users=30,
    combat_users=15,
    poll_interval=1,
    max_p95=None,
    fixed_zones=False,
):
    if (
        seconds <= 0
        or poll_interval <= 0
        or not 0 <= combat_users <= users
        or users < 1
    ):
        raise ValueError("Paramètres de charge invalides")
    with tempfile.TemporaryDirectory() as directory:
        clients = _prepare_clients(
            Path(directory) / "load.sqlite3", users, combat_users, fixed_zones
        )
        context = multiprocessing.get_context("spawn")
        connection, child = context.Pipe()
        process = context.Process(
            target=serve_load,
            args=(
                str(Path(directory) / "load.sqlite3"),
                [token for token, combat in clients if combat],
                child,
            ),
        )
        process.start()
        child.close()
        if not connection.poll(15):
            process.terminate()
            process.join()
            raise RuntimeError("Le serveur de test ne démarre pas")
        origin = f"http://127.0.0.1:{connection.recv()}"
        barrier = threading.Barrier(users)

        def client(item):
            token, combat = item
            transport = http.client.HTTPConnection(
                "127.0.0.1", int(origin.rsplit(":", 1)[1]), timeout=10
            )
            hashes, values = {}, {}
            measurements, errors, rejections, server_times, action_times = (
                [],
                [],
                [],
                [],
                [],
            )
            full_bytes = delta_bytes = full_count = delta_count = actions = 0
            request_attempts = 0
            successful_requests = 0
            failed_requests = 0
            incomplete_requests = 0
            timeout_requests = 0
            request_pending = False
            barrier.wait()
            deadline = time.monotonic() + seconds
            cycle = 0
            while time.monotonic() < deadline:
                started = time.monotonic()
                try:
                    if transport.sock is None:
                        transport = http.client.HTTPConnection(
                            "127.0.0.1",
                            int(origin.rsplit(":", 1)[1]),
                            timeout=10,
                        )
                    request_attempts += 1
                    request_pending = True
                    transport.request(
                        "GET",
                        "/api/state",
                        headers={
                            "Authorization": "Bearer " + token,
                            "X-RPG-Bundles": "1",
                            "X-RPG-Bundle-Hashes": json.dumps(hashes),
                        },
                    )
                    response = transport.getresponse()
                    body = response.read()
                    expected_length = response.getheader("Content-Length")
                    if expected_length is not None and len(body) != int(expected_length):
                        raise http.client.IncompleteRead(body, int(expected_length))
                    server_timing = response.getheader("Server-Timing")
                    if not server_timing:
                        raise http.client.IncompleteRead(body)
                    server_times.append(float(server_timing.split("=")[-1]))
                    if response.status != 200:
                        failed_requests += 1
                        request_pending = False
                        raise RuntimeError(f"HTTP {response.status}: {body.decode()}")
                    data = json.loads(body)
                    for key in data["removed"]:
                        values.pop(key, None)
                    values.update(data["bundles"])
                    if cycle == 0:
                        full_bytes += len(body)
                        full_count += 1
                    else:
                        delta_bytes += len(body)
                        delta_count += 1
                    hashes = data["hashes"]
                    measurements.append((time.monotonic() - started) * 1000)
                    successful_requests += 1
                    request_pending = False
                    if (
                        combat
                        and cycle % max(1, round(4 / poll_interval)) == 0
                        and values.get("session/tutorial/battle")
                    ):
                        battle = values["session/tutorial/battle"]
                        me = values["session/me"]
                        unit = battle["players"][me]
                        destination = (
                            [2, 8]
                            if cycle % max(1, round(8 / poll_interval)) == 0
                            else [1, 8]
                        )
                        route = tactics.path(
                            battle["map"], unit["position"], destination
                        )
                        if route:
                            params = {
                                "session_id": values["session/id"],
                                "revision": values["session/revision"],
                                "encounter": values[
                                    "session/tutorial/encounter_number"
                                ],
                                "x": destination[0],
                                "y": destination[1],
                                "path": route,
                            }
                            payload = json.dumps(
                                {
                                    "request_id": uuid.uuid4().hex,
                                    "action": "battle_move",
                                    "params": params,
                                }
                            ).encode()
                            action_started = time.monotonic()
                            request_attempts += 1
                            request_pending = True
                            transport.request(
                                "POST",
                                "/api/commands",
                                body=payload,
                                headers={
                                    "Authorization": "Bearer " + token,
                                    "Content-Type": "application/json",
                                    "X-RPG-Command-Ack": "1",
                                },
                            )
                            response = transport.getresponse()
                            response_body = response.read()
                            expected_length = response.getheader("Content-Length")
                            if expected_length is not None and len(response_body) != int(expected_length):
                                raise http.client.IncompleteRead(response_body, int(expected_length))
                            if response.status == 200:
                                actions += 1
                                action_times.append(
                                    (time.monotonic() - action_started) * 1000
                                )
                                successful_requests += 1
                                request_pending = False
                            elif response.status == 409:
                                rejections.append(json.loads(response_body)["error"])
                                failed_requests += 1
                                request_pending = False
                            else:
                                failed_requests += 1
                                request_pending = False
                                raise RuntimeError(
                                    f"HTTP {response.status}: {response_body.decode()}"
                                )
                except Exception as error:
                    errors.append(str(error))
                    if request_pending:
                        failed_requests += 1
                        if isinstance(error, (TimeoutError, socket.timeout)):
                            timeout_requests += 1
                        if isinstance(error, (http.client.IncompleteRead, json.JSONDecodeError)):
                            incomplete_requests += 1
                        request_pending = False
                    transport.close()
                cycle += 1
                time.sleep(max(0, poll_interval - (time.monotonic() - started)))
            transport.close()
            return (
                measurements,
                errors,
                rejections,
                full_bytes,
                delta_bytes,
                full_count,
                delta_count,
                actions,
                server_times,
                action_times,
                request_attempts,
                successful_requests,
                failed_requests,
                incomplete_requests,
                timeout_requests,
            )

        started = time.monotonic()
        try:
            health_samples = []
            with ThreadPoolExecutor(max_workers=users) as executor:
                futures = [executor.submit(client, item) for item in clients]
                unfinished = set(futures)
                while unfinished:
                    _, unfinished = wait(unfinished, timeout=60)
                    connection.send("inspect")
                    if not connection.poll(15):
                        raise RuntimeError(
                            "Le serveur ne répond plus pendant l'endurance"
                        )
                    health_samples.append(
                        {
                            "elapsed_seconds": round(time.monotonic() - started, 2),
                            **connection.recv(),
                        }
                    )
                results = [future.result() for future in futures]
            latencies = sorted(value for result in results for value in result[0])
            errors = [value for result in results for value in result[1]]
            server_times = sorted(value for result in results for value in result[8])
            action_times = sorted(value for result in results for value in result[9])
            request_attempts = sum(result[10] for result in results)
            successful_requests = sum(result[11] for result in results)
            failed_requests = sum(result[12] for result in results)
            incomplete_requests = sum(result[13] for result in results)
            timeout_requests = sum(result[14] for result in results)
            outcomes = outcome_counts(
                request_attempts,
                successful_requests,
                failed_requests,
                incomplete=incomplete_requests,
                timeouts=timeout_requests,
            )
            full_count = sum(result[5] for result in results)
            delta_count = sum(result[6] for result in results)
            full = sum(result[3] for result in results) / full_count if full_count else 0
            delta = sum(result[4] for result in results) / delta_count if delta_count else 0
            health = {
                key: value
                for key, value in health_samples[-1].items()
                if key != "elapsed_seconds"
            }
            latency_summary = summarize_samples(latencies)
            server_summary = summarize_samples(server_times)
            movement_summary = summarize_samples(action_times)
            latency_p95 = latency_summary["p95"]
            report = {
                "metadata": environment_metadata(
                    "http-load-smoke",
                    {
                        "seconds": seconds,
                        "users": users,
                        "combat_users": combat_users,
                        "poll_interval_seconds": poll_interval,
                        "max_p95_ms": max_p95,
                        "fixed_zones": fixed_zones,
                        "expected_state_requests_per_second_per_user": 1 / poll_interval,
                    },
                    len(latencies),
                ),
                "request_outcomes": outcomes,
                "fixed_zones": fixed_zones,
                "users": users,
                "combat_users": combat_users,
                "town_users": users - combat_users,
                "duration_seconds": round(time.monotonic() - started, 2),
                "state_requests": len(latencies),
                "successful_movement_actions": sum(result[7] for result in results),
                "expected_action_conflicts": [
                    value for result in results for value in result[2]
                ],
                "errors": errors,
                "latency_ms": latency_summary,
                "server_processing_ms": server_summary,
                "movement_latency_ms": movement_summary,
                "latency_target_ms": max_p95,
                "latency_target_met": bool(latencies)
                and bool(server_times)
                and (
                    max_p95 is None
                    or (
                        latency_p95 < max_p95
                        and (
                            not action_times
                            or movement_summary["p95"] < max_p95
                        )
                    )
                ),
                "average_full_bytes": round(full),
                "average_delta_bytes": round(delta),
                "reduction_percent": round(100 * (1 - delta / full), 1)
                if full
                else None,
                **health,
                "separate_server_process": True,
                "persistent_http_connections": True,
                "poll_interval_seconds": poll_interval,
                "fixture": f"{combat_users} independent combat sessions with real mob AI, boosted player HP to keep fighting; {users - combat_users} town sessions; {1 / poll_interval:g} state requests/second/user, movement every 4 seconds in combat; localhost",
            }
            report["health_samples"] = health_samples
            report["request_attempts"] = request_attempts
            report["successful_requests"] = successful_requests
            report["failed_requests"] = failed_requests
            report["incomplete_requests"] = incomplete_requests
            report["timeout_requests"] = timeout_requests
            report["error_rate"] = outcomes["failure_rate"]
            report["percentile_method"] = "nearest-rank (one-based rank, ceil(n*p))"
            return report
        finally:
            if process.is_alive():
                with suppress(OSError):
                    connection.send("stop")
                process.join(timeout=15)
            if process.is_alive():
                process.terminate()
                process.join()
            connection.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=int, default=30)
    parser.add_argument("--users", type=int, choices=range(1, 501), default=30)
    parser.add_argument("--output", default="test/load/30_users.json")
    parser.add_argument("--combat-users", type=int, choices=range(501), default=15)
    parser.add_argument(
        "--poll-interval", type=float, choices=(0.25, 0.5, 1), default=1
    )
    parser.add_argument("--max-p95", type=float)
    parser.add_argument("--fixed-zones", action="store_true")
    args = parser.parse_args()
    if args.combat_users > args.users:
        parser.error("--combat-users ne peut pas dépasser --users")
    report = run(
        args.seconds,
        users=args.users,
        combat_users=args.combat_users,
        poll_interval=args.poll_interval,
        max_p95=args.max_p95,
        fixed_zones=args.fixed_zones,
    )
    Path(args.output).write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False))
    raise SystemExit(
        bool(report["errors"])
        or not report["server_alive"]
        or not report["ticker_alive"]
        or not report["latency_target_met"]
    )
