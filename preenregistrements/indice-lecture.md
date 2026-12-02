# L'indice mécanique aide-t-il le modèle à lire la question ? (préenregistrement, 2026-12-02, 9 h 55)

Décision de l'auteur (9 h 50 : « il faut passer ce banc quand même »). Principe de l'auteur (9 h 30) : la mécanique
pousse des éléments par correspondance pour faciliter le travail de l'IA, pas pour la remplacer. Écrit avant tout
appel au modèle.

## Questions et vérité
Les 526 questions Metaculus du test de `lecture-mecanique-distillation.md` (186 pour le seuil, 340 pour la date),
avec les étiquettes du contrôleur indépendant (`registre/reprise2-lecture-controleur.json`). Le petit modèle a été
figé avant ces questions ; il n'est pas modifié ici.

## Deux lectures par question, par le modèle du bot
gpt-5-mini (température 0,2), même consigne et mêmes conventions que le contrôleur, rend en JSON le seuil, le sens et
l'unité (questions du seuil) ou l'échéance (questions de la date) :
- **sans indice** : question, critères, contexte ;
- **avec indice** : la même chose, plus une ligne « Lecture mécanique (peut être fausse ; à vérifier dans le texte) :
  seuil probable X, sens S, unité U » ou « échéance probable D ». L'indice est le **premier choix du petit modèle
  sans abstention** (sens et unité du petit modèle), calculé et enregistré avant tout appel
  (`registre/indices-lecture.json`). Pas d'indice si la mécanique n'a aucun candidat.
Ordre des deux lectures tiré au hasard par question (graine 20261205). Plafond : 2 $.

## Critère
Par champ, exactitude contre le contrôleur (seuil à 0,5 % près, date à un jour près ; une valeur rendue là où le
contrôleur dit null compte comme fausse ; null rendu là où il y a une valeur compte comme faux) :
- **l'indice aide** si l'exactitude avec indice dépasse celle sans indice et que la borne basse de l'intervalle
  bootstrap à 95 % de l'écart apparié (2 000 tirages, graine 20261205) est > 0 ;
- **garde-fou** : sur les questions où l'indice est faux, l'exactitude avec indice ne doit pas baisser de plus de 5
  points par rapport à sans indice (sinon l'indice entraîne le modèle dans l'erreur).
Si les deux tiennent pour un champ, l'indice peut être poussé au modèle du bot pour ce champ (ombre d'abord, revue
indépendante, décision de l'auteur). Un seul passage.
Conflit d'intérêts déclaré : indice et contrôleur viennent d'un modèle d'Anthropic ; le lecteur est un modèle d'OpenAI.

## Résultat du passage unique (2026-12-02, 9 h 32 UTC ; `registre/banc-indice-lecture.json`, coût 0,98 $)
1 052 lectures, aucune erreur d'appel.
| Champ | Sans indice | Avec indice | Écart [IC 95 %] | Indice faux : sans → avec |
|---|---|---|---|---|
| seuil | 90,9 % | 82,8 % | −8,1 [−13,4 ; −3,2] | 82,4 % → 60,3 % (68) |
| sens | 81,7 % | 78,0 % | −3,8 [−10,2 ; +2,7] | 83,1 % → 57,6 % (59) |
| unité | 91,4 % | 83,9 % | −7,5 [−12,4 ; −2,7] | 82,3 % → 58,1 % (62) |
| échéance | 94,1 % | 94,1 % | 0,0 [−2,1 ; +1,8] | 63,9 % → 63,9 % (36) |
**Critère non atteint ; l'indice nuit.** Pour le seuil, le modèle suit l'indice même quand il est faux (−22 points
sur ces questions), malgré la mention « peut être fausse ». Pour l'échéance, l'indice ne change rien.
Constat à retenir : **le modèle du bot lit déjà mieux que la mécanique et le petit modèle** (seuil 91 %, échéance 94 %
contre le contrôleur). L'indice n'est pas poussé au bot.
