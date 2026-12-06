# Liste quotidienne des « questions probables » : mesure prospective sur ForecastBench (préenregistrement)

Écrit le 2026-12-06 à 20 h 40 (heure de Paris), AVANT la première liste et avant tout calcul. Piste 1 des « six pistes »
(décision de l'auteur du 2026-12-05, 21 h 24 ; ordre validé à 21 h 27 ; lancement validé le 2026-12-06, 20 h 06).

## La liste
Chaque nuit, `questions_probables.py` écrit `registre/questions-probables/<jour>.json` (public : seulement des noms de
sujets, des dates, des comptes ; aucun titre d'article, aucune cote). Une ligne = un sujet qui a l'air d'une question :
- un moment du registre dans les 30 jours (issue datée, source qui tranchera connue), et/ou
- un sujet de la carte ou du calendrier en pic d'attention (`attention.py`).
Score = 1 par condition remplie ; au plus 60 sujets ; les mots-clés de chaque sujet sont enregistrés avec la liste.
Les listes ne sont jamais réécrites après leur jour.

## Données de la mesure
Les jeux ForecastBench archivés (`registre/forecastbench/`) dont la date est **postérieure au 2026-12-07** : questions
Polymarket, Kalshi, Manifold et INFER (jamais Metaculus). Les questions des jeux déjà archivés ne servent pas.

## Correspondance (fixée maintenant)
Une question est « anticipée » par une liste si un mot-clé d'un sujet de la liste figure dans son titre (règle
`calendrier_echeances.correspond` : sans casse ; pour une élection, mots distinctifs de plus de 4 lettres hors termes
génériques ; mots génériques des thèmes écartés par `attention.utiles`).

## Comparaison
- **Fraîche** : l'union des listes des 7 jours qui précèdent la date du jeu.
- **Témoin** : l'union des listes des jours 28 à 34 avant la date du jeu (même taille de fenêtre). Il mesure ce qu'apporte
  la fraîcheur de la liste, au-delà des sujets permanents (Fed, Ukraine…).
- Écart = part anticipée (fraîche) − part anticipée (témoin), par question.

## Critère (écrit avant le calcul)
- Calcul quand au moins **4 jeux** postérieurs au 2026-12-07 ont été archivés ET que des listes existent pour les deux
  fenêtres de chacun (premier calcul possible vers début février 2027).
- Intervalle à 95 % par rééchantillonnage des questions (2 000 tirages, graine 20261206).
- **Réussite** si l'écart est d'au moins 2 points ET si la borne basse est au-dessus de 0.
- Rapporté aussi : part anticipée absolue, taille moyenne des listes (une liste de mille sujets « anticipe » tout),
  part par plateforme, part par raison (moment seul, pic seul, les deux).

## Décision prévue
- Réussite : la liste devient la première vue de la section Briques et sert à préparer les briques de recherche (sources
  ciblées) avant les questions.
- Échec : la liste reste affichée comme simple aide ; on revoit la règle (nouveau préenregistrement), sans réglage sur
  les mêmes jeux.

Un seul passage, résultat rapporté tel quel dans `registre/questions-probables-mesure.json`.
