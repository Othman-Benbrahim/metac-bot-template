# Essai « modèles de fondation sur les questions de séries »

Idée de l'auteur (2026-12-11, 20 h 37-20 h 40) : savoir concrètement ce qu'un modèle de fondation pour séries peut
apporter ; premier pas proposé et accepté : les questions de séries, mesurées sur ForecastBench. Texte proposé puis validé
par l'auteur le 2026-12-11 à 20 h 42 (« D'accord »).

**Question** : sur les questions de séries de ForecastBench, un modèle de fondation libre donne-t-il de meilleures
probabilités que la fréquence passée d'une hausse ?

**Concurrents** : Chronos-Bolt Small et TimesFM 2.5, tous deux sous licence Apache 2.0, donc utilisables dans le bot.
TS-ICL n'en fait pas partie : il n'est pas utilisable dans le bot.

**Comparateur** : la fréquence, dans le passé de la même série, d'une hausse sur un horizon de même durée.

**Questions**
- Les questions de séries des lots ForecastBench du 21 juin au 22 novembre 2026, seulement celles déjà résolues.
- Sources retenues : FRED, DBnomics et Wikipédia.
- Sources écartées : Yahoo Finance, à cause de ses conditions d'utilisation, et ACLED, qui demande un compte.
- Toutes ces dates sont postérieures à la sortie des deux modèles, donc il n'y a pas de contamination possible.

**Données**
- L'historique de chaque série, coupé à la date de gel de ForecastBench : rien de ce qui suit.
- Il est récupéré par le serveur auprès des sources publiques. Les modèles reçoivent les 512 derniers points.

**Mesure**
- La probabilité que la valeur à l'échéance dépasse la dernière valeur connue, lue sur les quantiles comme dans l'essai
  des prix.
- Une approximation à connaître : ForecastBench compare à la valeur du jour de la prévision, environ 10 jours après le
  gel. Nous comparons à la dernière valeur connue, comme le font les prévisionnistes à la date de gel. La même règle vaut
  pour le comparateur.
- Score : le score de Brier, celui de ForecastBench. On mesure l'écart δ par rapport au comparateur.

**Critère, fixé d'avance**
- Un modèle bat la fréquence passée si les trois conditions sont réunies :
  - δ < 0 ;
  - la borne haute de l'intervalle à 95 % est sous 0 ;
  - p de Holm < 0,05 sur les deux modèles.
- L'intervalle vient d'un rééchantillonnage par série, parce que les questions d'une même série se ressemblent :
  2 000 tirages, graine 20261211.

**Décision, fixée d'avance**
- Un modèle gagne : il devient candidat pour donner une base chiffrée aux questions de séries du bot. Il passe ensuite
  par la procédure habituelle : accord de l'auteur, relecture indépendante, suite complète des tests.
- Aucun ne gagne : on ferme le dossier.

**Conditions** : une seule passe et gratuite. Les données sont récupérées par le serveur, et les modèles tournent dans
l'espace de travail. Jamais de données Metaculus, et rien n'entre dans le bot.

## Constat avant toute donnée (2026-12-11, 20 h 45), soumis à l'auteur
Les questions « Wikipédia » de ForecastBench ne sont pas des séries téléchargeables : elles lisent des tableaux de pages
Wikipédia (classements Elo de la FIDE, listes…), avec des seuils propres (« au moins 1 % plus haut »). Il n'existe pas
d'historique public à récupérer comme pour FRED ou DBnomics. Elles sont donc hors de l'essai, sauf avis contraire de
l'auteur. Restent FRED (1 400 questions résolues) et DBnomics (1 236). L'auteur (20 h 44) : « fais-le tout simplement ».

## Constat avant tout calcul (2026-12-11, 22 h 30)
DBnomics refuse les robots, sur son site comme sur son API (robots.txt), pour toutes les séries des questions. Règle de
l'auteur : un refus d'accès ne se contourne que s'il n'y a pas d'autre moyen ; ces séries sont des copies de sources
d'origine (BCE, Météo-France…) qu'on pourrait collecter à part plus tard. L'essai porte donc sur les questions FRED
seulement (1 400 questions résolues, 162 séries) ; le critère et la décision ne changent pas.

## Précisions techniques (écrites avant tout calcul)
- Questions : lots registre/forecastbench/questions-*.jsonl.gz du 2026-06-21 au 2026-11-22, source fred ou dbnomics ;
  issues dans resolutions-*.jsonl.gz (resolved vrai, resolved_to 0 ou 1), par (identifiant, date de résolution).
- Données (serveur, collecte_series_fb.py) : FRED par fredgraph.csv (comme collecte_fred.py), DBnomics par son API
  publique ; valeurs depuis le 2010-01-01 ; registre/forecastbench/series.csv.gz (source, id, jour, valeur).
- Pour chaque question : historique = valeurs datées au plus tard du jour de gel (freeze_datetime) ; dernière valeur
  connue = la dernière de cet historique ; pas = fréquence propre de la série (écart médian entre dates) ; longueur de
  prévision = nombre de pas entre la dernière date connue et la date de résolution (arrondi au supérieur, au moins 1) ;
  contexte = 512 derniers points (moins si la série est plus courte, au moins 30, sinon question écartée pour tous).
- Modèles : comme l'essai des prix (Chronos-Bolt Small, quantiles 0,1 à 0,9 ; TimesFM 2.5, tête de quantiles continue,
  contexte 512, horizon maximal porté à la plus longue prévision demandée) ; probabilité = 1 − F(dernière valeur),
  même interpolation, bornée à [0,001 ; 0,999].
- Comparateur : sur l'historique jusqu'au gel, part des couples (t, t + même nombre de pas) où la valeur a monté
  (strictement) ; bornée à [0,001 ; 0,999] ; au moins 30 couples, sinon question écartée pour tous.
- Brier = (p − issue)² ; δ = moyenne par question de Brier(modèle) − Brier(comparateur) ; rééchantillonnage par
  identifiant de série (blocs), 2 000 tirages, graine 20261211, IC à 95 %, p = part des tirages ≥ 0 ; Holm sur les deux.
- Programme : mise_au_point/modeles_fondation_series.py ; résultat : registre/modeles-fondation-series.json.
