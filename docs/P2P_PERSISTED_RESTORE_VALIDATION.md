# Restauration et validation des sauvegardes P2P

État : validation stricte implémentée dans le chemin P2P ; tests automatisés ajoutés. La PR doit encore passer l'intégralité de la CI sur son HEAD final.

## Périmètre

La validation stricte est activée explicitement par `P2PHostRuntime` via `SQLiteSimulationStore(strict_validation=True)`. Le `SQLiteSimulationStore` utilisé par le `GameService` ordinaire conserve son comportement historique par défaut : cette mission ne change donc pas le chemin de restauration du mode solo.

Le schéma SQLite commun reste en version 4. Le versionnement P2P est isolé dans la table latérale `p2p_tutorial_versions`, créée par `SQLiteSimulationStore.ensure_schema()` uniquement dans le runtime P2P. La table `tutorials` et ses colonnes restent inchangées ; le mode solo ne dépend pas de cette table latérale.

## Formats de snapshots de tutoriel

| Version | Format | Traitement |
| --- | --- | --- |
| 0 | JSON historique non versionné, sans ligne dans `p2p_tutorial_versions` | Pris en charge comme format hérité. Validation complète avant ajout atomique de la version 1. Le JSON d'origine n'est pas réécrit. |
| 1 | Même objet JSON de groupe, avec `p2p_tutorial_versions.format_version = 1` | Format courant. Validation stricte avant restauration et avant chaque écriture P2P. |
| Toute autre valeur | Version inconnue, négative, non entière ou incompatible | Refus explicite. Aucun remplacement par un groupe vide et aucune modification de la ligne. |

La migration 0 → 1 est volontairement non destructive : elle valide d'abord le JSON et les champs structurels, puis ajoute ou met à jour uniquement la version dans `p2p_tutorial_versions` dans une transaction SQLite. Les données JSON restent octet pour octet identiques. Une erreur de validation ou d'écriture annule la transaction et laisse la ligne originale inchangée.

## Contrôles effectués

- Snapshot absent pour une session active, JSON absent, mal formé, non objet ou comportant des clés dupliquées : refus.
- Constantes non standard `NaN`, `Infinity`, `-Infinity` et valeurs flottantes non finies : refus, y compris dans les structures imbriquées.
- Champs fondamentaux du groupe absents ou de mauvais type : refus.
- Identités de personnages, niveaux, statistiques, énergies, effets, invocations et structures de membres incomplets : refus.
- Version de snapshot inconnue ou incompatible : refus.
- Les champs supplémentaires ne sont pas supprimés lors du chargement ou de la migration ; le snapshot validé complet est conservé. Aucun nettoyage silencieux des données n'est effectué.

Les lignes de clients P2P sont également contrôlées à la lecture : identifiants, empreintes de jetons hexadécimales SHA-256, dates finies et indicateur de révocation. Le schéma de la table doit correspondre exactement au schéma attendu. Une structure inconnue ou un enregistrement corrompu est refusé.

## Atomicité et erreurs remontées

- La validation complète est exécutée avant toute mise à niveau de version et avant tout écrasement par une écriture ultérieure.
- Les opérations de sauvegarde P2P relisent et valident le snapshot existant ; elles refusent de remplacer une donnée corrompue ou de version inconnue.
- La mise à niveau d'un snapshot hérité utilise une transaction ou un savepoint et vérifie que la ligne n'a pas changé entre lecture et écriture.
- La reprise P2P fait tourner le jeton et charge l'état dans la même transaction ; si le snapshot est refusé, la rotation du jeton et le changement de hash du joueur sont annulés.
- Les erreurs de persistance/corruption remontent au transport P2P comme HTTP 503 `host_storage_unavailable`. Les données fautives restent présentes pour diagnostic ou restauration manuelle.

## Tests de non-régression et limites

Les tests couvrent JSON mal formé, racine inattendue, clés dupliquées, constantes non finies, champs obligatoires absents, version inconnue, migration d'un snapshot historique valide, migration corrompue et échec forcé de migration. Ils vérifient explicitement que les octets JSON et la version restent inchangés après un refus ou un rollback.

Les tests P2P couvrent aussi un enregistrement client corrompu et une reprise refusée : les empreintes des jetons, l'état de révocation et les données de tutoriel restent inchangés.

Aucune réparation automatique n'est tentée. Il n'existe pas de récupération sûre d'un snapshot dont les données sont déjà corrompues : conserver une copie SQLite avant toute opération de maintenance reste nécessaire. Les migrations prises en charge sont celles explicitement déclarées dans `jeuxRPG/multiplayer/migrations`; une base de schéma plus récente que le serveur est refusée par le mécanisme de versionnement existant.

La CI sur le HEAD final de la PR reste la preuve requise avant de déclarer cette mission terminée. Aucun merge ni déploiement n'est autorisé par cette livraison.
