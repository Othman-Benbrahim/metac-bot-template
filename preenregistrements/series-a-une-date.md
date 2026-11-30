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

## Résultat du passage unique (2026-11-30, 2 h 05 ; `registre/mise-au-point/series-a-une-date.json`)
- **Grand Lac Salé, critère atteint aux trois horizons, sur les deux bras** : couverture 80 % de 0,800 à 0,826 et 60 %
  de 0,600 à 0,648 (environ 875 ancres par horizon) ; stable par saison (0,74 à 0,88). Largeur médiane 10-90 :
  0,22 pied à 7 jours, 0,47 à 30 jours, 1,04 à 90 jours.
- **Sécheresse suisse, critère non atteint** (couverture 80 % : 0,40 ; 60 % : 0,30 à 0,34).
- `MORTGAGE30US` absente au moment du calcul (collecte FRED pas encore passée) : au passage suivant, même règle.

## Erreur de mesure constatée sur la Suisse (diagnostic, 2 h 10 : compte des égalités et couverture sans la règle des moitiés, à 30 jours seulement)
À 30 jours, sur 1 346 ancres, la valeur réelle tombe **sur une borne** de l'intervalle dans 941 cas (69,9 %), presque
toujours 0 (la série vaut 0 la plupart des semaines, la borne basse est ramenée à 0). La règle « une valeur égale à une
borne compte pour moitié » fait donc tomber la couverture mécaniquement vers 0,40 ; sans elle, elle vaut 0,752. Aucune
des deux règles ne convient à une série de comptes dominée par les zéros ; la mesure adaptée est la transformation
intégrale de probabilité aléatoire (PIT randomisé) des distributions discrètes. Relance éventuelle de la Suisse avec
cette mesure : **décision de l'auteur**, consignée ici avant tout calcul.

## Branchement du Grand Lac Salé (0.10.525, 2026-11-30, décision de l'auteur à 1 h 47)
Questions numériques seulement (`alphabet_bot._run_forecast_on_numeric`, après la rougeole) ; titre qui nomme le lac et
sa hauteur, hors extremum ou moyenne ; bras sud par défaut (station 10010000), nord si le titre dit north arm, Saline ou
Gunnison ; silence au-delà de 95 jours, si la dernière observation a plus de 10 jours, ou si elle sort de l'échelle de
la question (± 5 pieds). Relecture indépendante : « prêt », défauts mineurs (motifs) corrigés avant l'envoi. Réserve
relevée : le calibrage tourne sur des valeurs USGS déjà révisées (provisoires puis approuvées), léger avantage au passé.
