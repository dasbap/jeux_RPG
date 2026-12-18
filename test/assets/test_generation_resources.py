"""Tests for generation resource checks and lock cleanup."""

import json
import multiprocessing
import os
import signal
import subprocess
import sys
import threading
import time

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


def test_run_rejects_empty_command_before_acquiring_lock(monkeypatch, tmp_path):
    def unexpected_slot(**kwargs):
        pytest.fail("Le verrou ne doit pas être acquis pour une commande vide")

    monkeypatch.setattr(resources, "generation_slot", unexpected_slot)
    with pytest.raises(ValueError, match="commande de génération"):
        resources.run([], lock_path=tmp_path / "generation.lock")


def test_run_releases_lock_when_sample_interval_is_invalid(monkeypatch, tmp_path):
    monkeypatch.setattr(resources, "available_ram_bytes", lambda: 8 * resources.GIB)
    lock = tmp_path / "generation.lock"
    with pytest.raises(ValueError, match="sample_interval_seconds"):
        resources.run(
            [sys.executable, "-c", "pass"],
            lock_path=lock,
            sample_interval_seconds=0,
        )
    with resources.generation_slot(lock_path=lock):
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
    assert data["system_memory"]["ram_available_delta_bytes"] == resources.GIB
    assert data["system_memory"]["vram_available_before_bytes"] is None
    assert data["generator_process"]["pid"] > 0
    assert data["generator_process"]["process_scope"] == "root_and_observed_descendants"
    assert data["generator_process"]["descendants"]["included_in_process_tree"] is True
    assert (
        data["generator_process"]["process_tree"]["aggregation"]
        == "sum_of_simultaneous_live_process_uss_samples"
    )
    assert data["generator_process"]["vram_measurement_status"] == "not_requested"
    assert len(data["samples"]) >= 2
    assert (
        data["samples"][0]["system_memory"]["ram_available_bytes"] == 8 * resources.GIB
    )
    assert data["samples"][0]["generator_process"]["peak_rss_bytes"] is not None
    assert "vram_bytes" in data["samples"][0]["generator_process"]
    assert "estimated_ram_consumption_bytes" not in data


def _generation_worker(lock_path, events, duration):
    with resources.generation_slot(lock_path=lock_path, poll_seconds=0.01):
        events.put(("start", time.monotonic()))
        time.sleep(duration)
        events.put(("end", time.monotonic()))


def test_independent_processes_never_hold_the_generation_slot_together(tmp_path):
    context = multiprocessing.get_context("spawn")
    events = context.Queue()
    lock = str(tmp_path / "generation.lock")
    processes = [
        context.Process(target=_generation_worker, args=(lock, events, 0.15))
        for _ in range(3)
    ]
    for process in processes:
        process.start()
    for process in processes:
        process.join(timeout=5)
        assert process.exitcode == 0
    received = [events.get(timeout=1) for _ in range(6)]
    active = 0
    for event, _timestamp in sorted(received, key=lambda item: item[1]):
        active += 1 if event == "start" else -1
        assert active in (0, 1)
    assert active == 0


@pytest.mark.skipif(
    os.name == "nt", reason="L'héritage du descripteur de verrou est POSIX."
)
def test_child_keeps_lock_after_parent_is_killed(tmp_path):
    lock = tmp_path / "generation.lock"
    marker = tmp_path / "child-started"
    child_code = (
        "from pathlib import Path; import time; "
        f"Path({str(marker)!r}).write_text('started'); time.sleep(0.8)"
    )
    parent_code = (
        "import sys; from scripts.generation_resources import run; "
        f"run([sys.executable, '-c', {child_code!r}], "
        f"lock_path={str(lock)!r}, sample_interval_seconds=0.01)"
    )
    parent = subprocess.Popen([sys.executable, "-c", parent_code])
    deadline = time.monotonic() + 3
    while not marker.exists() and time.monotonic() < deadline:
        time.sleep(0.01)
    assert marker.exists()
    parent.kill()
    parent.wait(timeout=2)

    contender_code = (
        "import time\n"
        "from scripts.generation_resources import generation_slot\n"
        "start = time.monotonic()\n"
        f"with generation_slot(lock_path={str(lock)!r}, poll_seconds=0.01):\n"
        "    print(time.monotonic() - start)\n"
    )
    contender = subprocess.run(
        [sys.executable, "-c", contender_code],
        capture_output=True,
        text=True,
        check=True,
        timeout=4,
    )
    assert float(contender.stdout.strip()) >= 0.4


def test_run_releases_lock_after_child_returns_error(tmp_path):
    lock = tmp_path / "generation.lock"
    result = resources.run(
        [sys.executable, "-c", "raise SystemExit(7)"],
        lock_path=lock,
        sample_interval_seconds=0.01,
    )
    assert result == 7
    with resources.generation_slot(lock_path=lock):
        pass


def test_run_terminates_timed_out_child_and_releases_lock(tmp_path):
    lock = tmp_path / "generation.lock"
    result = resources.run(
        [sys.executable, "-c", "import time; time.sleep(10)"],
        lock_path=lock,
        sample_interval_seconds=0.01,
        timeout_seconds=0.1,
    )
    assert result == 124
    with resources.generation_slot(lock_path=lock):
        pass


def test_lock_wait_timeout_does_not_enter_generation_slot(tmp_path):
    context = multiprocessing.get_context("spawn")
    events = context.Queue()
    lock = str(tmp_path / "generation.lock")
    holder = context.Process(target=_generation_worker, args=(lock, events, 0.4))
    holder.start()
    assert events.get(timeout=3)[0] == "start"
    started = time.monotonic()
    with (
        pytest.raises(resources.ResourceCheckError, match="Délai dépassé"),
        resources.generation_slot(
            lock_path=lock,
            poll_seconds=0.01,
            lock_timeout_seconds=0.05,
        ),
    ):
        pytest.fail("Le créneau doit rester détenu par le processus concurrent")
    assert time.monotonic() - started < 0.3
    holder.join(timeout=3)
    assert holder.exitcode == 0


def test_lock_timeout_rejects_non_positive_values(tmp_path):
    with (
        pytest.raises(ValueError, match="strictement positif"),
        resources.generation_slot(
            lock_path=tmp_path / "generation.lock",
            lock_timeout_seconds=0,
        ),
    ):
        pass


@pytest.mark.parametrize("stdout", ["1024\n", " 1024 \n"])
def test_available_vram_converts_single_mib_value(monkeypatch, stdout):
    class Result:
        returncode = 0
        stderr = ""

    Result.stdout = stdout
    monkeypatch.setattr(resources.shutil, "which", lambda _name: "nvidia-smi")
    monkeypatch.setattr(resources.subprocess, "run", lambda *args, **kwargs: Result())
    assert resources.available_vram_bytes(0) == 1024 * 1024**2


@pytest.mark.parametrize("stdout", ["N/A\n", "1024\n2048\n", "", "bad\n"])
def test_available_vram_rejects_missing_or_ambiguous_values(monkeypatch, stdout):
    class Result:
        returncode = 0
        stderr = ""

    Result.stdout = stdout
    monkeypatch.setattr(resources.shutil, "which", lambda _name: "nvidia-smi")
    monkeypatch.setattr(resources.subprocess, "run", lambda *args, **kwargs: Result())
    with pytest.raises(
        resources.ResourceCheckError, match="Réponse nvidia-smi invalide"
    ):
        resources.available_vram_bytes(0)


def test_available_vram_reports_command_failure(monkeypatch):
    class Result:
        returncode = 1
        stdout = ""
        stderr = "driver unavailable"

    monkeypatch.setattr(resources.shutil, "which", lambda _name: "nvidia-smi")
    monkeypatch.setattr(resources.subprocess, "run", lambda *args, **kwargs: Result())
    with pytest.raises(resources.ResourceCheckError, match="driver unavailable"):
        resources.available_vram_bytes(0)


def test_process_vram_measurement_matches_exact_pid_and_converts_mib(monkeypatch):
    class Result:
        returncode = 0
        stdout = "123, 256\n456, 1024\n"

    monkeypatch.setattr(resources.shutil, "which", lambda _name: "nvidia-smi")
    monkeypatch.setattr(resources.subprocess, "run", lambda *args, **kwargs: Result())
    assert resources.process_vram_bytes(456, 0) == 1024 * 1024**2
    assert resources.process_vram_bytes(789, 0) is None


def test_process_vram_measurement_uses_selected_gpu(monkeypatch):
    calls = []

    class Result:
        returncode = 0
        stdout = "456, 64\n"

    def run(command, **kwargs):
        calls.append(command)
        return Result()

    monkeypatch.setattr(resources.shutil, "which", lambda _name: "nvidia-smi")
    monkeypatch.setattr(resources.subprocess, "run", run)
    assert resources.process_vram_bytes(456, 1) == 64 * 1024**2
    assert "--id=1" in calls[0]


@pytest.mark.parametrize(
    "stdout",
    [
        "456, N/A\n",
        "456, [N/A]\n",
        "456, 64\n456, 128\n",
    ],
)
def test_process_vram_measurement_rejects_missing_invalid_or_ambiguous_rows(
    monkeypatch, stdout
):
    class Result:
        returncode = 0

    Result.stdout = stdout
    monkeypatch.setattr(resources.shutil, "which", lambda _name: "nvidia-smi")
    monkeypatch.setattr(resources.subprocess, "run", lambda *args, **kwargs: Result())
    assert resources.process_vram_bytes(456, 0) is None


def test_process_vram_measurement_raises_when_command_fails(monkeypatch):
    class Result:
        returncode = 1
        stdout = ""
        stderr = "driver unavailable"

    monkeypatch.setattr(resources.shutil, "which", lambda _name: "nvidia-smi")
    monkeypatch.setattr(resources.subprocess, "run", lambda *args, **kwargs: Result())
    with pytest.raises(resources.ResourceCheckError, match="nvidia-smi a échoué"):
        resources.process_vram_bytes(456, 0)


@pytest.mark.parametrize(
    "error",
    [OSError("nvidia-smi failed"), subprocess.TimeoutExpired("nvidia-smi", 5)],
)
def test_process_vram_measurement_raises_on_execution_errors(monkeypatch, error):
    monkeypatch.setattr(resources.shutil, "which", lambda _name: "nvidia-smi")

    def fail(*args, **kwargs):
        raise error

    monkeypatch.setattr(resources.subprocess, "run", fail)
    with pytest.raises(
        resources.ResourceCheckError, match="Échec d'exécution de nvidia-smi"
    ):
        resources.process_vram_bytes(456, 0)


def test_process_vram_measurement_raises_when_nvidia_smi_is_missing(
    monkeypatch,
):
    monkeypatch.setattr(resources.shutil, "which", lambda _name: None)
    with pytest.raises(resources.ResourceCheckError, match="nvidia-smi est absent"):
        resources.process_vram_bytes(456, 0)


@pytest.mark.parametrize(
    "stdout",
    ["456\n", "456, 1, unexpected\n", "456, not-a-number\n"],
)
def test_process_vram_measurement_raises_on_invalid_output(monkeypatch, stdout):
    class Result:
        returncode = 0
        stderr = ""

    Result.stdout = stdout
    monkeypatch.setattr(resources.shutil, "which", lambda _name: "nvidia-smi")
    monkeypatch.setattr(resources.subprocess, "run", lambda *args, **kwargs: Result())
    with pytest.raises(resources.ResourceCheckError, match="nvidia-smi"):
        resources.process_vram_bytes(456, 0)


@pytest.mark.skipif(
    os.name == "nt", reason="Ce test vérifie les groupes de processus POSIX."
)
def test_timeout_terminates_grandchild_process(tmp_path):
    marker = tmp_path / "grandchild-survived"
    grandchild_code = (
        "import time; from pathlib import Path; time.sleep(0.8); "
        f"Path({str(marker)!r}).write_text('alive')"
    )
    child_code = (
        "import subprocess, sys, time; "
        f"subprocess.Popen([sys.executable, '-c', {grandchild_code!r}]); "
        "time.sleep(10)"
    )
    result = resources.run(
        [sys.executable, "-c", child_code],
        lock_path=tmp_path / "generation.lock",
        sample_interval_seconds=0.01,
        timeout_seconds=0.15,
    )
    assert result == 124
    time.sleep(0.9)
    assert not marker.exists()
    with resources.generation_slot(lock_path=tmp_path / "generation.lock"):
        pass


@pytest.mark.skipif(
    os.name == "nt", reason="Ce test vérifie les groupes de processus POSIX."
)
def test_keyboard_interrupt_terminates_grandchild_process(tmp_path):
    marker = tmp_path / "interrupt-grandchild-survived"
    started = tmp_path / "interrupt-grandchild-started"
    grandchild_code = (
        "import time; from pathlib import Path; "
        f"Path({str(started)!r}).write_text('started'); "
        "time.sleep(0.8); "
        f"Path({str(marker)!r}).write_text('alive')"
    )
    child_code = (
        "import subprocess, sys, time; "
        f"subprocess.Popen([sys.executable, '-c', {grandchild_code!r}]); "
        "time.sleep(10)"
    )

    def send_interrupt():
        deadline = time.monotonic() + 3
        while not started.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        if started.exists():
            os.kill(os.getpid(), signal.SIGINT)

    interrupter = threading.Thread(target=send_interrupt, daemon=True)
    interrupter.start()
    with pytest.raises(KeyboardInterrupt):
        resources.run(
            [sys.executable, "-c", child_code],
            lock_path=tmp_path / "generation.lock",
            sample_interval_seconds=0.01,
        )
    interrupter.join(timeout=3)
    time.sleep(0.9)
    assert not marker.exists()
    with resources.generation_slot(lock_path=tmp_path / "generation.lock"):
        pass


@pytest.mark.skipif(os.name != "nt", reason="Ce test vérifie les Windows Job Objects.")
def test_parent_termination_kills_job_children_and_releases_lock(tmp_path):
    lock = tmp_path / "generation.lock"
    started = tmp_path / "windows-child-started"
    marker = tmp_path / "windows-child-survived"
    child_code = (
        "import time; from pathlib import Path; "
        f"Path({str(started)!r}).write_text('started'); "
        "time.sleep(0.8); "
        f"Path({str(marker)!r}).write_text('alive')"
    )
    parent_code = (
        "import sys; from scripts.generation_resources import run; "
        f"run([sys.executable, '-c', {child_code!r}], "
        f"lock_path={str(lock)!r}, sample_interval_seconds=0.01)"
    )
    parent = subprocess.Popen([sys.executable, "-c", parent_code])
    deadline = time.monotonic() + 5
    while not started.exists() and time.monotonic() < deadline:
        time.sleep(0.01)
    assert started.exists()
    time.sleep(0.1)
    parent.kill()
    parent.wait(timeout=3)

    with resources.generation_slot(
        lock_path=lock,
        poll_seconds=0.01,
        lock_timeout_seconds=0.5,
    ):
        pass
    time.sleep(0.9)
    assert not marker.exists()



def test_process_tree_snapshot_tracks_nested_processes_and_exit(tmp_path):
    grandchild_code = "import time; time.sleep(1)"
    child_code = (
        "import subprocess, sys, time; "
        f"subprocess.Popen([sys.executable, '-c', {grandchild_code!r}]); "
        "time.sleep(20)"
    )
    parent = subprocess.Popen([sys.executable, "-c", child_code])
    try:
        deadline = time.monotonic() + 5
        snapshot = resources.process_tree_snapshot(parent.pid)
        while len(snapshot["pids"]) < 3 and time.monotonic() < deadline:
            time.sleep(0.02)
            snapshot = resources.process_tree_snapshot(parent.pid)
        assert snapshot["status"] == "available"
        assert len(snapshot["pids"]) >= 3
        assert snapshot["uss_bytes"] > 0
        parent.terminate()
        parent.wait(timeout=3)
        deadline = time.monotonic() + 3
        snapshot = resources.process_tree_snapshot(parent.pid)
        while snapshot["status"] != "unavailable" and time.monotonic() < deadline:
            time.sleep(0.02)
            snapshot = resources.process_tree_snapshot(parent.pid)
        assert snapshot["status"] == "unavailable"
        assert snapshot["uss_bytes"] is None
    finally:
        if parent.poll() is None:
            parent.kill()
            parent.wait(timeout=3)


def test_process_tree_snapshot_marks_missing_process_unavailable():
    snapshot = resources.process_tree_snapshot(2147483647)
    assert snapshot["status"] == "unavailable"
    assert snapshot["pids"] == []
    assert snapshot["uss_bytes"] is None


def test_process_tree_vram_sums_only_matching_unique_pids(monkeypatch):
    class Result:
        returncode = 0
        stdout = "123, 256\\n456, 1024\\n789, 64\\n"

    monkeypatch.setattr(resources.shutil, "which", lambda _name: "nvidia-smi")
    monkeypatch.setattr(resources.subprocess, "run", lambda *args, **kwargs: Result())
    assert resources.process_tree_vram_bytes([456, 789], 0) == 1088 * 1024**2


def test_process_tree_vram_is_unavailable_without_matching_gpu_process(monkeypatch):
    class Result:
        returncode = 0
        stdout = "123, 256\\n"

    monkeypatch.setattr(resources.shutil, "which", lambda _name: "nvidia-smi")
    monkeypatch.setattr(resources.subprocess, "run", lambda *args, **kwargs: Result())
    assert resources.process_tree_vram_bytes([456], 0) is None



@pytest.mark.skipif(
    os.name != "nt", reason="Ce test vérifie les lanceurs batch Windows."
)
def test_batch_launcher_is_identified_as_wrapper_and_tree_is_measured(tmp_path):
    batch = tmp_path / "generator.cmd"
    batch.write_text(
        '@echo off\r\npython -c "import time; time.sleep(0.2)"\r\n',
        encoding="utf-8",
    )
    report = tmp_path / "batch-report.json"
    result = resources.run(
        [str(batch)],
        lock_path=tmp_path / "generation.lock",
        report_path=report,
        sample_interval_seconds=0.02,
    )
    data = json.loads(report.read_text(encoding="utf-8"))
    assert result == 0
    assert data["generator_process"]["root_process_role"] == "command_wrapper"
    assert data["generator_process"]["process_scope"] == "root_and_observed_descendants"
    assert (
        data["generator_process"]["process_tree"]["peak_sampled_uss_bytes"]
        is not None
    )



def test_process_tree_vram_reports_unsupported_process_as_unavailable(monkeypatch):
    class Result:
        returncode = 0
        stdout = "456, N/A\\n"

    monkeypatch.setattr(resources.shutil, "which", lambda _name: "nvidia-smi")
    monkeypatch.setattr(resources.subprocess, "run", lambda *args, **kwargs: Result())
    assert resources.process_tree_vram_bytes([456], 0) is None
