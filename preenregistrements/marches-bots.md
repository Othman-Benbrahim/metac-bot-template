# Essai marches-bots — le jugement de foule des programmes prévoit-il les variations ?

Texte validé par l'auteur le 2026-12-11 à 9 h 21 (« Oui, tu peux y aller »), famille 7 autorisée, avant toute donnée
et tout calcul. Une seule passe. Hypothèse de l'auteur (9 h 19) : une grande partie des ordres est passée par des
programmes ; ce qu'ils calculent se réalise ; il faut évaluer leurs variables (comment ils sont conçus, ce qu'ils
calculent, à partir de quoi) et faire un jugement de foule des programmes pour prévoir les variations.

## Familles relevées
1 suiveurs de tendance ; 2 ciblage de volatilité ; 3 rééquilibrage de fin de mois des fonds de pension ; 4 fonds
indiciels à levier ; 5 couverture des options ; 6 ordres stop aux chiffres ronds ; 7 cryptomonnaies : liquidations des
positions à levier (taux de financement et positions ouvertes des plateformes).

## Partie A — mesurer chaque famille
Pour les familles 1, 2 et 3, calcul chaque jour, à partir des seuls cours passés, de ce que les programmes de la
famille devraient acheter ou vendre selon leurs règles publiées ; on regarde si ça annonce le rendement des 1 à 5 jours
suivants et l'agitation du marché. Sens attendu écrit à l'avance : les achats calculés annoncent une hausse ; les
ventes forcées du ciblage de volatilité annoncent plus d'agitation. NASDAQ, Nikkei, bitcoin, éther ; réglage
2004-2015, épreuve 2016-2026 ; tirage par blocs mensuels, Holm, une seule passe.

## Partie B — jugement de foule des programmes
Les familles combinées en une « foule », chaque famille pesant selon la part de marché que lui attribuent les
publications ; la foule donne le flux net attendu ; test sur le banc de questions de seuil de prix contre la méthode
actuelle du bot.

Critère : une famille ou la foule « tient » si l'effet va dans le sens annoncé et reste significatif après Holm (5 %) ;
pour la partie B, il faut en plus que la foule améliore le score des prévisions avec un intervalle entièrement du bon
côté. Hors de l'essai : familles 4 (pas de données en séance), 5 (pas de données d'options), 6 (déjà rejetée). Famille 7
autorisée par l'auteur. Le verdict sera celui du critère, sans commentaire qui le contredise.

## Précisions techniques (écrites après la validation, AVANT toute donnée et tout calcul ; elles ne changent ni les
## familles, ni les sens attendus, ni le critère — deux écarts sont déclarés à l'auteur avant le calcul, marqués ⚠)
- Données : NASDAQ et Nikkei = registre/humeur-indices.csv (FRED, depuis 1990) ; bitcoin et éther = registre/fred.csv
  (CBBTCUSD, CBETHUSD). Taux à 10 ans américain DGS10 depuis 1990 et taux de financement des contrats perpétuels
  BTCUSDT et ETHUSDT (API publique de Binance, sinon de Bybit) : collecte_marches_bots.py sur le serveur.
- ⚠ Périodes des cryptomonnaies : leurs cours ne commencent qu'en 2015-2016 ; réglage 2016-2019, épreuve 2020-2026.
  Indices : réglage 2004-2015, épreuve 2016-2026 comme annoncé.
- Rendement futur : somme des log-rendements des jours t+1 à t+5. Agitation future : log de l'écart-type des
  rendements t+1 à t+5 (annualisé), comparé en tenant compte de l'agitation présente (log de l'écart-type des 20 derniers
  jours, mis dans la régression).
- Famille 1 (suiveurs de tendance, Moskowitz, Ooi et Pedersen 2012) : signal = moyenne de signe(ln P_t − ln P_{t−k})
  pour k = 21, 63 et 252 jours de cotation ; position = signal × 10 % / volatilité annualisée des 60 derniers jours
  (plafond 2) ; flux du jour = variation de la position. Attendu : flux > 0 → rendement futur > 0.
- Famille 2 (ciblage de volatilité) : exposition = min(2 ; 10 % / volatilité annualisée des 20 derniers jours) ; flux =
  variation relative de l'exposition. Attendu (A2) : flux > 0 → rendement futur > 0 ; (A3) ventes forcées =
  max(0 ; −flux) → agitation future plus forte, à agitation présente égale.
- Famille 3 (rééquilibrage, Harvey, Mazzoleni et Melone 2025) : pour chaque mois, au 6e jour de cotation avant la fin,
  écart D = rendement du NASDAQ depuis le début du mois moins celui d'une obligation à 10 ans (rendement quotidien
  approché : −8 × variation du taux + taux / 252). Résultat : rendement du NASDAQ des 5 derniers jours du mois. Attendu :
  D > 0 → rendement < 0. NASDAQ seulement (pas de taux japonais quotidien ; pas de fonds de pension en cryptomonnaies).
- Famille 7 (cryptomonnaies) : taux de financement du jour = somme des taux versés ce jour-là (toutes les 8 heures).
  Attendu : (A5) taux élevé → rendement futur < 0 ; (A6) taux élevé → agitation future plus forte, à agitation présente
  égale. Les positions ouvertes n'ont pas d'historique public long : seul le taux de financement est utilisé. Si aucune
  des deux plateformes ne répond, la famille 7 est retirée et l'auteur est prévenu.
- Tests de la partie A, tous sur la période d'épreuve, pente d'une régression avec constante, tirage par blocs
  mensuels (2 000 tirages, graine 20261211), p unilatéral = part des tirages du mauvais côté de zéro :
  A1 famille 1 × 4 actifs, A2 famille 2 × 4, A3 ventes forcées × 4, A4 famille 3 × NASDAQ, A5 financement × 2,
  A6 financement × agitation × 2 = 17 tests ; Holm sur les 17.
- ⚠ Poids de la foule (partie B) : les publications ne donnent pas de parts de marché comparables pour ces familles ;
  les poids sont donc estimés sur la période de réglage (régression du rendement des 5 jours suivants sur les flux
  standardisés des familles 1, 2, 3 et 7, et de l'agitation future sur les ventes forcées et le financement).
- Banc de la partie B : celui de l'essai marches-largeur (départ tous les 5 jours de cotation, horizons 7, 30 et 90
  jours, seuils à ±2, 5, 10 et 20 %, formes « à la date » et « atteint avant », jugées sur les clôtures), sur la période
  d'épreuve. Référence = méthode actuelle du bot sur ce banc : loi de Student à variance 1 (degrés de liberté réglés
  par actif et horizon sur la période de réglage), volatilité des 30 derniers jours, sans dérive. Foule = même loi, avec
  la dérive prévue des 5 jours (appliquée une fois, pas multipliée par l'horizon) et la volatilité multipliée par
  l'agitation prévue. Perte logarithmique bornée à [0,001 ; 0,999], tirage par blocs mensuels ; la foule tient si la
  différence de perte est < 0 avec un intervalle à 95 % entièrement < 0.
- Forme « atteint avant » avec dérive (loi de Student) : réflexion sur la distance au seuil diminuée de la dérive
  (distance |x − m| si la dérive ne franchit pas le seuil, sinon probabilité 1). Précision ajoutée sans avoir
  ouvert les données ; elles étaient arrivées sur le dépôt deux minutes plus tôt (8 h 24 UTC), le texte est daté 8 h 26.
- Calcul : mise_au_point/marches_bots.py ; résultat registre/marches-bots.json ; une seule passe.
