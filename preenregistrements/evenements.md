# Reprises et événements dans les résultats de recherche (préenregistrement)

Écrit le 2026-12-07 à 19 h 45 (heure de Paris), AVANT le tirage des paires et avant toute réponse de l'auteur.
Accord de l'auteur à 19 h 20 (« Ces deux points m'intéressent »), d'après RSSMonster (docs/events.md).
Code : `evenements.py`.

## Ce qui est en service tout de suite (sans réglage)
- **Reprises** : deux titres dont les mots significatifs (minuscules, sans accents, sans le nom du site en fin de
  titre, sans mots vides) se recouvrent à 60 % ou plus (Jaccard) sont la même dépêche. Dans la page de recherche, les
  reprises sont REPLIÉES sous le premier résultat (« + n reprises »), dépliables : rien n'est retiré.
- **Sources indépendantes** d'un groupe : sites distincts, chaque grappe de reprises comptée une fois.

## Étalonnage du seuil des événements
- **Paires** : articles des 30 derniers jours (espace actualité) ayant un vecteur ; au plus 4 000 tirés au hasard
  (graine 20261208) ; paires de sites différents, dates à 1 jour au plus, pas des reprises, au moins un mot significatif
  commun. Six tranches de cosinus : [0,65 ; 0,70[, [0,70 ; 0,75[, [0,75 ; 0,80[, [0,80 ; 0,85[, [0,85 ; 0,90[,
  [0,90 ; 1] ; 5 paires tirées au hasard par tranche ; 30 paires mélangées, cosinus caché à l'auteur.
- **Question à l'auteur** : « Ces deux articles racontent-ils le même fait ? » : O, N ou ? (ne sait pas).
- **Règle** : seuil = le plus petit bord s parmi 0,65 / 0,70 / 0,75 / 0,80 / 0,85 / 0,90 tel que, parmi les paires de
  cosinus ≥ s (au moins 5, « ? » retirés), au moins 80 % soient jugées O. Si aucun bord ne l'atteint : pas de seuil,
  seules les reprises sont regroupées.
- **Événement** (une fois le seuil fixé) : un résultat rejoint le groupe dont la tête a un cosinus ≥ seuil avec lui,
  une date à 1 jour au plus et au moins un mot significatif commun. Repli dans la page comme pour les reprises.

## Mesure
Version E ajoutée au second banc de la recherche (voir `preenregistrements/recherche-hybride-2.md`, ajout du
2026-12-07 à 19 h 45). Un seul passage, aucune retouche du seuil après coup.
