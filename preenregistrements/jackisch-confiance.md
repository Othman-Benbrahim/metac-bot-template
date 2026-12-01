# Règle de Jackisch : taux de base, jugement et confiance (préenregistrement, 2026-12-02, 0 h 50)

Décision de l'auteur (2026-12-02, 0 h 36) : « les deux » (test rapide sur données existantes ET banc neuf).
Source : A. Jackisch (pseudonyme, laboratoire de méthodologie du BND, à titre personnel), « From Outside View to
Intelligence Estimate », v1.23, Zenodo 24710093 (PDF fourni par l'auteur). Fiche : claude/veille-2026-12-02-tri.md.
Écrit avant tout calcul et avant tout appel de modèle pour ces essais.

## La règle
P = B + C × (I − B), B = taux de base (notre brique, vue extérieure), I = jugement du modèle SANS voir B (vue
intérieure), C ∈ [0, 1] = confiance analytique : moyenne de quatre notes de 0 à 100 (quantité de preuves, qualité des
preuves, expertise, prévisibilité du phénomène), divisée par 100. Variante en log-cotes (conseillée par l'auteur près
des extrêmes) : logit P = logit B + C × (logit I − logit B).

## Règles comparées (aucune n'est apprise)
- B : taux de base seul.
- I : jugement aveugle seul.
- FIXE_lin : B + 0,5 (I − B) ; FIXE_log : logit moyen à poids 0,5 (= notre « C_aveugle » du 17/11).
- VAR_lin : B + C (I − B) ; VAR_log : logit B + C (logit I − logit B). **VAR_log est la règle testée.**
Probabilités bornées à [0,01 ; 0,99] avant tout calcul.

## Essai 1, « rapide » (exploratoire, aucune décision)
- Données : `registre/banc-aveugle.jsonl` (131 questions ACLED « une fois », I = p_aveugle, déjà résolues ; elles ont
  déjà servi au test de FIXE_log le 17/11 : essai non neuf, d'où son statut exploratoire).
- C : noté après coup par gpt-5-mini (température 0,2) à partir du titre, des critères s'ils sont disponibles et de la
  raison donnée par le modèle aveugle (300 caractères). Le noteur ne voit ni B, ni p_aveugle, ni l'issue.
- Rapporté : perte log de chaque règle ; différences VAR_log − FIXE_log et VAR_log − B avec intervalle par blocs de jeu.
- Plafond : 0,50 $.

## Essai 2, « neuf » (décisionnel)
- Questions : ForecastBench, familles ACLED (« une fois », comme le banc aveugle), FRED et DBnomics, jeux postérieurs au
  2026-07-01, qu'AUCUN banc à modèle de langue n'a lues (tous les `registre/banc-*.jsonl` hors bancs d'indicateurs,
  banc aveugle compris, et `preenregistrements/silence-vus.txt`). Entrelacées par empreinte. Jusqu'à 300 questions.
- Une recherche bornée avant la date d'information (comme le banc aveugle), puis UN appel gpt-5-mini (température 0,2) :
  la consigne aveugle du 17/11 (sans B) demandant en même temps p ET les quatre notes de confiance. B est calculé par le
  code, jamais montré. Une question où le modèle dit connaître l'issue est exclue.
- **Critère principal** : perte log moyenne de VAR_log inférieure à celle de FIXE_log, intervalle à 95 % de la
  différence (bootstrap par blocs de jeu, 2 000 tirages, graine 20261202) entièrement sous 0.
- Secondaire (rapporté, sans effet) : VAR_log contre B ; résultat par famille ; corrélation entre C et l'erreur de I ;
  C moyen par famille (la prévisibilité varie-t-elle ?).
- Plafond : 3 $ (règle des tests à 2-3 $ au plus).

## Suite
- Critère atteint → proposition à l'auteur d'une ombre prospective dans le bot (C noté par le bras A aveugle), nouveau
  préenregistrement ; rien n'est posté sans décision datée de l'auteur.
- Non atteint → la confiance notée par le modèle ne sert pas de poids ; pas de nouvel essai sur ces données.
Un seul passage par essai ; relance seulement sur erreur de mesure prouvée, consignée ici avant.
Conflit d'intérêts déclaré : procédure rédigée par un modèle d'Anthropic ; le noteur et le juge sont des modèles
d'OpenAI (gpt-5-mini, Azure).
