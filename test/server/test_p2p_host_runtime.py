import json

from jeuxRPG.multiplayer.p2p_host import P2PHostRuntime


def test_host_runtime_close_is_idempotent():
    host = P2PHostRuntime()

    host.close()
    host.close()

    response = json.loads(host.handle({"type": "state", "client_id": "closed-client"}))

    assert response == {
        "status": 503,
        "body": {
            "error": "host_closed",
            "message": "L'hôte local est fermé.",
        },
    }


def test_host_runtime_handles_requests_before_close():
    host = P2PHostRuntime()

    try:
        registered = json.loads(
            host.handle(
                {
                    "type": "register",
                    "client_id": "lifecycle-client",
                    "name": "Joueur cycle de vie",
                    "class_name": "Knight",
                    "resume_token": "a" * 64,
                }
            )
        )

        assert registered["status"] == 200
        assert registered["body"]["player"]["name"] == "Joueur cycle de vie"

        host.close()

        closed = json.loads(
            host.handle({"type": "state", "client_id": "lifecycle-client"})
        )
        assert closed["status"] == 503
        assert closed["body"]["error"] == "host_closed"
    finally:
        host.close()
