import ast
import importlib.util
import io
import json
from pathlib import Path

import yaml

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


def parse_workflow(source):
    workflow = yaml.load(source, Loader=yaml.BaseLoader)
    assert isinstance(workflow, dict), "Le workflow YAML doit être un objet."
    return workflow


def validate_trigger(workflow):
    triggers = workflow.get("on")
    assert isinstance(triggers, dict), "Bloc de déclencheurs absent."
    assert set(triggers) == {"push", "workflow_dispatch"}, (
        "Seuls push et workflow_dispatch sont autorisés."
    )
    push = triggers["push"]
    assert push == {"branches": ["prod"]}, (
        "Le déclencheur push doit cibler exclusivement prod."
    )
    assert triggers["workflow_dispatch"] in (None, ""), (
        "Le déclencheur manuel workflow_dispatch doit être conservé sans filtre."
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
    functions = {
        node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)
    }
    fetch = functions.get("fetch_checks")
    assert fetch is not None, "La fonction fetch_checks est absente."
    fetch_source = ast.get_source_segment(checks_source, fetch)
    assert "commits/{sha}/check-runs" in fetch_source, (
        "Les check-runs doivent être récupérés pour le SHA reçu."
    )
    main = functions.get("main")
    assert main is not None, "La fonction main est absente."
    calls = [
        node
        for node in ast.walk(main)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "wait_for_checks"
    ]
    assert len(calls) == 1, "main doit attendre les contrôles exactement une fois."
    call = calls[0]
    assert len(call.args) == 1 and isinstance(call.args[0], ast.Lambda), (
        "wait_for_checks doit recevoir le chargement différé des contrôles."
    )
    fetch_calls = [
        node
        for node in ast.walk(call.args[0].body)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "fetch_checks"
    ]
    assert len(fetch_calls) == 1, "Le contrôle doit appeler fetch_checks une fois."
    args = fetch_calls[0].args
    assert len(args) == 3 and all(
        isinstance(arg, ast.Name) and arg.id == expected
        for arg, expected in zip(args, ("repository", "sha", "token"), strict=True)
    ), "Le dépôt, le SHA exact et le jeton doivent être transmis à fetch_checks."
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "get"
        and len(node.args) >= 1
        and isinstance(node.args[0], ast.Constant)
        and node.args[0].value == "GITHUB_SHA"
        for node in ast.walk(main)
    ), "Le SHA doit provenir de GITHUB_SHA."


def validate_step_order(workflow):
    jobs = workflow.get("jobs")
    assert isinstance(jobs, dict) and {"quality", "deploy"} <= set(jobs), (
        "Les jobs quality et deploy doivent exister."
    )
    quality = jobs["quality"]
    deploy = jobs["deploy"]
    assert deploy.get("needs") == "quality", (
        "Le job deploy doit dépendre du job quality."
    )
    quality_steps = quality.get("steps")
    assert isinstance(quality_steps, list), "Les étapes quality sont absentes."
    assert any(
        step.get("run") == "python test/checks/verify_release_checks.py"
        for step in quality_steps
    ), "La validation des neuf contrôles doit précéder la publication."
    assert quality.get("if") == "github.ref == 'refs/heads/prod'", (
        "Le job quality doit être limité à la branche prod."
    )
    assert deploy.get("if") == "github.ref == 'refs/heads/prod'", (
        "Le job deploy doit être limité à la branche prod."
    )
    steps = deploy.get("steps")
    assert isinstance(steps, list), "Les étapes de publication sont absentes."
    names = [step.get("name") for step in steps if isinstance(step, dict)]
    positions = []
    for name in DEPLOY_STEPS:
        assert names.count(name) == 1, (
            f"L'étape doit apparaître exactement une fois : {name}"
        )
        positions.append(names.index(name))
    assert positions == sorted(positions), (
        "L'ordre des contrôles, sauvegarde, stockage, build, vérification "
        "en ligne et promotion est incorrect."
    )
    verification = names.index("Verifier les routes et la connexion admin en ligne")
    promotion = names.index("Promouvoir la version verifiee")
    assert verification < promotion, (
        "La promotion doit suivre la vérification en ligne."
    )


def validate_vercel_config(config_source):
    config = json.loads(config_source)
    assert config.get("git", {}).get("deploymentEnabled") is False, (
        "git.deploymentEnabled doit rester strictement à false."
    )


def read_workflow():
    return parse_workflow(WORKFLOW_PATH.read_text(encoding="utf-8"))


def test_workflow_push_is_limited_to_prod_and_manual_dispatch_remains():
    validate_trigger(read_workflow())


def test_nine_required_checks_are_bound_to_the_exact_commit_sha():
    validate_required_checks(CHECKS_PATH.read_text(encoding="utf-8"))


def test_release_steps_keep_the_required_order_and_quality_gate():
    validate_step_order(read_workflow())


def test_vercel_git_deployments_remain_disabled():
    validate_vercel_config(VERCEL_PATH.read_text(encoding="utf-8"))


def test_invalid_push_branch_is_rejected():
    workflow = read_workflow()
    workflow["on"]["push"]["branches"] = ["master"]
    try:
        validate_trigger(workflow)
    except AssertionError:
        return
    raise AssertionError("Une branche push incorrecte a été acceptée.")


def test_push_to_multiple_branches_is_rejected():
    workflow = read_workflow()
    workflow["on"]["push"]["branches"].append("master")
    try:
        validate_trigger(workflow)
    except AssertionError:
        return
    raise AssertionError("Un déclencheur push trop large a été accepté.")


def test_unrestricted_push_is_rejected():
    workflow = read_workflow()
    workflow["on"]["push"] = {}
    try:
        validate_trigger(workflow)
    except AssertionError:
        return
    raise AssertionError("Un déclencheur push sans restriction a été accepté.")


def test_missing_manual_dispatch_is_rejected():
    workflow = read_workflow()
    del workflow["on"]["workflow_dispatch"]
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
    workflow = read_workflow()
    steps = workflow["jobs"]["deploy"]["steps"]
    promotion = next(
        step for step in steps if step.get("name") == "Promouvoir la version verifiee"
    )
    verification = next(
        step
        for step in steps
        if step.get("name") == "Verifier les routes et la connexion admin en ligne"
    )
    steps.remove(promotion)
    steps.insert(steps.index(verification), promotion)
    try:
        validate_step_order(workflow)
    except AssertionError:
        return
    raise AssertionError("Une promotion avant vérification en ligne a été acceptée.")


def test_missing_deploy_step_is_rejected():
    workflow = read_workflow()
    workflow["jobs"]["deploy"]["steps"] = [
        step
        for step in workflow["jobs"]["deploy"]["steps"]
        if step.get("name") != "Verifier la base persistante selectionnee"
    ]
    try:
        validate_step_order(workflow)
    except AssertionError:
        return
    raise AssertionError("Une étape de publication manquante a été acceptée.")


def test_duplicate_deploy_step_is_rejected():
    workflow = read_workflow()
    steps = workflow["jobs"]["deploy"]["steps"]
    target = next(
        step
        for step in steps
        if step.get("name") == "Verifier les routes et la connexion admin en ligne"
    )
    steps.append(target.copy())
    try:
        validate_step_order(workflow)
    except AssertionError:
        return
    raise AssertionError("Une étape de publication dupliquée a été acceptée.")


def test_vercel_git_deployments_cannot_be_enabled():
    config = VERCEL_PATH.read_text(encoding="utf-8").replace(
        '"deploymentEnabled": false', '"deploymentEnabled": true', 1
    )
    try:
        validate_vercel_config(config)
    except AssertionError:
        return
    raise AssertionError("L'activation des déploiements Git Vercel a été acceptée.")


def load_release_checks_module():
    spec = importlib.util.spec_from_file_location("verify_release_checks", CHECKS_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_each_required_check_must_complete_successfully():
    module = load_release_checks_module()
    checks = [
        {
            "id": index,
            "name": name,
            "app": {"id": 15368},
            "status": "completed",
            "conclusion": "success",
        }
        for index, name in enumerate(sorted(REQUIRED_CHECKS), start=1)
    ]
    assert module.check_state(checks) == ([], [])

    for name in REQUIRED_CHECKS:
        remaining = [check for check in checks if check["name"] != name]
        assert module.check_state(remaining) == ([name], [])

        failed = [dict(check) for check in checks]
        next(check for check in failed if check["name"] == name)["conclusion"] = (
            "failure"
        )
        assert module.check_state(failed) == ([], [name])

        pending = [dict(check) for check in checks]
        next(check for check in pending if check["name"] == name)["status"] = (
            "in_progress"
        )
        assert module.check_state(pending) == ([name], [])

        wrong_app = [dict(check) for check in checks]
        next(check for check in wrong_app if check["name"] == name)["app"] = {"id": 1}
        assert module.check_state(wrong_app) == ([name], [])


def test_release_check_request_uses_the_exact_sha(monkeypatch):
    module = load_release_checks_module()
    sha = "a" * 40
    requested = []

    def fake_urlopen(request, timeout):
        requested.append(request.full_url)
        return io.BytesIO(b'{"check_runs": []}')

    monkeypatch.setattr(module, "urlopen", fake_urlopen)
    assert module.fetch_checks("owner/repo", sha, "token") == []
    assert requested == [
        f"https://api.github.com/repos/owner/repo/commits/{sha}/check-runs"
        "?filter=latest&per_page=100&page=1"
    ]


def test_main_passes_github_sha_to_release_check_loader(monkeypatch):
    module = load_release_checks_module()
    sha = "b" * 40
    received = []

    monkeypatch.setenv("GITHUB_REPOSITORY", "owner/repo")
    monkeypatch.setenv("GITHUB_SHA", sha)
    monkeypatch.setenv("GH_TOKEN", "token")
    monkeypatch.setattr(
        module,
        "fetch_checks",
        lambda repository, commit_sha, token: (
            received.append((repository, commit_sha, token)) or []
        ),
    )
    monkeypatch.setattr(module, "wait_for_checks", lambda fetch: fetch())
    assert module.main() == 0
    assert received == [("owner/repo", sha, "token")]
