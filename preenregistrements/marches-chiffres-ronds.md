# Préenregistrement : les seuils ronds (marches-chiffres-ronds, 2026-12-11)

Statut : VALIDÉ par l'auteur le 2026-12-11 à 2 h 46, avant tout calcul (validation groupée des quatre pistes).

## Règles communes
Règles communes : référence R = la brique des seuils de prix en service ; perte logarithmique ; écart à R ; intervalle à
95 % par blocs (mois de départ), 2 000 tirages, graine fixée ; Holm sur les bras d'un même essai ; probabilités bornées
à [0,001 ; 0,999] ; une seule passe ; relecture indépendante avant tout branchement ; résultat publié tel quel sur la page
du laboratoire. Aucune cote de marché, aucune prévision de foule, aucune volatilité implicite.

## Plan
- Hypothèse : les ordres automatiques s'accumulent sur les chiffres ronds ; un seuil rond n'est pas touché au même
  rythme qu'un seuil quelconque à la même distance (Osler, 2003, marché des changes). Sens non supposé.
- Questions « atteint avant » en séance (bougies Coinbase : bitcoin, éther, litecoin, bitcoin cash), seuils RONDS les
  plus proches entre 2 et 20 % du cours (bitcoin : multiples de 5 000 $ ; éther : 500 $ ; litecoin : 10 $ ; bitcoin
  cash : 50 $), et seuils TÉMOINS à la même distance mais décalés d'un demi-pas (non ronds).
- Bras O1 : R corrigé d'un facteur sur la cote pour les seuils ronds, exp(γ), γ réglé sur 2016-2020.
- Épreuve 2023 à aujourd'hui sur les seuils ronds ; lecture descriptive de la différence ronds / témoins.

## Précisions techniques (écrites après la validation, AVANT tout calcul ; elles ne changent ni les bras ni le critère)
- R = la brique en service pour « atteint avant » en séance (volatilité de Parkinson, repli si plus de 3 fois celle des
  clôtures ; Student du bitcoin et de l'éther jusqu'à 120 jours). Horizons 7, 30, 90 jours ; un départ tous les 5 jours.
- Seuils ronds : tous les multiples du pas situés entre 2 et 20 % du cours ; témoin de chaque seuil rond : décalé de
  0,37 pas vers l'extérieur (gardé s'il reste entre 2 et 20 %). γ cherché sur une grille de −1,5 à 1,5 par pas de 0,05,
  sur les seuils ronds de 2016-2020 dont l'échéance tombe avant 2021. 2021-2022 ne servent pas.

## Compte rendu de la passe (2026-12-11, nuit)
- Passe unique : γ réglé à −0,3 (seuils ronds touchés un peu moins que prévu sur 2016-2020). Épreuve 2023+ (10 172
  questions à seuil rond) : O1 PERD, +0,0105 [+0,0038 ; +0,0169]. Lecture : sur l'épreuve, seuils ronds et témoins
  s'écartent de la brique dans le même sens et de la même façon (ronds : 47,3 % réalisé, 46,3 % annoncé ; témoins :
  40,7 % et 38,8 %). Pas d'effet propre des chiffres ronds visible. Rien n'est branché.

