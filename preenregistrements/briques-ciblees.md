# Préenregistrement — briques de recherche : les sources ciblées sont-elles plus utiles ?

Écrit le 2026-12-06, avant toute donnée (les briques entrent en service la nuit du 6 au 7 décembre 2026).
Validation de l'auteur à obtenir avant le calcul. Un seul passage, pas de reprise.

## Question

Sur la page de recherche, les résultats venant des sources de la brique (étiquette « ciblée ») sont-ils plus souvent
jugés utiles que les autres (bloc « large ») ?

## Données

- Les notes oui / non de jugements.jsonl (privé), datées à partir du 2026-12-07, qui portent le champ `bloc`
  (« ciblee » ou « large »). Les notes « je ne sais pas » sont écartées.
- Trois cas séparés, jamais additionnés : recherche par mots (origine libre ou nuage), mode question, fil de notation.

## Quand calculer

Pas avant le 2027-01-04, et seulement si un cas a au moins 100 notes dans chaque bloc, réparties sur au moins
15 requêtes différentes. Un cas qui n'atteint pas ce seuil n'est pas calculé.

## Mesure

- Pour chaque cas : part de « oui » dans le bloc ciblé moins part de « oui » dans le bloc large.
- Comparaison à rang égal pour neutraliser l'effet de la position (les ciblés sont montrés en premier) : on ne garde
  que les notes données aux rangs 1 à 20, et on compare les deux blocs à l'intérieur de chaque tranche de 5 rangs
  (moyenne des écarts par tranche, pondérée par le nombre de notes de la tranche ; une tranche sans note dans l'un des
  blocs est écartée).
- Intervalle à 95 % par rééchantillonnage des REQUÊTES (bootstrap, 2 000 tirages, graine 20261206).

## Décision fixée d'avance

- Borne basse de l'intervalle au-dessus de 0 : les briques aident, on les garde.
- Borne haute en dessous de 0 : les briques nuisent ; on les retire (l'étiquette reste affichée, sans réordonner).
- Intervalle qui contient 0 : pas de conclusion. On garde le réglage actuel et on note le résultat tel quel.

## Limites connues

- L'auteur voit l'étiquette « ciblée » avant de noter : elle peut influencer sa note. Ce biais n'est pas corrigé ici.
- Avec environ 88 % de « oui », un écart réel peut rester invisible.
