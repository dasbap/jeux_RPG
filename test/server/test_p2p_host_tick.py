import concurrent.futures
import json

import pytest

from jeuxRPG.multiplayer.p2p_host import P2PHostRuntime
from jeuxRPG.multiplayer.service import GameError


def test_p2p_host_owns_tick_scheduling_and_skips_idle_sessions(monkeypatch):
    host = P2PHostRuntime()
    calls = []
    monkeypatch.setattr(host.service, "tick", lambda **kwargs: calls.append(kwargs))
    try:
        assert host.tick() is False
        assert calls == []

        host.register("tick-first", "Premier tick", "Knight", "a" * 64)
        host.register("tick-second", "Second tick", "Mage", "b" * 64)
        created = host.command("tick-first", "tick-create", "create", {})
        assert host.tick() is True

        joined = host.command(
            "tick-second",
            "tick-join",
            "join",
            {"invite": created["invite"]},
        )
        started = host.command(
            "tick-first",
            "tick-start",
            "start",
            {
                "session_id": joined["session"]["id"],
                "revision": joined["session"]["revision"],
            },
        )
        assert started["session"]["state"] == "running"
        assert host.tick() is True
        assert calls == [
            {"prepare_views": False},
            {"prepare_views": False},
        ]
    finally:
        host.close()


def test_p2p_host_tick_rejects_a_closed_runtime():
    host = P2PHostRuntime()
    host.close()

    with pytest.raises(GameError) as rejected:
        host.tick()

    assert rejected.value.code == "host_closed"
    assert rejected.value.status == 503


def test_p2p_host_close_is_safe_under_concurrent_calls():
    host = P2PHostRuntime()

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        futures = [executor.submit(host.close) for _ in range(16)]
        for future in futures:
            future.result()

    assert host.closed is True


def test_projection_preparation_does_not_mutate_authoritative_state():
    host = P2PHostRuntime()
    try:
        host.register("projection-first", "Premier joueur", "Knight", "c" * 64)
        host.register("projection-second", "Second joueur", "Mage", "d" * 64)
        created = host.command("projection-first", "projection-create", "create", {})
        joined = host.command(
            "projection-second",
            "projection-join",
            "join",
            {"invite": created["invite"]},
        )
        started = host.command(
            "projection-first",
            "projection-start",
            "start",
            {
                "session_id": joined["session"]["id"],
                "revision": joined["session"]["revision"],
            },
        )
        attacked = host.command(
            "projection-second",
            "projection-attack",
            "attack",
            {
                "session_id": started["session"]["id"],
                "revision": started["session"]["revision"],
            },
        )
        session_id = attacked["session"]["id"]
        session = host.db.execute(
            "SELECT revision FROM sessions WHERE id=?", (session_id,)
        ).fetchone()
        tutorial = host.db.execute(
            "SELECT data FROM tutorials WHERE session_id=?", (session_id,)
        ).fetchone()
        party = json.loads(tutorial["data"])
        candidate = (
            session_id,
            party,
            session["revision"],
            host.service._now(persist=False),
        )
        before = (
            host.db.execute(
                "SELECT revision FROM sessions WHERE id=?", (session_id,)
            ).fetchone()["revision"],
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?", (session_id,)
            ).fetchone()["data"],
            tuple(
                tuple(row)
                for row in host.db.execute(
                    "SELECT sequence, tick, event_type, message FROM events WHERE session_id=? ORDER BY sequence",
                    (session_id,),
                )
            ),
        )
        host.service.prepare_views((candidate,))
        after = (
            host.db.execute(
                "SELECT revision FROM sessions WHERE id=?", (session_id,)
            ).fetchone()["revision"],
            host.db.execute(
                "SELECT data FROM tutorials WHERE session_id=?", (session_id,)
            ).fetchone()["data"],
            tuple(
                tuple(row)
                for row in host.db.execute(
                    "SELECT sequence, tick, event_type, message FROM events WHERE session_id=? ORDER BY sequence",
                    (session_id,),
                )
            ),
        )
        assert after == before
        assert any(key[0] == session_id for key in host.service._prepared_views)
    finally:
        host.close()
