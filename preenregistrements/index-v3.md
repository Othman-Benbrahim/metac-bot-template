# Index propre contre Keenable (préenregistrement, 2026-12-03, 8 h 50)

Décision de l'auteur (8 h 23 : « oui ») : la liste d'exclusion supprime pour de bon ce qu'elle attrape (aucune erreur
mesurée) ; la note « hors sujet » du modèle ne supprime rien et fait seulement descendre les titres suspects ; puis
on compare l'index à Keenable. Recherche filtrée par l'étiquette des articles, non des sites (auteur, 7 h 52).
Écrit avant le tirage des requêtes et tout calcul.

## Requêtes
- les questions du bot (journal) jamais jugées au premier banc : 18 ;
- 30 questions binaires ouvertes de Metaculus publiées depuis le 2026-11-19, jamais traitées par le bot, tirées au
  hasard (graine 20261219). Titre seul, jamais la prévision de la communauté.
(Le bot n'a pas tourné depuis le 2 décembre, 10 h 24 UTC : pas de question plus récente de son journal.)

## Index
Index du premier banc, **rafraîchi le jour même** par le même workflow (45 minutes de collecte au plus, ordre des
flux tiré au hasard, robots.txt respecté), nettoyé comme la version 2 (titres vides, doublons).
Le petit modèle donne à chaque titre son domaine le plus proche (18, descriptions v2) et une note « hors sujet »
(plus proche du hors-sujet que de tout domaine), et à chaque requête son domaine le plus proche.

## Moteurs (5 premiers résultats)
- **A2** : index v2 tel quel (BM25 sans dates ni nombres, filtre des entités nommées).
- **A3** : A2 sans les titres attrapés par la liste ; titres « hors sujet » placés après les autres.
- **A4** : A3, et parmi les titres non hors sujet, ceux du même domaine que la requête d'abord.
  A3 et A4 ne font que réordonner les mêmes candidats qu'A2.
- **K** : Keenable, même requête, même jour.

## Jugement et critère
Comme au premier banc (`index-prototype.md`) : un contrôleur indépendant voit pour chaque question la réunion des
résultats, mélangés, sans savoir de quel moteur ils viennent, et dit « utile pour prévoir cette question » ou non.
- **Critère principal (inchangé)** : l'index apporte quelque chose si le succès@5 du meilleur bras ≥ 0,8 × celui de
  Keenable, **ou** si sa complémentarité (résultat utile d'un domaine absent des 5 de Keenable) ≥ 15 %.
- Secondaires : A3 contre A2 (effet du nettoyage), A4 contre A3 (effet de l'étiquette) ; succès@5 et précision@5.
Un seul passage. Conflit d'intérêts : index, étiquetage, requêtes et contrôleur viennent d'un modèle d'Anthropic
(sauf le petit modèle). Limite : 48 questions ; un index de flux ne couvre que les dernières semaines.

## Résultat du passage unique (2026-12-03, 10 h 10 ; passage 47058651416 ; `registre/index-prototype/v3/resultat.json`)
Index rafraîchi : 32 492 titres ajoutés (156 570 au total, 146 017 après nettoyage ; 28 refus robots.txt respectés).
**22 questions au lieu de 48** : 18 du bot, et seulement 4 questions binaires ouvertes publiées depuis le 19 novembre
que le bot n'avait pas traitées. 271 résultats jugés à l'aveugle.
| Moteur | Succès@5 | Précision@5 | Complémentarité |
|---|---|---|---|
| A2 (index v2) | 45,5 % (10 / 22) | 25,0 % | 45,5 % |
| A3 (nettoyé) | 50,0 % (11 / 22) | 26,0 % | 45,5 % |
| A4 (nettoyé + étiquette) | 50,0 % (11 / 22) | 26,0 % | 40,9 % |
| Keenable | 100 % (22 / 22) | 84,4 % | — |
**Critère atteint par la complémentarité seulement** (comme au premier banc) ; le succès@5 reste loin de 0,8 ×
Keenable. Effets secondaires : le nettoyage change 13 résultats et gagne une question (+4,5 points, dans le bruit d'un
échantillon de 22) ; l'étiquette change 45 résultats sans rien gagner.
Lecture : le bruit et l'étiquetage ne sont pas ce qui sépare l'index de Keenable. L'écart tient à la **recherche
elle-même** (BM25 sur des titres seuls, sans le texte) et à la **couverture** (environ 500 sites, quelques semaines
de flux, contre le web entier en texte intégral). Les deux bancs donnent le même tableau : l'index trouve quelque
chose d'utile dans une question sur deux, souvent d'un site que Keenable n'a pas, mais il ne le remplace pas.
