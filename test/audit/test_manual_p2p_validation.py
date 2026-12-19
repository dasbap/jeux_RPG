from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "scripts"
    / "audit"
    / "manual_p2p_validation.py"
)


def run_cli(*arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *arguments],
        capture_output=True,
        text=True,
        check=False,
    )


def test_init_list_record_and_report(tmp_path: Path) -> None:
    registry = tmp_path / "manual.json"
    evidence = tmp_path / "evidence.txt"
    evidence.write_text("preuve terrain horodatée", encoding="utf-8")
    base = ["--file", str(registry)]

    assert run_cli(*base, "init").returncode == 0
    assert "P2P-TRANSPORT-LOSS" in run_cli(*base, "list").stdout

    refused = run_cli(
        *base,
        "record",
        "--case",
        "P2P-TRANSPORT-LOSS",
        "--status",
        "PASS",
        "--environment",
        "lab",
        "--validated-by",
        "tester",
    )
    assert refused.returncode != 0

    arguments = [
        "record",
        "--case",
        "P2P-TRANSPORT-LOSS",
        "--status",
        "PASS",
        "--environment",
        "lab",
        "--validated-by",
        "tester",
        "--evidence",
        str(evidence),
        "--confirm",
        "1",
        "--confirm",
        "2",
        "--confirm",
        "3",
    ]
    assert run_cli(*base, *arguments).returncode == 0
    case = json.loads(registry.read_text(encoding="utf-8"))["cases"][
        "P2P-TRANSPORT-LOSS"
    ]
    assert case["status"] == "PASS"
    assert case["evidence"][0]["sha256"]
    assert run_cli(*base, "report").returncode == 0
    assert registry.with_suffix(".md").is_file()


def test_missing_registry_and_malformed_json_are_rejected(tmp_path: Path) -> None:
    missing = run_cli("--file", str(tmp_path / "missing.json"), "list")
    assert missing.returncode != 0

    malformed = tmp_path / "malformed.json"
    malformed.write_text("{", encoding="utf-8")
    result = run_cli("--file", str(malformed), "list")
    assert result.returncode != 0
    assert "Registre illisible ou malformé" in result.stderr


def test_tampered_registry_and_invalid_pass_are_rejected(tmp_path: Path) -> None:
    registry = tmp_path / "manual.json"
    base = ["--file", str(registry)]
    assert run_cli(*base, "init").returncode == 0

    data = json.loads(registry.read_text(encoding="utf-8"))
    data["cases"]["P2P-TRANSPORT-LOSS"]["status"] = "PASS"
    data["environment"] = "lab"
    data["cases"]["P2P-TRANSPORT-LOSS"]["validated_by"] = "tester"
    data["cases"]["P2P-TRANSPORT-LOSS"]["validated_at"] = "2026-12-19T00:00:00+00:00"
    registry.write_text(json.dumps(data), encoding="utf-8")

    result = run_cli(*base, "list")
    assert result.returncode != 0
    assert "PASS sans preuves" in result.stderr


def test_missing_evidence_and_unconfirmed_criteria_are_rejected(tmp_path: Path) -> None:
    registry = tmp_path / "manual.json"
    base = ["--file", str(registry)]
    assert run_cli(*base, "init").returncode == 0

    evidence = tmp_path / "evidence.txt"
    evidence.write_text("preuve", encoding="utf-8")
    result = run_cli(
        *base,
        "record",
        "--case",
        "P2P-TRANSPORT-LOSS",
        "--status",
        "PASS",
        "--environment",
        "lab",
        "--validated-by",
        "tester",
        "--evidence",
        str(evidence),
        "--confirm",
        "1",
    )
    assert result.returncode != 0

    absent = run_cli(
        *base,
        "record",
        "--case",
        "P2P-TRANSPORT-LOSS",
        "--status",
        "FAIL",
        "--environment",
        "lab",
        "--validated-by",
        "tester",
        "--evidence",
        str(tmp_path / "absent.txt"),
    )
    assert absent.returncode != 0
