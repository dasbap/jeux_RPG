import json

import pytest

from jeuxRPG.multiplayer.p2p_signaling import P2PSignalingBroker
from jeuxRPG.multiplayer.realtime_store import RuntimeStore


def description(kind="offer", sdp="v=0\\r\\n"):
    return {"type": kind, "description": {"type": kind, "sdp": sdp}}


def test_signal_is_delivered_only_to_the_target_and_session():
    broker = P2PSignalingBroker(clock=lambda: 10)
    broker.publish("session-a", "player-a", "player-b", description())
    assert broker.poll("session-a", "player-c") == []
    assert broker.poll("session-b", "player-b") == []
    messages = broker.poll("session-a", "player-b")
    assert len(messages) == 1
    assert messages[0]["from_player_id"] == "player-a"
    assert messages[0]["message"] == description()
    assert broker.poll("session-a", "player-b") == []


@pytest.mark.parametrize(
    "message",
    [
        {},
        {"type": "command", "payload": {"action": "attack"}},
        {"type": "offer", "description": {"type": "answer", "sdp": "v=0"}},
        {"type": "answer", "description": {"type": "answer", "sdp": ""}},
        {"type": "ice", "candidate": {"candidate": ""}},
    ],
)
def test_invalid_signaling_messages_are_rejected(message):
    broker = P2PSignalingBroker()
    with pytest.raises(ValueError):
        broker.publish("session-a", "player-a", "player-b", message)


def test_signaling_queue_is_bounded_and_expires_messages():
    now = [100]
    broker = P2PSignalingBroker(clock=lambda: now[0], message_ttl=5, max_pending=1)
    broker.publish("session-a", "player-a", "player-b", description())
    with pytest.raises(OverflowError):
        broker.publish("session-a", "player-c", "player-b", description("answer"))
    now[0] += 6
    broker.publish("session-a", "player-c", "player-b", description("answer"))
    messages = broker.poll("session-a", "player-b")
    assert len(messages) == 1
    assert messages[0]["from_player_id"] == "player-c"


def test_signaling_rejects_self_delivery_and_closes_cleanly():
    broker = P2PSignalingBroker()
    with pytest.raises(ValueError):
        broker.publish("session-a", "player-a", "player-a", description())
    broker.close()
    assert broker.poll("session-a", "player-b") == []


def test_serverless_signaling_survives_runtime_snapshot_and_stays_session_scoped():
    environment = {"RPG_ADMIN_TOKEN": "a" * 40}
    store = RuntimeStore(environment)
    restored = None
    try:
        first = store.service.register("Alice", "Knight")
        second = store.service.register("Bob", "Mage")
        outsider = store.service.register("Charlie", "Knight")
        created = store.service.command(first["token"], "signal-create", "create")
        joined = store.service.command(
            second["token"],
            "signal-join",
            "join",
            invite=created["invite"],
        )
        session_id = joined["session"]["id"]
        first_id = store.service._authenticate(first["token"])["id"]
        second_id = store.service._authenticate(second["token"])["id"]
        offer = {
            "type": "offer",
            "description": {"type": "offer", "sdp": "v=0\\r\\n"},
        }

        sent = store.request(
            {
                "path": "/api/p2p/signal/send",
                "method": "POST",
                "body": {
                    "session_id": session_id,
                    "to_player_id": second_id,
                    "message": offer,
                },
                "host": "localhost",
                "peer": "127.0.0.1",
                "scheme": "http",
                "headers": {"Authorization": "Bearer " + first["token"]},
            }
        )
        assert sent["status"] == 202
        snapshot = json.loads(store.snapshot())
        assert len(snapshot["p2p_signals"]) == 1
        assert snapshot["p2p_signals"][0]["recipient_id"] == second_id

        restored = RuntimeStore(environment, snapshot)
        received = restored.request(
            {
                "path": "/api/p2p/signal/poll",
                "method": "POST",
                "body": {"session_id": session_id},
                "host": "localhost",
                "peer": "127.0.0.1",
                "scheme": "http",
                "headers": {"Authorization": "Bearer " + second["token"]},
            }
        )
        assert received["status"] == 200
        assert received["body"] == {
            "messages": [
                {
                    "session_id": session_id,
                    "from_player_id": first_id,
                    "message": offer,
                }
            ]
        }

        unauthorized = restored.request(
            {
                "path": "/api/p2p/signal/poll",
                "method": "POST",
                "body": {"session_id": session_id},
                "host": "localhost",
                "peer": "127.0.0.1",
                "scheme": "http",
                "headers": {"Authorization": "Bearer " + outsider["token"]},
            }
        )
        assert unauthorized["status"] == 404
        assert json.loads(restored.snapshot())["p2p_signals"] == []
    finally:
        if restored is not None:
            restored.close()
        store.close()
