# Essai marches-humeur — les chaînons environnement-humain vers les marchés tiennent-ils encore ?

Texte validé par l'auteur le 2026-12-11 à 7 h 24 (« Oui, fait le »), avant toute donnée et tout calcul. Une seule passe.
Origine : hypothèse de l'auteur sur les mécanismes environnement-humain (relevé ecosystemes/chainons/).

## Question
Les chaînons environnement-humain vers les marchés tiennent-ils encore, sur nos données, après leur publication ?

## Partie A — mesurer le mécanisme
Pour chaque mécanisme, rendement quotidien de l'indice relié à la condition d'environnement, sur la période APRÈS la
publication de l'étude. Sens de l'effet écrit à l'avance (celui de l'étude). Tirage au hasard par blocs mensuels,
correction de Holm sur l'ensemble, une seule passe.
- M1 : pluie à New York (Central Park, NOAA) → S&P 500 le jour même. Attendu : négatif (approximation des nuages de
  l'étude d'origine, annoncée plus faible). 2004-2026.
- M2 : pluie à Tokyo → Nikkei, même règle.
- M3 : lundi qui suit un changement d'heure aux États-Unis → S&P 500. Attendu : négatif (Kamstra, Kramer et Levi 2000).
  2001-2026.
- M4 : nuits longues → S&P 500 et Nikkei. Attendu : négatif en automne, positif en hiver (Kamstra, Kramer et Levi
  2003). 2004-2026.
- M5 : élimination de l'équipe du Japon (Coupe du monde, Coupe d'Asie) → Nikkei le jour ouvré suivant. Attendu :
  négatif. Peu d'événements, puissance faible annoncée.
- Écartés faute de donnée : pollution, Ramadan, accidents d'avion, ton de la presse.

Critère : un mécanisme « tient » si l'effet va dans le sens annoncé et reste significatif après Holm (5 %).

## Partie B — seulement pour ce qui tient
Usage dans la brique sur des questions de prix à 7 jours ou moins ; préenregistrement séparé. Annoncé : ces effets durent
un jour et pèseront peu sur des questions à 30 ou 90 jours.

## Données
Historique de Central Park et de Tokyo depuis 1990 (serveur) ; résultats des matchs internationaux (base ouverte).

## Précisions techniques (écrites après la validation, AVANT toute donnée et tout calcul ; elles ne changent ni les
## mécanismes, ni les sens attendus, ni le critère)
- **Indice américain** : FRED ne publie le S&P 500 que sur dix ans (2016-2026). Pour M1, M3 et M4 « S&P 500 », l'indice
  compté au critère est le NASDAQ Composite (FRED depuis 1971, cotations de New York), sur les périodes annoncées. Le
  S&P 500 2016-2026 est calculé et montré, NON compté au critère. Déclaré à l'auteur avant le calcul.
- Rendement : logarithme du rapport de deux clôtures successives.
- M1, M2 : jour de pluie = pluie relevée ce jour-là ≥ 1,0 mm (GHCN, valeurs sans drapeau de qualité). Effet = rendement
  moyen des jours de pluie moins celui des jours secs ; test unilatéral (négatif).
- M3 : premier jour de cotation après chaque changement d'heure américain (jusqu'en 2006 : premier dimanche d'avril et
  dernier dimanche d'octobre ; depuis 2007 : deuxième dimanche de mars et premier dimanche de novembre). Effet = moyenne
  de ces jours moins celle des autres lundis ; unilatéral (négatif). Indice NASDAQ, 2001-2026.
- M4 : variable de Kamstra, Kramer et Levi (2003) : SAD = heures de nuit − 12 entre le 21 septembre et le 20 mars, 0
  sinon (latitude 40,7° N pour New York, 35,7° N pour Tokyo) ; plus une indicatrice d'automne (21 septembre-20
  décembre). Régression r = a + b·SAD + c·automne. Testé au critère : b > 0 (unilatéral), un test par indice (NASDAQ,
  Nikkei). c est montré.
- M5 : match à élimination directe de la Coupe du monde ou de la Coupe d'Asie (hors qualifications) perdu par le Japon
  (au score ou aux tirs au but) ET dernier match du Japon dans ce tournoi. Rendement du Nikkei au premier jour de
  cotation strictement après la date du match. Période après publication d'Edmans, García et Norli (2007) : 2008-2026.
  Test par permutation (rendements de jours tirés au hasard dans la même période, 20 000 tirages), les blocs mensuels
  n'ayant pas de sens pour une poignée de jours.
- Six tests au critère (M1, M2, M3, M4 NASDAQ, M4 Nikkei, M5), Holm sur les six. Blocs mensuels : 2 000 tirages,
  graine 20261211.
- Calcul : mise_au_point/marches_humeur.py ; résultat registre/marches-humeur.json ; une seule passe (le programme
  refuse d'écrire un second résultat).
