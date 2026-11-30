# Brique « valeur d'une série publiée à une date » : calibrage (préenregistrement, 2026-11-30, 1 h 50)

Décision de l'auteur (30/11, 1 h 24) : couvrir les questions numériques hors prix par des puits de données. Famille 1
(hydrologie, climat, taux), sources validées à 1 h 29. Écrit avant toute lecture des résultats ; aucun appel de modèle.

## Constat qui motive le banc
Suivi `couverture-numerique.json` : 8 questions numériques résolues, la valeur réelle est tombée 8 fois sur 8 dans
l'intervalle 10-90 du bot (attendu : environ 6,4), 5 fois entre les centiles 60 et 80. Indice (non prouvé, 17 % de
chances par hasard) de distributions trop larges. Revue du 30/11 : 7 des 10 pires scores de pair MiniBench sont
numériques ou discrets.

## Séries (registre/series-publiques.csv, FRED)
- `grand_lac_sale_sud_ft`, `grand_lac_sale_nord_ft` : quotidiennes, depuis 2000 (USGS) ;
- `suisse_regions_tres_sec_plus` (critère) et `suisse_regions_sec_plus` (rapporté) : hebdomadaires, 0 à 38 régions,
  depuis 1991 (BAFU) ;
- `MORTGAGE30US` : hebdomadaire (FRED), si présente au moment du calcul ; sinon calculée au passage suivant, même règle.

## Modèle (fixé avant calcul)
Pour une dernière valeur x₀ observée le jour d₀ et une échéance d₀ + h :
- variations historiques Δ = x(d + h) − x(d) pour tous les jours d de l'historique **antérieurs à d₀** (rien après) ;
- séries saisonnières (lac, Suisse) : seulement les d dont le jour de l'année est à ± 30 jours de celui de d₀ ;
  taux : les 10 dernières années, sans fenêtre saisonnière ;
- centiles 10, 20, 40, 60, 80, 90 de x₀ + Δ (centiles empiriques) ; comptes suisses bornés à [0 ; 38] ;
- au moins 30 variations, sinon la brique se tait.

## Calibrage
- Dates d'ancrage : une tous les 7 jours, après 10 ans d'historique (lac : dès 2010 ; Suisse : dès 2001 ; taux : dès
  la 11ᵉ année de la série), jusqu'à la dernière date qui laisse l'échéance observée.
- Horizons : 7, 30 et 90 jours (ceux des questions vues : de quelques jours à environ un mois, et fin d'année).
- Mesure : part des valeurs réelles dans l'intervalle 10-90 (attendu 0,80) et 20-80 (attendu 0,60).
- Pour les comptes suisses (beaucoup d'égalités, souvent 0), une valeur égale à une borne compte pour moitié dedans.

## Critère, par série et par horizon
Couverture 10-90 dans [0,75 ; 0,85] **et** 20-80 dans [0,55 ; 0,65] (critère des fourchettes de prix du 20/11). Une
série ou un horizon hors bornes n'est pas branché ; pas de réglage de la largeur sur ces mêmes données.

## Rapporté sans effet
Largeur médiane de l'intervalle 10-90 ; couverture par saison ; série `suisse_regions_sec_plus`.

## Après
Critère atteint : branchement dans le bot pour les questions numériques qui nomment la série (motifs de titre à écrire
et tester), en remplacement de la distribution du modèle seul, comme les fourchettes de prix ; relecture indépendante
avant de dire « prêt ». Un seul passage ; relance seulement pour une erreur de mesure prouvée, consignée ici avant.

Conflit d'intérêts déclaré : la procédure est rédigée par un modèle d'Anthropic.
