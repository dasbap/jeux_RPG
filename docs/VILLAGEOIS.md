# Déplacement des habitants

Les habitants suivent les rues praticables calculées à partir du Builder.
L’aller et le retour parcourent toute la rue à 0,8 case par seconde réelle au
rythme normal du monde. Une pause de dix secondes maximum sépare les trajets.
Le cycle reste déterministe, décalé par habitant et calculé depuis l’origine
persistée : consulter la scène ne modifie pas la simulation ni ses événements.

L’ancien cycle réservait un quart d’heure de monde à chaque trajet, quelle
que soit la longueur de la rue. Sur une petite carte, cela produisait des pas
presque invisibles. Les positions étaient aussi arrondies à une seconde réelle.
Elles sont maintenant échantillonnées au dixième de seconde réelle. Le client
WebGL interpole les habitants avec un tampon de 250 ms et anime la marche d’après
le déplacement dessiné. Il s’arrête au dernier point connu, sans extrapoler.
Les gardes conservent leur tampon adapté à leurs pas ; une nouvelle rencontre
réinitialise la piste visuelle.

Les validations couvrent les rues praticables, le calendrier intact, l’aller et
le retour sur une petite rue, la cadence des positions, les mises à jour
irrégulières, les arrêts sans dépassement et le client sur ordinateur/mobile.
