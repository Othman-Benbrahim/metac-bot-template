# Réflexion réduite de gpt-5-mini : même qualité pour moins cher ? (préenregistrement, 2026-12-02, 11 h 10)

Décision de l'auteur (11 h 02 : « c'est bon, tu peux y aller »). Levier 4 des coûts : le code règle le niveau de
réflexion à « low » pour gpt-oss, mais pas pour gpt-5-mini, qui tourne au niveau par défaut (« medium »). Les jetons
de réflexion cachés sont facturés comme des jetons de sortie. Écrit avant tout appel.

## Questions
Questions de plateformes (metaculus, polymarket, manifold, kalshi, infer) des jeux ForecastBench **2026**, résolues,
en cohorte complète (échéance jeu + horizon au plus tard le 2026-11-01, voir `taux-base-famille-horizon.md`), une par
(source, id). Tirage au hasard de 300 questions (graine 20261206) parmi elles. Toutes sont postérieures à la date de
connaissance de gpt-5-mini : pas de fuite par mémoire. Les issues ne sont lues qu'à la notation.

## Deux bras, même invite
L'invite binaire du bras A du bot (`main.py`, `_run_forecast_on_binary`) : question, contexte, critères (de la
plateforme et de ForecastBench), « Today is » = date du jeu, **sans recherche** (« No research available. ») pour
isoler l'effet de la réflexion. Lecture du chiffre : dernière ligne « Probability: ZZ% » (lecture mécanique, sinon la
réponse est comptée manquante et rejouée une fois). La cote de la foule (`freeze_datetime_value`) n'est jamais donnée.
- **Bras D** : gpt-5-mini, réflexion par défaut (comme aujourd'hui dans le bot).
- **Bras L** : gpt-5-mini, `reasoning_effort = "low"`.
Même température (celle du bot) ; ordre des deux bras tiré au hasard par question. Plafond : 3 $.

## Critère (non-infériorité et économie)
- **Qualité** : perte logarithmique (bornes 0,01-0,99). Écart apparié L − D, intervalle bootstrap à 95 % (2 000
  tirages, graine 20261206). **Non-infériorité** : borne haute de l'intervalle ≤ +0,02.
- **Économie** : coût moyen par question de L ≤ 75 % de celui de D (au moins 25 % d'économie).
Si les deux tiennent : `reasoning_effort = "low"` pour gpt-5-mini dans le bot, sur toutes ses étapes, après revue
indépendante ; le relevé des coûts par étape et le taux de JSON illisibles sont suivis 2 semaines (retour au niveau
par défaut si les JSON illisibles doublent). Sinon : rien ne change. Un seul passage.
Rapporté aussi : Brier, part de réponses manquantes, jetons de sortie par bras.
Conflit d'intérêts : banc écrit par un modèle d'Anthropic sur un modèle d'OpenAI.

Précision (11 h 20, avant tout appel au modèle) : 300 questions tirées parmi 979 candidates
(`registre/banc-reflexion-questions.json`, textes seuls). Un essai à blanc du script, avec un faux modèle rendant
20 % partout, a affiché la perte de cette constante sur l'échantillon : cela révèle seulement la part de oui globale,
identique pour les deux bras ; sans effet sur la comparaison appariée.

## Résultat du passage unique (2026-12-02, 11 h 37 UTC ; `registre/banc-reflexion.json`)
292 questions appariées (8 réponses illisibles sur 600 : 3 en D, 5 en L).
- Qualité : perte D 0,540, L 0,542 ; écart +0,001, IC 95 % [−0,037 ; +0,037]. Brier D 0,176, L 0,176.
- Coût moyen par question : D 0,00377 $, L 0,00196 $ : **−48 %**.
**Critère non atteint** : l'économie est nette (critère tenu), mais la non-infériorité n'est pas établie (borne haute
+0,037 > +0,02). En moyenne, aucune différence de qualité ; l'échantillon est trop petit pour exclure une perte de
0,02. Rien ne change dans le bot.
