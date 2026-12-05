# Diligences et passages de zone

Les sorties physiques du monde publié mènent directement à la carte voisine. La carte régionale reste consultable depuis le menu, mais ne s’ouvre pas lors des passages ou des voyages.

Les relais de Rosée et Brume ont des lignes de départ. Le relais des Éveillés est accessible en diligence mais ne possède actuellement aucune ligne de retour. Les arrêts de la Lisière, des Prairies et de la Tour des Cimes servent uniquement à descendre. Chaque ligne possède son propre sens : une arrivée n’implique jamais un trajet retour.

Approchez-vous du relais, puis choisissez une destination. Tous les compagnons vivants doivent être présents. Une poursuite ennemie empêche le départ. Le voyage montre un cheval attelé et une diligence animés ; sa progression est sauvegardée et l’arrivée replace directement le groupe sur la carte du lieu. L’ancienne animation de marche reste disponible pour les trajets à pied des catalogues historiques.

Dans le Builder, « Relais et arrêts » règle la carte, les coordonnées et le droit d’embarquement. L’édition synchronise le lieu physique correspondant. « Lignes de diligence » définit départ, arrivée, tarif en bronze et durée réelle en secondes ; le validateur refuse un départ depuis un arrêt de dépose.

Vérifications : `python -m pytest test/world/test_coaches.py`, puis `python test/e2e/browser/verify_coaches_browser.py`. Le second scénario utilise une base SQLite temporaire, embarque vers la Lisière, recharge pendant le voyage et vérifie l’arrivée, la sauvegarde, l’absence d’ouverture de l’atlas et la conservation du marcheur.

Le contrôle natif `node test/e2e/browser/verify_desktop_coaches.cjs --packaged` accepte `RPG_DESKTOP_EXECUTABLE`. Il marche jusqu’au relais, voyage avec le moteur Pyodide hors ligne puis ferme et rouvre le client sur un profil temporaire.

## Paiement

Le relais affiche la durée et le prix avant une confirmation distincte. Le personnage qui confirme paie un tarif par trajet pour tout son groupe, sur sa monnaie portée. Les autres comptes et les dépôts bancaires ne sont pas débités. Le devis est revérifié côté serveur avant le départ ; toute insuffisance ou modification de prix est refusée. Le paiement et le trajet sont sauvegardés ensemble. Un trajet déjà commencé avant cette évolution ne reçoit aucun débit rétroactif.

Tarifs initiaux configurables : Rosée–Brume et retour 20 bronze, Rosée–Éveillés et Rosée–Prairies 5 bronze, Rosée–Lisière 6 bronze, Brume–Tour des Cimes 8 bronze. Les anciennes lignes sans tarif sont migrées à 5 bronze. Le paiement est une dépense de service sans compte de prestataire tant que les budgets des PNJ ne sont pas modélisés.
