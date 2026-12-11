# Essai marches-bots-combinaisons — quelle famille de programmes, quelle combinaison, sur quelle période ?

Texte validé par l'auteur le 2026-12-11 à 12 h 02 (« Je valide »), avant tout calcul. Une seule passe.
Variante demandée par l'auteur (9 h 43) : au lieu de noter la foule entière, voir au cas par cas quelle famille de
programmes prévoit le mieux pour chaque catégorie, essayer les combinaisons sur différentes périodes, et voir si une
combinaison joue en notre faveur.

## Catégories
Une par actif : NASDAQ (indices américains), Nikkei (indice japonais), bitcoin, éther.

## Ce qu'on combine
- Familles : suiveurs de tendance ; ciblage de volatilité (son flux, et ses ventes forcées) ; rééquilibrage de fin de
  mois (NASDAQ seulement) ; taux de financement (cryptomonnaies seulement).
- Périodes de calcul de chaque programme : tendance sur 1 mois, 3 mois, 12 mois ou les trois ensemble ; agitation sur
  20 ou 60 jours.
- Usage de chaque famille : pour la direction, pour l'agitation, ou pour les deux.
Toutes les combinaisons possibles sont essayées, catégorie par catégorie.

## Trois périodes séparées
1. Réglage : on calcule le poids de chaque combinaison.
2. Sélection : on note toutes les combinaisons sur le banc de questions de seuil de prix et on garde UNE seule
   combinaison par catégorie, la meilleure.
3. Épreuve : on teste uniquement la combinaison retenue, contre la méthode actuelle.
Indices : réglage 2004-2011, sélection 2012-2015, épreuve 2016-2026. Cryptomonnaies : réglage de septembre 2019 à fin
2021, sélection 2022, épreuve 2023-2026 (le taux de financement ne commence qu'en septembre 2019).

## Critère
Dans une catégorie, la combinaison retenue gagne si elle réduit la perte des prévisions sur l'épreuve avec un
intervalle à 95 % entièrement du bon côté. Holm sur les 4 catégories, une seule passe.

Montré, sans compter : le classement des familles et des combinaisons de chaque catégorie sur la période de sélection ;
le résultat de la combinaison retenue année par année sur l'épreuve. Le verdict sera celui du critère.

## Précisions techniques (écrites après la validation, AVANT tout calcul ; elles ne changent ni les catégories, ni les
## familles, ni le critère)
- Données et banc : ceux de mise_au_point/marches_bots.py (cours, taux, financement ; départ tous les 5 jours de
  cotation, horizons 7/30/90, seuils ±2/5/10/20 %, « à la date » et « atteint avant », jugées sur les clôtures ; perte
  logarithmique bornée [0,001 ; 0,999]).
- Variables de direction possibles : flux de tendance (fenêtres {21}, {63}, {252} ou {21, 63, 252} jours de cotation ;
  position = moyenne des signes × 10 % / volatilité des 60 jours, plafond 2) ; flux du ciblage de volatilité (fenêtre 20
  ou 60 jours) ; rééquilibrage (NASDAQ, valeur D au 6e jour avant la fin du mois, 0 ailleurs) ; taux de financement
  (cryptomonnaies). Variables d'agitation possibles : ventes forcées (fenêtre 20 ou 60) ; taux de financement
  (cryptomonnaies). Une combinaison = au plus une variante par famille côté direction et au plus une côté agitation, pas
  toutes vides. Comptes : NASDAQ 89, Nikkei 44, bitcoin 179, éther 179.
- Poids (réglage) : direction = régression du rendement des 5 jours suivants sur les variables standardisées (dérive =
  prévision moins la constante) ; agitation = régression du log de l'agitation des 5 jours suivants sur le log de
  l'agitation des 20 jours et les variables (multiplicateur = exp(Σ c × (x − moyenne de réglage))). Seuls les jours
  dont les 5 jours suivants restent dans la période de réglage servent.
- Prévision : loi de Student à variance 1 (degrés de liberté par actif et horizon réglés sur la période de réglage) ;
  dérive appliquée une fois (comme marches-bots) ; multiplicateur appliqué aux 5 premiers jours de cotation de
  l'horizon (comme marches-agitation). Référence : même loi, volatilité des 30 jours, sans dérive ni multiplicateur.
- Sélection : seules les questions dont l'échéance tombe dans la période de sélection ; combinaison retenue = plus
  faible écart moyen de perte à la référence.
- Épreuve : écart moyen de perte, intervalle par blocs mensuels (2 000 tirages, graine 20261211), p unilatéral = part
  des tirages ≥ 0 ; Holm sur les 4 ; gagne si écart < 0, borne haute de l'intervalle < 0 et p de Holm < 0,05.
- Calcul : mise_au_point/marches_bots_combinaisons.py ; résultat registre/marches-bots-combinaisons.json.
