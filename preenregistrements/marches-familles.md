# Essai marches-familles — chaque famille de programmes seule, dans chaque catégorie, jugée sur l'épreuve

Texte validé par l'auteur le 2026-12-11 à 12 h 16 (« Yep »), avant tout calcul. Une seule passe.
Hypothèse de l'auteur : comparer les modèles (familles de programmes) entre eux, selon les catégories, indépendamment de
leur combinaison, pour voir s'il y a un modèle pertinent pour chaque catégorie.

## Ce qu'on teste
Chaque famille seule, dans chaque catégorie, contre la méthode actuelle, sur le banc de questions de seuil de prix :
NASDAQ (tendance, flux du ciblage de volatilité, ventes forcées, rééquilibrage de fin de mois) ; Nikkei (tendance, flux
du ciblage, ventes forcées) ; bitcoin et éther (tendance, flux du ciblage, ventes forcées, taux de financement). 15 tests.

Variante de chaque famille : celle qui a le mieux fait sur la période de sélection de l'essai combinaisons (tendance
1, 3, 12 mois ou les trois ; ciblage et ventes forcées 20 ou 60 jours ; financement pour la direction ou l'agitation).
Périodes, banc, référence et réglage : exactement ceux de l'essai combinaisons.

## Critère
Une famille est pertinente pour une catégorie si elle réduit la perte des prévisions sur l'épreuve avec un intervalle à
95 % entièrement du bon côté. Holm sur les 15, une seule passe. Le verdict sera celui du critère.

## Limite déclarée d'avance
Pour 3 des 15 tests, le résultat d'épreuve est déjà connu (Nikkei tendance +0,00010 ; bitcoin financement +0,00002 ;
éther financement −0,00036) ; recalculés à l'identique, ils comptent dans Holm. Les 12 autres n'ont jamais été vus sur
l'épreuve.

## Précisions techniques (avant tout calcul)
- Code : mise_au_point/marches_familles.py, qui réutilise mise_au_point/marches_bots_combinaisons.py (variables,
  réglage, banc, tirages, graine 20261211, 2 000 tirages). La variante de chaque famille est recalculée sur la période
  de sélection (calcul déterministe, identique à l'essai combinaisons).
- Gagne si écart < 0, borne haute de l'intervalle < 0 et p de Holm (15 tests) < 0,05.
- Résultat : registre/marches-familles.json.
