"""Tests for generation resource checks and lock cleanup."""

import json
import sys

import pytest

from scripts import generation_resources as resources


def test_ram_budget_refuses_insufficient_memory(monkeypatch, tmp_path):
    monkeypatch.setattr(resources, "available_ram_bytes", lambda: resources.GIB)
    with (
        pytest.raises(resources.ResourceCheckError, match="RAM insuffisante"),
        resources.generation_slot(
            required_ram_gib=2,
            lock_path=tmp_path / "generation.lock",
        ),
    ):
        pytest.fail("La génération ne doit pas démarrer")


def test_vram_budget_refuses_when_nvidia_smi_is_unavailable(monkeypatch, tmp_path):
    monkeypatch.setattr(resources, "available_ram_bytes", lambda: 8 * resources.GIB)
    monkeypatch.setattr(resources.shutil, "which", lambda _name: None)
    with (
        pytest.raises(resources.ResourceCheckError, match="nvidia-smi est absent"),
        resources.generation_slot(
            required_vram_gib=1,
            lock_path=tmp_path / "generation.lock",
        ),
    ):
        pytest.fail("La génération ne doit pas démarrer")


def test_slot_is_released_after_exception(monkeypatch, tmp_path):
    monkeypatch.setattr(resources, "available_ram_bytes", lambda: 8 * resources.GIB)
    lock = tmp_path / "generation.lock"
    with (
        pytest.raises(RuntimeError, match="job failed"),
        resources.generation_slot(lock_path=lock),
    ):
        raise RuntimeError("job failed")
    with resources.generation_slot(lock_path=lock):
        pass


def test_unmeasured_budgets_are_not_invented(monkeypatch, tmp_path):
    monkeypatch.setattr(resources, "available_ram_bytes", lambda: 8 * resources.GIB)
    with resources.generation_slot(lock_path=tmp_path / "generation.lock") as current:
        assert current.ram_available_bytes == 8 * resources.GIB
        assert current.vram_available_bytes is None


def test_invalid_budgets_are_rejected(tmp_path):
    with (
        pytest.raises(ValueError, match="strictement positif"),
        resources.generation_slot(
            required_ram_gib=0,
            lock_path=tmp_path / "generation.lock",
        ),
    ):
        pass


def test_run_writes_resource_and_duration_report(monkeypatch, tmp_path):
    calls = 0

    def ram_available():
        nonlocal calls
        calls += 1
        return (8 if calls == 1 else 7) * resources.GIB

    monkeypatch.setattr(resources, "available_ram_bytes", ram_available)
    report = tmp_path / "report.json"
    result = resources.run(
        [sys.executable, "-c", "import time; time.sleep(0.12)"],
        lock_path=tmp_path / "generation.lock",
        report_path=report,
        sample_interval_seconds=0.01,
    )
    data = json.loads(report.read_text(encoding="utf-8"))
    assert result == 0
    assert data["exit_code"] == 0
    assert data["elapsed_seconds"] >= 0.1
    assert data["estimated_ram_consumption_bytes"] == resources.GIB
    assert data["vram_available_before_bytes"] is None
