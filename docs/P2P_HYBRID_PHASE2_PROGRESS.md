# P2P hybride — progression de la phase 2

Dernière mise à jour : 14 décembre 2026.

Issue suivie : [#120 — Prototype du runtime hôte](https://github.com/dasbap/jeux_RPG/issues/120).

## Travaux présents sur la branche

- Le tick autoritaire est séparé de la préparation des projections UI.
- La sélection des sessions actives est portée par le store de persistance.
- La maintenance d'horloge, l'avancement du monde et l'expiration sont isolés dans la préparation du tick.
- Le ticker serveur orchestre explicitement maintenance, transition autoritaire et projections.
- `PersistencePort` expose la sélection des sessions et l'enregistrement atomique d'une transition.
- `SQLiteSimulationStore.save_transition()` enregistre l'état et les événements dans une même transaction.
- L'horloge est échantillonnée une seule fois pour l'ensemble des sessions d'un tick.
- Les tests vérifient notamment l'absence de projection dans la transaction autoritaire et le rollback intégral lorsqu'un événement est invalide.
- La persistance des clients P2P est isolée derrière `P2PHostPersistencePort`; le runtime ne réalise plus de requêtes SQL sur les identités clientes.
- L'adaptateur SQLite conserve la création de schéma, la rotation des jetons, la révocation et les mises à jour du jeton interne. Ces opérations restent dans la transaction orchestrée par l'hôte.

## Validation et correction en cours

La campagne CI doit être exécutée sur le HEAD courant après l'extraction de la persistance des clients P2P. Les tests ajoutés contrôlent l'injection du port, la révocation, l'absence de SQL client dans l'orchestration et le rollback d'une reprise interrompue.

Aucune validation n'est présumée avant la fin des workflows.

## Points encore ouverts

- Terminer l'audit des dépendances SQLite, présence, services runtime et configuration qui restent accessibles depuis le service.
- Extraire les frontières restantes de chargement/sauvegarde, événements, patrouilles et localisations sans dupliquer les règles métier.
- Mesurer CPU et mémoire par tick/session et par nombre d'entités.
- Comparer Pyodide/SharedWorker et Python local sur des scénarios strictement identiques, avec le même nombre de sessions, joueurs et entités.
- Valider les tests complets sur Python 3.11, 3.12 et 3.13, le Builder Windows et les suites navigateur.

Aucun test n'est supprimé, ignoré ou rendu non bloquant. Aucun déploiement Vercel n'est déclenché par cette progression.
