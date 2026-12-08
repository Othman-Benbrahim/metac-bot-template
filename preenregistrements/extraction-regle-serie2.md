# Lecture par règle des décisions de banques centrales — série 2 (préenregistrement)

Écrit le 2026-12-08 à 23 h 05 (heure de Paris), validé par l'auteur à 23 h 00 sur le texte envoyé à 22 h 58, AVANT
toute exécution sur les décisions ci-dessous.

## Contexte
Série 1 (`extraction-communiques.md`, résultat `registre/extraction-communiques.json`) : Qwen3 4 B sur le téléphone,
10 justes et 2 fausses acceptées sur 20 ; critères non remplis. Les 5 fiches fausses acceptées (4 B et 1,7 B) venaient
d'une vérification trop lâche (borne basse de la fourchette de la Fed acceptée). Une lecture par règle
(`mise_au_point/extraction_regle.py`) a ensuite été mise au point sur ces 20 communiqués déjà utilisés : 19 justes,
0 fausse, 1 sans réponse (trait d'union insécable de la Fed, corrigé avant ce préenregistrement).

## Population
Les **33 décisions de `registre/extraction-population.csv` jamais utilisées** (absentes de
`registre/extraction-tirage.csv`) : BCE 10, Banque d'Angleterre 10, Fed 7, Banque du Canada 6. Toutes, sans tirage.

## Méthode
La règle telle qu'elle est dans le commit qui introduit ce préenregistrement, sans modification ensuite. Un seul passage
sur le serveur (tâche `extraction_regle_serie2`). Textes en mémoire seulement ; journal et registre ne contiennent que
les verdicts. Vérité : les mêmes tableaux officiels, avec la même règle (`extraction-communiques.md`, ajout de 20 h 40).

## Critères (écrits avant le calcul)
1. **Sûreté** : aucune réponse fausse (décision, variation ou taux différents de la vérité).
2. **Utilité** : au moins **30 justes sur 33** ; « sans réponse » et page illisible comptent comme non-justes.

Les deux remplis → pour les pages qui tranchent de ces quatre banques, la notification dit « la banque a décidé X »
quand la règle répond ; sinon, la notification actuelle. Sinon, rien n'est branché.

Le modèle du téléphone n'est pas mesuré ici ; un rôle de secours pour les « sans réponse » demanderait sa propre série.

**Bonus hors critères** : la décision de la Fed du 2026-12-09, rapportée à part.

Résultat : `registre/extraction-regle-serie2.json`.
