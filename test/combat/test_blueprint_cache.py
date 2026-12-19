import pytest

from jeuxRPG.multiplayer import content, map_building, tutorial


@pytest.fixture(autouse=True)
def clear_blueprints():
    tutorial.blueprint.cache_clear()
    yield
    tutorial.blueprint.cache_clear()


def test_blueprint_cache_reuses_a_blueprint_and_reports_hits():
    first = tutorial._cached_blueprint("Knight", 1)
    second = tutorial._cached_blueprint("Knight", 1)

    assert first is second
    info = tutorial.blueprint.cache_metrics()
    assert info["hits"] == 1
    assert info["misses"] == 1
    assert info["invalidations"] == 0
    assert info["builds"] == 1
    assert info["build_time_ns"] > 0
    assert info["currsize"] == 1
    assert info["maxsize"] == 128
    cache_memory_bytes = tutorial.blueprint.cache_metrics(include_memory=True)[
        "estimated_memory_bytes"
    ]
    assert cache_memory_bytes > 0


def test_blueprint_cache_invalidates_when_content_catalog_is_replaced(monkeypatch):
    tutorial._cached_blueprint("Knight", 1)
    monkeypatch.setattr(content, "DATA", dict(content.DATA))

    replacement = tutorial._cached_blueprint("Knight", 1)
    info = tutorial.blueprint.cache_metrics()

    assert replacement is not None
    assert info["invalidations"] == 1
    assert info["misses"] == 2
    assert info["builds"] == 2
    assert info["currsize"] == 1


def test_blueprint_cache_invalidates_when_mob_catalog_is_replaced(monkeypatch):
    tutorial._cached_blueprint("Knight", 1)
    monkeypatch.setattr(map_building, "MOBS", dict(map_building.MOBS))

    replacement = tutorial._cached_blueprint("Knight", 1)
    info = tutorial.blueprint.cache_metrics()

    assert replacement is not None
    assert info["invalidations"] == 1
    assert info["misses"] == 2
    assert info["builds"] == 2
    assert info["currsize"] == 1


def test_blueprint_cache_clear_resets_entries_and_counters():
    tutorial._cached_blueprint("Knight", 1)
    tutorial._cached_blueprint("Knight", 1)

    tutorial.blueprint.cache_clear()

    info = tutorial.blueprint.cache_metrics()
    assert info["hits"] == 0
    assert info["misses"] == 0
    assert info["invalidations"] == 0
    assert info["builds"] == 0
    assert info["build_time_ns"] == 0
    assert info["currsize"] == 0
    assert info["maxsize"] == 128


def test_blueprint_cache_can_be_disabled_without_changing_results(monkeypatch):
    cached = tutorial._cached_blueprint("Knight", 1)
    expected = tutorial.pack(tutorial._clone_blueprint(cached))

    monkeypatch.setenv("P2P_DISABLE_BLUEPRINT_CACHE", "1")
    first = tutorial._cached_blueprint("Knight", 1)
    second = tutorial._cached_blueprint("Knight", 1)

    assert first is not second
    assert tutorial.pack(tutorial._clone_blueprint(first)) == expected
    assert tutorial.pack(tutorial._clone_blueprint(second)) == expected
