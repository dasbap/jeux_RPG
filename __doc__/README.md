# Générateur de documentation technique

Ce répertoire contient le générateur de documentation du dépôt.

- `generate_docs.py` sélectionne les sources selon une liste blanche, analyse les symboles Python avec l'AST sans importer ni exécuter les modules, puis produit des pages Markdown et un index.
- `docs.toml` définit les motifs autorisés, le répertoire de sortie et les descriptions.
- `USAGE.md` décrit les options et les règles de génération.

Depuis la racine du dépôt, `python __doc__/generate_docs.py --dry-run` affiche le périmètre sans écrire de fichiers. Sans `--dry-run`, le script peut remplacer des pages générées et nettoyer certaines anciennes pages inchangées ; vérifier la configuration et le diff avant de valider la sortie.
