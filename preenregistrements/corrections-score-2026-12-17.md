# Corrections et amélioration du score (préenregistrement, 2026-12-17)

Validé par l'auteur le 2026-12-17 à 18 h 47 (« Je valide tout »), seuil de la partie C laissé au choix de Claude.
Né du diagnostic du 17/12 (claude/diagnostic-pertes-briques-2026-12-17.md ; decisions.json). Le bot poste sur
FutureEval sans y participer officiellement ; l'engagement officiel attend le critère de la partie C.

## Partie A — corrections (réparations, pas un test de méthode)
1. Reconnaissance par les briques déjà validées :
   - « BTC_USD » et les écritures avec souligné ;
   - deux actifs cités quand l'un n'apparaît que dans une parenthèse ou une précision
     (« (NYSE/Nasdaq early-close session) ») ;
   - forme « close below X during <mois> » ;
   - inflation de Tokyo, quel que soit l'ordre des mots.
2. Probabilité réellement postée : le journal garde la valeur finale (après briques et juge) ; l'autopsie, le score
   interne et le tableau la lisent.
3. Brent du 14/12 : établir pourquoi la brique n'a rien servi ; constat seulement.

Contrôles fixés d'avance (une correction passe s'ils passent tous) :
- les titres ratés du diagnostic sont reconnus ;
- non-régression : sur tous les titres des journaux et des corpus de calibrage, aucune reconnaissance existante ne
  change en dehors des cas visés (liste des changements publiée) ;
- relecture par un agent indépendant ; suite complète au vert ;
- le tableau est recalculé avec les vraies valeurs postées et publié tel quel.

## Partie B — garde-fou permanent
Chaque semaine, revue Metaculus en lecture seule : la valeur postée sur Metaculus est comparée à la valeur finale du
journal ; un écart de plus de 0,005 sur une question déclenche une alerte et un signalement, jamais de correction
automatique.

## Partie C — score
- Aucun réglage appris sur les données Metaculus. Résultats d'entreprise (BPA) et Fed (votes dissidents) : chacun son
  préenregistrement, mesuré sur des données extérieures.
- Critère d'engagement officiel (choisi par Claude à la demande de l'auteur) : parties A et B faites ; puis, sur les
  questions notées dont la prévision est postérieure aux corrections, AU MOINS 30 questions oui/non résolues, et à la
  fois :
  1. taux de réussite des oui/non d'au moins 70 % (seuil de l'auteur) ;
  2. score de pair moyen (spot) au-dessus de 0 sur toutes les questions notées de la même période.
  Les deux sont lus une fois, au premier relevé où les 30 questions sont atteintes, et publiés tels quels. Si le
  critère n'est pas atteint : pas d'engagement, et un nouveau relevé seulement après de nouvelles corrections
  documentées.
