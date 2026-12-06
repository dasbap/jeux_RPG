from jeuxRPG.multiplayer.service import GameService


class FakeClock:
    def __init__(self):
        self.value = 0.0

    def now(self):
        return self.value


def test_game_service_persists_simulation_state_and_events_through_adapter(tmp_path):
    clock = FakeClock()
    service = GameService(
        tmp_path / "simulation.sqlite3",
        clock=clock,
        log_directory=tmp_path,
    )
    try:
        player = service.register("P2P test", "Knight")
        result = service.command(
            player["token"],
            "p2p-store-001",
            "tutorial",
            field_mode=True,
        )
        session_id = result["session"]["id"]
        state = service.simulation_store.load_state(session_id, game_time=clock.now())

        assert state is not None
        assert state.session_id == session_id
        assert state.revision == result["session"]["revision"]
        assert state.tick == state.revision
        assert isinstance(state.data["party"], dict)

        state.data["party"]["_p2p_adapter_test"] = True
        with service._transaction():
            saved = service.simulation_store.save_state(state)

        restored = service.simulation_store.load_state(
            session_id,
            game_time=clock.now(),
        )
        assert saved.revision == state.revision + 1
        assert restored.revision == saved.revision
        assert restored.data["party"]["_p2p_adapter_test"] is True

        with service._transaction():
            service._event(session_id, clock.now(), "Événement de test P2P.")

        event = service.db.execute(
            "SELECT game_time, message, sequence, tick, event_type "
            "FROM events WHERE session_id=? ORDER BY id DESC LIMIT 1",
            (session_id,),
        ).fetchone()
        assert tuple(event) == (
            clock.now(),
            "Événement de test P2P.",
            3,
            saved.revision,
            "message",
        )
    finally:
        service.close()


def test_sqlite_simulation_store_rejects_a_stale_revision(tmp_path):
    clock = FakeClock()
    service = GameService(
        tmp_path / "simulation-stale.sqlite3",
        clock=clock,
        log_directory=tmp_path,
    )
    try:
        player = service.register("P2P stale", "Knight")
        result = service.command(
            player["token"],
            "p2p-stale-001",
            "tutorial",
            field_mode=True,
        )
        session_id = result["session"]["id"]
        state = service.simulation_store.load_state(session_id, game_time=clock.now())
        service.db.execute(
            "UPDATE sessions SET revision=revision+1 WHERE id=?",
            (session_id,),
        )

        with service._transaction():
            try:
                service.simulation_store.save_state(state)
            except RuntimeError as error:
                assert "périmé" in str(error)
            else:
                raise AssertionError("Une révision périmée doit être refusée")
    finally:
        service.close()
