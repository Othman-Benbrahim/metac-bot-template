# Rattraper VIEWS : trois candidats fixés d'avance (préenregistrement)

Écrit le 2026-12-13 vers 19 h 10, après le verdict de l'étalon (la brique ne tient pas : Brier 0,0469 contre 0,0303) et
avant tout calcul des candidats. **Validé par l'auteur le 2026-12-13 à 19 h 11** (« Oui, je valide »). Suite prévue par
preenregistrements/etalon-views.md (« ne tient pas : on étudie ce que VIEWS fait mieux »).

## Ce que VIEWS fait et pas nous (d'après sa documentation, pas d'après nos résultats)
Apprentissage sur la violence d'État elle-même ; modèles en arbres ; types de violence et contagion séparés.

## Candidats (fixés ici, aucun réglage après coup)
- **C1** : régression logistique (C = 1) ; les 9 variables de la brique recalculées sur la violence d'État (UCDP
  catégorie 1, voisins compris) + le total des trois types (mois t, somme 12 mois).
- **C2** : gradient boosting calibré du banc conflit pays-mois (HistGradientBoosting, max_iter 300, learning_rate 0,05,
  l2 1,0, graine 0 ; calibration isotone, cv = 3) sur les variables de C1.
- **C3** : C2 + violence entre groupes armés et contre les civils séparées (mois t, somme 12 mois) + total des voisins
  (mois t).

## Évaluation (identique à l'étalon, amendement option a)
Violence d'État, au moins 25 morts au mois T, janvier 2022 à décembre 2025, mêmes pays, apprentissage sur les cibles
connues jusqu'à décembre Y−2, VIEWS = publication dont les données s'arrêtent à T−1. La brique actuelle (variables du
total, réapprise sur la même cible) est recalculée à côté.
- Écart moyen (candidat − VIEWS) ; intervalle à **98,33 %** (Bonferroni, 3 candidats) par rééchantillonnage des pays,
  2 000 tirages, graine 20261213.
- « tient la route » si la borne haute est sous +0,002 ; « meilleure » si elle est sous 0 ; sinon « ne tient pas ».
- Rapportés : écart avec la brique actuelle et avec la persistance (même intervalle).
- Rapportés sans verdict : calibration par déciles ; Brier par groupe d'intensité des pays (moyenne mensuelle de violence
  d'État jusqu'à 2021 : calme, bas, moyen, haut).

## Décision
- Au moins un candidat tient la route : le meilleur (plus petit Brier parmi ceux qui tiennent) remplace la brique en
  ombre ; confirmation prospective sur 2026 quand l'UCDP définitif 2026 sortira (vers mi-2027), nouveau préenregistrement.
- Aucun : la brique reste ; VIEWS noté meilleur ; étape suivante proposée à l'auteur : données économiques et politiques.

## Limite dite d'avance
Le résultat 2022-2025 de la brique est connu ; les candidats sont fixés à partir de la seule documentation de VIEWS et ne
seront pas retouchés.
