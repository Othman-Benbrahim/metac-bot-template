# Essai « l'arbre anticipe les mouvements »

Validé par l'auteur le 2026-12-12 à 6 h 42 (« C'est bon »). Suite de l'essai « propagation pour cibler les
micro-hypothèses » (même jour, non gagnant) : ici on prévoit des mouvements, pas des liens, et le réseau est la carte.

**Question** : quand des compartiments de la carte bougent fort ce mois-ci, la propagation le long des relations de la
carte prévoit-elle quels compartiments bougeront fort le mois suivant ?

**Différence avec l'essai de ce matin** : on ne prévoit plus des liens, on prévoit des mouvements. Et le réseau n'est pas
appris sur les données : c'est la carte elle-même, ses relations et ses ponts.

**Données** : les séries de la carte, regroupées par mois, de 2016 à aujourd'hui. Un compartiment « bouge fort » si sa
variation du mois dépasse 2 écarts habituels de sa propre série (calculés sur les 36 mois précédents).

**Activation d'un compartiment au mois suivant** : la somme des |z| de ses voisins de la carte, ce mois-ci.

**Témoin** : la persistance (son propre |z| ce mois-ci).

**Critère, fixé d'avance** : le classement « témoin + activation » (moyenne des rangs) gagne si son aire sous la courbe ROC
dépasse celle du témoin seul, avec un intervalle à 95 % au-dessus de 0 (tirages par compartiment, 2 000, graine
20261212). Contrôle final de la même façon sur 2023 et après.

**Décision** : s'il gagne les deux fois, l'arbre peut signaler chaque mois les compartiments « à surveiller » en premier.
Sinon, on garde l'observation.

## Précisions techniques (écrites le 2026-12-12 vers 6 h 50, avant tout calcul ; elles ne changent pas la procédure)
- Carte : `ecosystemes.assembler(ecosystemes.charger(ecosystemes.DOSSIER, automatique=False))` ; nœuds = compartiments
  qui ont une série (`micro_hypotheses.Series`) ; un compartiment par série (le premier par identifiant), les voisins
  d'une série étant l'union des voisins de ses compartiments.
- Voisins : relations (hors modules, hors boucles) et ponts résolus, sans tenir compte du sens ; deux séries voisines si un
  de leurs compartiments est relié.
- Variation mensuelle : `calibrer.regrouper(serie, "mois")` puis différence d'un mois à l'autre ; z = (variation − moyenne
  des 36 variations précédentes) / leur écart type, avec au moins 24 de ces 36 variations présentes et un écart type
  > 0 ; sinon pas de z ce mois-là. « Bouge fort » : |z| > 2.
- Lignes jugées : (compartiment, mois t) avec t de 2016-01 à l'avant-dernier mois disponible, un z au mois t ET au mois
  t + 1, et au moins un voisin. Issue : |z(t + 1)| > 2. Activation : somme des |z(t)| des voisins qui ont un z au mois t.
  Témoin : |z(t)|.
- Essai : mois t de 2016-01 à 2022-11 (issue jusqu'en 2022-12) ; contrôle final, seulement si l'essai gagne : mois t à
  partir de 2023-01.
- Classement : moyenne des rangs (ex æquo au rang moyen), calculée sur toutes les lignes jugées de la période.
- AUC (Mann-Whitney, ex æquo ½) ; δ = AUC(témoin + activation) − AUC(témoin) ; 2 000 tirages, graine 20261212, séries
  tirées avec remise (chaque ligne compte autant de fois que sa série est tirée) ; IC 95 % par percentiles ; gagne si
  δ > 0 et la borne basse > 0.
- Rapporté à part, sans effet : AUC de l'activation seule, nombre de lignes, taux de mouvements forts.
- Programme : mise_au_point/arbre_mouvements.py ; résultat : registre/arbre-mouvements.json.
