import json
import time

from jeuxRPG.multiplayer.p2p_host import (
    RESUME_TOKEN_TTL_SECONDS,
    P2PHostRuntime,
)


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
        assert "token" not in registered["body"]

        host.close()

        closed = json.loads(
            host.handle({"type": "state", "client_id": "lifecycle-client"})
        )
        assert closed["status"] == 503
        assert closed["body"]["error"] == "host_closed"
    finally:
        host.close()


def test_host_runtime_reopens_file_backed_database(tmp_path):
    database_path = tmp_path / "p2p-host.sqlite3"
    host = P2PHostRuntime(database_path=str(database_path))

    host.register(
        "persistent-client",
        "Joueur persistant",
        "Knight",
        "b" * 64,
    )
    created = host.command("persistent-client", "persistent-create", "create", {})
    session_id = created["session"]["id"]
    revision = created["session"]["revision"]
    host.close()

    restored = P2PHostRuntime(database_path=str(database_path))
    try:
        row = restored.db.execute(
            "SELECT revision FROM sessions WHERE id=?",
            (session_id,),
        ).fetchone()
        assert row is not None
        assert row["revision"] == revision

        resumed = restored.resume(
            "persistent-client",
            "b" * 64,
            "c" * 64,
            session_id,
        )
        assert resumed["state"]["revision"] == revision
        assert resumed["resume_token"] == "c" * 64
        assert "token" not in resumed
        assert restored.state("persistent-client", session_id)["revision"] == revision
    finally:
        restored.close()


def test_resume_token_is_rotated_and_cannot_be_reused():
    host = P2PHostRuntime()
    try:
        host.register("rotate-client", "Joueur rotation", "Knight", "d" * 64)

        resumed = host.resume("rotate-client", "d" * 64, "e" * 64)

        assert resumed["resume_token"] == "e" * 64
        assert host.db.execute(
            "SELECT resume_token_hash FROM p2p_clients WHERE client_id=?",
            ("rotate-client",),
        ).fetchone()["resume_token_hash"]
        response = json.loads(
            host.handle(
                {
                    "type": "resume",
                    "client_id": "rotate-client",
                    "resume_token": "d" * 64,
                    "next_resume_token": "f" * 64,
                }
            )
        )
        assert response["status"] == 401
    finally:
        host.close()


def test_resume_rejects_expired_and_revoked_tokens():
    host = P2PHostRuntime()
    try:
        host.register("expired-client", "Joueur expiré", "Knight", "1" * 64)
        host.db.execute(
            "UPDATE p2p_clients SET expires_at=? WHERE client_id=?",
            (time.time() - 1, "expired-client"),
        )
        expired = json.loads(
            host.handle(
                {
                    "type": "resume",
                    "client_id": "expired-client",
                    "resume_token": "1" * 64,
                    "next_resume_token": "2" * 64,
                }
            )
        )
        assert expired["status"] == 401

        host.register("revoked-client", "Joueur révoqué", "Knight", "3" * 64)
        host.revoke("revoked-client")
        revoked = json.loads(
            host.handle(
                {
                    "type": "resume",
                    "client_id": "revoked-client",
                    "resume_token": "3" * 64,
                    "next_resume_token": "4" * 64,
                }
            )
        )
        assert revoked["status"] == 401
    finally:
        host.close()


def test_resume_token_expiry_is_bounded():
    assert RESUME_TOKEN_TTL_SECONDS == 30 * 24 * 60 * 60


def test_resume_rejects_malformed_or_unchanged_rotation_token():
    host = P2PHostRuntime()
    try:
        host.register("invalid-client", "Joueur invalide", "Knight", "5" * 64)

        for next_token in ("invalid", "5" * 64):
            response = json.loads(
                host.handle(
                    {
                        "type": "resume",
                        "client_id": "invalid-client",
                        "resume_token": "5" * 64,
                        "next_resume_token": next_token,
                    }
                )
            )
            assert response["status"] == 401
    finally:
        host.close()
