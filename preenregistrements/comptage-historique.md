# Comptage par l'historique : une règle commune pour toutes les questions « combien de… » (préenregistrement, 2026-12-17)

Validé par l'auteur le 2026-12-17 à 22 h 06 (« Je valide »), voie 2 (questions fabriquées hors Metaculus ; « on n'a pas
le choix »). Remplace le préenregistrement abandonné sur les votes dissidents au FOMC : l'auteur a rappelé sa décision
du 2026-11-26, corriger par des règles communes et non question par question.

## Pourquoi
Sur les questions de comptage, le modèle choisit une case au jugé et y met trop de poids (votes au FOMC, partielles,
récompenses, indice Kp, lancements). Règle commune : la distribution est construite par le code à partir des valeurs
passées du même compte, et non choisie par le modèle. Ce banc ne valide que la partie « code » (la distribution
est-elle calibrée ?) ; l'extraction des valeurs passées dans la recherche sera vérifiée à part, en production (chaque
valeur doit apparaître telle quelle dans une source).

## Questions fabriquées (séries publiques déjà collectées, jamais Metaculus)
Manifestations aux États-Unis (Crowd Counting Consortium), feux actifs (FIRMS), heures d'alerte aérienne en Ukraine,
comptes d'événements GDELT (manifestations, hostilités), cas de rougeole CDC. Une question tous les 7 jours depuis
2019, pour chaque série : « combien au prochain pas ? ».

## La règle (fixée d'avance)
Les 20 dernières valeurs du même compte, au même pas, toutes antérieures à la question (au moins 5) ; distribution =
ces valeurs, lissée : 10 % de poids réparti uniformément entre le plus bas et le plus haut observés, élargis de moitié.
Aucune autre donnée ; rien de réglé sur les questions jugées.

## Critère (le même que pour toutes nos fourchettes)
Intervalle 80 % : 75 à 85 % des valeurs réelles ; intervalle 60 % : 55 à 65 %. Jugé sur l'ensemble des séries ; série
par série à titre descriptif. Si atteint : la règle complète (extraction vérifiée + distribution par le code) est
proposée au branchement pour toutes les questions de comptage (décision de l'auteur ; distribution du modèle scellée à
côté).

## Contrôles automatiques
1. Aucune valeur postérieure à la question.
2. Mêmes dates de questions pour toutes les séries d'un même pas.
3. Chaque série a au moins 100 questions, sinon elle est écartée et nommée.

## Limite connue
Le banc valide la calibration de la distribution, pas l'extraction, et ne dit pas si la règle bat le modèle (pas de
questions de comptage résolues hors Metaculus). Même logique que les fourchettes de prix en service. Coût : 0 $.

## Précisions techniques (écrites après validation, AVANT tout calcul)
- **Séries et pas.** Une série = un compte d'un lieu : feux actifs par pays et par jour (registre/feux-historique.csv,
  2012-2025, et registre/feux.csv, 2026, réunis) ; heures d'alerte par oblast et par jour (registre/alertes-ukraine.csv.gz) ;
  GDELT par pays et par jour (registre/gdelt-manifestations.csv : colonnes manifestations et emeutes ;
  registre/gdelt-hostilites-ru.csv : colonnes agressions, combats, violence_masse) ; manifestations du Crowd Counting
  Consortium par MOIS (registre/ccc-manifestations.csv : le fichier est mensuel, pas quotidien) ; rougeole CDC par
  semaine (différences des totaux hebdomadaires de registre/rougeole-cdc.csv).
- **Dates des questions.** Pas quotidien : tous les 7 jours à partir du 2019-01-04, communs à toutes les séries
  quotidiennes (contrôle 2) ; une série n'est questionnée qu'à partir de sa 21ᵉ valeur. Pas hebdomadaire : chaque
  semaine. Pas mensuel : chaque mois. « Prochain pas » = la valeur du jour (de la semaine, du mois) qui suit la dernière
  valeur connue ; une valeur manquante au prochain pas = pas de question.
- **Fenêtre** : les 20 dernières valeurs au même pas (moins si la série est plus courte, au moins 5).
- **Lissage** : bornes lo = min − (max − min)/2 et hi = max + (max − min)/2, ramenées à 0 au plus bas ; si max = min,
  la demi-largeur vaut max(1, 10 % de la valeur). Comptes entiers (feux, GDELT, CCC, rougeole) : le poids uniforme
  est réparti sur les entiers de [lo, hi] ; heures d'alerte (continues) : uniforme continue. [Remplacé par les
  corrections de relecture ci-dessous : entiers de [lo, hi] arrondi vers l'intérieur ; heures plafonnées à 24.]
- **Couverture pour des comptes entiers** : les ex aequo gonflent la couverture d'un intervalle de quantiles ; on
  utilise donc le rang aléatoire standard (PIT randomisé) : u = F(y−1) + V·(F(y) − F(y−1)), V uniforme (graine fixe
  20261217) ; « dans l'intervalle 80 % » si 0,1 ≤ u ≤ 0,9, « dans l'intervalle 60 % » si 0,2 ≤ u ≤ 0,8. Pour les heures
  d'alerte, u = F(y). [Remplacé : rang aléatoire aussi pour les heures, voir les corrections de relecture.]
- **Ensemble** : toutes les questions de toutes les séries retenues, à poids égal par question ; par famille (feux,
  alertes, GDELT, CCC, rougeole) à titre descriptif.
- **Corrections de relecture (avant tout calcul)** : (1) heures d'alerte : beaucoup de valeurs exactement 0 ou 24 ; le
  rang aléatoire (u = F(y⁻) + V·(F(y) − F(y⁻))) s'applique aussi aux heures, et la borne haute est plafonnée à 24 ;
  (2) GDELT : un pays sans événement un jour n'a pas de ligne ; chaque jour COLLECTÉ (présent dans le fichier pour au
  moins un pays, du 2024-07-01 au 2026-12-15, sauf le trou de collecte du 2025-06-14 au 2025-07-01) vaut 0 pour chaque
  pays présent, sinon les jours à zéro seraient écartés ; les jours du trou restent sans valeur ; (3) bornes entières :
  entiers de [lo, hi] (arrondi vers l'intérieur) ; (4) contrôles 1 et 2 réellement vérifiés (toutes les dates de la
  fenêtre avant la question ; dates de questions communes). Annoncé avant calcul : CCC (93 questions) et rougeole
  (5 relevés) seront écartés par le contrôle 3 ; le verdict reposera sur feux (8 pays de 2012 à 2025, les autres n'ont
  que 2026), alertes et GDELT ; à poids égal par question, GDELT pèsera le plus. Limite : la fenêtre des 20 dernières
  valeurs peut enjamber un trou (feux : décembre 2025 → juin 2026, quelques questions).
