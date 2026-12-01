"""Measure independent local coordinators against a dedicated, empty real D1 Worker.

This measures D1 transactions, not Vercel transport or browser rendering.
"""

# ruff: noqa: E402
import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))


import argparse
import asyncio
import json
import math
import re
import secrets
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import dotenv_values

from jeuxRPG.multiplayer.d1_client import D1Client, SnapshotConflict
from jeuxRPG.multiplayer.d1_runtime import RUNTIME_KEYS, D1Coordinator, changes
from jeuxRPG.multiplayer.realtime_store import TABLES, RuntimeStore


def validate_target(environment):
    url = urlsplit(environment.get("RPG_D1_WORKER_URL", ""))
    if (
        url.scheme != "https"
        or not re.fullmatch(
            r"jeux-rpg-load-test-\d{8}\.[a-z0-9-]+\.workers\.dev", url.netloc
        )
        or url.path not in ("", "/")
        or url.query
        or url.fragment
        or environment.get("RPG_DATABASE_BACKEND") != "d1"
    ):
        raise ValueError(
            "Charge réservée à un Worker D1 dédié jeux-rpg-load-test-AAAAMMJJ"
        )


def distribution(values):
    if not values:
        return {"count": 0}
    values = sorted(values)
    return {
        "count": len(values),
        "p50": round(values[math.ceil(len(values) * 0.5) - 1], 2),
        "p95": round(values[math.ceil(len(values) * 0.95) - 1], 2),
        "max": round(values[-1], 2),
    }


class MeasuredClient(D1Client):
    def __init__(self, environment):
        super().__init__(environment)
        self.lock = threading.Lock()
        self.samples = []
        self.conflicts = 0

    def request(self, operation, **fields):
        started = time.perf_counter()
        try:
            result = super().request(operation, **fields)
        except SnapshotConflict:
            with self.lock:
                self.conflicts += 1
            raise
        if operation in ("runtime_snapshot", "commit_runtime"):
            with self.lock:
                self.samples.append(
                    {
                        "operation": operation,
                        "ms": (time.perf_counter() - started) * 1000,
                        "bytes": len(
                            json.dumps(
                                result, ensure_ascii=False, separators=(",", ":")
                            ).encode()
                        ),
                    }
                )
        return result


def message(path, index, token=None, body=None):
    return {
        "path": path,
        "method": "POST" if body is not None else "GET",
        "body": body,
        "host": "localhost",
        "scheme": "https",
        "peer": f"10.0.0.{index + 1}",
        "headers": {"authorization": "Bearer " + token} if token else {},
    }


def assert_empty(snapshot):
    if any(rows for table, rows in snapshot.items() if table != "meta"):
        raise RuntimeError(
            "La base dédiée doit être vide ; aucune donnée existante ne sera effacée"
        )


def cleanup(client):
    snapshot = client.runtime_snapshot()
    metadata = {row["key"]: row["value"] for row in snapshot["meta"]}
    changes = {
        (table, tuple(row[key] for key in RUNTIME_KEYS[table])): None
        for table in reversed(tuple(RUNTIME_KEYS))
        if table != "meta"
        for row in snapshot[table]
    }
    # The dedicated fixture is bounded to 40 users and ten rounds.
    # Refuse an oversized cleanup instead of breaking FK atomicity across batches.
    if len(changes) > 1000:
        raise RuntimeError(
            "Nettoyage supérieur à 1000 lignes : conserver la cible isolée pour inspection"
        )
    client.commit_runtime(int(metadata.get("runtime_fence", 0)), changes)
    assert_empty(client.runtime_snapshot())


def prepare_fixture(client, environment, users):
    snapshot = client.runtime_snapshot()
    assert_empty(snapshot)
    metadata = {row["key"]: row["value"] for row in snapshot["meta"]}
    store = RuntimeStore(environment, {key: snapshot[key] for key in TABLES})
    tokens, sessions = [], []
    try:
        for index in range(users):
            account = store.service.account_login(
                f"Load{index}", secrets.token_urlsafe(24), signup=True
            )
            token = account["token"]
            store.service.account_character(
                token, "create", name=f"Load{index}", class_name="Knight"
            )
            session = store.service.command(
                token, f"load-setup-{index:04d}", "tutorial", field_mode=True
            )["session"]
            tokens.append(token)
            sessions.append(session)
        after = {table: store.rows(table) for table in RUNTIME_KEYS}
        client.commit_runtime(
            int(metadata.get("runtime_fence", 0)), changes(snapshot, after)
        )
        return tokens, sessions
    finally:
        store.close()


async def run(environment, users=40, instances=4, rounds=3, deadline_seconds=30):
    validate_target(environment)
    if (
        not 1 <= users <= 40
        or not 1 <= instances <= users
        or not 1 <= rounds <= 10
        or not 0 < deadline_seconds <= 120
    ):
        raise ValueError("Charge bornée : 1–40 joueurs, 1–N instances, 1–10 tours")
    environment = {
        **environment,
        "RPG_RUNTIME_MODE": "d1",
        "VERCEL": "1",
        "VERCEL_URL": "localhost",
        "RPG_RUNTIME_REALMS": "1",
    }
    client = MeasuredClient(environment)
    if client.health().get("runtime_transactions") != 1:
        raise RuntimeError("Le Worker ne prend pas en charge les transactions D1")
    assert_empty(client.runtime_snapshot())
    coordinators = [D1Coordinator(environment, client) for _ in range(instances)]
    tokens, sessions = [], []
    report = {
        "users": users,
        "instances": instances,
        "rounds": rounds,
        "scope": "local Python coordinators -> real Cloudflare Worker/D1; no Vercel, WebSocket or browser",
        "errors": [],
        "client_deadline_seconds": deadline_seconds,
        "runtime_flags": {
            "living_world": environment.get("RPG_LIVING_WORLD") == "1",
            "realms": 1,
        },
        "workload": f"{users} independent field adventures; alternating state reads and stop_move commands; one burst per round",
        "payload_measurement": "UTF-8 JSON reserialization of Worker responses; excludes HTTP headers",
    }
    try:
        tokens, sessions = await asyncio.to_thread(
            prepare_fixture, client, environment, users
        )
        print(f"Fixture D1 prête : {users} personnages fictifs", flush=True)
        client.samples.clear()
        client.conflicts = 0
        latencies, settled_latencies, trips = [], [], []
        expired_requests = set()
        started = time.perf_counter()

        async def operation(index, turn):
            start = time.perf_counter()
            expired = False
            try:
                body = (
                    {
                        "request_id": f"load-stop-{index:04d}-{turn}",
                        "action": "stop_move",
                        "params": {
                            "session_id": sessions[index]["id"],
                            "revision": sessions[index]["revision"],
                        },
                    }
                    if (turn + index) % 2
                    else None
                )
                result = await coordinators[index % instances].rpc(
                    message(
                        "/api/commands" if body else "/api/state",
                        index,
                        tokens[index],
                        body,
                    )
                )
                if result["status"] != 200:
                    raise RuntimeError(
                        f"HTTP {result['status']}: {result['body'].get('message', '')}"
                    )
                sessions[index] = result["body"]["session"]
                trips.append(int(result["headers"]["X-RPG-D1-Trips"]))
            except asyncio.CancelledError:
                expired = True
                report["errors"].append(
                    {"user": index, "round": turn, "error": "client_deadline"}
                )
                raise
            except Exception as error:
                report["errors"].append(
                    {
                        "user": index,
                        "round": turn,
                        "error": "client_deadline"
                        if (index, turn) in expired_requests
                        else str(error),
                    }
                )
            finally:
                elapsed = (time.perf_counter() - start) * 1000
                settled_latencies.append(elapsed)
                latencies.append(
                    deadline_seconds * 1000
                    if expired or (index, turn) in expired_requests
                    else elapsed
                )

        for turn in range(rounds):
            tasks = {
                asyncio.create_task(operation(index, turn)): index
                for index in range(users)
            }
            _, pending = await asyncio.wait(tasks, timeout=deadline_seconds)
            for task in pending:
                expired_requests.add((tasks[task], turn))
                task.cancel()
            # rpc waits for an in-flight commit even after a client timeout.
            # Drain it before inspecting state or cleaning the isolated fixture.
            await asyncio.gather(*tasks, return_exceptions=True)
            print(f"Charge D1 : tour {turn + 1}/{rounds} terminé", flush=True)
            if pending:
                report["stopped_after_deadline"] = True
                break
        report.update(
            {
                "rounds_executed": turn + 1,
                "duration_seconds": round(time.perf_counter() - started, 2),
                "latency_ms_including_queue": distribution(latencies),
                "settlement_ms_including_cancelled_commits": distribution(
                    settled_latencies
                ),
                "d1_trips_per_success": distribution(trips),
                "conflicts": client.conflicts,
                "successful_operations": len(trips),
                "snapshot_payload_bytes": distribution(
                    [
                        s["bytes"]
                        for s in client.samples
                        if s["operation"] == "runtime_snapshot"
                    ]
                ),
                "snapshot_roundtrip_ms": distribution(
                    [
                        s["ms"]
                        for s in client.samples
                        if s["operation"] == "runtime_snapshot"
                    ]
                ),
                "commit_roundtrip_ms": distribution(
                    [
                        s["ms"]
                        for s in client.samples
                        if s["operation"] == "commit_runtime"
                    ]
                ),
            }
        )
        # Rebuild an engine solely from committed D1 data, then verify its roster.
        snapshot = client.runtime_snapshot()
        resumed = RuntimeStore(
            environment, {table: snapshot[table] for table in TABLES}
        )
        try:
            for index, token in enumerate(tokens):
                if resumed.service.state(token)["player"]["name"] != f"Load{index}":
                    raise RuntimeError("Reprise d'un personnage fictif invalide")
        finally:
            resumed.close()
        cold = await D1Coordinator(environment, client).rpc(
            message("/api/state", 0, tokens[0])
        )
        if cold["status"] != 200:
            raise RuntimeError("Reprise d'un coordinateur froid invalide")
        report["cold_coordinator_resume_verified"] = 1
        report["cold_resume_verified"] = len(tokens)
        return report
    finally:
        await asyncio.to_thread(cleanup, client)
        report["cleanup_verified"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--users", type=int, default=40)
    parser.add_argument("--instances", type=int, default=4)
    parser.add_argument("--rounds", type=int, default=3)
    args = parser.parse_args()
    report = asyncio.run(
        run(dotenv_values(args.env_file), args.users, args.instances, args.rounds)
    )
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))
    return bool(report["errors"])


if __name__ == "__main__":
    raise SystemExit(main())
