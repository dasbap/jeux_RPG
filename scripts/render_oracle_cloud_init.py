"""Ancien générateur cloud-init Oracle, retiré après migration du déploiement."""

import argparse
import re


def render(revision, domain=None):
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Un commit Git complet de 40 caractères est requis")
    if domain and (
        len(domain) > 253
        or "." not in domain
        or any(
            not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
            for label in domain.split(".")
        )
    ):
        raise ValueError("Un nom DNS sans protocole ni chemin est requis")
    raise RuntimeError(
        "Le déploiement Oracle a été retiré ; utilisez le déploiement Northflank."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--domain", default="jeux-rpg.duckdns.org")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        render(args.revision, args.domain)
    except (ValueError, RuntimeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
