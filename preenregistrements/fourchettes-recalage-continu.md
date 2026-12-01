# Fourchettes de prix : recalage en continu sur les erreurs passées (préenregistrement, 2026-12-01, 14 h 30)

Décision de l'auteur (01/12, 14 h 18) après le résultat FRED des queues épaisses : le log-normal en service est trop
étroit et sans dérive (au-dessus du centile 90 : 13,4 % à 7 j). Écrit avant tout calcul de ce recalage.
**Réserve déclarée** : l'idée vient d'avoir vu les résultats 2018-2026 ; c'est pourquoi chaque prévision n'utilise que
des erreurs dont l'échéance est **antérieure** à sa date (aucun paramètre n'est fixé sur la période évaluée).

## Modèle recalé
Pour une date d'ancrage d, un actif, un horizon h (7 ou 14 jours) :
- z = log(clôture à l'échéance / dernier prix) / (σ √t), avec σ du modèle en service (30 rendements) ;
- réservoir : les z de **tous les actifs de la famille**, même horizon, pour les ancrages d' dont l'échéance d' + h est
  **strictement antérieure à d** ; au moins 100 valeurs, sinon pas de prévision recalée pour cet ancrage ;
- percentiles prévus : dernier prix × exp(σ √t × quantile empirique de z au niveau p), p = 0,1, 0,2, 0,4, 0,6, 0,8, 0,9.
Le recalage corrige à la fois la largeur, la dérive (asymétrie) et la forme des queues, sans aucun réglage.

## Évaluation
Mêmes actifs et ancrages que `fourchettes_essai.py` (tous les 7 jours) ; réservoir dès 2018 ; **évaluation des
ancrages à partir du 2020-01-01** (deux ans de rodage), sur les mêmes ancrages pour les deux modèles.
- couvertures 80 % et 60 %, parts sous 0,10 et au-dessus de 0,90 ;
- **perte « pinball » moyenne** sur les 6 percentiles, en log-rendement (plus bas = meilleur ; mesure propre des
  quantiles, proche de l'esprit du score des questions numériques).

## Critère (par famille : FRED, actions)
Le modèle recalé remplace le log-normal si, **aux deux horizons** : couverture 80 % dans [0,75 ; 0,85] **et** 60 % dans
[0,55 ; 0,65] **et** perte pinball plus basse (différence < 0, IC bootstrap 95 % par blocs d'actif au-dessous de 0 ;
1 000 tirages, graine 20261201). Branchement éventuel : décision de l'auteur, relecture indépendante.

## Limites
Ancrages qui se chevauchent ; réservoir commun à des actifs de volatilités différentes (z est déjà normalisé par σ) ;
la dérive apprise est celle du passé récent, elle peut s'inverser.
Un seul passage par famille. Conflit d'intérêts déclaré : procédure rédigée par un modèle d'Anthropic.
