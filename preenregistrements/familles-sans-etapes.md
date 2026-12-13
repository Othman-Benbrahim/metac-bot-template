# Mesure « familles sans étapes programmées » (forme réduite du plan des fiches de procédure)

Validé par l'auteur le 2026-12-13 à 6 h 52 (« Ok, je valide, fais tes tests, s'ils passent on l'applique, sinon on
vire »), sur la proposition : « mesurer d'abord si les familles sans étapes programmées perdent ; construire seulement
là où elles perdent ». Plan d'origine : claude/plan-fiches-procedure-2026-12-02.md. Écrit avant toute donnée.

## Question
Dans les familles de questions qui n'ont pas d'étapes programmées propres, le jugement du bras M (ce que le bot poste)
fait-il PIRE que le point de départ mécanique (taux des questions semblables, p_S) ? Si oui dans une famille, une
procédure programmée y a de la marge : on construit sa fiche. Sinon, rien à construire : on retire du registre.

## Groupes (première famille de `familles_situation.familles(titre)`)
1. conflit : conflit_escalade
2. accords et rencontres : accord_conflit, accord_general, rencontre
3. élections et maintien : election, maintien
4. procédures : procedure_legislative, justice, autorisation_reglementaire, action_executive
5. technologie et entreprises : technologie_ia, entreprise

## Données
- Questions ForecastBench résolues de Polymarket, Manifold et INFER (`registre/jugement-questions.jsonl` ; jamais
  Metaculus), issue 0 ou 1, cohorte complète (`banc_jugement.cohorte_complete`), p_S calculé comme le bot.
- 25 questions par groupe, ordre fixé par l'empreinte de l'identifiant (`banc_jugement_alphabet.rang`).
- Entrées identiques au banc du bras M : question, critères et contexte du jeu ForecastBench (jamais la valeur gelée du
  marché), recherche bornée avant la date du jeu, gelée par question (`trace_recherche.chercher_fige`), modèle
  azure_ai/gpt-5-mini, température 0,2.
- Bras M comme le bot aujourd'hui : notes puis jugement final depuis p_S ; si une décision du calendrier tombe dans la
  période (règle de l'essai depart-moment), départ = avis du modèle seul (version 2 de cet essai).
- Exclusion : une question où le modèle déclare connaître l'issue sort du critère.

## Critère (fixé avant tout calcul)
- Perte log, probabilités bornées à [0,01 ; 0,99]. Pour chaque groupe : δ = moyenne de perte(M) − perte(p_S) ;
  2 000 tirages avec remise, graine 20261213 ; IC 95 % par percentiles ; correction de Holm sur les 5 groupes
  (p unilatéral par bootstrap : part des tirages où δ ≤ 0).
- **Le groupe « perd »** si δ > 0 et la correction de Holm le garde au seuil de 5 %.
- Décision : pour chaque groupe qui perd, construire sa fiche de procédure (étapes programmées, modèle limité à un rôle
  nommé), puis la mesurer par un préenregistrement avant toute mise en service. Aucun groupe ne perd : la décision du
  2 décembre est retirée du registre.

## Limites connues
- 25 questions par groupe : un écart modeste peut passer inaperçu ; c'est la règle de l'auteur (« s'ils ne passent
  pas, on vire »).
- p_S est calculé sur un historique qui contient aussi des questions Metaculus résolues (comme dans le bot).

## Coût et programme
- Plafond 3 $ ; si le plafond arrête l'essai, le critère est jugé sur les questions faites, et le nombre est rapporté.
- Programme : `banc_familles_etapes.py`, tâche serveur `banc_familles_etapes` ; résultat :
  `registre/banc-familles-etapes.json`.
