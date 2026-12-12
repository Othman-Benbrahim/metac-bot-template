# Essai « point de départ quand une décision est programmée »

Validé par l'auteur le 2026-12-12 à 17 h 05 (« Oui »). Origine : deux questions résolues du tournoi ratées par le bras M
(Fed, Palisades) ; pour la Fed, le point de départ générique (12 %, questions semblables) a tiré la prévision vers le bas
alors que la question se jouait à une réunion programmée. L'auteur (17 h 03) : « si la date est fixée d'avance, on aurait
dû le prévoir ». Les questions Metaculus ne servent ni au réglage ni à la mesure.

- Questions : 60 questions ForecastBench résolues (Polymarket, Manifold, INFER, jamais Metaculus), tirées au hasard
  parmi celles dont la période contient une décision de notre calendrier.
- Deux versions du bras M :
  1. comme aujourd'hui, en partant du taux des questions semblables ;
  2. en partant de l'avis du modèle seul, puisque la question se joue à une date connue.
- Critère, fixé d'avance : la version 2 gagne si sa perte est plus basse, avec un intervalle à 95 % sous 0.
- Décision : si elle gagne, le bot l'applique quand une décision du calendrier tombe dans la période, avec la procédure
  habituelle (relecture, tests).
- Coût : environ 2,5 $.

## Précisions techniques (écrites le 2026-12-12 vers 17 h 15, avant toute donnée ; elles ne changent pas la procédure)
- Questions : `moments.questions_fb()` (jugement-questions.jsonl, Polymarket, Manifold, INFER), issue 0 ou 1, cohorte
  complète (`banc_jugement.cohorte_complete`) ; « décision du calendrier dans la période » = règle préenregistrée de
  `moments.au_registre` (moment daté entre le jeu et la résolution, mot-clé dans le titre ; moments des sources qui ont
  un historique, comme la mesure du 6/12). Ordre fixé par l'empreinte de l'identifiant (`banc_jugement_alphabet.rang`) ;
  on prend les 60 premières questions où les deux versions donnent une probabilité.
- Entrées identiques à celles du banc du bras M (`banc_jugement_alphabet`) : question, critères et contexte du jeu
  ForecastBench (jamais la valeur de marché au gel), recherche bornée avant la date du jeu, gelée par question
  (`trace_recherche.chercher_fige`), modèle azure_ai/gpt-5-mini, température 0,2.
- Version 1 : point de départ p_S (questions semblables, `banc_jugement.calculer`, comme `bras_m.semblables` du bot),
  puis notes puis jugement final (`banc_jugement_alphabet.consigne_notes` et `consigne_finale`).
- Version 2 : d'abord l'avis du modèle seul (consigne du bras A du banc SANS la ligne du taux de base, comme le bras A du
  bot qui ne le reçoit pas), puis notes et jugement final avec ce point de départ ; dans ces deux consignes, « taux de
  base » est remplacé par « point de départ (avis du modèle seul : la question se joue à une date de décision programmée,
  connue d'avance) ».
- Exclusion : une question où le modèle déclare connaître l'issue dans un des appels sort du critère (comme le banc).
- Mesure : perte log (probabilités bornées à [0,01 ; 0,99]) ; δ = moyenne de perte(version 2) − perte(version 1) ;
  2 000 tirages des questions avec remise, graine 20261212 ; IC 95 % par percentiles ; gagne si δ < 0 et la borne haute
  < 0.
- Budget plafonné à 3 $ ; si le plafond arrête l'essai avant 60 questions, le critère est jugé sur les questions faites,
  et le nombre est rapporté.
- Limite connue : le taux des questions semblables de la version 1 est calculé, comme dans le bot, sur un historique
  qui contient aussi des questions Metaculus résolues ; la version 2 n'en dépend pas.
- Programme : banc_depart_moment.py (tâche serveur banc_depart_moment) ; résultat : registre/banc-depart-moment.json.
