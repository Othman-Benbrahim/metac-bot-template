# Préenregistrement : reclasser les résultats de la page de recherche avec les notes de l'auteur (2026-12-05)

Décision de l'auteur du 2026-12-05, 22 h 46 (« oui »). Écrit AVANT tout calcul ; un seul passage. Rien ne touche le
bot ni ses prévisions : il s'agit de l'ordre des résultats de la page de recherche de l'auteur (et, à terme, de la
recherche par le sens du moteur autonome).

## Question
Un classement appris sur les notes de l'auteur (« oui » / « non ») range-t-il mieux les résultats que l'ordre actuel ?

## Données
- `~/alphabet/recherche/jugements.jsonl` sur le serveur (privé), état figé au moment du calcul ; son empreinte SHA-256
  est écrite dans le résultat.
- Unité : un couple (recherche normée, lien) noté 1 ou 0 ; la dernière note l'emporte. Les « je ne sais pas » (-1) et
  les signaux sont exclus de la mesure.
- Articles retrouvés dans l'index (titre, traduction, mots-clés, source, date) ; un couple dont le lien n'est plus
  dans l'index est écarté (nombre écrit).

## Découpage
Par RECHERCHE (jamais la même recherche dans les deux parts), 70 % apprentissage / 30 % test, graine 20261205.
Les statistiques par source (part de « oui ») sont calculées sur la part d'apprentissage seulement.

## Indices (fixés ici)
1. score BM25 de l'article pour la recherche (recalculé sur l'index du jour) ;
2. champ où la recherche est trouvée (titre, traduction, mots-clés), en trois indicateurs ;
3. part de « oui » de la source, lissée (a priori 0,35, poids 5), apprentissage seulement ;
4. ancienneté de l'article au jour de la note (jours, plafonnée à 60) ;
5. longueur du titre (mots) ; présence d'une traduction ; genre (flux ou brief) ;
6. proximité de sens entre la recherche et le titre (et sa traduction, le meilleur des deux) : cosinus des vecteurs du
   modèle de `preselection.py` (fastembed, local, gratuit).

## Modèle
Régression logistique (scikit-learn, pénalité L2, C = 1, indices centrés réduits sur l'apprentissage).

## Mesure
- Pour chaque recherche de test ayant au moins un « oui » et un « non » : aire sous la courbe ROC (AUC) de l'ordre
  proposé, à l'intérieur de la recherche ; moyenne sur les recherches.
- Comparaisons : modèle contre (a) l'ordre actuel « récents d'abord », (b) BM25 seul, (c) la proximité de sens seule.
- Écart apparié par recherche, intervalle à 90 % par bootstrap (5 000 tirages sur les recherches, graine 20261205).

## Critère (fixé ici)
Le modèle est retenu si la borne basse de l'intervalle à 90 % de l'écart est > 0 contre (a) ET contre (b).
Si (c) seule bat (a) avec le même critère, c'est noté comme résultat secondaire (première preuve de l'intérêt de la
recherche par le sens).

## Analyses secondaires (descriptives, sans critère)
- Effet de position : sur les notes qui portent leur rang (enregistré depuis le 2026-12-05 au soir), part de « oui »
  selon le rang, et même mesure restreinte à ces notes si elles sont au moins 100.
- Poids de chaque indice dans le modèle.
- Notes issues du nuage contre recherches libres.

## Si le critère est atteint
Le modèle est PROPOSÉ à l'auteur pour le tri « Utiles d'abord » ; « Récents d'abord » reste le défaut tant que
l'auteur n'a pas décidé autrement. Aucun branchement sur le bot.

## Confidentialité, coût
Calcul sur le serveur. Seuls des chiffres agrégés sont écrits dans le dépôt public (`registre/banc-reclassement.json`) :
nombres, AUC, intervalles, poids des indices ; aucune recherche, aucun titre, aucun lien. Coût : 0 (aucun appel à un
modèle payant).
