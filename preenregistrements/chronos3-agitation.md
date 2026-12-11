# Essai « Chronos-3 pour l'agitation de la brique des prix » (étape 1)

Idée de l'auteur (2026-12-11, 21 h 21) : adapter les modèles de fondation à nos besoins (« fine-tuning programmatique »)
pour les mouvements boursiers. Étape 1 proposée (viser l'agitation, pas la direction ; nourrir le modèle de nos signaux
vérifiés) et validée par l'auteur le 2026-12-11 à 21 h 24 (« Yep »).

**Question** : si l'on garde la brique des prix telle quelle (sa direction et sa loi de Student) et qu'on remplace
seulement son estimation de l'agitation, aujourd'hui l'écart-type des 30 derniers jours, par celle de Chronos-3, la
brique prévoit-elle mieux ?

**Deux bras**
1. Chronos-3 seul : il reçoit seulement les 512 dernières clôtures.
2. Chronos-3 avec appui : il reçoit en plus, comme séries d'appui passées, nos signaux d'agitation déjà vérifiés. Ce sont
   les ventes forcées pour le NASDAQ et le Nikkei, et les taux de financement pour le bitcoin et l'éther. Ils sont pris
   tels qu'ils sont dans nos fichiers, connus au jour du départ, jamais après.

**Le modèle** : Chronos-3 Small (Amazon, 156 millions de paramètres, licence Apache 2.0).

**L'agitation lue sur Chronos-3**
- On prend la demi-largeur de sa fourchette à 68 % (entre ses quantiles 16 % et 84 %) sur le rendement logarithmique
  jusqu'à l'échéance.
- Elle remplace la volatilité de la brique. Tout le reste de la brique est inchangé : direction, degrés de liberté,
  dérive NASDAQ.
- Comme seule l'agitation change, les deux formes de questions sont couvertes : « à la date » et « touche ».

**Questions** : le banc habituel, sur NASDAQ, Nikkei, bitcoin et éther, aux horizons de 7, 30 et 90 jours, avec des seuils
de ±2, 5, 10 et 20 %, et des départs chaque semaine.
- Seulement les départs à partir du 1er février 2025. Chronos-3 n'a vu aucune donnée après le 15 janvier 2025. Toute la
  période testée est donc propre, et il n'y a pas besoin d'une confirmation en deux temps.

**Mesure** : la perte logarithmique, comparée à celle de la brique actuelle sur les mêmes questions (δ).

**Critère, fixé d'avance** : un bras bat la brique si les trois conditions suivantes sont réunies.
- δ < 0.
- La borne haute de l'intervalle à 95 % est sous 0. L'intervalle est calculé par rééchantillonnage en blocs mensuels,
  avec 2 000 tirages et la graine 20261211.
- Le p de Holm est inférieur à 0,05 sur les deux bras.

**Décision, fixée d'avance**
- Un bras gagne : il devient candidat pour l'agitation de la brique, selon la procédure habituelle (accord de l'auteur,
  relecture indépendante, suite complète des tests). On prépare aussi l'étape 2 : un vrai réentraînement de Chronos-2
  sur nos séries, avec son propre préenregistrement.
- Aucun ne gagne : on ferme le dossier de l'agitation par modèle de fondation.

**Conditions** : une seule passe, faite dans l'espace de travail cloud, gratuite. Rien n'entre dans le bot.

## Précisions techniques (écrites avant tout calcul ; elles ne changent pas la procédure)
- Environnement à part (celui de l'essai précédent, paquet chronos-forecasting 3.0.0) ; poids amazon/chronos-3-small.
- Séries et signaux : mise_au_point/marches_bots.Serie (clôtures, `vente` = ventes forcées, `fin` = taux de
  financement), alignés jour par jour sur les clôtures ; valeurs manquantes laissées vides (le modèle les accepte).
- Départs : premier jour coté de chaque semaine ISO à partir du 2025-02-03, au moins 512 clôtures avant ; issue par
  marches_largeur.issues (clôture à l'échéance, plus haut et plus bas des clôtures jusqu'à l'échéance) ; départs dont
  l'échéance dépasse la dernière donnée exclus.
- Chronos-3 : appel `predict` avec `cross_learning=False` (chaque départ prévu seul, sans dépendre des autres du lot),
  réglages par défaut sinon ; quantiles 16 % et 84 % du prix lus au pas de l'issue (interpolation entre les niveaux
  fournis) ; σ_horizon = (ln q84 − ln q16) / 2 ; volatilité annualisée = σ_horizon / √t, t en années comme dans la
  brique (seuils_prix.annees).
- Brique : seuils_prix.estimer tel qu'en service, fiche « lue par le modèle », forme « date » ou « touche », jugée à la
  clôture, date d'information = lendemain du départ. Pour un bras, on remplace seulement la volatilité renvoyée par
  seuils_prix.etat par celle de Chronos-3 (le dernier prix est inchangé). Le Nikkei, non couvert par estimer : mêmes
  formules (p_a_la_date ou p_atteint_avant, nu_seuil, 252 jours par an), sans dérive, volatilité des 30 derniers
  rendements pour la brique.
- Perte −ln p (marches_largeur.perte) ; δ = moyenne par question de perte(bras) − perte(brique) ; blocs = mois du départ ;
  2 000 tirages ; graine 20261211 ; IC à 95 % ; p = part des tirages ≥ 0 ; Holm sur les deux bras.
- Programme : mise_au_point/chronos3_agitation.py ; résultat : registre/chronos3-agitation.json.
