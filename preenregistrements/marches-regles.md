# Préenregistrement : lire la règle de résolution (marches-regles, 2026-12-11)

Statut : VALIDÉ par l'auteur le 2026-12-11 à 2 h 46, avant tout calcul (validation groupée des quatre pistes).

## Règles communes
Règles communes : référence R = la brique des seuils de prix en service ; perte logarithmique ; écart à R ; intervalle à
95 % par blocs (mois de départ), 2 000 tirages, graine fixée ; Holm sur les bras d'un même essai ; probabilités bornées
à [0,001 ; 0,999] ; une seule passe ; relecture indépendante avant tout branchement ; résultat publié tel quel sur la page
du laboratoire. Aucune cote de marché, aucune prévision de foule, aucune volatilité implicite.

## Plan
- Constat de la nuit : la façon dont une question se juge (clôture ou plus haut de séance) change la bonne probabilité.
- Lecteur à écrire : dans le titre et les critères de résolution, il relève la place qui fait foi (Coinbase, Binance,
  CoinGecko, CME…), l'heure de coupure (UTC, New York), la forme (clôture, à tout moment, moyenne), le produit (comptant,
  contrat à terme).
- Épreuve : 60 vraies questions de prix tirées au hasard dans le registre (hors Metaculus), étiquetées à l'aveugle par
  l'auteur. Critère : au moins 90 % de bonnes lectures sur chaque champ. Si atteint, la brique choisit son modèle
  (clôture / séance) d'après le lecteur au lieu des seuls mots « close / settle ».
- Coût : environ 30 minutes d'étiquetage pour l'auteur.

Note : l'étiquetage par l'auteur est reporté (2 h 46, « trente minutes, c'est trop » ce soir) ; le lecteur sera écrit, l'épreuve attendra les étiquettes.

## Précisions (écrites avant toute étiquette)
- Le registre des questions ne garde que les titres : l'échantillon est tiré parmi les questions de prix de ForecastBench,
  qui gardent leurs critères de résolution (78 questions distinctes ; 60 tirées, graine 20261211 ; Kalshi 29,
  Polymarket 20, FRED 7, Manifold 3, yfinance 1).
- Le lecteur (regles_resolution.py) est commité AVANT les étiquettes ; ses sorties ne sont pas montrées à l'auteur.
- Page d'étiquetage : https://othman-benbrahim.github.io/lecteur-local/etiquetage-regles.html
