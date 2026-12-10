# Recherche hybride, second banc : sens seul et mode question assoupli (préenregistrement)

Écrit le 2026-12-07 à 15 h 05 (heure de Paris), AVANT l'existence du jeu de questions utilisé (ForecastBench du
2026-12-20, archivé par le serveur la nuit suivante) et avant tout code de mesure. Suite du premier banc
(`preenregistrements/recherche-hybride.md`, verdict du 2026-12-07 : C remplace le mode mots ; C ne remplace pas Q,
+4,7 points [0,0 ; +9,3] ; descriptif : le sens seul B à 17,3 % devant C à 14,3 %). Ordre validé par l'auteur à 12 h 50.

## Versions
- **Q** : mode question actuel (inchangé).
- **Q2** : mode question assoupli : les candidats viennent de C (100 premiers, fenêtre de 60 jours et échéance) au lieu
  du filtre dur « un nom de la question dans le titre » ; le classement de Q (somme pondérée actuelle, briques) est
  appliqué ensuite à ces candidats.
- **B** : sens seul (comme au premier banc).
- **C** : fusion RRF mots + sens (en service dans le mode mots depuis le 2026-12-07).

## Requêtes
60 questions tirées au hasard (graine 20261220) parmi les questions Polymarket et Kalshi du jeu ForecastBench du
2026-12-20, titres distincts, jamais vues par aucun banc. Si le jeu n'existe pas (retard de publication), le premier
jeu publié après le 2026-12-20 est utilisé, sans autre changement.

## Jugement (à l'aveugle, à deux niveaux)
Union des 5 premiers de chaque version, mélangée, sans indication de version. Pour chaque titre, le juge (chaîne
`decouverte_ia`, modèle noté) répond :
- **direct** : l'article informe directement sur l'événement, ses acteurs ou son calendrier ;
- **indirect** : signal de contexte plausible (escalade, situation voisine qui pèse sur l'issue) ;
- **non**.
Leçon du contrôle du 7 décembre (accord 23/30, kappa 0,32 ; le juge ignorait les signaux indirects que l'auteur compte).

## Mesures
- Précision@5 directe (seuls les « direct » comptent) ; précision@5 large (« direct » ou « indirect »).
- Intervalles appariés par rééchantillonnage des questions (2 000 tirages, graine 20261220).

## Critères (écrits avant le calcul)
1. **Q2 remplace Q** si précision@5 directe(Q2) − (Q) ≥ 5 points ET borne basse > 0.
2. **B remplace C dans le mode mots** si précision@5 directe(B) − (C) ≥ 5 points ET borne basse > 0.
3. Si Q2 remplace Q, on compare aussi B et Q2 (rapporté, sans critère).
4. La précision large est rapportée, sans critère.
5. Contrôle par l'auteur : 30 titres tirés au hasard, mêmes trois réponses ; accord rapporté, verdict inchangé.

## Ajout du 2026-12-07 à 19 h 45 (avant tout code de mesure et avant le jeu de questions)
Accord de l'auteur à 19 h 20 sur les reprises et les événements (`preenregistrements/evenements.md`).
- **Version E** : classement de C, puis regroupement (`evenements.annoter`, reprises et, si fixé, seuil des événements
  en vigueur le jour du banc) ; seules les têtes de groupe sont gardées ; les 5 premières têtes sont jugées.
- **Critère 6** : le repli des événements (pas celui des reprises) est désactivé par défaut si précision@5 directe(E)
  − (C) ≤ −5 points ET borne haute < 0. Sinon il reste. L'écart E − C est rapporté dans tous les cas.

## Ajout du 2026-12-08 à 8 h 05 (avant tout code de mesure ; accord de l'auteur à 8 h 02)
D'après Basanos (Jamil, Zenodo 10.5281/zenodo.24956798) : **fragilité** de chaque comparaison des critères 1, 2 et 6 =
nombre minimal de jugements du juge à inverser (direct ↔ non direct) pour que l'écart moyen de précision@5 directe
franchisse le seuil du critère (5 points, ou −5 pour le critère 6) dans l'autre sens. Calcul exact sur l'estimation
ponctuelle (chaque inversion d'un article présent dans une seule des deux listes déplace l'écart d'un même pas ; les
articles présents dans les deux listes ne comptent pas). La borne du bootstrap n'entre pas dans ce calcul. Rapportée à
côté de chaque verdict, **sans changer aucun critère**.

Un seul passage. Coût prévu : moins de 2 $. Résultat : `registre/banc-recherche-hybride-2.json`.

## Précision du 2026-12-10 (avant tout calcul du banc 2)

Depuis le 10 décembre, le puits (registre/puits) est dans l'espace « actualité » de l'index en service (essai
préenregistré réussi, preenregistrements/puits-moteur.md : précision@5 de 22,3 % à 35,7 %). Le banc 2 tournera donc sur
l'index avec le puits pour toutes ses versions ; il rapporte en plus, sans critère, la version sans le puits (genres
flux, brief, vide) pour confirmer l'écart sur des questions neuves, comme prévu par ce préenregistrement-là.
