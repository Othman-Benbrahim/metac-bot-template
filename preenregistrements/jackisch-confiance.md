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

## Résultats (2026-12-02)
**Essai 1, rapide (exploratoire)** — 131 questions ACLED, 0,13 $. Perte log : B 0,516 ; I 0,510 ; FIXE_log 0,505 ;
VAR_log 0,504. VAR_log − FIXE_log = −0,0016, IC [−0,011 ; 0,001]. C noté après coup presque constant (médiane 0,31,
écart-type 0,07) et sans lien avec l'erreur de I (corrélation −0,01).

**Essai 2, neuf (décisionnel)** — run 46775327032, 0,69 $. **Dispositif non tenu** : 148 questions candidates jamais
lues (les autres jeux avaient déjà servi à d'autres bancs ; le jeu du 2026-11-22 était indisponible), dont 98 sans taux
de base calculable ; restent **50 questions ACLED d'un seul jeu** (2026-11-08), au lieu de 300 sur trois familles.
L'intervalle par blocs de jeu est dégénéré (un seul bloc). Ce n'est pas une erreur de mesure : pas de relance.
- Perte log : B 0,639 ; FIXE_lin 0,645 ; FIXE_log 0,657 ; VAR_lin 0,663 ; VAR_log 0,680 ; I 0,722.
- **Critère non atteint** (VAR_log pire que FIXE_log de +0,023, et pire que B de +0,042).
- Corrélation entre C et l'erreur de I : **+0,52** : plus le modèle se dit confiant, plus il se trompe ; la confiance
  qu'il déclare va dans le mauvais sens pour servir de poids.
**Lecture commune.** Sur ces données, la confiance notée par gpt-5-mini (après coup ou en même temps que le jugement)
n'aide pas à doser l'écart au taux de base : nulle au premier essai, à rebours au second. La règle de Jackisch n'est pas
réfutée en soi (elle suppose une confiance fondée sur des preuves, évaluée selon une procédure) ; c'est la confiance
auto-déclarée du modèle qui échoue. Pas de nouvel essai sur ces données. Une confiance calculée (quantité de sources
datées, qualité selon le registre des sources, historique de la famille) reste une piste, à soumettre à l'auteur.
