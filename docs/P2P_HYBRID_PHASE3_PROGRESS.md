# P2P hybride — progression du protocole et du transport

Dernière mise à jour : 13 décembre 2026.

Issue suivie : [#121 — Protocole et transport WebRTC](https://github.com/dasbap/jeux_RPG/issues/121).

## Travaux présents sur la branche

- Le backend authentifie l'émetteur, vérifie son appartenance à la session et contrôle l'appartenance du destinataire avant d'accepter un signal.
- Le broker de signalisation borne la taille des messages, la file par destinataire et la durée de rétention.
- Le navigateur établit deux DataChannels distincts : fiable/ordonné pour les commandes et accusés de réception, non fiable pour les mises à jour transitoires.
- Les enveloppes transportées sont versionnées et contiennent session, séquence, epoch, tick, révision, identifiant et type de message.
- Les séquences d'émission et de réception sont indépendantes par canal.
- Les messages mal formés, surdimensionnés, dupliqués ou obsolètes sont rejetés avant remise à l'application.
- Les candidats ICE reçus avant la description distante sont mis en attente puis appliqués après négociation.
- Le transport n'exécute aucune commande métier et ne modifie aucun état de simulation.

## Tests ajoutés

- Tests Node du transport : validation des enveloppes, tailles, séquences, messages obsolètes, négociation offer/answer, tampon ICE, fermeture et erreurs d'initialisation.
- Test navigateur avec deux contextes Chromium indépendants : signalisation locale, connexion WebRTC directe et via TURN, DataChannel fiable, canal transitoire et accusé de réception.
- Les tests sont ajoutés aux workflows CI moteur et performance ; ils restent bloquants.

## Limites non validées

- Le workflow de performance démarre un serveur coturn local éphémère et vérifie un candidat relay sélectionné via `getStats()` ; les identifiants sont des valeurs de test locales au workflow.
- Aucun secret TURN de production n'est ajouté au dépôt.
- Le transport n'est pas encore le chemin d'exécution des commandes du client de jeu.
- La séquence des événements confirmés, la réplication des snapshots, l'epoch d'hôte et le bail backend relèvent des phases 4 et 5.
- Le fallback HTTP/WebSocket doit rester disponible jusqu'à la validation des phases suivantes.

## État de validation

Les tests ont été ajoutés sur la branche `rpg/p2p-hybrid-audit`. Leur résultat doit être confirmé sur un SHA unique par les workflows CI.

La phase 2 (#120) reste ouverte tant que ses critères d'audit et la CI complète ne sont pas validés. La phase 3 (#121) reste ouverte : le test TURN local est présent, mais l'intégration au chemin d'exécution du client et les mesures réseau restent à démontrer.

Aucune activation en production, aucun déploiement Vercel et aucune fusion de la PR #112 ne sont effectués.
