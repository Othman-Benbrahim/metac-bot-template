# Banc « conflit pays-mois » (préenregistrement, 2026-12-02, 0 h 30)

Demande de l'auteur (2026-12-02, 0 h 17) : « exploite tout ça… si c'est pertinent, adapte-le au nôtre ». Origine :
micvittorio-unh/conflict-early-warning (MIT, Université de New Haven, 30/11/2026), gabarit d'alerte précoce par
cellules sur ACLED/UCDP. Leur tableau de résultats porte sur des données SYNTHÉTIQUES (démo) : rien n'est repris de
leurs chiffres, seulement la méthode. Écrit avant tout calcul ; aucun effectif de résultat n'a été regardé.

## Ce qu'on reprend (leçons de méthode)
1. Battre la **persistance**, pas le hasard : prédire la violence là où elle est déjà donne une AUC élevée pour rien.
2. Mesurer **à part les déclenchements** (onsets) : pays sans aucun mort UCDP les 12 mois précédents.
3. Validation **dans l'ordre du temps** (origine glissante), jamais de découpage au hasard.
4. Variables (ViEWS) : décalages 1, 3 et 12 mois, mois depuis le dernier événement avec décroissance (demi-vie 6 mois),
   **décalage spatial** (contagion par les voisins), tendance 3 mois contre 12 mois ; calibration isotone.

## Adaptation au nôtre
- Unité : **pays-mois** (nos questions portent sur des pays, et c'est ce que nous avons déjà :
  `registre/cartes/ucdp-pays-mois.csv`, UCDP GED, morts « meilleure estimation »). Seule la source « historique »
  (définitive, 1989-01 à 2025-12) sert ; les événements candidats 2026 (révisables) sont exclus.
- Pays : les 130 pays ayant au moins un événement UCDP depuis 1989 ; mois sans ligne = 0 mort.
- Voisins : `registre/voisins.json` (GeoNames, frontières terrestres), ISO2 → ISO3 par `ecosystemes/villes.csv`.
- Référence maison à battre en plus de la persistance : **la matrice d'enchaînements** de nos états UCDP (calme 0 ;
  bas 1-24 ; moyen 25-999 ; haut ≥ 1 000), estimée sur la seule période d'apprentissage.

## Cible
Au moins **25 morts** dans le pays au mois t+1 (état « moyen » ou « haut ») sachant tout ce qui est connu à la fin
du mois t. (Seuil des épisodes de notre lecture UCDP du 23/11.)

## Modèles (aucun réglage sur le test)
- P : persistance, p = 1 si ≥ 25 morts au mois t, sinon 0 (rapportée telle quelle ; Brier sévère par construction).
- M : enchaînements, p = fréquence d'apprentissage de « ≥ 25 au mois suivant » selon l'état au mois t.
- L : régression logistique (variables standardisées, C = 1, poids non équilibrés).
- G : gradient boosting (HistGradientBoostingClassifier, max_iter 300, learning_rate 0,05, l2 1,0, graine 0),
  calibration isotone (CalibratedClassifierCV, cv = 3). **Modèle principal**, comme dans le dépôt d'origine.
Variables : log1p morts t ; log1p somme 3 mois ; log1p somme 12 mois ; au moins un mort sur 12 mois ; mois depuis le
dernier mort (plafond 120) ; décroissance 0,5^(mois/6) ; log1p morts des voisins t ; log1p morts des voisins sur
3 mois ; tendance (moyenne 3 mois − moyenne 12 mois, en log1p).

## Validation
Origine glissante annuelle : pour chaque année de test 2010 à 2025, apprentissage sur toutes les lignes dont la cible
est connue avant janvier de cette année (mois t ≤ décembre de l'année précédente − 1), prédiction des 12 mois.

## Mesures et critère
- Brier, log loss, AUC, précision moyenne (AP), sur tous les pays-mois testés et sur les seuls déclenchements.
- Intervalles : bootstrap par blocs de pays (1 000 tirages, graine 20261202).
- **Critère principal** : Brier de G < Brier de M sur tous les pays-mois, intervalle à 95 % de la différence
  entièrement sous 0.
- **Critère secondaire** (rapporté, sans effet sur la décision) : AP de G > AP de M sur les déclenchements.
- Calibration : tableau par déciles de G.

## Suite selon le résultat
- Atteint → brique « conflit pays-mois » proposée **en ombre** pour les questions de morts par pays (nouveau
  préenregistrement avant tout branchement).
- Non atteint → la matrice d'enchaînements reste la référence ; pas de nouvel essai sur ces données.
Un seul passage. Relance seulement sur erreur de mesure prouvée, consignée ici avant. Aucun coût (processeur seul).
Conflit d'intérêts déclaré : procédure rédigée par un modèle d'Anthropic.

Précision avant calcul (0 h 45, contrôle du panneau sans modèle) : 126 pays ont des événements dans la source
« historique » (les 4 autres n'apparaissent que dans les événements candidats 2026, exclus) ; tous ont des voisins
connus ; 55 818 lignes pays-mois (1989-01 à 2025-11 pour les variables).

## Résultat du passage unique (2026-12-01, 23 h 26 UTC ; `registre/banc-conflit-pays-mois.json`)
**Critère principal atteint.** 24 192 pays-mois testés (2010-2025), 3 865 avec au moins 25 morts le mois suivant.
- Brier : persistance 0,0527 ; enchaînements (M) 0,0455 ; logistique (L) 0,0355 ; gradient boosting (G) 0,0339.
  G − M = −0,0116, IC à 95 % [−0,0143 ; −0,0090] (bootstrap par pays). AUC G 0,982 contre M 0,956.
- **Déclenchements : aucune capacité** (critère secondaire non atteint) : 19 cas sur 13 057 pays-mois calmes depuis un
  an ; AP G 0,0018 contre M 0,0018, AUC 0,53. Comme dans la littérature (Mueller et Rauh 2022) : la persistance et
  l'intensité se prévoient, le basculement d'un pays calme non.
- Calibration de G correcte au milieu ; légèrement trop prudente en haut (décile supérieur : 0,91 annoncé, 0,96 observé).
- La régression logistique, beaucoup plus simple, fait presque aussi bien que G.
Suite prévue : brique « conflit pays-mois » en ombre pour les questions de morts par pays, nouveau préenregistrement
avant tout branchement (décision de l'auteur).
