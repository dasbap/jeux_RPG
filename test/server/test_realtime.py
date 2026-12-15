import asyncio
import json
import time
import uuid
from copy import deepcopy
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from test_serverless import Transport

from jeuxRPG.multiplayer import content, realtime_store
from jeuxRPG.multiplayer.realtime import Coordinator, create_app
from jeuxRPG.multiplayer.realtime_store import RuntimeStore, progress_signature
from jeuxRPG.multiplayer.schema import initialize
from jeuxRPG.multiplayer.turso import TursoConnection

ENV = {"RPG_ADMIN_TOKEN": "a" * 40}


def message(path, body=None, token=None):
    return {
        "path": path,
        "method": "POST" if body else "GET",
        "body": body,
        "host": "localhost",
        "peer": "127.0.0.1",
        "scheme": "http",
        "headers": {"authorization": "Bearer " + token} if token else {},
    }


def adventure(store):
    player = store.request(
        message("/api/register", {"name": "Alice", "class_name": "Knight"})
    )["body"]
    result = store.request(
        message(
            "/api/commands",
            {"request_id": uuid.uuid4().hex, "action": "tutorial", "params": {}},
            player["token"],
        )
    )
    assert result["status"] == 200
    store.saved(store.pending_batch())
    return player, result["body"]["session"]["id"]


def mutate(store, session_id, change):
    party = json.loads(
        store.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?", (session_id,)
        ).fetchone()[0]
    )
    change(party)
    store.db.execute(
        "UPDATE tutorials SET data=? WHERE session_id=?",
        (json.dumps(party), session_id),
    )
    return party


def test_refresh_and_combat_do_not_access_turso(monkeypatch):
    store = RuntimeStore(ENV)
    player, room = adventure(store)

    def blocked(*args, **kwargs):
        raise AssertionError("Accès distant pendant le jeu")

    monkeypatch.setattr(realtime_store, "TursoConnection", blocked)
    for _index in range(20):
        mutate(
            store,
            room,
            lambda party: party["characters"][player["player"]["id"]]["stats"][
                "hp"
            ].update(current=5),
        )
        response = store.request(message("/api/state", token=player["token"]))
        assert response["status"] == 200
        assert response["headers"]["X-RPG-Runtime"] == "memory"
    assert not store.pending
    store.close()


def test_rapid_progress_changes_are_coalesced_and_rooms_are_not_saved():
    store = RuntimeStore(ENV)
    player, room = adventure(store)
    identifier = player["player"]["id"]
    mutate(store, room, lambda party: party.update(position="rosee"))
    store.capture()
    store.saved(store.pending_batch())
    mutate(store, room, lambda party: party["characters"][identifier].update(exp=50))
    store.capture(now=100)
    assert store.due == 105
    mutate(store, room, lambda party: party["inventory"][identifier].update(wood=2))
    store.capture(now=102)
    assert store.due == 105
    saved = json.loads(store.pending[("tutorials", (room,))]["data"])
    mutate(
        store,
        room,
        lambda party: party.update(
            position=__import__(
                "jeuxRPG.multiplayer.world", fromlist=["PLACES"]
            ).PLACES["rosee"]["points"][0]["id"],
            combat_step="another-room",
        ),
    )
    store.capture(now=103)
    assert json.loads(store.pending[("tutorials", (room,))]["data"]) == saved
    assert saved["characters"][identifier]["exp"] == 50
    assert saved["inventory"][identifier]["wood"] == 2
    store.close()


def test_progress_signature_tracks_custom_quest_acceptance_progress_and_completion():
    base = {"position": "rosee", "inventory": {}, "characters": {}, "custom_quests": {}}
    accepted = {**base, "custom_quests": {"side": {"status": "active", "progress": 0}}}
    progressed = {
        **base,
        "custom_quests": {"side": {"status": "active", "progress": 1}},
    }
    completed = {
        **base,
        "custom_quests": {"side": {"status": "completed", "progress": 1}},
    }
    assert progress_signature(base) != progress_signature(accepted)
    assert progress_signature(accepted) != progress_signature(progressed)
    assert progress_signature(progressed) != progress_signature(completed)


def test_custom_quest_survives_runtime_restart_at_every_lifecycle_stage(monkeypatch):
    authored = deepcopy(content.DATA)
    side = {
        "id": "restart_side",
        "name": "Quête de redémarrage",
        "npc": "mira",
        "kind": "kill",
        "target": "goblin",
        "zone": "",
        "count": 1,
        "reward_xp": 0,
        "description": "Test de persistance",
        "requirements": {},
    }
    authored["quests"].append(side)
    monkeypatch.setattr(content, "DATA", authored)
    store = RuntimeStore(ENV)
    _, room = adventure(store)

    def load_party(runtime):
        return json.loads(
            runtime.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?", (room,)
            ).fetchone()[0]
        )

    def restart(runtime):
        snapshot = json.loads(runtime.snapshot())
        runtime.close()
        return RuntimeStore(ENV, snapshot)

    mutate(store, room, lambda party: content.quest_dialogue(party, "mira"))
    store.capture()
    accepted = load_party(store)
    assert accepted["custom_quests"][side["id"]] == {"status": "active", "progress": 0}
    store = restart(store)
    assert load_party(store)["custom_quests"][side["id"]] == {
        "status": "active",
        "progress": 0,
    }

    mutate(
        store,
        room,
        lambda party: content.quest_event(
            party, side["kind"], side["target"], side.get("zone")
        ),
    )
    store.capture()
    progressed = load_party(store)["custom_quests"][side["id"]]
    assert progressed["status"] == "active"
    assert progressed["progress"] == 1
    store = restart(store)
    assert load_party(store)["custom_quests"][side["id"]] == progressed

    mutate(store, room, lambda party: content.quest_dialogue(party, side["npc"]))
    store.capture()
    completed = load_party(store)["custom_quests"][side["id"]]
    assert completed["status"] == "completed"
    assert completed["progress"] == side["count"]
    store = restart(store)
    assert load_party(store)["custom_quests"][side["id"]] == completed
    store.close()


def test_active_custom_quest_and_progress_trigger_persistence():
    store = RuntimeStore(ENV)
    _, room = adventure(store)
    mutate(
        store,
        room,
        lambda party: party.setdefault("custom_quests", {}).update(
            side={"status": "active", "progress": 0}
        ),
    )
    store.capture()
    assert ("tutorials", (room,)) in store.pending
    store.saved(store.pending_batch())
    mutate(store, room, lambda party: party["custom_quests"]["side"].update(progress=1))
    store.capture()
    assert ("tutorials", (room,)) in store.pending
    saved = json.loads(store.pending[("tutorials", (room,))]["data"])
    assert saved["custom_quests"]["side"] == {"status": "active", "progress": 1}
    store.close()


def test_completed_quests_and_level_trigger_checkpoint():
    store = RuntimeStore(ENV)
    player, room = adventure(store)
    mutate(store, room, lambda party: party.update(quest="completed"))
    store.capture()
    assert ("tutorials", (room,)) in store.pending
    store.saved(store.pending_batch())
    mutate(
        store,
        room,
        lambda party: party["characters"][player["player"]["id"]].update(level=2),
    )
    store.capture()
    assert ("tutorials", (room,)) in store.pending
    store.close()


def test_accepting_mira_quest_is_saved_without_refresh_writes():
    store = RuntimeStore(ENV, clock=SimpleNamespace(now=lambda: 0, ratio=240))
    player, room = adventure(store)
    mutate(store, room, lambda party: party.update(step="village", position="mira"))
    store.capture()
    store.saved(store.pending_batch())
    state = store.request(message("/api/state", token=player["token"]))["body"][
        "session"
    ]
    result = store.request(
        message(
            "/api/commands",
            {
                "request_id": uuid.uuid4().hex,
                "action": "talk",
                "params": {
                    "npc": "mira",
                    "session_id": room,
                    "revision": state["revision"],
                },
            },
            player["token"],
        )
    )
    assert result["status"] == 200
    assert result["body"]["session"]["tutorial"]["quest"] == "active"
    assert (
        json.loads(store.pending[("tutorials", (room,))]["data"])["quest"] == "active"
    )
    store.saved(store.pending_batch())
    for _ in range(5):
        assert (
            store.request(message("/api/state", token=player["token"]))["status"] == 200
        )
    assert not store.pending
    store.close()


def test_mira_accepts_stale_revision_then_revalidates_changed_quest():
    store = RuntimeStore(ENV, clock=SimpleNamespace(now=lambda: 0, ratio=240))
    player, room = adventure(store)
    mutate(store, room, lambda party: party.update(step="village", position="mira"))
    state = store.request(message("/api/state", token=player["token"]))["body"][
        "session"
    ]
    params = {
        "npc": "mira",
        "session_id": room,
        "revision": state["revision"],
        "world_context": state["tutorial"]["world_context"],
    }
    store.db.execute("UPDATE sessions SET revision=revision+100 WHERE id=?", (room,))

    def talk():
        return store.request(
            message(
                "/api/commands",
                {"request_id": uuid.uuid4().hex, "action": "talk", "params": params},
                player["token"],
            )
        )

    accepted = talk()
    assert accepted["status"] == 200
    assert accepted["body"]["session"]["tutorial"]["quest"] == "active"
    stale = talk()
    assert stale["status"] == 200
    assert stale["body"]["session"]["tutorial"]["quest"] == "active"
    assert (
        stale["body"]["session"]["tutorial"]["quest_journal"]
        == accepted["body"]["session"]["tutorial"]["quest_journal"]
    )
    store.close()


def test_same_zone_room_does_not_change_signature():
    a = {"position": "rosee", "inventory": {}, "characters": {}}
    from jeuxRPG.multiplayer.world import PLACES

    point = PLACES["rosee"]["points"][0]["id"]
    assert progress_signature(a) == progress_signature({**a, "position": point})
    assert progress_signature(a) != progress_signature({**a, "position": "brume"})


def test_joystick_stop_cancels_route_without_checkpoint():
    from jeuxRPG.multiplayer import fields

    store = RuntimeStore(ENV, clock=SimpleNamespace(now=lambda: 0, ratio=240))
    player, room = adventure(store)
    identifier = player["player"]["id"]

    def prepare(party):
        fields.enter(party, "rosee", [32, 20], 0)
        party["battle"]["players"][identifier]["route"] = [[33, 20]]

    mutate(store, room, prepare)
    state = store.request(message("/api/state", token=player["token"]))["body"][
        "session"
    ]
    store.saved(store.pending_batch())
    store.db.execute("UPDATE sessions SET revision=revision+100 WHERE id=?", (room,))
    params = {
        "session_id": room,
        "revision": state["revision"],
        "encounter": state["tutorial"]["encounter_number"],
    }
    result = store.request(
        message(
            "/api/commands",
            {"request_id": uuid.uuid4().hex, "action": "stop_move", "params": params},
            player["token"],
        )
    )
    assert result["status"] == 200
    assert (
        result["body"]["session"]["tutorial"]["battle"]["players"][identifier]["route"]
        == []
    )
    assert ("tutorials", (room,)) not in store.pending
    assert any(table == "receipts" for table, _ in store.pending)
    params["encounter"] += 100
    result = store.request(
        message(
            "/api/commands",
            {"request_id": uuid.uuid4().hex, "action": "stop_move", "params": params},
            player["token"],
        )
    )
    assert result["status"] == 409
    store.close()


def test_persistence_is_batched_and_fenced(monkeypatch):
    transport = Transport()
    initialize(transport.db)
    monkeypatch.setattr(
        realtime_store,
        "TursoConnection",
        lambda *args: TursoConnection(
            "https://test.invalid", "test-token", transport=transport
        ),
    )
    store = RuntimeStore(
        {
            **ENV,
            "TURSO_DATABASE_URL": "https://test.invalid",
            "TURSO_AUTH_TOKEN": "test-token",
        }
    )
    _player = store.request(
        message("/api/register", {"name": "Alice", "class_name": "Knight"})
    )["body"]
    batch = store.pending_batch()
    store.persist(10, batch)
    store.saved(batch)
    assert transport.db.execute("SELECT name FROM players").fetchone()[0] == "Alice"
    assert not store.pending
    with pytest.raises(RuntimeError, match="remplacé"):
        store.persist(9, batch)
    assert not transport.db.in_transaction
    store.close()


def test_save_failure_keeps_changes_for_retry(monkeypatch):
    async def run():
        store = RuntimeStore(ENV)
        store.request(
            message("/api/register", {"name": "Alice", "class_name": "Knight"})
        )
        calls = []

        def persist(fence, batch):
            calls.append(batch)
            if len(calls) == 1:
                raise OSError("Turso indisponible")

        monkeypatch.setattr(store, "persist", persist)
        coordinator = Coordinator(ENV, store=store)
        await coordinator.save(store, 1)
        assert store.pending and store.last_save_error
        await coordinator.save(store, 1)
        assert not store.pending and store.save_count == 1
        store.close()

    asyncio.run(run())


def test_state_subscribers_are_notified_after_authoritative_commands():
    store = RuntimeStore(ENV)
    player = store.request(
        message("/api/register", {"name": "Alice", "class_name": "Knight"})
    )["body"]
    coordinator = Coordinator(ENV, store=store)
    updates = asyncio.Queue(maxsize=1)
    coordinator.state_subscribers.add(updates)

    async def run():
        result = await coordinator.rpc(
            message(
                "/api/commands",
                {
                    "request_id": uuid.uuid4().hex,
                    "action": "tutorial",
                    "params": {},
                },
                player["token"],
            )
        )
        assert result["status"] == 200
        assert updates.get_nowait() is True

    try:
        asyncio.run(run())
    finally:
        coordinator.state_subscribers.discard(updates)
        if coordinator.started:
            asyncio.run(coordinator.close())
        else:
            store.close()


def test_websocket_rpc_push_and_origin_protection():
    store = RuntimeStore(ENV)
    coordinator = Coordinator(ENV, store=store)
    reads = []
    original_rpc = coordinator.rpc

    async def counted_rpc(message):
        if message.get("path") == "/api/state":
            reads.append(message)
        return await original_rpc(message)

    coordinator.rpc = counted_rpc
    app = create_app(ENV, coordinator)
    with TestClient(app, base_url="http://localhost") as client:
        with (
            pytest.raises(WebSocketDisconnect),
            client.websocket_connect(
                "/api/ws", headers={"origin": "https://evil.test"}
            ),
        ):
            pass
        with client.websocket_connect(
            "/api/ws", headers={"origin": "http://localhost", "host": "localhost"}
        ) as socket:
            socket.send_json(
                {
                    "id": "register",
                    "path": "/api/register",
                    "method": "POST",
                    "body": {"name": "Alice", "class_name": "Knight"},
                }
            )
            registered = socket.receive_json()["result"]
            assert registered["status"] == 201
            socket.send_json(
                {
                    "id": "state",
                    "path": "/api/state",
                    "headers": {
                        "Authorization": "Bearer " + registered["body"]["token"]
                    },
                }
            )
            state = socket.receive_json()
            assert state["id"] == "state" and state["result"]["status"] == 200
            pushed = socket.receive_json()
            assert pushed["type"] == "state" and pushed["subscription"] == "state"
            assert pushed["result"]["headers"]["X-RPG-Runtime"] == "memory"
            socket.send_json({"type": "visibility", "active": False})
            while socket.receive_json().get("type") != "visibility":
                pass
            before = len(reads)
            time.sleep(0.7)
            socket.send_json({"type": "ping"})
            assert socket.receive_json()["type"] == "pong"
            assert len(reads) == before
            socket.send_json({"type": "visibility", "active": True})
            assert socket.receive_json()["type"] == "visibility"
            assert socket.receive_json()["type"] == "state"


def test_private_npc_notebook_and_news_stay_scoped_through_http_websocket_and_restore():
    from jeuxRPG.multiplayer import npc_notes

    store = RuntimeStore(ENV)
    alice = store.service.register("Alice", "Knight")
    lobby = store.service.command(alice["token"], uuid.uuid4().hex, "create")
    bob = store.service.register("Bob", "Knight")
    store.service.command(
        bob["token"], uuid.uuid4().hex, "join", invite=lobby["invite"]
    )
    session = store.service.command(alice["token"], uuid.uuid4().hex, "tutorial")[
        "session"
    ]
    session_id = session["id"]
    alice_id = alice["player"]["id"]
    bob_id = bob["player"]["id"]
    party = json.loads(
        store.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?", (session_id,)
        ).fetchone()["data"]
    )
    npc_notes.remember(
        party,
        alice_id,
        {
            "id": "mira",
            "name": "Mira",
            "rp_profile": {
                "kind": "person",
                "role": "capitaine",
                "social_class": "milieu modeste",
                "important": True,
                "persona": "private alice motive",
                "stats": {"hp": 20},
            },
        },
        "rosee",
        "Rosée",
    )
    npc_notes.remember(
        party,
        bob_id,
        {
            "id": "rusk",
            "name": "Rusk",
            "rp_profile": {
                "kind": "person",
                "role": "éclaireur",
                "social_class": "milieu modeste",
                "important": True,
                "persona": "private bob motive",
                "stats": {"hp": 18},
            },
        },
        "brume",
        "Brume",
    )
    npc_notes._book(party, alice_id)["people"]["mira"]["private_fact"] = (
        "private alice motive"
    )
    npc_notes._book(party, bob_id)["people"]["rusk"]["private_fact"] = (
        "private bob motive"
    )
    alice_report = {
        "id": "alice-public-report",
        "message": "La route de Rosée est ouverte.",
        "source": "adventurer",
        "confidence": "reported",
        "audience": "public",
        "at": 10,
        "received_at": 12,
    }
    bob_report = {
        "id": "bob-public-report",
        "message": "Un convoi arrive à Brume.",
        "source": "bard",
        "confidence": "rumour",
        "audience": "public",
        "at": 13,
        "received_at": 14,
    }
    npc_notes.hear(
        party,
        alice_id,
        {
            "id": "alice-bard",
            "name": "Barde Alice",
            "kind": "bard",
            "location": "Rosée",
            "news": [
                alice_report,
                {
                    **alice_report,
                    "id": "alice-private-report",
                    "message": "Une quête privée est en cours.",
                    "audience": "private",
                },
                {
                    **alice_report,
                    "id": "alice-team-report",
                    "message": "Une information réservée à l'équipe.",
                    "audience": "team",
                },
            ],
        },
    )
    npc_notes.hear(
        party,
        alice_id,
        {
            "id": "alice-bard",
            "name": "Barde Alice",
            "kind": "bard",
            "location": "Rosée",
            "news": [alice_report],
        },
    )
    npc_notes.hear(
        party,
        bob_id,
        {
            "id": "bob-bard",
            "name": "Barde Bob",
            "kind": "bard",
            "location": "Brume",
            "news": [
                bob_report,
                {
                    **bob_report,
                    "id": "bob-private-report",
                    "message": "Secret réservé à Bob.",
                    "audience": "private",
                },
                {
                    **bob_report,
                    "id": "bob-team-report",
                    "message": "Secret réservé à l'équipe de Bob.",
                    "audience": "team",
                },
            ],
        },
    )
    store.db.execute(
        "UPDATE tutorials SET data=? WHERE session_id=?",
        (json.dumps(party), session_id),
    )
    store.capture()
    store.saved(store.pending_batch())

    restored_store = RuntimeStore(ENV, durable=json.loads(store.snapshot()))
    try:
        for runtime in (store, restored_store):
            app = create_app(ENV, Coordinator(ENV, store=runtime))
            with TestClient(app, base_url="http://localhost") as client:
                for (
                    player,
                    own_person,
                    other_person,
                    own_news,
                    other_news,
                    own_fact,
                    other_fact,
                ) in (
                    (
                        alice,
                        "Mira",
                        "Rusk",
                        "alice-public-report",
                        "bob-public-report",
                        "private alice motive",
                        "private bob motive",
                    ),
                    (
                        bob,
                        "Rusk",
                        "Mira",
                        "bob-public-report",
                        "alice-public-report",
                        "private bob motive",
                        "private alice motive",
                    ),
                ):
                    headers = {"Authorization": "Bearer " + player["token"]}
                    response = client.get("/api/state", headers=headers)
                    assert response.status_code == 200
                    body = response.json()
                    notebook = body["session"]["tutorial"]["npc_notebook"]
                    assert "npc_notes" not in body["session"]["tutorial"]
                    names = {entry["name"] for entry in notebook["people"]}
                    assert own_person in names
                    assert other_person not in names
                    notebook_json = json.dumps(notebook)
                    assert own_fact in notebook_json
                    assert other_fact not in notebook_json
                    news = {report["id"]: report for report in notebook["news"]}
                    assert set(news) == {own_news}
                    assert other_news not in news
                    assert news[own_news]["confidence"] in ("reported", "rumour")
                    assert not any(
                        "private" in report["id"] for report in news.values()
                    )

                    with client.websocket_connect(
                        "/api/ws",
                        headers={"origin": "http://localhost", "host": "localhost"},
                    ) as socket:
                        socket.send_json(
                            {
                                "id": "private-state",
                                "path": "/api/state",
                                "headers": headers,
                            }
                        )
                        direct = socket.receive_json()
                        assert direct["id"] == "private-state"
                        assert direct["result"]["status"] == 200
                        pushed = socket.receive_json()
                        assert pushed["type"] == "state"
                        direct_notebook = direct["result"]["body"]["session"][
                            "tutorial"
                        ]["npc_notebook"]
                        assert direct_notebook == notebook

                        pushed_result = pushed["result"]
                        assert pushed_result["status"] == 200
                        pushed_body = pushed_result["body"]
                        assert pushed_body["bundle_protocol"] == 1
                        pushed_notebook = pushed_body["bundles"][
                            "session/tutorial/npc_notebook"
                        ]
                        pushed_notebook_json = json.dumps(pushed_notebook)
                        assert own_fact in pushed_notebook_json
                        assert other_fact not in pushed_notebook_json
                        pushed_names = {
                            entry["name"] for entry in pushed_notebook["people"]
                        }
                        assert own_person in pushed_names
                        assert other_person not in pushed_names
                        pushed_news = {
                            report["id"] for report in pushed_notebook["news"]
                        }
                        assert pushed_news == {own_news}
    finally:
        restored_store.close()
        store.close()


def test_http_compatibility_reads_same_memory():
    store = RuntimeStore(ENV)
    app = create_app(ENV, Coordinator(ENV, store=store))
    with TestClient(app, base_url="http://localhost") as client:
        registered = client.post(
            "/api/register", json={"name": "Alice", "class_name": "Knight"}
        )
        assert registered.status_code == 201
        token = registered.json()["token"]
        state = client.get("/api/state", headers={"authorization": "Bearer " + token})
        assert state.status_code == 200
        assert state.headers["x-rpg-runtime"] == "memory"
        assert client.get("/api/admin/accounts").status_code == 401


@pytest.mark.parametrize("public", ["", "https://game.example.test"])
def test_new_deployment_validates_origin_before_relay_to_old_owner(public):
    common = {
        **ENV,
        "VERCEL": "1",
        "VERCEL_PROJECT_PRODUCTION_URL": "game.vercel.app",
        "RPG_PUBLIC_ORIGIN": public,
    }
    old = {**common, "VERCEL_URL": "old.vercel.app"}
    new = {**common, "VERCEL_URL": "new.vercel.app"}
    store = RuntimeStore(old)
    coordinator = Coordinator(new, store=store)
    received = []
    original = coordinator.rpc

    async def record(item):
        received.append(item)
        return await original(item)

    coordinator.rpc = record
    with TestClient(
        create_app(new, coordinator), base_url="https://new.vercel.app"
    ) as client:
        accepted = client.get(
            "/api/admin/accounts", headers={"origin": "https://new.vercel.app"}
        )
        assert accepted.status_code == 401
        assert accepted.json()["error"] == "unauthorized"
        canonical = "game.example.test" if public else "game.vercel.app"
        assert received[0]["host"] == canonical
        assert received[0]["headers"]["origin"] == "https://" + canonical
        for headers, error in [
            ({"host": "evil.test", "origin": "https://evil.test"}, "invalid_host"),
            ({"origin": "https://evil.test"}, "invalid_origin"),
            (
                {"origin": "https://new.vercel.app", "sec-fetch-site": "cross-site"},
                "invalid_origin",
            ),
            (
                {"host": "evil.test", "x-forwarded-host": "new.vercel.app"},
                "invalid_host",
            ),
        ]:
            rejected = client.get("/api/admin/accounts", headers=headers)
            assert rejected.status_code == 403
            assert rejected.json()["error"] == error
        assert len(received) == 1


def test_realtime_serves_all_modular_frontend_assets():
    app = create_app(ENV, Coordinator(ENV, store=RuntimeStore(ENV)))
    with TestClient(app, base_url="http://localhost") as client:
        for path in (
            "/app_core.js",
            "/app_world.js",
            "/app_skills.js",
            "/app_tutorial.js",
            "/app_battle.js",
            "/app_camera.js",
            "/app_social.js",
            "/app_bootstrap.js",
            "/app_session.js",
            "/app.js",
        ):
            response = client.get(path)
            assert response.status_code == 200, path
            assert response.headers["content-type"].startswith("text/javascript")


def test_catalogue_does_not_start_a_database_or_coordinator(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("Le catalogue ne doit pas démarrer le moteur")

    monkeypatch.setattr(RuntimeStore, "load", blocked)
    app = create_app(ENV)
    with TestClient(app, base_url="http://localhost") as client:
        response = client.get("/api/classes")
        assert response.status_code == 200
        assert any(item["id"] == "Knight" for item in response.json())
        assert not app.state.coordinator.started
        home = client.get("/")
        assert home.status_code == 200
        assert "{{CLASS_OPTIONS}}" not in home.text
        assert 'value="Knight"' in home.text


@pytest.mark.parametrize("automatic", [False, True])
def test_inn_exit_survives_runtime_snapshot_restore(monkeypatch, automatic):
    from jeuxRPG.multiplayer import fatigue, inns
    from jeuxRPG.multiplayer.service import GameError

    rules = dict(fatigue.DEFAULT_RULES, enabled=True)
    monkeypatch.setattr(fatigue, "settings", lambda: rules)
    store = RuntimeStore(ENV)
    restored = None
    try:
        player, room = adventure(store)
        identifier = player["player"]["id"]

        def enter(party):
            record = fatigue.state(party, identifier, 0, rules)
            record.update(mode="inn", inn_id="test_inn", inn_until=180)
            party["autosave_checkpoint"] = party.get("autosave_checkpoint", 0) + 1

        mutate(store, room, enter)
        store.capture()
        store.saved(store.pending_batch())

        def leave(party):
            if automatic:
                fatigue.tick(
                    party,
                    180,
                    3,
                    {"resource_interval_real": 1},
                    force=True,
                )
            else:
                inns.execute(
                    party, identifier, "test_inn", "leave", "auto", 0, 1, GameError
                )

        mutate(store, room, leave)
        store.capture()
        assert ("tutorials", (room,)) in store.pending
        restored = RuntimeStore(ENV, durable=json.loads(store.snapshot()))
        saved = json.loads(
            restored.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?", (room,)
            ).fetchone()[0]
        )
        assert saved["fatigue"][identifier]["mode"] == "idle"
        assert "inn_until" not in saved["fatigue"][identifier]
        assert "inn_id" not in saved["fatigue"][identifier]
    finally:
        if restored:
            restored.close()
        store.close()


def test_progress_signature_tracks_personal_npc_notebook_changes():
    before = {
        "npc_notes": {
            "p": {"people": {}, "adventurers": {}},
            "q": {"people": {}, "adventurers": {}},
        }
    }
    after = deepcopy(before)
    after["npc_notes"]["p"]["people"]["mira"] = {"name": "Mira", "seen": ["rosee"]}

    assert progress_signature(before) != progress_signature(after)
