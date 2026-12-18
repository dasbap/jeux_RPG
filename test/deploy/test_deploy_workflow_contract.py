import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW_PATH = ROOT / ".github/workflows/deploy-vercel.yml"
CHECKS_PATH = ROOT / "test/checks/verify_release_checks.py"
VERCEL_PATH = ROOT / "vercel.json"

REQUIRED_CHECKS = {
    "tests (3.11)",
    "tests (3.12)",
    "tests (3.13)",
    "builder",
    "ui",
    "lint",
    "package",
    "benchmark",
    "d1-worker",
}

DEPLOY_STEPS = (
    "Verifier l'acces de deploiement",
    "Exporter et restaurer le stockage actif avant publication",
    "Conserver uniquement la sauvegarde chiffree hors production",
    "Verifier la base persistante selectionnee",
    "Verifier le Worker D1 avant toute configuration Vercel",
    "Cibler exclusivement jeux-rpg",
    "Synchroniser les acces du stockage actif vers Vercel",
    "Recuperer la configuration de build du projet exact",
    "Completer la configuration locale du build avec les secrets CI",
    "Construire l'artefact de production en CI",
    "Preparer la version de production",
    "Verifier les routes et la connexion admin en ligne",
    "Promouvoir la version verifiee",
)


def validate_trigger(workflow):
    trigger = re.search(r"(?m)^on:\n((?:[ \t].*\n)+)", workflow)
    assert trigger, "Bloc de déclencheurs absent."
    block = trigger.group(1)
    assert re.search(r"(?m)^  push:\n    branches:\n      - prod$", block), (
        "Le déclencheur push doit cibler uniquement prod."
    )
    assert re.search(r"(?m)^  workflow_dispatch:$", block), (
        "Le déclencheur manuel workflow_dispatch doit être conservé."
    )


def validate_required_checks(checks_source):
    tree = ast.parse(checks_source)
    required = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "REQUIRED"
            for target in node.targets
        ):
            required = set(ast.literal_eval(node.value))
            break
    assert required == REQUIRED_CHECKS, (
        "La liste des neuf contrôles CI requis est absente ou incorrecte."
    )
    assert re.search(
        r'commits/\{sha\}/check-runs', checks_source
    ), "La récupération des contrôles doit cibler le SHA reçu."
    assert re.search(
        r"wait_for_checks\(lambda: fetch_checks\(repository, sha, token\)\)",
        checks_source,
    ), "Le SHA exact doit être transmis au contrôle des check-runs."
    assert 'check.get("app", {}).get("id") != 15368' in checks_source, (
        "Les contrôles doivent provenir de l'application CI attendue."
    )
    assert 'check.get("status") != "completed"' in checks_source, (
        "Un contrôle incomplet ne doit pas autoriser la publication."
    )
    assert 'check.get("conclusion") != "success"' in checks_source, (
        "Un contrôle en échec ne doit pas autoriser la publication."
    )


def validate_step_order(workflow):
    quality = re.search(r"(?ms)^  quality:\n(.*?)(?=^  deploy:)", workflow)
    deploy = re.search(r"(?ms)^  deploy:\n(.*)", workflow)
    assert quality and deploy, "Les jobs quality et deploy doivent exister."
    assert re.search(r"(?m)^    needs: quality$", deploy.group(1)), (
        "Le job deploy doit dépendre du job quality."
    )
    assert "test/checks/verify_release_checks.py" in quality.group(1), (
        "Les contrôles CI doivent précéder le job de publication."
    )
    positions = []
    for step in DEPLOY_STEPS:
        match = re.search(
            rf"(?m)^      - name: {re.escape(step)}$", deploy.group(1)
        )
        assert match, f"Étape de publication absente : {step}"
        positions.append(match.start())
    assert positions == sorted(positions), (
        "L'ordre des contrôles, sauvegarde, stockage, build, vérification "
        "en ligne et promotion est incorrect."
    )


def validate_vercel_config(config_source):
    config = json.loads(config_source)
    assert config.get("git", {}).get("deploymentEnabled") is False, (
        "git.deploymentEnabled doit rester strictement à false."
    )


def test_workflow_push_is_limited_to_prod_and_manual_dispatch_remains():
    validate_trigger(WORKFLOW_PATH.read_text(encoding="utf-8"))


def test_nine_required_checks_are_bound_to_the_exact_commit_sha():
    validate_required_checks(CHECKS_PATH.read_text(encoding="utf-8"))


def test_release_steps_keep_the_required_order_and_quality_gate():
    validate_step_order(WORKFLOW_PATH.read_text(encoding="utf-8"))


def test_vercel_git_deployments_remain_disabled():
    validate_vercel_config(VERCEL_PATH.read_text(encoding="utf-8"))


def test_invalid_push_branch_is_rejected():
    workflow = WORKFLOW_PATH.read_text(encoding="utf-8").replace(
        "      - prod", "      - master", 1
    )
    try:
        validate_trigger(workflow)
    except AssertionError:
        return
    raise AssertionError("Une branche push incorrecte a été acceptée.")


def test_missing_manual_dispatch_is_rejected():
    workflow = WORKFLOW_PATH.read_text(encoding="utf-8").replace(
        "  workflow_dispatch:\n", "", 1
    )
    try:
        validate_trigger(workflow)
    except AssertionError:
        return
    raise AssertionError("L'absence de workflow_dispatch a été acceptée.")


def test_missing_required_check_is_rejected():
    source = CHECKS_PATH.read_text(encoding="utf-8").replace(
        '    "d1-worker",\n', "", 1
    )
    try:
        validate_required_checks(source)
    except AssertionError:
        return
    raise AssertionError("Une liste incomplète de contrôles a été acceptée.")


def test_out_of_order_promotion_is_rejected():
    workflow = WORKFLOW_PATH.read_text(encoding="utf-8")
    promotion = "      - name: Promouvoir la version verifiee"
    verification = "      - name: Verifier les routes et la connexion admin en ligne"
    workflow = workflow.replace(promotion, "      - name: PROMOTION_TEMP", 1)
    workflow = workflow.replace(verification, promotion, 1)
    workflow = workflow.replace("      - name: PROMOTION_TEMP", verification, 1)
    try:
        validate_step_order(workflow)
    except AssertionError:
        return
    raise AssertionError("Une promotion avant vérification en ligne a été acceptée.")


def test_vercel_git_deployments_cannot_be_enabled():
    config = VERCEL_PATH.read_text(encoding="utf-8").replace(
        '"deploymentEnabled": false', '"deploymentEnabled": true', 1
    )
    try:
        validate_vercel_config(config)
    except AssertionError:
        return
    raise AssertionError("L'activation des déploiements Git Vercel a été acceptée.")
