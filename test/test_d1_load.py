import asyncio
import time

import pytest
from test_d1_runtime import Database

from scripts import verify_d1_load

ENV = {
    "RPG_DATABASE_BACKEND": "d1",
    "RPG_D1_WORKER_URL": "https://jeux-rpg-load-test-20261125.fixture.workers.dev",
}


@pytest.mark.parametrize(
    "url",
    [
        "https://jeux-rpg-production.fixture.workers.dev",
        "https://jeux-rpg-d1-preview.fixture.workers.dev",
        "https://jeux-rpg-oracle-test.fixture.workers.dev",
        "https://jeux-rpg-load-test-20261125.fixture.workers.dev.evil.test",
        "https://jeux-rpg-load-test-20261125.fixture.workers.dev/?target=production",
    ],
)
def test_load_rejects_production_import_preview_and_ambiguous_targets(url):
    with pytest.raises(ValueError):
        verify_d1_load.validate_target({**ENV, "RPG_D1_WORKER_URL": url})


def test_load_exercises_real_commands_and_cleans_only_its_empty_fixture(monkeypatch):
    database = Database()
    database.samples = []
    monkeypatch.setattr(verify_d1_load, "MeasuredClient", lambda environment: database)
    report = asyncio.run(verify_d1_load.run(ENV, users=2, instances=1, rounds=3))
    assert report["errors"] == []
    assert report["successful_operations"] == 6
    assert report["cold_resume_verified"] == 2
    assert report["cleanup_verified"] is True
    verify_d1_load.assert_empty(database.runtime_snapshot())
    with pytest.raises(RuntimeError):
        verify_d1_load.assert_empty({"meta": [], "accounts": [{"id": "existing"}]})


def test_load_drains_timed_out_transactions_before_cleanup(monkeypatch):
    database = Database()
    database.samples = []
    snapshot = database.runtime_snapshot
    prepare = verify_d1_load.prepare_fixture
    blocked = False

    def delayed_snapshot():
        if blocked:
            time.sleep(0.03)
        return snapshot()

    def prepared(*args):
        nonlocal blocked
        result = prepare(*args)
        blocked = True
        return result

    database.runtime_snapshot = delayed_snapshot
    monkeypatch.setattr(verify_d1_load, "MeasuredClient", lambda environment: database)
    monkeypatch.setattr(verify_d1_load, "prepare_fixture", prepared)
    report = asyncio.run(
        verify_d1_load.run(ENV, users=2, instances=2, rounds=1, deadline_seconds=0.005)
    )
    assert report["stopped_after_deadline"] is True
    assert all(error["error"] == "client_deadline" for error in report["errors"])
    assert report["latency_ms_including_queue"]["max"] == 5
    assert report["cleanup_verified"] is True
    verify_d1_load.assert_empty(snapshot())
