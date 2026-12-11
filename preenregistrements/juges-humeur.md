# Essai juges-humeur — la chaleur, le sommeil et le sport changent-ils encore les décisions des juges ?

Texte validé par l'auteur le 2026-12-11 à 8 h 56 (« Oui »), avant toute donnée et tout calcul. Une seule passe.
Origine : relevé des chaînons environnement-humain (ecosystemes/chainons/transversal.yaml), point de convergence
« décisions de justice » ; ordre demandé par l'auteur : questions boursières d'abord (essai marches-humeur), puis juges.

## Données
- Décisions des tribunaux de l'immigration américains (base publique du ministère de la Justice, EOIR) : décisions
  d'asile, comme les études d'origine.
- Température quotidienne de chaque ville de tribunal (stations NOAA).
- Résultats des matchs de football américain (base ouverte sur GitHub).
Période : 2020-2025 (après les publications).

## Mesure
Pour chaque mécanisme, on compare les décisions d'un même juge (asile accordé ou refusé) selon que la condition est
présente ou non. Sens attendu écrit à l'avance : moins d'asiles accordés.
- J1 chaleur : jour plus chaud que d'habitude dans la ville du tribunal → moins d'asiles accordés (Heyes et Saberian 2019).
- J2 sommeil : lundi qui suit le passage à l'heure d'été → décisions plus dures (Cho, Barnes et Guanara 2017).
- J3 sport : premier jour d'audience après une défaite de l'équipe de football américain de la ville → moins d'asiles
  accordés (Chen et Loecher 2025).
Tirage au hasard par blocs (juge et mois), correction de Holm sur les trois, une seule passe.

Critère : un mécanisme « tient » si l'effet va dans le sens annoncé et reste significatif après Holm (5 %).

Risque sur les données : le fichier fait plusieurs gigaoctets et passe par le serveur ; si le serveur ne peut pas le
récupérer ou si le site l'interdit aux robots, l'essai s'arrête et l'auteur est prévenu ; pas d'autre chemin.

Remarque (dite une fois) : l'essai mesure le mécanisme ; il ne dit pas comment s'en servir sur les 240 questions de
justice, où l'on ne connaît ni le jour de la décision ni le temps qu'il fera ce jour-là au moment de prévoir.

## Précisions techniques (écrites après la validation, AVANT toute donnée et tout calcul ; elles ne changent ni les
## mécanismes, ni les sens attendus, ni le critère)
- Source : fichier mensuel « EOIR Case Data » de la bibliothèque FOIA du ministère (fileshare.eoir.justice.gov),
  téléchargé par le serveur ; tables tbl_Court_Appln (APPL_CODE, APPL_DEC), b_tblProceeding (IJ_CODE, COMP_DATE,
  BASE_CITY_CODE), tblLookupBaseCity (BASE_CITY_CODE, BASE_CITY, BASE_STATE). Demande d'asile = APPL_CODE « ASYL »
  (vérifié dans tblLookUp_Appln au passage ; s'il ne désigne pas l'asile, l'essai s'arrête). Décision gardée seulement
  si APPL_DEC = « G » (accordé) ou « D » (refusé) ; les retraits et abandons sont écartés. Date de la décision =
  COMP_DATE de la procédure ; jours de semaine seulement ; 2020-01-01 au 2025-12-31.
- Juges : comparaison à l'intérieur de chaque juge (on retire à chaque décision la part moyenne d'asiles accordés par
  ce juge sur la période) ; juges avec moins de 50 décisions écartés.
- J1 : station NOAA GHCN de la ville du tribunal (nom de station commençant par le nom de la ville, même État, station
  principale « USW » de préférence, température maximale relevée jusqu'en 2025). Écart du jour = température maximale
  du jour moins la moyenne des mêmes dates (± 7 jours) de 2010 à 2019 à cette station. Effet = pente de la part
  d'asiles accordés (corrigée du juge) sur l'écart, en points par degré. Attendu négatif. Villes sans station trouvée
  écartées de J1.
- J2 : lundi qui suit le deuxième dimanche de mars (passage à l'heure d'été), contre les autres lundis. Arizona,
  Hawaï, Porto Rico et îles Mariannes écartés (pas de changement d'heure). Attendu négatif.
- J3 : villes rattachées à une équipe de la NFL (table écrite dans le calcul, ville du tribunal → équipes de son
  agglomération). Pour chaque match de l'équipe (saison régulière et éliminatoires, base nflverse/nfldata), premier
  jour de semaine STRICTEMENT après la date du match. Groupe « après défaite » contre « après victoire » (si deux équipes
  de la ville jouent le même week-end avec des résultats différents, ce jour est écarté ; nul écarté). Attendu : moins
  d'asiles accordés après une défaite.
- Statistique : tirage par blocs « juge × mois », 2 000 tirages, graine 20261211 ; p unilatéral = part des tirages du
  mauvais côté de zéro ; Holm sur les trois.
- Calcul : mise_au_point/juges_humeur.py ; résultat registre/juges-humeur.json ; une seule passe.
