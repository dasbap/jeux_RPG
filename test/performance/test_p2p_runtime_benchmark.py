import math
import time
import tracemalloc

import pytest

from jeuxRPG.multiplayer.p2p_host import P2PHostRuntime


@pytest.mark.performance
def test_native_p2p_runtime_benchmark(record_property):
    startup_started = time.perf_counter()
    host = P2PHostRuntime()
    try:
        host.register("benchmark-first", "Client benchmark 1", "Knight", "e" * 64)
        startup_ms = (time.perf_counter() - startup_started) * 1000
        host.register("benchmark-second", "Client benchmark 2", "Mage", "f" * 64)
        created = host.command("benchmark-first", "benchmark-create", "create", {})
        joined = host.command(
            "benchmark-second", "benchmark-join", "join", {"invite": created["invite"]}
        )
        started = host.command(
            "benchmark-first",
            "benchmark-start",
            "start",
            {
                "session_id": joined["session"]["id"],
                "revision": joined["session"]["revision"],
            },
        )
        attacked = host.command(
            "benchmark-second",
            "benchmark-attack",
            "attack",
            {
                "session_id": started["session"]["id"],
                "revision": started["session"]["revision"],
            },
        )
        assert attacked["session"]["state"] == "running"
        wall_samples = []
        cpu_samples = []
        tracemalloc.start()
        try:
            for _ in range(12):
                time.sleep(0.2)
                wall_started = time.perf_counter()
                cpu_started = time.process_time()
                assert host.tick() is True
                cpu_samples.append((time.process_time() - cpu_started) * 1000)
                wall_samples.append((time.perf_counter() - wall_started) * 1000)
            memory_current, memory_peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        wall_samples.sort()
        cpu_samples.sort()
        p95_index = min(
            len(wall_samples) - 1, round((len(wall_samples) - 1) * 0.95)
        )
        wall_p95_ms = wall_samples[p95_index]
        cpu_p95_ms = cpu_samples[p95_index]
        record_property("native_runtime_startup_ms", round(startup_ms, 2))
        record_property("native_tick_wall_p95_ms", round(wall_p95_ms, 2))
        record_property("native_tick_cpu_p95_ms", round(cpu_p95_ms, 2))
        record_property("native_python_memory_current_bytes", memory_current)
        record_property("native_python_memory_peak_bytes", memory_peak)
        assert wall_p95_ms < 200
        assert cpu_p95_ms < 100
        assert 0 < memory_current <= memory_peak < 256 * 1024 * 1024
    finally:
        host.close()
