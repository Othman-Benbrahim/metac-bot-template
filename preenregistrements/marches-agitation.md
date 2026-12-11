# Essai marches-agitation — corriger la volatilité de la brique par l'agitation qu'annoncent les programmes

Texte validé par l'auteur le 2026-12-11 à 9 h 33 (« D'accord »), avant tout calcul. Une seule passe par partie.
Suite de l'essai marches-bots (registre/marches-bots.json) : critère atteint pour « ventes forcées du ciblage de
volatilité → agitation » (NASDAQ, Nikkei) et « taux de financement → agitation » (bitcoin, éther).

## Ce qu'on compare
Même banc que marches-bots (NASDAQ, Nikkei, bitcoin, éther ; horizons 7, 30 et 90 jours ; seuils ±2, 5, 10, 20 % ;
« à la date » et « atteint avant », jugées sur les clôtures) :
- Référence : méthode actuelle sur ce banc — loi de Student, volatilité des 30 derniers jours, aucune direction.
- Agitation : même méthode, volatilité multipliée par l'agitation prévue par les signaux qui ont atteint le critère
  (indices : ventes forcées du ciblage de volatilité ; bitcoin et éther : taux de financement). Aucune direction. Le
  multiplicateur ne s'applique qu'aux 5 premiers jours de cotation de l'horizon ; au-delà, volatilité inchangée.

## Périodes
Multiplicateur réglé sur la période de réglage (2004-2015 indices, 2016-2019 cryptomonnaies) ; jugement sur la période
d'épreuve (2016-2026, 2020-2026).

## Critère
L'agitation gagne si elle réduit la perte des prévisions avec un intervalle à 95 % entièrement du bon côté (tirage par
blocs mensuels). Détail par actif montré, non compté. Une seule passe.

## Limite déclarée d'avance
La période d'épreuve a déjà servi à repérer ces signaux (marches-bots) ; le score des prévisions n'y a jamais été calculé
pour cette méthode, mais le choix des signaux n'est pas vierge.

## Partie 2 — confirmation sur des données neuves
À partir d'aujourd'hui, le serveur collecte chaque jour le taux de financement ; on suit les deux méthodes sur les
questions qui se résolvent ensuite. Lecture le 31 mars 2027, même critère. Mise en service dans le bot envisagée
seulement après les deux parties, la relecture indépendante et les tests.

## Précisions techniques (écrites après la validation, AVANT tout calcul ; elles ne changent ni les bras ni le critère)
- Données, signaux, loi de Student (degrés de liberté par actif et horizon réglés sur la période de réglage), banc et
  perte : exactement ceux de mise_au_point/marches_bots.py (partie B), réutilisés tels quels.
- Multiplicateur : régression, sur la période de réglage, du log de l'agitation des 5 jours suivants sur le log de
  l'agitation des 20 derniers jours et le signal ; mult = exp(c × (signal − moyenne du signal sur la période de
  réglage)), c = coefficient du signal. Indices : signal = ventes forcées ; cryptomonnaies : taux de financement du jour.
- Volatilité sur l'horizon : n = h × (jours de cotation par an) / 365 pas ; référence σ√n ; agitation
  σ√(k·mult² + (n − k)) avec k = min(5, n) ; σ = écart-type des 30 derniers rendements quotidiens.
- Partie 1 : départs de la période d'épreuve jusqu'au dernier cours disponible ; résultat registre/marches-agitation.json.
  Les coefficients réglés y sont écrits et FIGÉS pour la partie 2.
- Partie 2 : départs à partir du 2026-12-12 ; cours des indices = registre/fred.csv (collecte quotidienne) ; taux de
  financement = registre/bots-financement.csv (collecte quotidienne ajoutée au serveur le 2026-12-11) ; résultat
  registre/marches-agitation-b.json, calculé le 2027-03-31 ou après (rappel serveur).
- Calcul : mise_au_point/marches_agitation.py (modes « epreuve » et « confirmation »).
