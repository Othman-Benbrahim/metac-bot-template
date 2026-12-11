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
