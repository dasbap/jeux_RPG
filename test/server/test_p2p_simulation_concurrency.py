import concurrent.futures
import json
import sqlite3
import threading

from jeuxRPG.multiplayer.simulation_contracts import SimulationState
from jeuxRPG.multiplayer.simulation_persistence import SQLiteSimulationStore


def test_concurrent_simulation_writes_use_revision_compare_and_swap(tmp_path):
    database = tmp_path / "concurrent-simulation.sqlite3"
    setup = sqlite3.connect(database)
    try:
        setup.executescript(
            """
            CREATE TABLE sessions (
                id TEXT PRIMARY KEY,
                revision INTEGER NOT NULL,
                state TEXT NOT NULL
            );
            CREATE TABLE tutorials (
                session_id TEXT PRIMARY KEY,
                data TEXT NOT NULL
            );
            CREATE TABLE events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                game_time REAL NOT NULL,
                message TEXT NOT NULL,
                sequence INTEGER NOT NULL DEFAULT 0,
                tick INTEGER NOT NULL DEFAULT 0,
                event_type TEXT NOT NULL DEFAULT 'message'
            );
            INSERT INTO sessions(id, revision, state)
            VALUES ('session-1', 4, 'running');
            INSERT INTO tutorials(session_id, data)
            VALUES ('session-1', '{"party":{"writer":"initial"}}');
            """
        )
    finally:
        setup.close()

    connections = [
        sqlite3.connect(database, timeout=5, check_same_thread=False),
        sqlite3.connect(database, timeout=5, check_same_thread=False),
    ]
    for connection in connections:
        connection.row_factory = sqlite3.Row

    stores = [SQLiteSimulationStore(connection) for connection in connections]
    barrier = threading.Barrier(2)
    initial = SimulationState(
        session_id="session-1",
        revision=4,
        tick=4,
        game_time=10.0,
        data={"party": {"writer": "initial"}},
    )

    def save(index):
        state = SimulationState(
            session_id=initial.session_id,
            revision=initial.revision,
            tick=initial.tick,
            game_time=initial.game_time,
            data={"party": {"writer": f"writer-{index}"}},
        )
        barrier.wait()
        return stores[index].save_state(state)

    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(save, index) for index in range(2)]
            outcomes = []
            for future in futures:
                try:
                    outcomes.append(("saved", future.result()))
                except RuntimeError as error:
                    outcomes.append(("rejected", str(error)))

        assert [outcome[0] for outcome in outcomes].count("saved") == 1
        assert [outcome[0] for outcome in outcomes].count("rejected") == 1

        row = (
            connections[0]
            .execute("SELECT revision FROM sessions WHERE id='session-1'")
            .fetchone()
        )
        persisted = json.loads(
            connections[0]
            .execute("SELECT data FROM tutorials WHERE session_id='session-1'")
            .fetchone()["data"]
        )
        assert row["revision"] == 5
        assert persisted["writer"] in {"writer-0", "writer-1"}

        loaded = stores[0].load_state("session-1", game_time=10.0)
        assert loaded.revision == 5
        assert loaded.data["party"]["writer"] == persisted["writer"]
    finally:
        for connection in connections:
            connection.close()
