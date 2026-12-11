# Préenregistrement : questions « atteint avant » jugées au plus haut ou au plus bas de séance (2026-12-11)

Statut : VALIDÉ par l'auteur le 2026-12-11 à 1 h 00, avant tout calcul. Une seule passe sur l'épreuve.

## Question
Les vraies questions « reach / hit » se jugent le plus souvent sur le plus haut (ou le plus bas) de la journée. Sur 95
vraies questions déjà résolues, surtout bitcoin et éther, la brique annonçait 21,6 % et 27,4 % se sont réalisées
(contrôle exploratoire de la relecture du 10/12, non préenregistré). La brique, qui ne voit que les clôtures, est-elle
trop prudente sur ces questions, et peut-on la corriger ?

## Données
Bougies quotidiennes Coinbase (registre/coinbase-ohlc.csv, collectées le 11/12) : bitcoin, éther, litecoin, bitcoin
cash, depuis le début de leur historique. Aucune autre source.

## Questions fabriquées
Même grille que les essais précédents (un départ tous les 5 jours, horizons 7, 30, 90 jours, seuils ±2, ±5, ±10,
±20 %), forme « atteint avant » SEULEMENT, mais jugée sur le plus haut de chaque jour (seuil au-dessus) ou le plus bas
(seuil au-dessous), du lendemain du départ à l'échéance. Cours de départ = clôture Coinbase du jour de départ.

## Bras (référence R = la brique en service pour ces questions : volatilité des 30 dernières clôtures, loi de Student
pour le bitcoin et l'éther jusqu'à 120 jours, normale sinon, sans correction de continuité)
- **D1, volatilité de séance** : volatilité tirée de l'amplitude des 30 dernières journées (estimateur de Parkinson,
  1980 : √(moyenne de ln(haut/bas)²) / (4 ln 2)), annualisée par √365 ; formule fixe, rien à régler.
- **D2, R + recalage global** : une correction des probabilités (régression logistique sur la log-cote) réglée sur la
  période de réglage.
- **D3, R + recalage en matriochka** : couches tous actifs → actif → horizon, chacune gardée seulement si elle bat la
  couche du dessus sur la période de choix.

## Périodes
- Réglage : départs jusqu'au 31/12/2020 (échéance avant le 1/1/2021). Choix des couches : départs 2021-2022 (échéance
  avant le 1/1/2023).
- Épreuve, une seule passe : départs du 1/1/2023 au dernier départ dont l'échéance est connue. Ces années ont servi
  aux essais du 10/12, mais avec des questions jugées sur les clôtures ; jamais avec des questions jugées en séance.

## Critère
Perte logarithmique ; écart à R ; intervalle à 95 % par blocs (mois de départ), 2 000 tirages, graine fixée ; Holm sur
les trois bras ; probabilités bornées à [0,001 ; 0,999]. Un bras gagne si sa valeur p corrigée est sous 0,05 et son
écart sous 0. Vérification secondaire descriptive : les vraies questions « atteint avant » résolues (bitcoin, éther).
Branchement seulement après relecture indépendante, et seulement pour les questions jugées en séance (titres sans
« close », « closing », « settle »). Résultat publié tel quel sur la page du laboratoire.

## Limites déclarées
- Cryptomonnaies seulement (pas de source gratuite propre de plus haut et plus bas pour les indices et le pétrole).
- Une place de marché (Coinbase) ; une question peut se juger sur une autre place, ou sur un indice composite.

## Précisions techniques (écrites après la validation, AVANT tout calcul ; elles ne changent ni les bras ni le critère)
- D1 garde tout le reste de R (loi de Student du bitcoin et de l'éther jusqu'à 120 jours, normale sinon) ; seule la
  volatilité change. Fenêtre de Parkinson : les 30 journées jusqu'au jour de départ inclus.
- D2 et D3 recalent les probabilités de R : p' = 1 / (1 + exp(−(a + b · logit p))) ; une fois les couches de D3 choisies
  sur 2021-2022, leurs corrections sont réglées à nouveau sur tout 2015-2022.
- Couches de D3 : 1. tous actifs ; 2. actif ; 3. actif × horizon.
- Vérification secondaire : vraies questions « atteint avant » du calibrage d'origine (seuils_prix_essai) sur le bitcoin
  et l'éther dont le titre ne contient pas « close », « closing », « settle » ; cours de départ et volatilités tirés de
  Coinbase au jour d'information.

