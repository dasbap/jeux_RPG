# Sources de contenu éditorial

Ce répertoire contient les fichiers JSON sources utilisés pour définir le contenu du monde et de l'aventure :

- `world.json` : cartes et données spatiales éditables ;
- `content.json` : paramètres de monde et contenu d'aventure, dont les quêtes ;
- `classes.json` : définitions des classes ;
- `mobs.json` : catalogue des créatures ;
- `encounters.json` : données de rencontres.

Ces fichiers sont des sources éditoriales, distinctes des données exportées ou empaquetées sous `jeuxRPG/maps/` et `jeuxRPG/resources/`. Leur consommation dépend des contrôleurs et scripts d'export du projet ; ne pas supposer qu'une modification est déjà livrée dans le client avant de vérifier le chemin de chargement et l'export correspondant.
