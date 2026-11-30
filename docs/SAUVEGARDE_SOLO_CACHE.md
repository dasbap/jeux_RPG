# Taille des sauvegardes solo

Pour copier un personnage du serveur vers le solo, voir
[Télécharger une aventure en ligne](TRANSFERT_ONLINE_SOLO.md). Le transfert inverse
d'une sauvegarde locale vers le serveur n'est pas disponible.

Les anciennes sauvegardes pouvaient atteindre la limite de 32 Mio parce que
chaque commande conservait sa réponse complète, contenant une vue du monde,
dans le journal anti-duplication. Sur la copie examinée, ces réponses occupaient
30 375 159 octets dans un fichier de 32 366 592 octets.

Le mode solo conserve maintenant un accusé de réception compact avec les mêmes
identifiants, empreintes et échéances. Une commande répétée ne s'exécute pas une
seconde fois : sa vue publique est reconstruite depuis l'état courant. Le mode
multijoueur conserve son comportement de stockage précédent.

Au chargement et à la sauvegarde, les réponses anciennes sont converties, les
entrées expirées sont supprimées selon leur durée de rétention existante et
l'espace SQLite libéré est récupéré. La limite de 32 Mio reste appliquée ; les
données de progression ne sont pas supprimées pour respecter cette limite.

## Réparer une copie

Depuis la racine du projet :

```powershell
.venv-reprise/Scripts/python.exe -m scripts.repair_solo_save source.sqlite3 copie-reparee.sqlite3
```

Le script refuse une sortie déjà existante. Il compare exactement les lignes
des joueurs, personnages, paramètres et aventures avant d'écrire la copie.
Il n'écrit pas dans le profil de l'application.

La copie examinée passe à 1 208 320 octets, avec trois personnages et leurs
données de progression identiques. Elle représente le dernier état sauvegardé
lu dans le profil, sans récupérer des actions qui n'auraient pas été enregistrées.

## Vérifications

`test/persistence/test_solo_save_cache.py` vérifie le compactage, le chargement d'un journal
dépassant 32 Mio, la conservation des données et des identifiants anti-duplication,
le rejeu d'une commande et le refus d'écraser un fichier pendant la réparation.

`test/e2e/node/verify_solo_cache_pyodide.cjs` vérifie la copie dans le runtime Pyodide
existant, en chargeant les sources corrigées en mémoire. Il teste les commandes,
leur rejeu et un nouveau chargement, sans build et sans modifier le profil réel.

Ces changements portent sur les sources. L'exécutable distribué ne reçoit le
correctif qu'après un prochain build explicitement demandé.
