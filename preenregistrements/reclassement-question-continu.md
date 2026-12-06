# Préenregistrement permanent : apprentissage continu du classement en mode question (2026-12-06)

Demande de l'auteur du 2026-12-06, 7 h 52 : améliorer le traitement des questions de façon continue, par une
automatisation sur le serveur, dès qu'il y a assez de notes. Protocole fixé UNE fois ici ; chaque cycle l'applique
tel quel. Il ne touche que l'ordre des résultats de la page de recherche (mode question), jamais le bot.

## Données
Notes du mode question (`mode = question`, 1 ou 0 ; « je ne sais pas » exclu ; la dernière note d'un couple
question-lien l'emporte), qui portent leur « Pourquoi » (5 indices enregistrés au moment de la note : objets, famille,
sens, source, fraîcheur).

## Déclenchement
Chaque jour ; un cycle n'a lieu que si au moins 20 notes nouvelles sont arrivées depuis le cycle précédent.

## Découpage
Dans le temps : les questions sont rangées par la date de leur première note ; les 30 % les plus récentes forment le
test, les autres l'apprentissage. (On apprend sur le passé, on vérifie sur ce qui suit.)

## Comparaison
- Champion : les poids en service (au départ objets 2, famille 0,6, sens 2, source 1, fraîcheur 0,4).
- Challenger : régression logistique (scikit-learn, L2, C = 1) sur les 5 indices bruts de l'apprentissage ; ses
  coefficients deviennent les poids.
- Mesure : AUC par question de test ayant au moins un oui et un non ; écart apparié challenger − champion ;
  intervalle à 90 % par bootstrap (5 000 tirages, graine 20261206).

## Règle de remplacement
Le challenger remplace le champion seulement si la borne basse de l'intervalle à 90 % est > 0, avec au moins 10
questions de test mesurables. Sinon, rien ne change. Un remplacement n'est jamais annulé à la main sans décision de
l'auteur ; le cycle suivant peut le remplacer à son tour selon la même règle.

## Traçabilité, confidentialité
Chaque cycle écrit une ligne de chiffres dans `registre/apprentissage-question.jsonl` (nombres de notes et de
questions, poids, AUC, écart, intervalle, décision ; aucune question, aucun lien). Les poids en service restent sur
le serveur (`~/alphabet/recherche/poids-question.json`). Coût : 0.

## Limites connues
Les poids ne corrigent pas le DÉCOUPAGE (noms lus, filtres) : cela passe par les pastilles corrigées par l'auteur et
par les résultats d'exploration, à analyser à part. Plusieurs cycles successifs multiplient les comparaisons : un
remplacement isolé reste à lire avec prudence, d'où la règle stricte (borne basse > 0) et le seuil de 10 questions.
