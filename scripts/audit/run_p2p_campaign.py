from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORT_DIR = ROOT / "artifacts" / "p2p-audit"

AUTOMATED_CASES = [
    {"id": "P2P-ISOLATION", "scope": "Isolation des sessions et absence de mutations croisées", "command": ["test/server/test_p2p_host_runtime.py::test_p2p_commands_cannot_mutate_another_session"]},
    {"id": "P2P-CONCURRENCY", "scope": "Progression concurrente de sessions indépendantes", "command": ["test/server/test_p2p_host_runtime.py::test_p2p_independent_sessions_progress_concurrently_without_cross_updates"]},
    {"id": "P2P-ROLLBACK", "scope": "Échec de stockage, rollback et retry idempotent", "command": ["test/server/test_p2p_host_runtime.py::test_p2p_storage_failure_rolls_back_command_and_allows_idempotent_retry"]},
]

MANUAL_CASES = [
    ("P2P-TRANSPORT-LOSS", "Perte réelle du canal WebRTC en cours de commande et reprise"),
    ("P2P-TURN-OUTAGE", "Indisponibilité TURN, bascule de chemin et récupération"),
    ("P2P-LEADER-FENCING", "Partition réseau, bail/epoch, fencing et rejet d'un ancien hôte"),
    ("P2P-HOST-CRASH", "Crash brutal de l'hôte pendant mutation/tick et reprise depuis un autre pair"),
    ("P2P-REPLICATION", "Journal confirmé, réplication, déduplication et ordre après transfert d'hôte"),
    ("P2P-SNAPSHOT-RECOVERY", "Snapshots corrompus, obsolètes, incompatibles ou désordonnés"),
    ("P2P-QUOTA", "Quota réel, éviction, navigation privée et effacement de stockage navigateur"),
    ("P2P-BROWSER", "Parcours multi-pairs dans de vrais navigateurs, hors simulation Node/jsdom"),
    ("P2P-SERVER-RECONCILIATION", "Réconciliation P2P vers runtime serveur et cohérence métier"),
]

def run_case(case: dict) -> dict:
    command = [sys.executable, "-m", "pytest", "-q", *case["command"]]
    completed = subprocess.run(command, cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
    return {"id": case["id"], "scope": case["scope"], "status": "PASS" if completed.returncode == 0 else "FAIL", "returncode": completed.returncode, "command": command, "output": completed.stdout[-12000:]}

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report-dir", type=Path, default=REPORT_DIR)
    args = parser.parse_args()
    args.report_dir.mkdir(parents=True, exist_ok=True)
    automated = [run_case(case) for case in AUTOMATED_CASES]
    manual = [{"id": case_id, "scope": scope, "status": "MANUAL_REQUIRED"} for case_id, scope in MANUAL_CASES]
    failed = sum(item["status"] == "FAIL" for item in automated)
    payload = {"generated_at": datetime.now(timezone.utc).isoformat(), "automated": automated, "manual": manual, "summary": {"automated_pass": sum(item["status"] == "PASS" for item in automated), "automated_fail": failed, "manual_required": len(manual)}}
    (args.report_dir / "report.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = ["# Campagne de vérification P2P — issue #125", "", f"Généré le : {payload['generated_at']}", "", "## Résumé", "", f"- Tests automatisés PASS : {payload['summary']['automated_pass']}", f"- Tests automatisés FAIL : {failed}", f"- Scénarios MANUAL_REQUIRED : {len(manual)}", "", "## Vérifications automatisées", "", "| ID | Périmètre | Statut |", "| --- | --- | --- |"]
    lines.extend(f"| {item['id']} | {item['scope']} | {item['status']} |" for item in automated)
    lines.extend(["", "## Vérifications manuelles", "", "| ID | Périmètre | Statut |", "| --- | --- | --- |"])
    lines.extend(f"| {item['id']} | {item['scope']} | {item['status']} |" for item in manual)
    lines.extend(["", "## Sorties pytest", ""])
    for item in automated:
        lines.extend([f"### {item['id']}", "", "```text", item["output"].rstrip(), "```", ""])
    lines.extend(["## Interprétation", "", "PASS signifie uniquement que le test automatisé nommé a réussi. Il ne valide pas à lui seul le scénario distribué complet.", "MANUAL_REQUIRED signifie qu'aucune preuve automatisée reproductible n'est fournie par cette campagne pour ce scénario.", "La campagne ne constitue pas une preuve de disponibilité, d'élection de leader ou de reprise après crash.", ""])
    (args.report_dir / "report.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Rapport Markdown : {args.report_dir / 'report.md'}")
    print(f"Rapport JSON : {args.report_dir / 'report.json'}")
    print(json.dumps(payload["summary"], ensure_ascii=False))
    return 1 if failed else 0

if __name__ == "__main__":
    raise SystemExit(main())