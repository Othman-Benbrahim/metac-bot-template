# Essai « Chronos-2 réentraîné pour l'agitation » (étape 2)

Validé par l'auteur le 2026-12-11 à 23 h 51 (« Je valide »). Suite de l'étape 1 (preenregistrements/chronos3-agitation.md),
dont la décision prévoyait cette étape.

**Question** : un Chronos-2 réentraîné sur nos séries donne-t-il une meilleure agitation que Chronos-3, qui est maintenant
en service dans la brique ?

**Pourquoi Chronos-2** : Chronos-3 ne peut pas être réentraîné (sa bibliothèque le refuse). Chronos-2 peut l'être
(120 millions de paramètres, licence Apache 2.0).

**Deux bras**
1. Chronos-2 tel quel, sans réentraînement. Il sert de repère, pour séparer l'effet du modèle de l'effet du
   réentraînement.
2. Chronos-2 réentraîné sur nos séries quotidiennes de marché (NASDAQ, S&P 500, Dow Jones, Nikkei, bitcoin, éther,
   pétrole WTI et Brent, taux à 10 ans, or), avec seulement les données jusqu'au 31 octobre 2025.

**Coupure dans le temps** : Chronos-2 est sorti le 20 octobre 2025. On ignore jusqu'où vont ses données d'entraînement,
mais elles ne vont pas au-delà de cette date. Le test commence donc aux départs du 3 novembre 2025. Ni le modèle d'origine
ni le réentraînement n'ont vu la période testée.

**Questions et mesure** : le même banc que l'étape 1 (NASDAQ, Nikkei, bitcoin, éther ; 7, 30 et 90 jours ; seuils ±2, 5,
10, 20 % ; un départ par semaine), avec la même perte logarithmique. L'agitation est lue de la même façon : la
demi-largeur entre les quantiles 16 % et 84 %. Seule l'agitation change dans la brique.

**Le tenant du titre** : la brique avec l'agitation de Chronos-3, sur les mêmes questions.

**Critère, fixé d'avance** : un bras bat le tenant si δ < 0, si la borne haute de l'intervalle à 95 % est sous 0 (blocs
mensuels, 2 000 tirages, graine 20261211) et si le p de Holm est sous 0,05 sur les deux bras.

**Décision, fixée d'avance**
- Un bras gagne : le meilleur des bras gagnants devient candidat pour remplacer Chronos-3 dans la brique, par la
  procédure habituelle (accord de l'auteur, relecture indépendante, suite complète, export ONNX).
- Aucun ne gagne : Chronos-3 reste en place et on ferme le dossier du réentraînement.

**Conditions** : une seule passe, gratuite, dans l'espace de travail. Jamais de données Metaculus, et rien n'entre dans
le bot.

**Limite connue** : avec cette coupure, il y a environ deux fois moins de départs qu'à l'étape 1 (13 mois au lieu de 22).
Les questions à 90 jours s'arrêtent aux départs de septembre 2026.

## Précisions techniques (écrites le 2026-12-12 vers 0 h 30, avant tout calcul de score ; elles ne changent pas la procédure)
- Environnement à part de l'espace de travail (torch 2.9.1, transformers 5.27.1, chronos-forecasting 3.0.0) ; poids
  amazon/chronos-2 (Chronos2Pipeline, quantiles 0,01 à 0,99) et amazon/chronos-3-small.
- Or : le cours quotidien n'est lisible que sur le serveur (clé Twelve Data) ; dans l'espace de travail seule la série
  mensuelle existe, ce n'est pas une série quotidienne → l'or est écarté du réentraînement (constat avant tout calcul).
  Séries d'entraînement : micro_boursieres.CIBLES par micro_boursieres.cours_cible, valeurs jusqu'au 2025-10-31 inclus,
  séries quotidiennes d'au moins 1 000 valeurs, histoire entière.
- Réentraînement : Chronos2Pipeline.fit avec les réglages par défaut de la bibliothèque (réentraînement complet,
  taux d'apprentissage 1e-6, 1 000 pas), sauf le lot : 16 séries au lieu de 256, car la machine n'a que 7 Go de mémoire
  (un lot de 64 a été tué faute de mémoire ; un essai de vitesse sur des séries synthétiques, sans score, donne 4,6 s par
  pas au lot de 16). prediction_length 64, context_length 512 (le contexte des bras), graine torch 20261211. Pas de
  jeu de validation.
- Lecture de l'agitation pour les trois modèles : comme l'étape 1 (mise_au_point/chronos3_agitation.py, bras « seul ») :
  512 dernières clôtures, `predict` avec `cross_learning=False`, un appel par (actif, horizon) à la longueur la plus
  longue du lot, quantiles 16 % et 84 % du prix interpolés au pas de l'issue, σ = (ln q84 − ln q16) / 2 / √t.
  Brique : chronos3_agitation.proba (même calcul que l'étape 1, seule la volatilité remplacée).
- Départs : premier jour coté de chaque semaine ISO à partir du 2025-11-03 ; issue par marches_largeur.issues ; départs
  dont l'échéance dépasse la dernière donnée exclus. Une question n'entre que si les trois modèles donnent une
  probabilité.
- δ = moyenne par question de perte(bras) − perte(tenant) ; blocs = mois du départ ; 2 000 tirages ; graine 20261211 ;
  IC à 95 % ; p = part des tirages ≥ 0 ; Holm sur les deux bras. Si les deux bras gagnent, « le meilleur » = le δ le
  plus bas.
- Programme : mise_au_point/chronos2_reentraine_agitation.py ; résultat : registre/chronos2-reentraine-agitation.json.
