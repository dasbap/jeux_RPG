"""Resource-aware serialization for local 3D generation processes."""

from __future__ import annotations

import argparse
import csv
import ctypes
import errno
import json
import math
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator, Sequence
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from pathlib import Path

import psutil

GIB = 1024**3


class ResourceCheckError(RuntimeError):
    pass


@dataclass(frozen=True)
class ResourceSnapshot:
    ram_available_bytes: int
    vram_available_bytes: int | None
    lock_file_descriptor: int | None = None


def available_ram_bytes() -> int:
    if os.name == "nt":

        class MemoryStatus(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        status = MemoryStatus()
        status.dwLength = ctypes.sizeof(status)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            raise ResourceCheckError("Windows n'a pas fourni l'état de la mémoire RAM.")
        return int(status.ullAvailPhys)

    meminfo = Path("/proc/meminfo")
    if meminfo.is_file():
        values = {}
        for line in meminfo.read_text(encoding="ascii").splitlines():
            key, value, *_ = line.replace(":", "").split()
            values[key] = int(value) * 1024
        if "MemAvailable" in values:
            return values["MemAvailable"]

    raise ResourceCheckError("Mesure de RAM disponible non prise en charge sur cet OS.")


def available_vram_bytes(gpu_index: int = 0) -> int:
    executable = shutil.which("nvidia-smi")
    if executable is None:
        raise ResourceCheckError(
            "VRAM non mesurable : nvidia-smi est absent. Installez le pilote NVIDIA "
            "ou retirez le contrôle VRAM uniquement si cette mesure n'est pas requise."
        )
    try:
        result = subprocess.run(
            [
                executable,
                f"--id={gpu_index}",
                "--query-gpu=memory.free",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ResourceCheckError("Lecture VRAM impossible avec nvidia-smi.") from error
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        raise ResourceCheckError(f"Lecture VRAM impossible : {detail}")
    lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    if len(lines) != 1 or not lines[0].isdecimal():
        raise ResourceCheckError("Réponse nvidia-smi invalide pour la VRAM.")
    mib = int(lines[0])
    return mib * 1024**2


def process_rss_bytes(pid: int) -> int | None:
    if os.name == "nt":

        class ProcessMemoryCounters(ctypes.Structure):
            _fields_ = [
                ("cb", ctypes.c_ulong),
                ("PageFaultCount", ctypes.c_ulong),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        kernel32.OpenProcess.restype = ctypes.c_void_p
        kernel32.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        psapi.GetProcessMemoryInfo.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ProcessMemoryCounters),
            ctypes.c_ulong,
        ]
        handle = kernel32.OpenProcess(0x0400 | 0x0010, False, pid)
        if not handle:
            return None
        try:
            counters = ProcessMemoryCounters()
            counters.cb = ctypes.sizeof(counters)
            if not psapi.GetProcessMemoryInfo(
                handle, ctypes.byref(counters), counters.cb
            ):
                return None
            return int(counters.PeakWorkingSetSize)
        finally:
            kernel32.CloseHandle(handle)

    status = Path(f"/proc/{pid}/status")
    try:
        if status.is_file():
            for line in status.read_text(encoding="ascii").splitlines():
                if line.startswith("VmHWM:"):
                    return int(line.split()[1]) * 1024
    except (OSError, ValueError):
        return None
    return None


def process_vram_bytes(pid: int, gpu_index: int = 0) -> int | None:
    if pid <= 0 or gpu_index < 0:
        raise ValueError("PID et index GPU doivent être valides.")
    executable = shutil.which("nvidia-smi")
    if executable is None:
        raise ResourceCheckError(
            "nvidia-smi est absent pendant la mesure VRAM du processus."
        )
    try:
        result = subprocess.run(
            [
                executable,
                f"--id={gpu_index}",
                "--query-compute-apps=pid,used_memory",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ResourceCheckError(
            f"Échec d'exécution de nvidia-smi : {error}"
        ) from error
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        raise ResourceCheckError(
            f"nvidia-smi a échoué ({result.returncode}) : {detail}"
        )
    matching_memory_mib = []
    try:
        rows = csv.reader(result.stdout.splitlines(), strict=True)
        for row in rows:
            if not row or all(not field.strip() for field in row):
                continue
            if len(row) != 2 or not row[0].strip().isdecimal():
                raise ResourceCheckError(
                    "Sortie nvidia-smi invalide pour la VRAM par processus."
                )
            if int(row[0].strip()) != pid:
                continue
            memory = row[1].strip()
            if memory.upper() in {"N/A", "NA", "[N/A]", "NOT SUPPORTED"}:
                return None
            if not memory.isdecimal():
                raise ResourceCheckError(
                    "Valeur VRAM invalide dans la sortie nvidia-smi."
                )
            matching_memory_mib.append(int(memory))
    except csv.Error as error:
        raise ResourceCheckError(f"Sortie CSV nvidia-smi invalide : {error}") from error
    if len(matching_memory_mib) != 1:
        return None
    return matching_memory_mib[0] * 1024**2


def process_tree_snapshot(pid: int) -> dict:
    try:
        root = psutil.Process(pid)
    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
        return {
            "status": "unavailable",
            "pids": [],
            "uss_bytes": None,
            "unavailable_process_count": 1,
        }
    unavailable = 0
    try:
        processes = [root, *root.children(recursive=True)]
    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
        processes = [root]
        unavailable = 1
    seen = set()
    uss_total = 0
    pids = []
    for process in processes:
        if process.pid in seen:
            continue
        seen.add(process.pid)
        try:
            memory = process.memory_full_info()
            if not hasattr(memory, "uss"):
                unavailable += 1
                continue
            uss_total += memory.uss
            pids.append(process.pid)
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            unavailable += 1
    status = (
        "available"
        if pids and not unavailable
        else "partial"
        if pids
        else "unavailable"
    )
    return {
        "status": status,
        "pids": sorted(pids),
        "uss_bytes": uss_total if pids else None,
        "unavailable_process_count": unavailable,
    }


def process_tree_vram_bytes(pids: Sequence[int], gpu_index: int = 0) -> int | None:
    if not pids:
        return None
    executable = shutil.which("nvidia-smi")
    if executable is None:
        raise ResourceCheckError(
            "nvidia-smi est absent pendant la mesure VRAM du groupe."
        )
    try:
        result = subprocess.run(
            [
                executable,
                f"--id={gpu_index}",
                "--query-compute-apps=pid,used_memory",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ResourceCheckError(
            f"Échec d'exécution de nvidia-smi : {error}"
        ) from error
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        raise ResourceCheckError(
            f"nvidia-smi a échoué ({result.returncode}) : {detail}"
        )
    matching = {}
    try:
        for row in csv.reader(result.stdout.splitlines(), strict=True):
            if not row or all(not field.strip() for field in row):
                continue
            if len(row) != 2 or not row[0].strip().isdecimal():
                raise ResourceCheckError(
                    "Sortie nvidia-smi invalide pour la VRAM du groupe."
                )
            process_id = int(row[0].strip())
            memory = row[1].strip()
            if process_id not in pids:
                continue
            if memory.upper() in {"N/A", "NA", "[N/A]", "NOT SUPPORTED"}:
                return None
            if not memory.isdecimal() or process_id in matching:
                raise ResourceCheckError(
                    "Mesure VRAM du groupe ambiguë ou invalide."
                )
            matching[process_id] = int(memory)
    except csv.Error as error:
        raise ResourceCheckError(f"Sortie CSV nvidia-smi invalide : {error}") from error
    return sum(matching.values()) * 1024**2 if matching else None

def _terminate_process_tree(
    process: subprocess.Popen, grace_seconds: float = 2
) -> None:
    if os.name == "nt":
        try:
            result = subprocess.run(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                capture_output=True,
                check=False,
                timeout=10,
            )
            if result.returncode:
                process.kill()
        except subprocess.TimeoutExpired:
            process.kill()
    else:
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGTERM)
        with suppress(subprocess.TimeoutExpired):
            process.wait(timeout=grace_seconds)
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
    process.wait()


def _close_windows_job(handle) -> None:
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    kernel32.CloseHandle(handle)


def _create_windows_job(pid: int):
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    class IoCounters(ctypes.Structure):
        _fields_ = [
            ("ReadOperationCount", ctypes.c_ulonglong),
            ("WriteOperationCount", ctypes.c_ulonglong),
            ("OtherOperationCount", ctypes.c_ulonglong),
            ("ReadTransferCount", ctypes.c_ulonglong),
            ("WriteTransferCount", ctypes.c_ulonglong),
            ("OtherTransferCount", ctypes.c_ulonglong),
        ]

    class BasicLimitInformation(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_longlong),
            ("PerJobUserTimeLimit", ctypes.c_longlong),
            ("LimitFlags", ctypes.c_ulong),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", ctypes.c_ulong),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", ctypes.c_ulong),
            ("SchedulingClass", ctypes.c_ulong),
        ]

    class ExtendedLimitInformation(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", BasicLimitInformation),
            ("IoInfo", IoCounters),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    kernel32.CreateJobObjectW.restype = ctypes.c_void_p
    kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
    kernel32.SetInformationJobObject.argtypes = [
        ctypes.c_void_p,
        ctypes.c_int,
        ctypes.c_void_p,
        ctypes.c_ulong,
    ]
    kernel32.OpenProcess.restype = ctypes.c_void_p
    kernel32.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
    kernel32.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]

    job = kernel32.CreateJobObjectW(None, None)
    if not job:
        raise ctypes.WinError(ctypes.get_last_error())
    info = ExtendedLimitInformation()
    info.BasicLimitInformation.LimitFlags = 0x2000
    if not kernel32.SetInformationJobObject(
        job, 9, ctypes.byref(info), ctypes.sizeof(info)
    ):
        error = ctypes.WinError(ctypes.get_last_error())
        kernel32.CloseHandle(job)
        raise error
    process_handle = kernel32.OpenProcess(0x0100 | 0x0001, False, pid)
    if not process_handle:
        error = ctypes.WinError(ctypes.get_last_error())
        kernel32.CloseHandle(job)
        raise error
    try:
        if not kernel32.AssignProcessToJobObject(job, process_handle):
            raise ctypes.WinError(ctypes.get_last_error())
    except OSError:
        kernel32.CloseHandle(job)
        raise
    finally:
        kernel32.CloseHandle(process_handle)
    return job


def snapshot(gpu_index: int = 0, include_vram: bool = False) -> ResourceSnapshot:
    return ResourceSnapshot(
        ram_available_bytes=available_ram_bytes(),
        vram_available_bytes=(
            available_vram_bytes(gpu_index) if include_vram else None
        ),
    )


@contextmanager
def generation_slot(
    *,
    required_ram_gib: float | None = None,
    required_vram_gib: float | None = None,
    gpu_index: int = 0,
    lock_path: str | Path | None = None,
    poll_seconds: float = 0.25,
    lock_timeout_seconds: float | None = None,
    measure_vram: bool = False,
) -> Iterator[ResourceSnapshot]:
    if required_ram_gib is not None and (
        not math.isfinite(required_ram_gib) or required_ram_gib <= 0
    ):
        raise ValueError("required_ram_gib doit être fini et strictement positif.")
    if required_vram_gib is not None and (
        not math.isfinite(required_vram_gib) or required_vram_gib <= 0
    ):
        raise ValueError("required_vram_gib doit être fini et strictement positif.")
    if not math.isfinite(poll_seconds) or poll_seconds <= 0:
        raise ValueError("poll_seconds doit être fini et strictement positif.")
    if gpu_index < 0:
        raise ValueError("gpu_index doit être positif ou nul.")
    if lock_timeout_seconds is not None and (
        not math.isfinite(lock_timeout_seconds) or lock_timeout_seconds <= 0
    ):
        raise ValueError("lock_timeout_seconds doit être fini et strictement positif.")

    path = (
        Path(lock_path)
        if lock_path
        else Path(tempfile.gettempdir()) / "jeux-rpg-3d-generation.lock"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = path.open("a+b")
    locked = False
    lock_started = time.monotonic()
    try:
        while not locked:
            try:
                if os.name == "nt":
                    import msvcrt

                    handle.seek(0, os.SEEK_END)
                    if handle.tell() == 0:
                        handle.write(b"0")
                        handle.flush()
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                locked = True
            except BlockingIOError:
                elapsed = time.monotonic() - lock_started
                if lock_timeout_seconds is not None and elapsed >= lock_timeout_seconds:
                    raise ResourceCheckError(
                        "Délai dépassé en attendant le verrou de génération."
                    ) from None
                wait_seconds = (
                    min(poll_seconds, lock_timeout_seconds - elapsed)
                    if lock_timeout_seconds is not None
                    else poll_seconds
                )
                time.sleep(wait_seconds)
            except OSError as error:
                if error.errno not in {errno.EACCES, errno.EAGAIN, errno.EDEADLK}:
                    raise
                elapsed = time.monotonic() - lock_started
                if lock_timeout_seconds is not None and elapsed >= lock_timeout_seconds:
                    raise ResourceCheckError(
                        "Délai dépassé en attendant le verrou de génération."
                    ) from error
                wait_seconds = (
                    min(poll_seconds, lock_timeout_seconds - elapsed)
                    if lock_timeout_seconds is not None
                    else poll_seconds
                )
                time.sleep(wait_seconds)

        measured = snapshot(
            gpu_index,
            include_vram=measure_vram or required_vram_gib is not None,
        )
        current = ResourceSnapshot(
            ram_available_bytes=measured.ram_available_bytes,
            vram_available_bytes=measured.vram_available_bytes,
            lock_file_descriptor=handle.fileno(),
        )
        if (
            required_ram_gib is not None
            and current.ram_available_bytes < required_ram_gib * GIB
        ):
            raise ResourceCheckError(
                f"RAM insuffisante : {current.ram_available_bytes / GIB:.2f} Gio "
                f"disponibles, {required_ram_gib:.2f} Gio requis."
            )
        if required_vram_gib is not None:
            available = current.vram_available_bytes
            if available is None or available < required_vram_gib * GIB:
                actual = 0 if available is None else available / GIB
                raise ResourceCheckError(
                    f"VRAM insuffisante : {actual:.2f} Gio disponibles, "
                    f"{required_vram_gib:.2f} Gio requis."
                )
        yield current
    finally:
        if locked:
            if os.name == "nt":
                import msvcrt

                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        handle.close()


def _validate_run_request(
    command: Sequence[str], timeout_seconds: float | None
) -> None:
    if not command:
        raise ValueError("Une commande de génération est requise.")
    if timeout_seconds is not None and (
        not math.isfinite(timeout_seconds) or timeout_seconds <= 0
    ):
        raise ValueError("timeout_seconds doit être fini et strictement positif.")


def _validate_sample_interval(sample_interval_seconds: float) -> None:
    if not math.isfinite(sample_interval_seconds) or sample_interval_seconds <= 0:
        raise ValueError(
            "sample_interval_seconds doit être fini et strictement positif."
        )


def _start_generation_process(
    command: Sequence[str], lock_file_descriptor: int | None
) -> subprocess.Popen:
    batch_file = os.name == "nt" and Path(command[0]).suffix.lower() in {
        ".cmd",
        ".bat",
    }
    if batch_file:
        return subprocess.Popen(
            subprocess.list2cmdline(command),
            shell=True,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
        )
    return subprocess.Popen(
        command,
        pass_fds=(lock_file_descriptor,)
        if os.name != "nt" and lock_file_descriptor is not None
        else (),
        start_new_session=os.name != "nt",
    )


def _attach_process_job(process: subprocess.Popen):
    if os.name != "nt":
        return None
    try:
        return _create_windows_job(process.pid)
    except OSError:
        _terminate_process_tree(process)
        raise


def run(
    command: Sequence[str],
    *,
    required_ram_gib: float | None = None,
    required_vram_gib: float | None = None,
    gpu_index: int = 0,
    lock_path: str | Path | None = None,
    report_path: str | Path | None = None,
    sample_interval_seconds: float = 0.25,
    measure_vram: bool = False,
    timeout_seconds: float | None = None,
    lock_timeout_seconds: float | None = None,
) -> int:
    _validate_run_request(command, timeout_seconds)
    with generation_slot(
        required_ram_gib=required_ram_gib,
        required_vram_gib=required_vram_gib,
        gpu_index=gpu_index,
        lock_path=lock_path,
        measure_vram=measure_vram,
        lock_timeout_seconds=lock_timeout_seconds,
    ) as resources:
        print(
            "Ressources avant lancement : "
            f"RAM disponible={resources.ram_available_bytes / GIB:.2f} Gio"
            + (
                f", VRAM disponible={resources.vram_available_bytes / GIB:.2f} Gio"
                if resources.vram_available_bytes is not None
                else ", VRAM non contrôlée"
            ),
            flush=True,
        )
        _validate_sample_interval(sample_interval_seconds)
        process = _start_generation_process(command, resources.lock_file_descriptor)
        job_handle = _attach_process_job(process)
        minimum_ram = resources.ram_available_bytes
        minimum_vram = resources.vram_available_bytes
        peak_process_rss = process_rss_bytes(process.pid)
        initial_tree = process_tree_snapshot(process.pid)
        peak_tree_uss = initial_tree["uss_bytes"]
        peak_tree_vram = None
        tree_status = initial_tree["status"]
        telemetry_errors = []
        peak_process_vram = None
        if measure_vram:
            try:
                peak_process_vram = process_vram_bytes(process.pid, gpu_index)
                peak_tree_vram = process_tree_vram_bytes(
                    initial_tree["pids"], gpu_index
                )
            except ResourceCheckError as error:
                telemetry_errors.append(str(error))
        started = time.monotonic()
        samples = [
            {
                "elapsed_seconds": 0.0,
                "system_memory": {
                    "ram_available_bytes": resources.ram_available_bytes,
                    "vram_available_bytes": resources.vram_available_bytes,
                },
                "generator_process": {
                    "peak_rss_bytes": peak_process_rss,
                    "vram_bytes": peak_process_vram,
                },
                "process_tree": {
                    "pids": initial_tree["pids"],
                    "uss_bytes": initial_tree["uss_bytes"],
                    "vram_bytes": peak_tree_vram,
                    "measurement_status": initial_tree["status"],
                    "unavailable_process_count": initial_tree[
                        "unavailable_process_count"
                    ],
                },
            }
        ]
        exit_code = None
        try:
            while process.poll() is None:
                if (
                    timeout_seconds is not None
                    and time.monotonic() - started >= timeout_seconds
                ):
                    _terminate_process_tree(process)
                    exit_code = 124
                    break
                time.sleep(sample_interval_seconds)
                sample_ram = None
                sample_vram = None
                sample_rss = process_rss_bytes(process.pid)
                tree_sample = process_tree_snapshot(process.pid)
                sample_tree_vram = None
                if tree_sample["status"] == "unavailable":
                    tree_status = "unavailable"
                elif tree_sample["status"] == "partial" and tree_status == "available":
                    tree_status = "partial"
                if tree_sample["uss_bytes"] is not None:
                    peak_tree_uss = (
                        tree_sample["uss_bytes"]
                        if peak_tree_uss is None
                        else max(peak_tree_uss, tree_sample["uss_bytes"])
                    )
                sample_process_vram = None
                try:
                    sample_ram = available_ram_bytes()
                    minimum_ram = min(minimum_ram, sample_ram)
                except ResourceCheckError as error:
                    telemetry_errors.append(str(error))
                if sample_rss is not None:
                    peak_process_rss = (
                        sample_rss
                        if peak_process_rss is None
                        else max(peak_process_rss, sample_rss)
                    )
                if minimum_vram is not None:
                    try:
                        sample_vram = available_vram_bytes(gpu_index)
                        minimum_vram = min(minimum_vram, sample_vram)
                    except ResourceCheckError as error:
                        telemetry_errors.append(str(error))
                if measure_vram:
                    try:
                        sample_process_vram = process_vram_bytes(
                            process.pid, gpu_index
                        )
                        sample_tree_vram = process_tree_vram_bytes(
                            tree_sample["pids"], gpu_index
                        )
                    except ResourceCheckError as error:
                        telemetry_errors.append(str(error))
                    if sample_tree_vram is not None:
                        peak_tree_vram = (
                            sample_tree_vram
                            if peak_tree_vram is None
                            else max(peak_tree_vram, sample_tree_vram)
                        )
                    if sample_process_vram is not None:
                        peak_process_vram = (
                            sample_process_vram
                            if peak_process_vram is None
                            else max(peak_process_vram, sample_process_vram)
                        )
                samples.append(
                    {
                        "elapsed_seconds": round(time.monotonic() - started, 3),
                        "system_memory": {
                            "ram_available_bytes": sample_ram,
                            "vram_available_bytes": sample_vram,
                        },
                        "generator_process": {
                            "peak_rss_bytes": sample_rss,
                            "vram_bytes": sample_process_vram,
                        },
                        "process_tree": {
                            "pids": tree_sample["pids"],
                            "uss_bytes": tree_sample["uss_bytes"],
                            "vram_bytes": sample_tree_vram,
                            "measurement_status": tree_sample["status"],
                            "unavailable_process_count": tree_sample[
                                "unavailable_process_count"
                            ],
                        },
                    }
                )
            if exit_code is None:
                exit_code = process.wait()
            return exit_code
        except KeyboardInterrupt:
            _terminate_process_tree(process)
            exit_code = 130
            raise
        finally:
            if report_path:
                report = {
                    "command": list(command),
                    "exit_code": exit_code,
                    "elapsed_seconds": round(time.monotonic() - started, 3),
                    "sample_interval_seconds": sample_interval_seconds,
                    "samples": samples,
                    "generator_process": {
                        "pid": process.pid,
                        "peak_rss_bytes": peak_process_rss,
                        "measurement_method": (
                            "GetProcessMemoryInfo PeakWorkingSetSize"
                            if os.name == "nt" and peak_process_rss is not None
                            else "/proc VmHWM kernel peak"
                            if Path("/proc").is_dir() and peak_process_rss is not None
                            else "unavailable on this platform"
                        ),
                        "peak_vram_bytes": peak_process_vram,
                        "vram_gpu_index": gpu_index if measure_vram else None,
                        "vram_measurement_status": (
                            "available"
                            if peak_process_vram is not None
                            else "unavailable"
                            if measure_vram
                            else "not_requested"
                        ),
                        "process_scope": "root_and_observed_descendants",
                        "root_process_role": (
                            "command_wrapper"
                            if os.name == "nt"
                            and Path(command[0]).suffix.lower() in {".cmd", ".bat"}
                            else "generator_or_launcher"
                        ),
                        "process_tree": {
                            "peak_sampled_uss_bytes": peak_tree_uss,
                            "peak_sampled_vram_bytes": peak_tree_vram,
                            "vram_measurement_status": (
                                "available"
                                if peak_tree_vram is not None
                                else "unavailable"
                                if measure_vram
                                else "not_requested"
                            ),
                            "measurement_status": tree_status,
                            "aggregation": (
                                "sum_of_simultaneous_live_process_uss_samples"
                            ),
                            "process_discovery": "psutil_recursive_children",
                        },
                        "descendants": {
                            "measurement_status": tree_status,
                            "included_in_process_tree": True,
                            "individually_identified_by_pid": True,
                        },
                        "vram_measurement_method": (
                            "sampled nvidia-smi compute-apps PID match"
                            if peak_process_vram is not None
                            else "unavailable or process not exposed by "
                            "NVIDIA compute-apps"
                        ),
                    },
                    "system_memory": {
                        "ram_available_before_bytes": resources.ram_available_bytes,
                        "ram_available_min_bytes": minimum_ram,
                        "ram_available_delta_bytes": resources.ram_available_bytes
                        - minimum_ram,
                        "vram_available_before_bytes": resources.vram_available_bytes,
                        "vram_available_min_bytes": minimum_vram,
                        "vram_available_delta_bytes": (
                            resources.vram_available_bytes - minimum_vram
                            if resources.vram_available_bytes is not None
                            and minimum_vram is not None
                            else None
                        ),
                        "interpretation": (
                            "System-wide availability variation; "
                            "not process consumption."
                        ),
                    },
                    "telemetry_errors": telemetry_errors,
                }
                destination = Path(report_path)
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_text(
                    json.dumps(report, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
            if job_handle is not None:
                _close_windows_job(job_handle)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--required-ram-gib", type=float)
    parser.add_argument("--required-vram-gib", type=float)
    parser.add_argument("--gpu-index", type=int, default=0)
    parser.add_argument("--lock-file")
    parser.add_argument("--report")
    parser.add_argument("--sample-interval-seconds", type=float, default=0.25)
    parser.add_argument("--measure-vram", action="store_true")
    parser.add_argument("--timeout-seconds", type=float)
    parser.add_argument("--lock-timeout-seconds", type=float)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    try:
        return run(
            command,
            required_ram_gib=args.required_ram_gib,
            required_vram_gib=args.required_vram_gib,
            gpu_index=args.gpu_index,
            lock_path=args.lock_file,
            report_path=args.report,
            sample_interval_seconds=args.sample_interval_seconds,
            measure_vram=args.measure_vram,
            timeout_seconds=args.timeout_seconds,
            lock_timeout_seconds=args.lock_timeout_seconds,
        )
    except (ResourceCheckError, ValueError, OSError) as error:
        print(f"GENERATION_REFUSED: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
