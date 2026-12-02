# Procédure « taux de base par famille et par horizon » (préenregistrement, 2026-12-02, 9 h 20)

Décision de l'auteur (9 h 16 : « Oui ») : étape 1 de la famille 2 du plan des fiches de procédure. Écrit avant tout
calcul ; aucune issue regardée par famille ni par horizon avant ce texte. Aucun modèle, aucun coût.

## Observation qui motive l'essai
Les questions de la famille 2 qui arrivent au bot (rencontres, maintien, conflit, sport ; un tiers du flux) sont à
horizon court et les briques ne s'y déclenchent pas (2 sur 9 en 4 jours). Le bot finit souvent près d'un taux de base
bas après toute sa chaîne. Hypothèse (auteur, 2 décembre) : à chaque famille son raisonnement ; la formulation forme
le point de départ.

## Données
`registre/jugement-questions.jsonl` : 5 841 lignes de questions résolues (ForecastBench, CC BY-SA 4.0 : polymarket,
manifold, metaculus, infer), titre, horizon (jours), jeu, issue. Une question par (source, id) : sa première
apparition. **Mise au point** : jeux antérieurs au 2026-01-01. **Test** : jeux 2026, questions absentes de la mise au
point. Un seul passage.

## Procédure (fixée ici, aucun réglage)
- Famille : première famille de `familles_situation.familles(titre)` ; sinon « sans ».
- Horizon en tranches : ≤ 14 j, 15-60, 61-180, 181-365, > 365, inconnu.
- Prévision = part de oui de la case (famille × tranche) dans la mise au point, rétrécie vers la part de la famille,
  elle-même rétrécie vers la part globale : p = (oui + 20·p_parent) / (n + 20) à chaque niveau ; bornée à [0,02 ; 0,98].
- Référence : part de oui globale de la mise au point par source (constante par source).
  Seconde référence descriptive : part de oui de la famille seule (sans horizon).

## Critère
Perte logarithmique sur le test, procédure contre référence, écart apparié avec intervalle bootstrap à 95 %
(2 000 tirages, graine 20261202) :
1. **Principal** : questions de la famille 2 (conflit_escalade, accord_conflit, maintien, rencontre,
   accord_general, sport, distinction_classement) : écart < 0 et borne haute de l'intervalle < 0.
2. **Confirmation** : toutes les questions du test, écart < 0.
Si 1 et 2 tiennent : la procédure peut servir de point de départ (prior) au rôle unique du modèle prévu pour la
famille 2 (« le fait est-il annoncé, daté, confirmé ? ») ; branchement en ombre seulement, décision de l'auteur.
Rapporté aussi par source et par famille (descriptif).

## Limites déclarées
Le corpus est surtout fait de marchés (Polymarket) ; les questions du tournoi Metaculus du bot sont plus variées et à
horizon plus court. Le biais des rédacteurs varie dans le temps (règle du questionneur) : la mise au point est
antérieure au test. Conflit d'intérêts : procédure écrite par un modèle d'Anthropic.

## Passage 1 (2026-12-02, 8 h 16 UTC) : erreur de mesure prouvée, résultat invalide
Critère formellement atteint (famille 2 : −0,220, IC [−0,272 ; −0,173] ; tout : −0,179), **mais la mesure est
fausse** : part de oui 6,7 % en mise au point contre 38,7 % au test. Les deux pertes (0,79 et 1,01 sur la famille 2)
sont pires qu'une pièce à 0,5 (0,693). Cause : **biais de survie à la résolution**. Le corpus ne garde que les
questions déjà résolues ; pour les jeux récents, les « oui » se résolvent tôt (l'événement arrive) tandis que les
« non » attendent l'échéance. Les questions 2026 encore ouvertes sont surtout des « non » à venir.

## Amendement 1 (2026-12-02, 9 h 25) : cohortes complètes, un seul nouveau passage
Erreur de mesure prouvée ci-dessus : nouveau passage unique autorisé par la règle. La procédure, la référence, les
tranches, le rétrécissement (K = 20) et le critère sont **inchangés**. Seule la sélection change :
- ne garder que les questions dont l'horizon est connu et dont l'échéance (jeu + horizon) tombe au plus tard le
  2026-11-01 (un mois avant l'extraction du corpus, le 2026-12-01) : pour elles, oui et non sont tous résolus ;
- même séparation (jeux 2025 et avant / jeux 2026).
Les résultats par famille du passage 1 ont été vus ; rien n'est réglé sur eux (aucun paramètre libre).

## Passage 2, unique après amendement (2026-12-02, 8 h 17 UTC ; `registre/banc-taux-famille-horizon.json`)
Mise au point 990 questions (14,5 % de oui), test 942 (29,7 % de oui).
- Famille 2 (358) : procédure 0,672 contre référence 0,695 ; écart −0,023, IC [−0,052 ; +0,006] : **non significatif**.
- Tout le test : 0,701 contre 0,695 (+0,006) : la procédure ne fait pas mieux.
**Critère non atteint.** La procédure ne fait guère mieux qu'une pièce (0,693). Même en cohortes complètes, la part
de oui double entre les jeux 2025 et 2026 : le biais des rédacteurs bouge plus que ce que la famille et l'horizon
expliquent. Un taux de base appris sur le passé ne suffit pas de point de départ. Rien n'entre dans le bot.
