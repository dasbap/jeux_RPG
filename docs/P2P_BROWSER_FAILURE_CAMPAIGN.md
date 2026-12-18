# Campagne de résilience du stockage navigateur P2P — Phase 2

Date de consolidation : 18 décembre 2026  
Branche : `rpg/p2p-phase2-hardening`  
Référence initiale : `69433eb828f0e20d1c3bfed81dbbebdf9f30e0f7`

## Portée et règles

Cette campagne vérifie uniquement la persistance locale du runtime hôte P2P et l'isolation des sessions. Elle ne met en place aucun transport WebRTC, aucune mutation métier via DataChannel et aucune autorité de joueur sur un autre joueur. Le mode solo n'est pas modifié.

Les scénarios automatisés injectent des erreurs déterministes. Ils ne doivent jamais être présentés comme une saturation physique, une éviction ou un effacement réellement exécuté par le navigateur.

## Matrice de résultats reproductibles

| Scénario | Preuve automatisée disponible | Résultat / limite |
| --- | --- | --- |
| Quota IndexedDB signalé | `test/e2e/node/verify_p2p_host_worker.cjs` : injection de `QuotaExceededError` à `FS.syncfs(false)` | Refus HTTP 503 avec `storage_quota_exceeded`; les requêtes suivantes restent refusées dans le runtime dégradé. Simulation, pas saturation physique. |
| Données volumineuses | `test/persistence/test_browser_solo.py` couvre des bases SQLite solo de 34 Mio et la compaction | Ce test est solo et ne prouve pas la limite du stockage IDBFS P2P. Mesure P2P volumineuse dédiée non acquise. |
| Éviction navigateur | Aucune éviction effective provoquée | Non testé sur navigateur réel. IDBFS reste soumis à la politique d'éviction. |
| Mode privé | Aucun lancement en contexte privé documenté | Non testé. Le comportement dépend du navigateur et de sa politique de stockage. |
| Effacement des données pendant une session | Aucune suppression effective du stockage du site pendant une session documentée | Non testé sur navigateur réel. |
| Effacement après fermeture | Le harness ferme les ports/pages et redémarre le SharedWorker, puis restaure les sessions | La fermeture des pages/ports n'est pas un effacement des données du site. L'effacement volontaire après fermeture reste non testé. |
| Perte/corruption/indisponibilité | `verify_p2p_host_worker.cjs` injecte échec de restauration, échec/avortement de synchronisation, accusé interrompu et quota | Mutations non durables refusées ; restauration et reprise idempotente vérifiées après nouvelle instance. La corruption persistée physique du support n'est pas simulée par ce groupe. |
| Participant défaillant | Tests existants de sessions indépendantes et de commandes inter-sessions dans `test/server/test_p2p_host_runtime.py` | L'isolation des sessions est couverte côté runtime ; une panne matérielle d'un navigateur participant réel n'est pas un test de réplication P2P. |
| Navigateurs ciblés | Le job CI `ui-suites (p2p)` exécute `verify_p2p_host_worker_browser.cjs` avec Chromium et Firefox réels via Playwright headless. Il mesure `navigator.storage.estimate()` après écriture/restauration IDBFS. | Résultats et mesures détaillés ci-dessous. Cela valide ces moteurs dans le runner CI, pas les installations desktop de l'utilisateur, le mode privé, l'éviction, l'effacement ou une saturation physique. Aucun essai Safari/macOS/iOS n'est demandé. |

## Mesures navigateur obtenues en CI — 18 décembre 2026

Exécution : workflow `Tests du moteur et du POC`, run [50265166454](https://github.com/dasbap/jeux_RPG/actions/runs/50265166454), job `ui-suites (p2p)` (ID `155033738526`). Runner GitHub Actions `ubuntu-24.04`, image `20261129.29.1`, Node 22, Playwright `1.56.1`. Les navigateurs sont lancés en mode headless dans un contexte neuf temporaire. Le test crée deux clients, crée/rejoint une session, lance le tutoriel, exécute 12 ticks, ferme les pages et ports, redémarre le SharedWorker, puis reprend la session depuis IDBFS avant de lire l'estimation de stockage.

| Moteur Playwright | `navigator.storage.usage` | `navigator.storage.quota` | `navigator.storage.persisted()` |
| --- | ---: | ---: | --- |
| Chromium | 174 564 octets | 1 075 312 642 octets | `false` |
| Firefox | 468 656 octets | 10 737 418 240 octets | `false` |

Ces chiffres sont les estimations retournées par les profils CI après le scénario décrit ; ils incluent l'usage de l'origine et ne constituent pas une mesure isolée de la seule base SQLite. `persisted()` a été interrogé, mais `persist()` n'a pas été demandé. Les valeurs sont propres à ces runners/profils et ne doivent pas être extrapolées aux postes utilisateurs.

Le test confirme la restauration après fermeture des pages/ports et redémarrage du SharedWorker, avec révisions cohérentes. Il ne supprime pas les données du site. Il ne crée pas de snapshots de taille croissante et ne provoque ni quota réellement atteint, ni éviction, ni navigation privée. Les mesures de WebKit étaient `null` pour les trois champs de stockage ; WebKit n'est pas utilisé comme preuve Chromium/Firefox et aucune validation Safari/macOS/iOS n'est revendiquée.

## Procédures terrain restant à exécuter

Ces essais nécessitent une installation réelle des navigateurs officiellement ciblés et un profil de test jetable. Ils ne sont pas déclarés réalisés par la CI.

1. **Quota volumineux** : dans un profil de test, relever `navigator.storage.estimate()`, enregistrer progressivement des snapshots P2P croissants, conserver le rapport taille/usage/quota et vérifier que toute erreur de quota produit un refus explicite sans accusé de mutation durable.
2. **Éviction** : utiliser un profil et un environnement de test contrôlés où le navigateur peut évincer le stockage du site ; fermer puis rouvrir l'application, relever l'état IndexedDB et vérifier que l'application ne recrée pas silencieusement une session active vide.
3. **Mode privé** : démarrer une session, fermer complètement le contexte privé, en ouvrir un nouveau et vérifier que l'application traite l'absence de stockage comme une perte de persistance, sans annoncer une reprise garantie.
4. **Effacement pendant session** : démarrer deux sessions indépendantes dans le même profil, effacer les données du site depuis les paramètres du navigateur pendant que les pages sont ouvertes, puis vérifier que les mutations ne sont pas présentées comme persistées et qu'aucune session vide n'est restaurée.
5. **Effacement après fermeture** : fermer toutes les pages et workers, effacer les données du site, relancer et vérifier que la reprise échoue explicitement et qu'une nouvelle inscription n'hérite pas d'identifiants précédents.
6. **Participant isolé** : maintenir une seconde session active pendant la fermeture forcée du contexte du premier participant ; vérifier que la seconde session n'est ni supprimée ni modifiée. Ce scénario vérifie l'isolation locale existante, pas une tolérance à la perte d'un hôte répliqué.

Pour chaque essai, conserver navigateur/version, système, mode normal/privé, taille des données, valeurs d'estimation, étapes exactes, résultat observé et capture/logs. Ne jamais utiliser un compte ou une sauvegarde de production.

## Garanties actuellement démontrées

- Une erreur de quota ou de synchronisation connue ne produit pas de succès de mutation ; le runtime passe en état dégradé et refuse les requêtes suivantes.
- Un accusé de synchronisation interrompu est traité comme ambigu : le client peut reprendre et rejouer la même commande de façon idempotente.
- Une restauration indisponible est refusée ; les tests vérifient qu'aucune inscription partielle n'est conservée.
- Les tests de sessions indépendantes vérifient l'absence de mutation croisée.
- La fermeture des ports/pages et le redémarrage du SharedWorker permettent de tester la reprise à partir des données qui sont effectivement restées présentes dans IndexedDB.

## Limites non garanties

- IndexedDB/IDBFS ne constitue pas une sauvegarde durable universelle. Le navigateur peut refuser la persistance, appliquer des quotas, évincer les données ou les effacer sur demande de l'utilisateur.
- `navigator.storage.persist()` est une demande explicite ; même accordée, elle ne protège pas contre l'effacement volontaire, la panne matérielle ou la corruption.
- Les erreurs injectées ne prouvent pas le comportement de chaque navigateur lors d'une saturation physique.
- Aucun mécanisme de récupération ne peut recréer les données effacées ou réparer un snapshot corrompu sans sauvegarde valide.
- Une session active dont le snapshot est absent ou invalide doit être refusée, jamais remplacée par un état vide présenté comme restauré.
- Le mode solo reste hors de cette campagne et ne doit pas changer.

## État de validation

La CI existante du HEAD de référence a terminé avec succès sur les cinq workflows : Lint, Installation, Client Windows, Tests moteur/POC et Performance. Cette réussite porte uniquement sur les scénarios automatisés présents dans ce HEAD. Les essais terrain ci-dessus restent ouverts et bloquants pour toute affirmation de validation réelle du stockage navigateur.

Aucune Phase 3 WebRTC, fusion ou mise en production n'est incluse dans cette campagne.
