from __future__ import annotations

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FILE = ROOT / "artifacts" / "p2p-audit" / "manual-evidence.json"
STATUSES = ("PASS", "FAIL", "BLOCKED", "NOT_RUN")
CASES = {
    "P2P-TRANSPORT-LOSS": {
        "title": "Perte et reprise du transport WebRTC",
        "steps": [
            "Ouvrir deux pairs dans deux navigateurs ou profils indépendants et établir une session P2P.",
            "Lancer une commande identifiable et relever son identifiant et son état avant coupure.",
            "Couper le réseau d'un pair ou interrompre le canal DataChannel sans fermer proprement l'application.",
            "Rétablir le réseau puis observer la reconnexion et l'état de la commande.",
        ],
        "acceptance": [
            "La session détecte la perte sans annoncer une livraison confirmée à tort.",
            "La reconnexion ne réapplique pas deux fois la commande.",
            "Les deux pairs convergent vers le même état ou signalent explicitement une récupération impossible.",
        ],
    },
    "P2P-TURN-OUTAGE": {
        "title": "Indisponibilité TURN et récupération",
        "steps": [
            "Confirmer d'abord une session dont la connexion utilise réellement un relais TURN.",
            "Bloquer ou arrêter le serveur TURN de test sans arrêter les pairs.",
            "Observer les états ICE, les erreurs et la stratégie de reprise.",
            "Rétablir TURN ou autoriser un chemin direct, puis vérifier la reprise.",
        ],
        "acceptance": [
            "Le test prouve que le chemin initial était relayé.",
            "La panne TURN est détectée et n'est pas présentée comme une connexion saine.",
            "La session récupère via un chemin autorisé ou échoue proprement sans corruption.",
        ],
    },
    "P2P-LEADER-FENCING": {
        "title": "Partition réseau, epoch et fencing de l'ancien hôte",
        "steps": [
            "Démarrer au moins trois pairs et relever le pair hôte ainsi que l'epoch initial.",
            "Isoler l'ancien hôte d'une partie du groupe tout en laissant les autres pairs communiquer.",
            "Déclencher l'élection ou la procédure de reprise prévue par le protocole.",
            "Depuis l'ancien hôte isolé, tenter une mutation avec l'epoch précédent.",
            "Rétablir la connectivité et comparer les états.",
        ],
        "acceptance": [
            "Un seul hôte/epoch est accepté par les pairs qui communiquent.",
            "L'ancien hôte est fenced et sa mutation obsolète est rejetée.",
            "La reconnexion ne crée ni double mutation ni divergence silencieuse.",
        ],
    },
    "P2P-HOST-CRASH": {
        "title": "Crash brutal de l'hôte et reprise",
        "steps": [
            "Démarrer une session avec au moins deux pairs et relever l'état durable initial.",
            "Déclencher une mutation/tick identifiable.",
            "Terminer brutalement le processus de l'hôte sans fermeture propre au milieu du scénario.",
            "Laisser les autres pairs appliquer la procédure de détection et de reprise.",
            "Redémarrer l'ancien hôte comme pair et comparer les états.",
        ],
        "acceptance": [
            "La reprise ne dépend pas d'un hook de fermeture propre.",
            "Les mutations confirmées sont conservées et les mutations incertaines sont traitées selon la politique documentée.",
            "Aucune commande n'est appliquée deux fois et les pairs convergent.",
        ],
    },
    "P2P-REPLICATION": {
        "title": "Réplication, ordre et déduplication après transfert",
        "steps": [
            "Démarrer plusieurs pairs et générer une suite de commandes avec identifiants uniques et séquences connues.",
            "Vérifier quelles commandes sont confirmées et répliquées sur chaque pair.",
            "Transférer ou faire reprendre le rôle d'hôte selon le protocole.",
            "Renvoyer volontairement un identifiant déjà traité.",
            "Comparer les journaux et l'état métier final.",
        ],
        "acceptance": [
            "Les commandes confirmées survivent au transfert.",
            "L'ordre garanti par le protocole est respecté.",
            "Une commande répétée avec le même identifiant n'est pas appliquée une seconde fois.",
        ],
    },
    "P2P-SNAPSHOT-RECOVERY": {
        "title": "Snapshots corrompus, obsolètes et désordonnés",
        "steps": [
            "Créer un snapshot de référence et noter version, epoch et séquence.",
            "Préparer séparément des copies corrompue, obsolète, incompatible et hors ordre.",
            "Présenter chaque fixture au mécanisme de restauration dans un environnement isolé.",
            "Contrôler le rejet, le fallback ou la restauration selon le contrat documenté.",
        ],
        "acceptance": [
            "Chaque snapshot invalide est rejeté ou traité par un fallback documenté.",
            "Un snapshot invalide ne modifie pas partiellement l'état actif.",
            "La version et la séquence restaurées sont cohérentes.",
        ],
    },
    "P2P-QUOTA": {
        "title": "Quota et stockage navigateur réel",
        "steps": [
            "Utiliser un profil navigateur de test et relever navigateur/version/OS et espace disponible.",
            "Remplir progressivement le stockage jusqu'à déclencher une vraie erreur quota, sans mock ni injection.",
            "Répéter dans un profil privé si le navigateur le permet.",
            "Tester fermeture/réouverture, éviction ou effacement selon le cas.",
        ],
        "acceptance": [
            "L'erreur réelle est détectée et remontée proprement.",
            "Aucune confirmation de persistance n'est émise pour des données non écrites.",
            "L'état précédent reste cohérent ou une récupération explicite est proposée.",
        ],
    },
    "P2P-BROWSER": {
        "title": "Parcours P2P dans de vrais navigateurs",
        "steps": [
            "Lancer deux navigateurs ou deux machines distinctes, sans jsdom.",
            "Établir la session et relever les identifiants des pairs.",
            "Exécuter des déplacements et mutations concurrentes, puis une reconnexion.",
            "Comparer les états et les journaux côté chaque navigateur.",
        ],
        "acceptance": [
            "Les deux clients utilisent de vrais moteurs navigateur et des contextes indépendants.",
            "Les actions concurrentes respectent l'isolation et l'ordre attendu.",
            "La reconnexion converge sans perte silencieuse ni double application.",
        ],
    },
    "P2P-SERVER-RECONCILIATION": {
        "title": "Réconciliation P2P vers runtime serveur",
        "steps": [
            "Créer un état initial connu côté runtime serveur.",
            "Exécuter un ensemble de mutations P2P et relever leurs identifiants/versions.",
            "Déclencher la synchronisation ou réconciliation vers le runtime serveur.",
            "Répéter l'envoi d'une mutation déjà reçue puis vérifier les effets métier.",
        ],
        "acceptance": [
            "Les mutations autorisées sont réconciliées selon une règle déterministe.",
            "Les conflits sont résolus ou exposés explicitement.",
            "Le retry ne double pas les effets métier et l'état serveur est cohérent.",
        ],
    },
}


def now() -> str:
    return datetime.now(UTC).isoformat()


def load(path: Path) -> dict:
    if not path.exists():
        raise SystemExit(
            f"Aucun registre trouvé : {path}. Lancez d'abord la commande init."
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise SystemExit(f"Registre illisible ou malformé : {error}") from error
    if (
        not isinstance(data, dict)
        or data.get("issue") != 125
        or not isinstance(data.get("cases"), dict)
    ):
        raise SystemExit("Registre invalide : structure racine incorrecte.")
    if set(data["cases"]) != set(CASES):
        raise SystemExit(
            "Registre invalide : liste de scénarios incomplète ou inattendue."
        )
    for case_id, expected in CASES.items():
        case = data["cases"][case_id]
        if not isinstance(case, dict):
            raise SystemExit(f"Registre invalide : scénario {case_id} malformé.")
        required = ("title", "steps", "acceptance", "status", "evidence")
        if any(key not in case for key in required):
            raise SystemExit(f"Registre invalide : scénario {case_id} incomplet.")
        if any(case[key] != expected[key] for key in ("title", "steps", "acceptance")):
            raise SystemExit(f"Registre invalide : définition de {case_id} modifiée.")
        if case["status"] not in STATUSES or not isinstance(case["evidence"], list):
            raise SystemExit(
                f"Registre invalide : statut ou preuves incorrects pour {case_id}."
            )
        confirmed = case.get("confirmed", [])
        if not isinstance(confirmed, list) or any(
            type(index) is not int or index < 1 or index > len(case["acceptance"])
            for index in confirmed
        ):
            raise SystemExit(
                f"Registre invalide : critères confirmés incorrects pour {case_id}."
            )
        if case["status"] == "PASS":
            required_confirmations = set(range(1, len(case["acceptance"]) + 1))
            if not case["evidence"] or set(confirmed) != required_confirmations:
                raise SystemExit(
                    f"Registre invalide : PASS sans preuves et critères confirmés pour {case_id}."
                )
            for evidence in case["evidence"]:
                if not isinstance(evidence, dict):
                    raise SystemExit(
                        f"Registre invalide : preuve malformée pour {case_id}."
                    )
                reference = evidence.get("reference")
                expected_hash = evidence.get("sha256")
                if not isinstance(reference, str) or not isinstance(expected_hash, str):
                    raise SystemExit(
                    f"Registre invalide : preuve malformée pour {case_id}."
                )
                evidence_path = Path(reference)
                if not evidence_path.is_file():
                    raise SystemExit(
                        f"Registre invalide : fichier de preuve absent pour {case_id}."
                    )
                actual_hash = hashlib.sha256(evidence_path.read_bytes()).hexdigest()
                if actual_hash != expected_hash:
                    raise SystemExit(
                        f"Registre invalide : empreinte de preuve incorrecte pour {case_id}."
                    )
            if any(
                not isinstance(item, dict)
                or not isinstance(item.get("reference"), str)
                or not isinstance(item.get("sha256"), str)
                for item in case["evidence"]
            ):
                raise SystemExit(f"Registre invalide : preuve malformée pour {case_id}.")
    return data


def save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def resolve_evidence(reference: str) -> dict:
    evidence_path = Path(reference).expanduser().resolve()
    if not evidence_path.is_file():
        raise SystemExit(f"Preuve absente ou non exploitable : {reference}")
    digest = hashlib.sha256(evidence_path.read_bytes()).hexdigest()
    return {"reference": str(evidence_path), "sha256": digest}


def render(path: Path, data: dict) -> Path:
    lines = [
        "# Preuves de validation manuelle P2P — issue #125",
        "",
        f"Dernière mise à jour : {data['updated_at']}",
        "",
        f"Environnement de campagne : {data.get('environment', 'non renseigné')}",
        "",
        "| ID | Scénario | Statut | Preuves |",
        "| --- | --- | --- | ---: |",
    ]
    for case_id, case in data["cases"].items():
        lines.append(
            f"| {case_id} | {case['title']} | {case['status']} | {len(case['evidence'])} |"
        )
    lines.extend(["", "## Détails", ""])
    for case_id, case in data["cases"].items():
        lines.extend(
            [
                f"### {case_id} — {case['title']}",
                "",
                f"**Statut :** {case['status']}",
                "",
                "**Procédure exécutée**",
            ]
        )
        lines.extend(f"- {step}" for step in case["steps"])
        lines.extend(["", "**Critères d'acceptation**"])
        lines.extend(
            f"- [{'x' if index in case.get('confirmed', []) else ' '}] {item}"
            for index, item in enumerate(case["acceptance"], start=1)
        )
        lines.extend(["", "**Preuves**"])
        if case["evidence"]:
            lines.extend(
                f"- {item['reference']} (SHA-256 : {item['sha256']})"
                for item in case["evidence"]
            )
        else:
            lines.append("- Aucune preuve enregistrée")
        lines.extend(
            [
                "",
                f"**Notes :** {case.get('notes') or 'Aucune'}",
                "",
                f"**Validé par :** {case.get('validated_by') or 'Non renseigné'}",
                "",
                f"**Date :** {case.get('validated_at') or 'Non renseignée'}",
                "",
            ]
        )
    target = path.with_suffix(".md")
    target.write_text("\n".join(lines), encoding="utf-8")
    return target


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Collecte les preuves des scénarios P2P à validation manuelle."
    )
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("init")
    sub.add_parser("list")
    record = sub.add_parser("record")
    record.add_argument("--case", required=True, choices=CASES)
    record.add_argument("--status", required=True, choices=STATUSES)
    record.add_argument("--evidence", action="append", default=[])
    record.add_argument("--confirm", action="append", type=int, default=[])
    record.add_argument("--notes", default="")
    record.add_argument("--environment", required=True)
    record.add_argument("--validated-by", required=True)
    sub.add_parser("report")
    args = parser.parse_args()

    if args.action == "init":
        if args.file.exists():
            raise SystemExit(f"Le registre existe déjà : {args.file}")
        cases = {
            case_id: {
                **item,
                "status": "NOT_RUN",
                "evidence": [],
                "confirmed": [],
                "notes": "",
                "validated_by": "",
                "validated_at": None,
            }
            for case_id, item in CASES.items()
        }
        data = {
            "issue": 125,
            "created_at": now(),
            "updated_at": now(),
            "environment": "",
            "cases": cases,
        }
        save(args.file, data)
        print(f"Registre créé : {args.file}")
        return 0

    data = load(args.file)
    if args.action == "list":
        for case_id, case in data["cases"].items():
            print(f"{case_id}\t{case['status']}\t{case['title']}")
        return 0

    if args.action == "record":
        if not args.environment.strip() or not args.validated_by.strip():
            raise SystemExit("--environment et --validated-by doivent être renseignés.")
        case = data["cases"][args.case]
        required = list(range(1, len(case["acceptance"]) + 1))
        if any(index not in required for index in args.confirm):
            raise SystemExit(f"Critère invalide. Indices autorisés : {required}")
        if args.status == "PASS" and sorted(set(args.confirm)) != required:
            raise SystemExit(
                f"PASS exige la confirmation de chaque critère : {required}"
            )
        if args.status == "PASS" and not args.evidence:
            raise SystemExit("PASS exige au moins un fichier de preuve existant.")
        evidence = [resolve_evidence(item) for item in args.evidence]
        case.update(
            {
                "status": args.status,
                "evidence": evidence,
                "confirmed": sorted(set(args.confirm)),
                "notes": args.notes,
                "validated_by": args.validated_by.strip(),
                "validated_at": now(),
            }
        )
        data["environment"] = args.environment.strip()
        data["updated_at"] = now()
        validate_registry(data)
        save(args.file, data)
        print(f"{args.case}: {args.status}")
        print(render(args.file, data))
        return 0

    if args.action == "report":
        print(render(args.file, data))
        return 0
    return 2


def validate_registry(data: dict) -> dict:
    return load_data_validation(data)


def load_data_validation(data: dict) -> dict:
    if not isinstance(data, dict) or data.get("issue") != 125:
        raise SystemExit("Registre invalide.")
    for case_id in CASES:
        case = data["cases"][case_id]
        if case["status"] == "PASS" and (
            not case["evidence"]
            or set(case.get("confirmed", []))
            != set(range(1, len(case["acceptance"]) + 1))
        ):
            raise SystemExit(f"PASS sans preuves et critères confirmés : {case_id}")
    return data


if __name__ == "__main__":
    raise SystemExit(main())
