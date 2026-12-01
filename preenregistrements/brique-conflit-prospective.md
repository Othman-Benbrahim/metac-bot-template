# Brique « conflit pays-mois » en conditions réelles (préenregistrement, 2026-12-02, 1 h)

Décision de l'auteur (2026-12-02, 0 h 42 puis 0 h 44) : la brique validée par le banc (preenregistrements/
conflit-pays-mois.md : critère principal atteint) est mise à l'épreuve EN OMBRE, sur la carte de lecteur-local, plutôt
que branchée sur ce que poste le bot. Raison : aucune des 249 questions Metaculus vues par le bot ne porte sur des morts
de conflit par pays ; une ombre dans le bot resterait muette.

## Modèle (fixé ici)
- **Régression logistique** du banc (L : Brier 0,0355 contre 0,0339 pour le gradient boosting G, modèle principal du
  banc). Écart déclaré : L est retenue parce qu'elle s'exécute sans bibliothèque supplémentaire dans le dépôt
  (coefficients dans `registre/brique-conflit/modele.json`) ; L battait aussi la matrice d'enchaînements au banc.
- Apprise UNE fois sur l'UCDP définitif 1989-2025 (toutes les années), mêmes variables. Pas de réapprentissage avant le
  verdict, sauf nouvelle version définitive de l'UCDP (nouveau préenregistrement).

## Prévisions
- Chaque mois, après la lecture des cartes UCDP : pour chaque pays de l'UCDP, probabilité d'au moins 25 morts au mois
  suivant le dernier mois publié. En temps réel, les mois 2026 viennent des événements candidats (révisables) :
  c'est la condition réelle mesurée. Journal append-only `registre/brique-conflit/previsions.jsonl` ; une prévision
  par mois d'information, jamais réécrite.
- Première prévision : depuis 2026-10 (vers 2026-11). Limite connue : le cumul candidat 2026 de septembre compte moins de
  pays (34) que les mois précédents ; les variables sur 3 et 12 mois peuvent en être sous-estimées.

## Notation et critère
- Quand le mois visé est publié (candidats), Brier de la brique, de la matrice d'enchaînements (apprise sur la même
  période) et de la persistance, sur tous les pays prévus.
- **Critère** : après 6 mois visés notés (environ 780 prévisions), Brier cumulé de la brique inférieur à celui de la
  matrice, intervalle à 95 % de la différence (bootstrap par pays, 2 000 tirages) entièrement sous 0.
- Atteint → la brique devient la référence des questions de violence par pays (taux de base), et une veille dans le
  bot (questions « pays, morts, seuil, délai ») est proposée à l'auteur, revue indépendante avant entrée.
- Non atteint → la matrice reste la référence.
Rien n'est posté sur Metaculus. Aucun coût (processeur seul).
