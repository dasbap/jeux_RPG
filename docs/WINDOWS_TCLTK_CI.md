# Restauration Tcl/Tk dans la CI Windows

Le job `builder` du workflow `Tests du moteur et du POC` restaure les
bibliothèques Tcl/Tk avant les tests Tkinter. Cette opération concerne
uniquement l'environnement éphémère du runner Windows ; elle ne modifie pas
l'installation Python du poste de développement.

## Procédure

1. Python est installé par `actions/setup-python`. Le job importe `tkinter`
   et lit `info patchlevel` depuis un interpréteur Tcl réel. Une version qui
   ne respecte pas le format pris en charge `8.6.x` provoque un échec.
2. Le numéro complet est conservé pour la validation finale ; son dernier
   composant sélectionne le tag correspondant dans les dépôts officiels
   `tcltk/tcl` et `tcltk/tk` (par exemple `8.6.15` donne
   `core-8-6-15`).
3. Les sources sont copiées vers `tcl/tcl8.6` et `tcl/tk8.6` sous
   `sys.base_prefix`. Le chemin racine Python est donc découvert à
   l'exécution et n'est pas lié à un chemin local fixe.
4. La restauration échoue explicitement si un répertoire source est absent,
   si les fichiers Tcl/Tk ou ttk requis manquent, si une bibliothèque source
   est vide, si un fichier copié manque ou si son empreinte SHA-256 diffère.
   Les répertoires cibles sont recréés avant la copie pour éviter de conserver
   des fichiers résiduels d'une version précédente.
5. `TCL_LIBRARY` et `TK_LIBRARY` sont exportées vers les répertoires
   restaurés pour les étapes suivantes. Le job crée ensuite une vraie fenêtre
   Tk, exige que la version du package Tk corresponde à la version Tcl détectée
   et instancie les widgets ttk utilisés par l'interface.

## Version effectivement vérifiée

Le passage CI du 18 décembre 2026 a utilisé :

- Runner : GitHub Actions `windows-2025` (Windows Server 2025).
- Python : CPython `3.12.10`, x64.
- Tcl/Tk détecté : `8.6.15`.
- Références sources : `tcltk/tcl` et `tcltk/tk`, tag `core-8-6-15`.
- Bibliothèques restaurées et contrôlées : 1 015 fichiers.
- Widgets instanciés : Combobox, Spinbox, Button, Checkbutton, Entry,
  Notebook, Treeview, Progressbar et Scrollbar.

Le même passage a exécuté les tests sur le runner Windows réel :
le test ciblé du contrôleur Tk a réussi (1 test), la suite Builder/Sprite Maker
a réussi (138 tests), et les deux tests Tk supplémentaires du contrôleur ont
réussi (2 tests).

## Limites

- La validation observée porte sur Tcl/Tk 8.6.15 et Python 3.12.10 x64.
  Elle ne démontre pas la compatibilité des autres versions Tcl/Tk, des autres
  architectures Python ou de versions majeures différentes.
- Les erreurs de restauration sont traitées en échec bloquant, mais le job
  décrit ne simule pas encore chaque panne (dépôt absent, fichier source
  supprimé, corruption pendant la copie). Les contrôles de présence et
  d'empreinte sont exécutés sur la restauration nominale.
- L'initialisation Tk et les widgets ttk valident le chargement natif et les
  composants utilisés ; ils ne constituent pas une campagne exhaustive de
  toutes les interactions graphiques de Tk.
- La restauration ne répare pas un binaire Python `_tkinter` absent ou
  incompatible : l'import de Tkinter, la création de la fenêtre et le
  chargement du package Tk doivent réussir, sinon le job échoue.
