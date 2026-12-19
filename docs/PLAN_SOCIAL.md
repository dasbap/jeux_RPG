# Architecture sociale — A111-07

## Séparer les responsabilités

Le moteur conserve les actes vérifiés, pas une note globale de moralité. Une
rencontre n’est pas une dette, un service ne vaut pas une amitié et la renommée
n’est pas la confiance personnelle. Le carnet exprime des observations ou des
estimations ; les opinions privées et les comptes d’autrui ne sont pas projetés.
Les récompenses et conditions des quêtes existantes ne changent pas.

Les affiliations existantes sont des identifiants de groupe explicites, pas
des espèces, classes ou religions déduites. Les relations diplomatiques sont
dirigées : alliance, neutralité ou rivalité ne constituent pas une autorisation
de combat. Une absence de définition reste indéterminée. Aucun bonus, malus,
seuil de confiance, hostilité automatique ou relation réelle n’est inventé.

## Transmission des nouvelles

Seuls les événements publics explicitement sélectionnés peuvent voyager.
Un rapport conserve l'identifiant de l'événement, sa localité source et sa date.
La caravane constitue un premier transport physique déjà simulé : elle emporte
les nouvelles présentes à son départ et les dépose à son arrivée, après les
retards liés aux raids. Un destinataire ne reçoit pas une nouvelle avant
l’arrivée. Les rapports sont bornés par la limite historique existante et
dédupliqués. Aucun nouveau tick ou diffusion instantanée.

Le premier canal ne transporte que les événements publics de raids, pas les
quêtes personnelles, les secrets, les positions des joueurs ni les soldes.
La consultation doit rester locale ; un rapport n’est pas une observation
directe ni une autorisation d’accès. Les futures rumeurs, mensonges, témoins
mobiles, messagers et réactions à la diplomatie devront être explicitement
modélisés. Les anciennes sauvegardes sans mémoire ou rapports restent lisibles.

## Validation

Vérifier séparation des joueurs et des royaumes, absence de gain en répétant
une salutation, conservation des quêtes, neutralité en l’absence de règle,
direction des relations, non-divulgation à distance, trajet interrompu par
raid, reprise après sérialisation et rattrapage déterministe. Garder les
fonctions courtes, les contraintes Ruff inchangées et le calendrier existant.
