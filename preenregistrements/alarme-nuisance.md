# Alarme de nuisance sur les étapes actives (préenregistrement, 2026-11-29, 23 h)

Décision de l'auteur (22 h 40) : « c'est un autre harnais de sécurité et d'alarme… permet de repérer les erreurs de
fonctionnement plus rapidement. Je valide. » Origine : veille du 29/11 (tests « valides à tout moment »).

## But
Ce n'est pas un test d'amélioration (ceux-là gardent la règle « un seul passage »). C'est une alarme : prévenir l'auteur
dès qu'une étape qui change la prévision postée lui fait perdre des points de façon nette. L'alarme ne coupe rien ;
l'auteur décide.

## Données
- `registre/trace-questions.jsonl` (depuis le 2026-11-28) : probabilité avant et après chaque étape ; dernière ligne
  par question (la prévision qui compte au score) ; `registre/issues.jsonl` pour les issues (0 ou 1).
- Au 29/11 : 2 lignes de trace, aucune résolue. **L'alarme restera muette plusieurs semaines ; c'est attendu.**
- Questions où l'étape a réellement changé la probabilité seulement (écart non nul).

## Étapes surveillées (un suivi chacune)
- `pipeline` : p_A → p_pipeline (choix du bras, M) ;
- `brique:<famille>` : p_pipeline → p_brique, une ligne par famille de brique (seuils, banque centrale, compétitions,
  accords, sondes…), sauf brique annulée par le contradicteur ;
- `contradicteur_garde_fou` : p_brique → p_avant_juge.
- Le juge n'est pas suivi ici : `juge.py` a déjà son e-processus, qui le ferme seul (dossier-interne.md, § 5 bis).

## Calcul
Pour chaque question résolue : nuisance = 100 × (ln p_avant − ln p_après) sur l'issue réelle (positif = l'étape a fait
perdre). Test séquentiel par pari déjà en place (`score_registre.e_valeur`, mises prévisibles, Waudby-Smith et Ramdas),
borne générale des écarts (`borne_gain`, probabilités bornées à [0,001 ; 0,999]). H0 : l'étape ne nuit pas en moyenne.
**Alarme quand e ≥ 20 (α = 5 %)**, valide quel que soit le moment où l'on regarde. Plusieurs suivis tournent en même
temps : le risque d'une fausse alarme quelque part grandit avec leur nombre ; une alarme est un appel à regarder, pas un
verdict.

## Sorties
`registre/alarme-nuisance.json` chaque nuit (workflow du score) : pour chaque étape, nombre de questions, perte
cumulée, e. Une alarme nouvelle ouvre un ticket assigné à l'auteur (une seule fois par étape).

## Limites
Questions résolues le même jour sur un même sujet non indépendantes (le test les traite comme indépendantes) ; borne
large (690 points), donc l'alarme réagit surtout à des pertes répétées et grosses, c'est-à-dire à un dysfonctionnement,
pas à une dérive fine. Ombre : aucun effet sur la prévision postée.

Conflit d'intérêts déclaré : la procédure est rédigée par un modèle d'Anthropic.
