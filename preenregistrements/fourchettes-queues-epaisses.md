# Fourchettes de prix : contrôle des queues et loi à queues épaisses (préenregistrement, 2026-12-01, 14 h 25)

Décision de l'auteur (01/12, 14 h 10, « ça ne coûte rien »), après l'examen du dépôt spxa (bibliothèque de processus à
sauts, écartée). Écrit avant tout calcul. Aucun effet sur le bot tant que l'auteur n'a pas décidé d'un branchement.

## Constat déjà connu (20/11, `fourchettes-de-prix.md`)
Le modèle en service (log-normal sans dérive, σ sur 30 rendements) passe son critère **de justesse** : couverture de
l'intervalle 80 % de 0,751 à 0,763 (attendu 0,80), Nasdaq à 7 jours hors bornes (0,725). Les fourchettes sont un peu
trop étroites : signe de queues trop minces.

## Ce qui est calculé (mêmes actifs, mêmes ancrages tous les 7 jours depuis 2018, horizons 7 et 14 jours)
1. **Contrôle des queues du modèle en service** : rang de la clôture réelle dans la distribution prévue (PIT) ; part
   sous 0,10 et au-dessus de 0,90 (attendu 0,10 de chaque côté), moyenne du rang.
2. **Bras Student** : même centre et même variance que le modèle en service (σ sur 30 rendements), mais loi de Student
   sur le log-rendement à l'échéance. Degrés de liberté **estimés avant chaque ancrage, sans regard vers l'avant** :
   kurtosis excédentaire k des rendements quotidiens des 500 observations précédant l'ancrage ; pour n rendements
   quotidiens jusqu'à l'échéance (n = h × jours de cotation par an / 365), kurtosis à l'échéance k/n ; ν = 4 + 6 n / k,
   borné à [4 ; 60] (ν = 60 si k ≤ 0). Échelle = σ √t √((ν − 2)/ν) pour garder la même variance.
   Rien n'est réglé sur les données d'évaluation.
3. Pour les deux bras : couvertures 80 % et 60 %, parts dans les queues, et **log-densité prédictive moyenne** du
   log-rendement réalisé (plus haut = meilleur ; proche du score des questions numériques).

## Critère de remplacement (par famille : FRED, actions ; décidé avant calcul)
Le bras Student remplace le log-normal pour une famille si, **aux deux horizons** :
- sa couverture 80 % est dans [0,75 ; 0,85] et sa couverture 60 % dans [0,55 ; 0,65] ;
- sa log-densité moyenne dépasse celle du log-normal (différence > 0, intervalle bootstrap 95 % par blocs d'actif au-dessus de 0 :
  tirage avec remise des actifs, 1 000 tirages, graine 20261201).
Sinon, rien ne change. Branchement éventuel : décision de l'auteur et relecture indépendante.

## Limites
Ancrages qui se chevauchent (14 jours, pas de 7 jours) : marges optimistes. Kurtosis estimée sur 500 jours : bruitée.
La variance reste celle des 30 derniers rendements : le bras ne corrige que la forme, pas le niveau.

Un seul passage par famille. Conflit d'intérêts déclaré : procédure rédigée par un modèle d'Anthropic.
