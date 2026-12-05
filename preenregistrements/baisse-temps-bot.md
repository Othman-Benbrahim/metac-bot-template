# Préenregistrement : la baisse avec le temps sur les prévisions du bot (banc de jugement)
2026-12-05, écrit AVANT tout calcul. Un seul passage (script `etude_baisse_bot.py`, sans réseau, 0 $).

Décision de l'auteur du 2026-12-05, 13 h 41 (« let's go »), après l'étude GJP du temps qui passe
(claude/resultat-gjp-temps-qui-passe-2026-12-05.md : la baisse bat la probabilité figée, −0,041 de Brier, sur des
prévisions humaines). Question : en va-t-il de même pour les prévisions du BOT (bras M, gpt-5-mini) ?

## Données (déjà au dépôt, aucune nouvelle prévision)
- `registre/banc-jugement-alphabet.jsonl` : prévisions du bras M (p_M) et du bras A (p_A) faites à la date du jeu
  ForecastBench (`jeu`), sur des questions résolues ;
- `registre/jugement-questions.jsonl` : horizon (jours entre le jeu et l'échéance) et date de résolution (`resolue_le`).
Questions retenues : forme = « echeance » (questions « avant une date »), non exclues, p_M présente, horizon ≥ 14 jours,
appariement par (source, id, jeu). Une ligne par question (la première si doublon).

## Jours évalués
Pour chaque question : jours t = jeu + k (k = 1, 2, …) tant que t < min(resolue_le, jeu + horizon) — la question est
encore ouverte, situation où le bot laisserait sa prévision en place. Fraction écoulée f = k / horizon, gardée entre
0,10 et 0,95.

## Prévisions comparées
- H : p0 (la prévision du jeu) laissée telle quelle ;
- D : 1 − (1 − p0)^(1 − f) (même règle que l'étude GJP, prévision faite à f0 = 0).
Score : Brier du oui, moyenné sur les jours de la question, puis sur les questions (chacune pèse 1).

## Critère (un seul, sur le bras M)
D − H, intervalle à 90 % par rééchantillonnage des questions (5 000 tirages, graine 20261205).
- Intervalle entièrement sous zéro : la règle peut être PROPOSÉE à l'auteur pour le bot (mise à jour mécanique,
  quotidienne, de la prévision publiée entre deux prévisions complètes, sur les questions « avant une date ») ; sa mise
  en service passerait par une relecture indépendante et une décision datée de l'auteur.
- Sinon : pas de règle de baisse pour le bot.

## Rapporté sans être jugé
Nombre de questions et de jours, part de oui ; même calcul sur le bras A ; D − H par tranche de fraction écoulée ; par
source (Metaculus, Manifold, Polymarket, INFER).

## Limites dites d'avance
- `resolue_le` est la date de résolution, pas forcément celle de l'événement : une question « oui » peut rester comptée
  ouverte quelques jours de trop, ce qui DÉSAVANTAGE la baisse (prudence dans le bon sens).
- Le bras M a été évalué sur une recherche rétrospective (fuite possible, ForecastGym) : le niveau absolu peut être
  flatteur ; la comparaison D contre H porte sur la même prévision de départ.
- Questions de marchés et de plateformes 2024-2026 ; échantillon de quelques dizaines à quelques centaines.
