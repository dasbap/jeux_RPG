# Audit de la Phase 3 — Transport WebRTC

Date : 17 décembre 2026  
Branche : `rpg/p2p-phase3-webrtc`  
HEAD audité : `d3fc8307e8c629e206a632f7f39884fab8984942`  
Périmètre : audit statique du transport, de la signalisation, des contrats de simulation et des tests CI. Aucun déploiement n'a été exécuté.

## Conclusion

Le transport expérimental sait établir un canal direct ou relayé TURN et transporter des messages de test versionnés. Il reste isolé des mutations métier : aucun handler de commande n'est appelé depuis un DataChannel. Le transport n'est donc pas un runtime P2P de jeu et ne doit pas être présenté comme tel.

Les critères réseau de base et les cinq workflows CI sont documentés comme verts sur le HEAD audité. La Phase 3 reste bloquée par les garanties de séquence métier/rejeu, la validation des messages de signalisation côté client, la cartographie complète des prédictions, la preuve de confidentialité de futurs payloads métier et la validation d'un Worker D1 sur un environnement de test réellement déployé.

## 1. Signalisation, DataChannels et fallback

### Vérifié dans le code

- `P2PSignalingStore` persiste les messages dans `p2p_signals`, avec TTL, plafond de 128 messages par destinataire/session, validation de taille et consommation à la lecture.
- `Handler._dispatch_p2p_signal` authentifie l'expéditeur, vérifie son appartenance à la session, vérifie l'appartenance du destinataire à la même session et applique des limites de débit distinctes à l'envoi et au polling.
- Les messages de signalisation acceptés sont `offer`, `answer` et `ice`. SDP et candidats sont bornés et normalisés côté serveur.
- `p2p_transport.js` crée deux canaux : `rpg-reliable` ordonné et `rpg-transient` non ordonné avec `maxRetransmits: 0`.
- Les enveloppes DataChannel v1 imposent exactement les clés attendues, la session, des entiers sûrs non négatifs pour epoch/tick/révision, une séquence positive, un ID et un kind bornés, un payload présent et une taille maximale de 16 Kio.
- Le navigateur utilise `rpgRealtime.request` si disponible, sinon `fetch`, pour la signalisation HTTP.
- Le transport ne branche aucun message DataChannel sur `GameService.command()`, `SimulationEngine` ou un handler métier.

### Limites observées

- Le fallback WebSocket/HTTP est le transport de jeu préexistant, indépendant de WebRTC. Le code de cette PR ne réalise pas de bascule transparente DataChannel → WebSocket/HTTP, ni de rejeu automatique des intentions en attente. La disponibilité du fallback ne prouve donc pas une reprise sans perte.
- Le client valide les enveloppes DataChannel, mais ne valide pas intégralement le schéma des messages de signalisation reçus avant `setRemoteDescription` / `addIceCandidate`. Les erreurs sont remontées, sans stratégie explicite de reprise d'une négociation corrompue.
- Le broker normalise les champs SDP/ICE mais ne lie pas une négociation à un identifiant de tentative/epoch de transport. Les anciennes offres/candidats peuvent donc être ambigus lors d'une renégociation ou d'un changement de pair.
- Le polling consomme les messages avant que le client ait confirmé le traitement de la négociation. Une panne du client après lecture peut perdre une offre ou des candidats ; le TTL ne constitue pas un accusé de traitement.
- La file D1 ordonne par `created_at,id`; l'identifiant UUID sert de départage, pas de séquence causale.

## 2. Séquences, rejeu, idempotence et ordre

### Garanties réellement présentes

- Les compteurs d'envoi et de réception sont séparés par canal (`reliable` / `transient`).
- L'appelant peut exporter puis réinjecter `getSequenceState()` via `sequenceState` lors d'une nouvelle instance.
- Le récepteur rejette les séquences inférieures ou égales au dernier numéro observé, les epochs différents et les tick/révisions inférieurs à son watermark courant.
- Le canal fiable garantit aussi l'ordre au niveau WebRTC lorsque la connexion est active.

### Garanties absentes ou insuffisamment définies

- Ces compteurs ne sont pas des séquences métier par client ou par session. Ils ne sont ni attribués par une autorité, ni persistés par le serveur, ni associés à une identité de client authentifiée.
- Une séquence supérieure au dernier numéro est acceptée même si elle saute des numéros. C'est acceptable pour le canal transitoire non ordonné, mais le canal fiable ne détecte pas explicitement un trou.
- L'ID d'enveloppe n'est pas conservé dans un cache de déduplication ; l'idempotence repose seulement sur le compteur du canal courant. Il n'existe pas de règle de déduplication indépendante de la restauration de ce compteur.
- `epoch`, `tick` et `revision` démarrent à zéro dans chaque instance cliente. Leur mise à jour dépend d'un appelant externe à `setClock()`; aucun échange de synchronisation ou restauration atomique de ces watermarks n'est défini dans le transport.
- Le changement d'epoch ne réinitialise pas les séquences et aucun contrat n'explique si les compteurs doivent continuer ou repartir à zéro.
- Le rejeu des commandes après reconnexion/changement d'hôte doit rester interdit tant que l'issue #123 n'a pas défini la validation autoritaire, la clé d'idempotence durable et le sort des commandes dont l'accusé est inconnu.

### Contrat recommandé avant tout transport de commandes

1. Chaque client possède un `client_id` authentifié et un compteur strictement croissant `command_seq`, durable au-delà d'une reconnexion.
2. Chaque session/epoch possède un compteur `event_seq` strictement croissant attribué par l'unique autorité de simulation.
3. Chaque intention porte `session_id`, `epoch`, `client_id`, `command_seq`, `command_id`, `base_revision` et un hash canonique du contenu.
4. L'autorité mémorise durablement le résultat de chaque `command_id`. Même ID + même hash retourne le résultat précédent ; même ID + hash différent est rejeté.
5. Pour les commandes, un numéro inférieur ou égal au watermark est rejeté/dédupliqué ; un numéro supérieur avec un trou est mis en attente ou rejeté avec le watermark attendu. Aucune exécution opportuniste hors ordre.
6. Les événements sont acceptés uniquement dans l'epoch courant et dans l'ordre `event_seq`. Un trou déclenche resynchronisation ; un doublon est ignoré ; un ancien epoch est rejeté.
7. Le changement d'hôte incrémente l'epoch après restauration d'un checkpoint autoritaire. Les commandes non confirmées ne sont pas rejouées automatiquement : elles sont réconciliées avec le journal durable et les résultats idempotents.

Ce contrat est une proposition d'architecture, pas une fonctionnalité implémentée par cette PR.

## 3. RNG transitif depuis le tick

- `GameService.tick_authoritative()` appelle `SimulationEngine.advance()` avec un `TickContext` contenant le temps et le RNG de session.
- `GameService._session_random()` restaure `SimulationRNG` (SplitMix64 versionné) depuis `party._simulation_rng`; l'état est sauvegardé si un tirage a avancé le générateur.
- L'inventaire `docs/P2P_HYBRID_RNG_INVENTORY.md` liste les modules du graphe de simulation et distingue les sources d'entropie d'infrastructure.
- Les modules recensés sont testés contre les imports directs de sources globales d'entropie et d'horloges.

**Limite :** l'inventaire existant n'est pas une preuve transitive exhaustive. La checklist d'audit reconnaît les limites du graphe statique (alias dynamiques, factories, `getattr`, appels externes non résolus, expansions `*args/**kwargs`). Les usages de hasard dans les modules métier hors graphe doivent être classés explicitement avant clôture. L'inventaire ne doit pas être coché « exhaustif » sans analyse AST/imports sur le HEAD final et tests de garde.

## 4. Prédictions clientes et autorité

| Domaine | État observé | Conséquence protocolaire |
| --- | --- | --- |
| Déplacement continu en combat | `motion_client.js` / `RPGMotion` calcule un mouvement visuel local ; les intentions `move_axis` / `stop_move` transportent position et `position_seq`. Le serveur valide vitesse et position. | L'affichage interpolé/prédit reste provisoire ; seule la position acceptée par `GameService` est confirmée. |
| Déplacement hors combat | Contrôle libre et mouvement local existent, mais le périmètre exact des prédictions doit être vérifié par parcours e2e dédié. | Ne pas répliquer une position calculée côté client comme état métier. |
| Animations | Animation et interpolation de scène sont des états de présentation locaux. | Non déterminantes ; elles ne doivent pas déclencher une mutation. |
| Casts / compétences | La disponibilité, le coût, le cast et les échéances sont calculés dans le moteur et exposés dans les vues. Aucun chemin d'exécution métier via DataChannel. | Un cast affiché ou une animation de cast ne confirme pas l'acceptation de la compétence. |
| Cooldowns | Les vues dérivent les secondes restantes depuis les échéances de jeu et `now`. L'UI désactive/étiquette les contrôles à partir de ces valeurs. | Le compte à rebours local est une présentation ; le backend reste seul juge de la disponibilité. |
| Interactions | Les actions passent par les commandes HTTP/WebSocket existantes et leurs validations serveur. Aucune prédiction métier WebRTC n'est implémentée. | Afficher un état « en attente » au plus ; n'afficher une réussite qu'après accusé autoritaire. |

Le transport WebRTC ne doit transporter que des intentions ou des événements explicitement définis. Les mutations de personnage, ressources, combat, inventaire, réputation et journaux restent dans l'unique moteur autoritaire.

## 5. Timers UI et horloge

- Le runtime utilise `GameClock` fondée sur une origine monotone, un ratio configurable et une restauration sur temps de jeu.
- `GameService._now()` applique un plancher persistant pour interdire le recul de l'horloge.
- Les échéances métier (`ready`, `skill_ready`, `casting.ends_at`, effets, saignement, IA, régénération, fatigue, transit, auberge, monde vivant et patrouilles) sont stockées dans l'échelle de temps de jeu.
- Les vues calculent les secondes restantes à partir de `now`; les cooldowns UI ne sont donc pas des échéances autoritaires autonomes.
- `setTimeout`, `requestAnimationFrame` et les horloges monotones du navigateur servent à l'ordonnancement, au rendu ou au transport, pas à confirmer une échéance métier.

**À compléter :** tests navigateur avec latence, pause d'onglet, reprise, changement d'epoch et correction d'horloge pour démontrer que l'UI recale les compteurs sur la vue autoritaire sans déclencher de mutation locale.

## 6. Confidentialité

- Les endpoints de signalisation vérifient l'appartenance de l'expéditeur et du destinataire à la session.
- Le contenu de signalisation est limité aux descriptions SDP et candidats ICE.
- Aucun payload de jeu ni donnée privée de personnage n'est envoyé sur les DataChannels par le code de cette PR ; aucun handler métier n'est raccordé.

Cela prouve l'isolation du transport expérimental actuel, pas la confidentialité de futurs messages de jeu. Tout futur payload doit avoir une allowlist de champs par destinataire et des tests à deux comptes vérifiant qu'un joueur ne peut jamais lire les notes PNJ, journaux privés, données de compte, secrets, inventaires non partagés ou états réservés à un autre joueur.

## 7. D1 Worker et CI

- La migration `0005_p2p_signals.sql`, le schéma D1 et le test local du Worker couvrent la table de signalisation.
- Les tests actuels ne prouvent pas qu'un Worker D1 a été déployé et migré dans un environnement Cloudflare de test réel.
- Aucun déploiement ni migration distante n'a été exécuté pendant cet audit. La validation non-production nécessite un environnement de test identifié, isolé de la production, avec droits de lecture/écriture limités et sans afficher les secrets.
- Les cinq workflows associés au HEAD `d3fc8307e8c629e206a632f7f39884fab8984942` sont terminés avec succès : Lint et syntaxe, Installation et lancement, Performance du moteur, Client Windows, Tests du moteur et du POC.

## 8. Critères restant bloquants

- [x] Connexion directe et TURN démontrées dans le parcours navigateur CI.
- [x] Signalisation authentifiée, membres de session uniquement, TTL et consommation à lecture.
- [x] Enveloppes DataChannel versionnées, bornées et validées.
- [x] Fallback WebSocket/HTTP existant conservé, sans bascule/rejeu transparent revendiqué.
- [x] Aucun handler métier raccordé aux DataChannels.
- [x] Cinq workflows CI verts sur le HEAD audité.
- [ ] Séquences métier monotones client/session, idempotence durable et traitement des trous/hors-ordre.
- [ ] Règles de rejeu et resynchronisation après reconnexion/changement d'hôte, coordonnées avec #123.
- [ ] Inventaire RNG transitif exhaustif et contrôlé automatiquement sur le HEAD final.
- [ ] Cartographie complète des prédictions et tests séparant rendu provisoire et mutation confirmée.
- [ ] Tests de timers UI après latence, pause et reprise.
- [ ] Tests de confidentialité à deux comptes pour tout futur payload métier.
- [ ] Validation du Worker sur un environnement D1 de test réellement déployé.

La Phase 3 n'est pas déclarée terminée. La PR doit rester ouverte et aucun merge ou déploiement de production n'est autorisé par cet audit.
