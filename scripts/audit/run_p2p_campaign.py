from __future__ import annotations
import argparse
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
REPORT_DIR = ROOT / "artifacts" / "p2p-audit"
PYTEST_TARGETS = [
"test/server/test_p2p_host_runtime.py","test/server/test_p2p_host_tick.py","test/server/test_p2p_signaling.py",
"test/server/test_p2p_command_result_parity.py","test/server/test_p2p_tactical_failure_parity.py",
"test/server/test_p2p_tactical_parity.py","test/server/test_multiplayer.py","test/server/test_realtime.py",
"test/server/test_realtime_failures.py","test/server/test_realtime_health.py","test/server/test_simulation_persistence.py",
"test/server/test_security_regressions.py","test/persistence/test_browser_solo.py",
"test/persistence/test_runtime_storage_check.py","test/persistence/test_storage_level_exp.py",
"test/performance/test_p2p_runtime_benchmark.py","test/performance/test_p2p_runtime_comparison.py"]
COMMANDS = [
("P2P-PYTEST-SUITE","Python P2P, temps réel, persistance, sécurité et benchmarks",[sys.executable,"-m","pytest","-q","-rs",*PYTEST_TARGETS],{}),
("P2P-NODE-TRANSPORT","Harness Node du transport P2P",["node","test/e2e/node/verify_p2p_transport.cjs"],{}),
("P2P-NODE-HOST","Harness Node de l'hôte P2P",["node","test/e2e/node/verify_p2p_host_worker.cjs"],{}),
("P2P-BROWSER-TRANSPORT","Transport WebRTC dans Chromium",["node","test/e2e/browser/verify_p2p_transport_browser.cjs"],{}),
("P2P-BROWSER-CHROMIUM","Runtime P2P dans Chromium",["node","test/e2e/browser/verify_p2p_host_worker_browser.cjs"],{"PLAYWRIGHT_BROWSER":"chromium"}),
("P2P-BROWSER-FIREFOX","Runtime P2P dans Firefox",["node","test/e2e/browser/verify_p2p_host_worker_browser.cjs"],{"PLAYWRIGHT_BROWSER":"firefox"}),
("P2P-BROWSER-WEBKIT","Runtime P2P dans WebKit",["node","test/e2e/browser/verify_p2p_host_worker_browser.cjs"],{"PLAYWRIGHT_BROWSER":"webkit"})]
MANUAL_CASES = [
("P2P-TRANSPORT-LOSS","Panne réseau physique et reconnexion entre machines indépendantes"),
("P2P-TURN-OUTAGE","Panne réelle du relais TURN après preuve du chemin relayé"),
("P2P-LEADER-FENCING","Partition réseau, élection concurrente et fencing d'un ancien hôte"),
("P2P-HOST-CRASH","Crash brutal d'un processus hôte réel et reprise par un autre pair"),
("P2P-REPLICATION","Réplication distribuée, journal confirmé et déduplication après transfert d'hôte"),
("P2P-SNAPSHOT-RECOVERY","Restauration distribuée après snapshot corrompu, obsolète ou désordonné"),
("P2P-QUOTA","Quota navigateur physiquement atteint, éviction et mode privé"),
("P2P-BROWSER","Essais sur profils et machines physiques indépendants"),
("P2P-SERVER-RECONCILIATION","Réconciliation métier P2P vers runtime serveur réel")]

def run_case(case_id, scope, command, extra_env):
    env = os.environ.copy()
    env.update(extra_env)
    completed = subprocess.run(command, cwd=ROOT, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
    return {"id":case_id,"scope":scope,"status":"PASS" if completed.returncode==0 else "FAIL","returncode":completed.returncode,"command":command,"environment":extra_env,"output":completed.stdout[-16000:]}
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--report-dir", type=Path, default=REPORT_DIR)
    args = parser.parse_args()
    args.report_dir.mkdir(parents=True,exist_ok=True)
    results=[run_case(*item) for item in COMMANDS]
    manual=[{"id":case_id,"scope":scope,"status":"MANUAL_REQUIRED"} for case_id,scope in MANUAL_CASES]
    failed=sum(item["status"]=="FAIL" for item in results)
    payload={"generated_at":datetime.now(UTC).isoformat(),"automated":results,"manual":manual,"summary":{"automated_total":len(results),"automated_pass":sum(item["status"]=="PASS" for item in results),"automated_fail":failed,"manual_required":len(manual)}}
    (args.report_dir/"report.json").write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    lines=["# Campagne de vérification P2P — issue #125","","Généré le : "+payload["generated_at"],"","## Résumé","",f"- Suites automatisées PASS : {payload['summary']['automated_pass']}/{payload['summary']['automated_total']}",f"- Suites automatisées FAIL : {failed}",f"- Scénarios terrain MANUAL_REQUIRED : {len(manual)}","","## Vérifications automatisées","","| ID | Périmètre | Statut |","| --- | --- | --- |"]
    lines.extend(f"| {item['id']} | {item['scope']} | {item['status']} |" for item in results)
    lines.extend(["","## Vérifications terrain","","| ID | Périmètre | Statut |","| --- | --- | --- |"])
    lines.extend(f"| {item['id']} | {item['scope']} | {item['status']} |" for item in manual)
    for item in results:
        lines.extend(["","## "+item["id"],"","Commande : "+" ".join(item["command"]),"",item["output"].rstrip()])
    lines.extend(["","## Interprétation","","PASS valide uniquement la suite exécutée. Les tests Playwright couvrent des navigateurs automatisés en CI, pas des machines physiques indépendantes ni des pannes réseau opérateur.","Les tests Node et les mocks ne prouvent pas une panne TURN réelle, une partition réseau physique, un crash de machine ou un quota navigateur réellement épuisé.","Un scénario MANUAL_REQUIRED reste bloquant tant qu'une preuve terrain n'est pas jointe.",""])
    (args.report_dir/"report.md").write_text("\n".join(lines),encoding="utf-8")
    print(json.dumps(payload["summary"],ensure_ascii=False))
    return 1 if failed else 0
if __name__=="__main__":
    raise SystemExit(main())
