from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORT_DIR = ROOT / "artifacts" / "p2p-audit"
PYTEST_TARGETS = [
    "test/server/test_p2p_host_runtime.py",
    "test/server/test_p2p_host_tick.py",
    "test/server/test_p2p_signaling.py",
    "test/server/test_p2p_command_result_parity.py",
    "test/server/test_p2p_tactical_failure_parity.py",
    "test/server/test_p2p_tactical_parity.py",
    "test/server/test_multiplayer.py",
    "test/server/test_realtime.py",
    "test/server/test_realtime_failures.py",
    "test/server/test_realtime_health.py",
    "test/server/test_simulation_persistence.py",
    "test/server/test_security_regressions.py",
    "test/persistence/test_browser_solo.py",
    "test/persistence/test_runtime_storage_check.py",
    "test/persistence/test_storage_level_exp.py",
    "test/performance/test_p2p_runtime_benchmark.py",
    "test/performance/test_p2p_runtime_comparison.py",
    "test/audit/test_manual_p2p_validation.py",
]
COMMANDS = [
    (
        "P2P-PYTEST-SUITE",
        "Python P2P, temps réel, persistance, sécurité, benchmarks et registre manuel",
        [sys.executable, "-m", "pytest", "-q", "-rs", *PYTEST_TARGETS],
        {},
    ),
    (
        "P2P-NODE-TRANSPORT",
        "Harness Node du transport P2P",
        ["node", "test/e2e/node/verify_p2p_transport.cjs"],
        {},
    ),
    (
        "P2P-NODE-HOST",
        "Harness Node de l'hôte P2P",
        ["node", "test/e2e/node/verify_p2p_host_worker.cjs"],
        {},
    ),
    (
        "P2P-BROWSER-TRANSPORT",
        "Transport WebRTC direct et TURN dans Chromium",
        ["node", "test/e2e/browser/verify_p2p_transport_browser.cjs"],
        {},
    ),
    (
        "P2P-BROWSER-CHROMIUM",
        "Runtime P2P dans Chromium",
        ["node", "test/e2e/browser/verify_p2p_host_worker_browser.cjs"],
        {"PLAYWRIGHT_BROWSER": "chromium"},
    ),
    (
        "P2P-BROWSER-FIREFOX",
        "Runtime P2P dans Firefox",
        ["node", "test/e2e/browser/verify_p2p_host_worker_browser.cjs"],
        {"PLAYWRIGHT_BROWSER": "firefox"},
    ),
    (
        "P2P-BROWSER-WEBKIT",
        "Runtime P2P dans WebKit",
        ["node", "test/e2e/browser/verify_p2p_host_worker_browser.cjs"],
        {"PLAYWRIGHT_BROWSER": "webkit"},
    ),
]
MANUAL_CASES = [
    (
        "P2P-TRANSPORT-LOSS",
        "Panne réseau physique et reconnexion entre machines indépendantes",
    ),
    ("P2P-TURN-OUTAGE", "Panne réelle du relais TURN après preuve du chemin relayé"),
    (
        "P2P-LEADER-FENCING",
        "Partition réseau, élection concurrente et fencing d'un ancien hôte",
    ),
    (
        "P2P-HOST-CRASH",
        "Crash brutal d'un processus hôte réel et reprise par un autre pair",
    ),
    (
        "P2P-REPLICATION",
        "Réplication distribuée, journal confirmé et déduplication après transfert d'hôte",
    ),
    (
        "P2P-SNAPSHOT-RECOVERY",
        "Restauration distribuée après snapshot corrompu, obsolète ou désordonné",
    ),
    ("P2P-QUOTA", "Quota navigateur physiquement atteint, éviction et mode privé"),
    ("P2P-BROWSER", "Essais sur profils et machines physiques indépendants"),
    (
        "P2P-SERVER-RECONCILIATION",
        "Réconciliation métier P2P vers runtime serveur réel",
    ),
]


def run_case(
    case_id: str, scope: str, command: list[str], extra_env: dict[str, str]
) -> dict:
    env = os.environ.copy()
    env.update(extra_env)
    started = time.monotonic()
    try:
        completed = subprocess.run(
            command,
            cwd=ROOT,
            env=env,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
            timeout=180,
        )
        return {
            "id": case_id,
            "scope": scope,
            "status": "PASS" if completed.returncode == 0 else "FAIL",
            "returncode": completed.returncode,
            "command": command,
            "environment": extra_env,
            "duration_seconds": round(time.monotonic() - started, 3),
            "output": completed.stdout,
        }
    except subprocess.TimeoutExpired as error:
        output = error.stdout or ""
        if isinstance(output, bytes):
            output = output.decode("utf-8", errors="replace")
        return {
            "id": case_id,
            "scope": scope,
            "status": "FAIL",
            "returncode": 124,
            "command": command,
            "environment": extra_env,
            "duration_seconds": round(time.monotonic() - started, 3),
            "output": f"Suite interrompue après 180 secondes.\\n{output}",
        }
    except OSError as error:
        return {
            "id": case_id,
            "scope": scope,
            "status": "FAIL",
            "returncode": 127,
            "command": command,
            "environment": extra_env,
            "duration_seconds": round(time.monotonic() - started, 3),
            "output": f"Impossible de lancer la suite : {error}",
        }


def build_report(results: list[dict], generated_at: str) -> dict:
    expected_ids = [item[0] for item in COMMANDS]
    actual_ids = [item["id"] for item in results]
    missing = [case_id for case_id in expected_ids if actual_ids.count(case_id) != 1]
    unexpected = [case_id for case_id in actual_ids if case_id not in expected_ids]
    complete = not missing and not unexpected and len(results) == len(COMMANDS)
    manual = [
        {"id": case_id, "scope": scope, "status": "MANUAL_REQUIRED"}
        for case_id, scope in MANUAL_CASES
    ]
    failed = sum(item["status"] != "PASS" for item in results)
    return {
        "generated_at": generated_at,
        "manifest": {
            "expected_suite_ids": expected_ids,
            "expected_suite_count": len(expected_ids),
        },
        "automated": results,
        "manual": manual,
        "integrity": {
            "complete": complete,
            "missing_or_duplicate_ids": missing,
            "unexpected_ids": unexpected,
        },
        "summary": {
            "automated_total": len(results),
            "automated_expected": len(COMMANDS),
            "automated_pass": sum(item["status"] == "PASS" for item in results),
            "automated_fail": failed + (0 if complete else 1),
            "manual_required": len(manual),
        },
    }


def render_markdown(payload: dict) -> str:
    summary = payload["summary"]
    lines = [
        "# Campagne de vérification P2P — issue #125",
        "",
        f"Généré le : {payload['generated_at']}",
        "",
        "## Résumé",
        "",
        f"- Suites automatisées : {summary['automated_pass']}/{summary['automated_expected']} PASS",
        f"- Suites en échec ou intégrité invalide : {summary['automated_fail']}",
        f"- Scénarios terrain : {summary['manual_required']} MANUAL_REQUIRED",
        f"- Manifeste complet : {'oui' if payload['integrity']['complete'] else 'NON'}",
        "",
        "## Suites automatisées",
        "",
        "| ID | Périmètre | Statut | Code | Durée (s) |",
        "| --- | --- | --- | ---: | ---: |",
    ]
    lines.extend(
        f"| {item['id']} | {item['scope']} | {item['status']} | {item['returncode']} | {item['duration_seconds']} |"
        for item in payload["automated"]
    )
    lines.extend(
        [
            "",
            "## Scénarios terrain",
            "",
            "| ID | Périmètre | Statut |",
            "| --- | --- | --- |",
        ]
    )
    lines.extend(
        f"| {item['id']} | {item['scope']} | {item['status']} |"
        for item in payload["manual"]
    )
    lines.extend(["", "## Intégrité du manifeste", ""])
    if payload["integrity"]["complete"]:
        lines.append(
            "Toutes les suites attendues ont été exécutées exactement une fois."
        )
    else:
        lines.append(
            f"Suites absentes ou dupliquées : {payload['integrity']['missing_or_duplicate_ids']}"
        )
        lines.append(f"Suites inattendues : {payload['integrity']['unexpected_ids']}")
    for item in payload["automated"]:
        lines.extend(
            [
                "",
                f"## {item['id']}",
                "",
                f"Commande : {' '.join(item['command'])}",
                f"Code retour : {item['returncode']}",
                f"Durée : {item['duration_seconds']} s",
                f"Environnement additionnel : {item['environment']}",
                "",
                "SORTIE DE LA SUITE",
                item["output"].rstrip(),
            ]
        )
    lines.extend(
        [
            "",
            "## Interprétation",
            "",
            "PASS valide uniquement une suite réellement lancée et terminée avec le code 0.",
            "Les tests Playwright couvrent des moteurs navigateur automatisés en CI, pas des machines physiques indépendantes.",
            "Les mocks et erreurs injectées ne prouvent pas une panne TURN réelle, une partition réseau physique, un crash de machine ou un quota navigateur réellement épuisé.",
            "Les scénarios MANUAL_REQUIRED restent non validés tant que des preuves terrain vérifiables ne sont pas enregistrées.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report-dir", type=Path, default=REPORT_DIR)
    args = parser.parse_args()
    args.report_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for item in COMMANDS:
        print(f"START {item[0]}", flush=True)
        result = run_case(*item)
        results.append(result)
        print(f"END {item[0]} {result[\"status\"]}", flush=True)
    payload = build_report(results, datetime.now(UTC).isoformat())
    json_path = args.report_dir / "report.json"
    markdown_path = args.report_dir / "report.md"
    json_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    markdown_path.write_text(render_markdown(payload), encoding="utf-8")
    print(json.dumps(payload["summary"], ensure_ascii=False))
    return 1 if payload["summary"]["automated_fail"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
