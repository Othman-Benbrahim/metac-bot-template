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

## Résultats de la partie A et mise en place de B (2026-12-17, soir)
- **Relecture indépendante** : « pas prêt » au premier passage (la règle des parenthèses faisait prendre le bitcoin pour
  « Strategy (MSTR) … bitcoin » ; accords et escalade lus à tort ; passage de minuit) ; corrigé ; « prêt » au second.
  Suite complète : 1481 réussis, 10 ignorés.
- **Non-régression (A1)**, 180 968 titres (journaux, corpus de calibrage, ForecastBench ; balayage du relecteur :
  186 489 titres du registre). Changements de reconnaissance, publiés tels quels :
  1. « Tokyo 23-ward CPI excluding fresh food ("core") » → reconnu (visé) ;
  2. « Deribit BTC_USD index settlement price » (2 titres) → bitcoin (visé) ;
  3. « S&P 500 close above 7,000 … (NYSE/Nasdaq early-close session) » → S&P 500 (visé) ;
  4. « srf_btc_liquidity_chart » → bitcoin (identifiant technique, pas une question ; sans effet) ;
  5. titre d'article « … Nvidia H200 … (NVDA:NASDAQ) » → NVDA (non visé ; jugé correct par les deux relectures).
  Aucun autre changement.
- **« close below X during <mois> »** : pas de changement de mots-clés. Dans le bot, la forme est lue par le modèle
  depuis le 11/12 (lecture_enonce.py) et l'actif était déjà repéré ; la lecture par mots-clés ne sert qu'aux bancs hors
  ligne. Point ouvert : vérifier la lecture d'une fenêtre qui commence plus tard.
- **A2** : valeur_postee.py (trace des étapes, puis juge ; accords et escalade non lus ; tolérance du passage de
  minuit). Concordance avec Metaculus : 39 questions oui/non sur 39. Lus par l'autopsie (refaite si la valeur diffère :
  Trump-Poutine), le score interne et le tableau public. Tableau recalculé : 36 oui/non résolues, réussite 66,7 %,
  Brier 0,224, score de référence moyen 3,0 (affichés avant : 69 %, 0,199, 14,6).
- **A3 (Brent du 14/12)** : à l'heure de la passe (10 h 13 UTC), le dernier prix FRED du Brent datait du 8 décembre
  (6 jours) ; la brique refuse au-delà de 5 jours. Retard de publication de FRED, pas une erreur de code. Rien changé.
- **B** : revue chaque lundi (5 h 43 UTC), contrôle `controle_valeur_postee.py` ; aujourd'hui 39 comparées, 0 écart.
