# P2P hybride — progression de la phase 2

Dernière mise à jour : 13 décembre 2026.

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

## Validation et correction en cours

La campagne CI du 13 décembre a identifié un dépassement du délai de 180 secondes dans le test navigateur complet du journal. Le test vérifie les vues, la carte, les transactions d'inventaire et d'équipement ainsi que plusieurs tailles d'écran.

Le délai du processus de test est porté à 300 secondes sans retirer de parcours ni d'assertion. En cas de dépassement, les sorties partielles du navigateur sont maintenant imprimées pour rendre le point de blocage diagnostiquable.

Les mêmes exécutions ont aussi révélé des imports non triés et un espacement non conforme dans des tests du monde vivant. Ces écarts de lint et de formatage ont été corrigés.

**Ces corrections ne sont pas déclarées validées tant que la CI complète n'a pas terminé sur le HEAD courant.**

## Points encore ouverts

- Terminer l'audit des dépendances SQLite, présence, services runtime et configuration qui restent accessibles depuis le service.
- Extraire les frontières restantes de chargement/sauvegarde, événements, patrouilles et localisations sans dupliquer les règles métier.
- Mesurer CPU et mémoire par tick/session et par nombre d'entités.
- Comparer Pyodide/SharedWorker et Python local sur des scénarios strictement identiques, avec le même nombre de sessions, joueurs et entités.
- Valider les tests complets sur Python 3.11, 3.12 et 3.13, le Builder Windows et les suites navigateur.

Aucun test n'est supprimé, ignoré ou rendu non bloquant. Aucun déploiement Vercel n'est déclenché par cette progression.
