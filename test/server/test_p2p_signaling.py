import pytest

from jeuxRPG.multiplayer.p2p_signaling import P2PSignalingBroker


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
