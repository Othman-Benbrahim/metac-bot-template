# Essai « propagation pour cibler les micro-hypothèses »

Validé par l'auteur le 2026-12-12 à 6 h 32 (« Oui »). Inspiré de la page ExaBrain « thinking mode » (propagation
d'activité dans une mémoire), lue le 2026-12-12. Précédent : la propagation dans le réseau d'acteurs
(preenregistrements/reseau-propagation.md, 2026-11-20) n'a pas été confirmée, le motif tenait à la période.

**Question** : quand on propage l'activité dans le réseau des liens déjà vérifiés entre nos séries, prévoit-on mieux
quels nouveaux liens se vérifieront ensuite ? Si oui, le moteur testerait en premier les paires les plus « activées », au
lieu de tout tester.

**Réseau** : les nœuds sont nos séries. Un lien entre deux séries existe s'il ressort significatif sur l'époque A, avec les
données jusqu'à fin 2015 et la même procédure que les micro-hypothèses (retards de 0 à 12, BH 5 %).

**Activation d'une paire non reliée (X, Y)** : la somme, sur les séries Z reliées aux deux, de |r(X,Z)| × |r(Z,Y)|. Ce
sont les chemins en deux pas, comme une impulsion qui part de X et arrive à Y.

**Ce qu'on prévoit** : la paire se vérifie-t-elle sur l'époque B (2016 à 2022), avec la même procédure ? Le passé prédit le
futur, sans retour en arrière.

**Témoin** : le classement par la seule corrélation de la paire sur l'époque A, |r(X,Y)|.

**Critère, fixé d'avance** : la propagation gagne si l'aire sous la courbe ROC du classement « témoin + activation »
dépasse celle du témoin seul, avec un intervalle à 95 % au-dessus de 0 (tirages par série, 2 000, graine 20261212).

**Contrôle final** : si elle gagne, on refait une fois la même mesure en prévoyant 2023 et après, avec un réseau appris
jusqu'à fin 2022. Cela vérifie que l'effet ne tient pas à une période, ce qui avait fait échouer l'essai du 20 novembre.

**Décision** : si la propagation gagne les deux fois, les micro-hypothèses testent en premier les paires activées, puis on
applique la même méthode au moteur de recherche dès qu'il aura assez de traces. Sinon, on garde l'idée comme une
observation et rien ne change.

**Conditions** : une seule passe, gratuite, jamais de données Metaculus.

## Précisions techniques (écrites le 2026-12-12 vers 6 h 45, avant tout calcul ; elles ne changent pas la procédure)
- Séries : une par compartiment de la carte qui en a une (`micro_hypotheses.Series`, carte sans les droits automatiques) ;
  une seule fois chaque série (compartiments partageant une série fusionnés) ; variations d'une période à l'autre, pas
  semaine ou mois comme `Series.paire`.
- Paires : non ordonnées, deux séries différentes, compatibles (`calibrer.compatibles`), pas de même nature
  (`micro_hypotheses.meme_nature`) — les filtres des angles morts.
- « Même procédure », pour une époque E : pour chaque paire, meilleure corrélation sur les retards 0 à 12 dans les deux
  sens (X mène Y ou Y mène X), points t et t + k dans l'époque, au moins 24 points (sinon la paire est hors de l'époque) ;
  p bilatéral (Fisher) × 26 (13 retards × 2 sens), plafonné à 1 ; BH 5 % sur toutes les paires de l'époque. « Reliée sur
  E » = survit au BH sur E. |r| de la paire = la valeur absolue de cette meilleure corrélation.
- Époques, par année du point (année ISO pour les pas en semaines, comme `micro_hypotheses.r_retard`) : A = ≤ 2015 ;
  B = 2016 à 2022. Contrôle final : A' = ≤ 2022 ; B' = ≥ 2023.
- Paires jugées : présentes dans les deux époques (24 points dans chacune) et NON reliées sur l'époque A. Issue = reliée
  sur l'époque B (BH calculé sur toutes les paires présentes en B).
- Activation : somme sur Z de |r_A(X,Z)| × |r_A(Z,Y)| pour les Z reliés à X et à Y sur A (0 si aucun).
- Classement « témoin + activation » : moyenne des rangs (rang de |r_A(X,Y)| + rang de l'activation, ex æquo au rang
  moyen), fixée avant tout calcul (pas d'ajustement sur l'issue).
- AUC (Mann-Whitney, ex æquo comptés ½) ; δ = AUC(témoin + activation) − AUC(témoin). Intervalle : 2 000 tirages, graine
  20261212 ; à chaque tirage, les séries sont tirées avec remise et chaque paire jugée compte (multiplicité de X ×
  multiplicité de Y) fois ; IC 95 % par percentiles. Gagne si δ > 0 et la borne basse > 0.
- Si aucune paire jugée ne se relie sur B (AUC indéfinie) : non concluant = ne gagne pas.
- Rapporté à part, sans effet sur le critère : AUC de l'activation seule, nombre de paires, taux de liens nouveaux.
- Programme : mise_au_point/propagation_micro_hypotheses.py ; résultat : registre/propagation-micro-hypotheses.json.
