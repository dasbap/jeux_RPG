import json
import statistics
import time
import tracemalloc

import pytest

from jeuxRPG._balance.simulator import simulate_duel
from jeuxRPG._class.character import Character
from scripts.performance_metrics import environment_metadata, summarize_samples


@pytest.mark.performance
def test_character_creation_and_duel_budget(record_property):
    samples = []
    tracemalloc.start()
    try:
        for batch in range(5):
            start = time.perf_counter()
            for index in range(100):
                character = Character.create(
                    "Knight", f"perf-{batch}-{index}", "Benchmark"
                )
                assert character.is_alive()
            samples.append(time.perf_counter() - start)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    start = time.perf_counter()
    result = simulate_duel("Knight", "Goblin", matches=100, seed=42, max_rounds=100)
    duration = time.perf_counter() - start
    record_property(
        "benchmark_metadata_json",
        json.dumps(
            environment_metadata(
                "character-creation-and-duel",
                {
                    "creation_batches": 5,
                    "characters_per_batch": 100,
                    "duel_matches": 100,
                    "seed": 42,
                },
                len(samples),
            ),
            sort_keys=True,
        ),
    )
    creation_summary = summarize_samples(samples)
    record_property("creation_successful_samples", len(samples))
    record_property("creation_failed_samples", 0)
    for key, value in creation_summary.items():
        record_property(f"creation_100_{key}", value)
    record_property("creation_peak_bytes", peak)
    record_property("duel_100_seconds", duration)
    assert result.fights == 100
    assert result.side_a.wins + result.side_b.wins + result.draws == 100
    assert statistics.median(samples) < 5
    assert peak < 64 * 1024 * 1024
    assert duration < 10


@pytest.mark.performance
def test_persistent_adventure_budget(tmp_path, record_property, monkeypatch):
    from jeuxRPG.adventure import Adventure

    session = Adventure(tmp_path / "player.json", seed=42)
    timings = {"combat_and_craft": 0.0, "auto_craft": 0.0, "save": 0.0}
    samples = {"combat_and_craft": [], "auto_craft": [], "save": []}
    total_rounds = 0
    original_encounter = session._encounter
    original_auto_craft = session.auto_craft
    original_save = session.save

    def measured_encounter(*args, **kwargs):
        nonlocal total_rounds
        start = time.perf_counter()
        report = original_encounter(*args, **kwargs)
        elapsed = time.perf_counter() - start
        timings["combat_and_craft"] += elapsed
        samples["combat_and_craft"].append(elapsed)
        total_rounds += report["rounds"]
        return report

    def measured_auto_craft():
        start = time.perf_counter()
        try:
            return original_auto_craft()
        finally:
            elapsed = time.perf_counter() - start
            timings["auto_craft"] += elapsed
            samples["auto_craft"].append(elapsed)

    def measured_save():
        start = time.perf_counter()
        try:
            return original_save()
        finally:
            elapsed = time.perf_counter() - start
            timings["save"] += elapsed
            samples["save"].append(elapsed)

    monkeypatch.setattr(session, "_encounter", measured_encounter)
    monkeypatch.setattr(session, "auto_craft", measured_auto_craft)
    monkeypatch.setattr(session, "save", measured_save)

    start = time.perf_counter()
    for _ in range(100):
        session.encounter(auto_craft=True)
    duration = time.perf_counter() - start
    restored = Adventure(session.path)
    assert restored.status() == session.status()
    assert restored.inventory == session.inventory
    record_property("persistent_100_battles_seconds", duration)
    record_property("persistent_100_total_rounds", total_rounds)
    record_property("persistent_combat_and_craft_seconds", timings["combat_and_craft"])
    record_property("persistent_auto_craft_seconds", timings["auto_craft"])
    record_property("persistent_save_seconds", timings["save"])
    record_property(
        "benchmark_metadata_json",
        json.dumps(
            environment_metadata(
                "persistent-adventure",
                {
                    "seed": 42,
                    "encounters": 100,
                    "auto_craft": True,
                    "budget_seconds": 10,
                    "save_limit_bytes": 1024 * 1024,
                },
                sum(len(values) for values in samples.values()),
            ),
            sort_keys=True,
        ),
    )
    for operation, values in samples.items():
        assert len(values) == 100
        record_property(f"persistent_{operation}_successful_samples", len(values))
        record_property(f"persistent_{operation}_failed_samples", 0)
        summary = summarize_samples(values)
        for key, value in summary.items():
            record_property(f"persistent_{operation}_{key}_seconds", value)
    record_property("save_bytes", session.path.stat().st_size)
    assert duration < 10, (
        f"100 combats: {duration:.3f}s; rounds: {total_rounds}; "
        f"encounter: {timings['combat_and_craft']:.3f}s; "
        f"auto-craft: {timings['auto_craft']:.3f}s; "
        f"save: {timings['save']:.3f}s"
    )
    assert session.path.stat().st_size < 1024 * 1024


@pytest.mark.performance
def test_persistent_adventure_seed_reproduces_outcomes(tmp_path):
    from jeuxRPG.adventure import Adventure

    outcomes = []
    for run in range(2):
        session = Adventure(tmp_path / f"repro-{run}.json", seed=42)
        rounds = [session.encounter(auto_craft=True)["rounds"] for _ in range(100)]
        outcomes.append((rounds, session.status(), session.inventory))

    assert outcomes[0] == outcomes[1]
