"""Tests for generation resource checks and lock cleanup."""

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
