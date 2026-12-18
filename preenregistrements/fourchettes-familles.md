# Fourchettes numériques : étendre les fourchettes calibrées à d'autres séries de niveau (préenregistrement, 2026-12-17)

Validé par l'auteur le 2026-12-17 à 21 h 19 (« Oui »). Né du diagnostic du 17/12 : médianes souvent justes mais
fourchettes du modèle trop larges (USD1, or, riesgo país, NVDA) ; couverture des questions numériques du bot : 12 % hors
de la fourchette 10-90 au lieu de 20 %. Pour les séries qu'on peut suivre, la fourchette du modèle serait remplacée par
une fourchette calibrée sur l'historique, comme pour le bitcoin, le Brent ou le Nasdaq depuis le 20/11.

## Familles
- Taux (FRED, quotidien) : rendements du Trésor américain à 2, 10 et 30 ans (DGS2, DGS10, DGS30).
- Changes (FRED, quotidien) : euro, yen, yuan, peso mexicain, real brésilien contre le dollar (DEXUSEU, DEXJPUS,
  DEXCHUS, DEXMXUS, DEXBZUS).
- Métaux (Twelve Data, déjà utilisé par le bot) : or et argent au comptant (XAU/USD, XAG/USD).

## Modèle (rien n'est réglé sur les données jugées)
- Changes et métaux : log-normale sans dérive, volatilité sur les 30 derniers rendements, centiles 10, 20, 40, 60, 80, 90.
- Taux : loi normale de la variation en points (un taux peut être proche de zéro), même fenêtre.

## Calibrage
Un départ tous les 7 jours depuis 2018, horizons de 7 et 14 jours, comme la brique en service.

## Critère, par famille (le même que la brique en service)
Couverture de l'intervalle 80 % entre 0,75 et 0,85 et de l'intervalle 60 % entre 0,55 et 0,65, aux deux horizons. Une
famille qui passe est proposée au branchement (décision de l'auteur ; distribution du modèle scellée à côté) ; une
famille qui échoue n'est ni branchée ni retouchée sur ces données.

## Contrôles automatiques
1. Chaque fourchette n'utilise que des valeurs antérieures au départ.
2. Mêmes départs pour toutes les séries d'une famille.
3. Sanité : la brique en service, recalculée par le même programme, retrouve sa couverture publiée (0,751 à 7 jours
   pour la famille FRED).

## Limite connue
Riesgo país, dollar « blue » argentin, taux de Téhéran, offre de stablecoins : pas de série chez nous ; ils restent à
la fourchette du modèle. Coût : 0 $ (aucun modèle de langue).

## Précisions techniques (écrites après validation, avant tout calcul sur les familles)
- Programme : mise_au_point/fourchettes_familles.py ; résultat : registre/fourchettes-familles.json ; passe unique
  dans GitHub (workflow banc_fourchettes_familles.yaml).
- Contrôle 3 : calculé sur registre/fred.csv tel qu'il était au commit 08254c8a (celui qui a publié 0,751 / 0,580 /
  0,763 / 0,579 sur 2 772 départs le 2026-11-20), avec les départs propres à chaque actif comme le programme d'origine.
  Lancé à l'avance (aucune famille calculée) : 2 772 départs, 0,751 / 0,580 / 0,763 / 0,579, passe. Exigé : mêmes
  nombres de départs, couvertures à 0,001 près.
- Volatilité annualisée avec 252 jours de cotation pour les trois familles ; valeur réelle = première observation à
  l'échéance ou après ; séries lues depuis le 2016-06-01 (pour avoir 30 valeurs avant le premier départ de 2018).
- Départs communs : tous les 7 jours à partir du plus tard des premiers départs possibles des séries de la famille,
  jusqu'au plus tôt des derniers. Une série introuvable rend la famille non conclue (critère non lu).
- Pas de critère d'ensemble toutes familles confondues : chaque famille est jugée seule.
- Corrections de relecture (avant tout calcul) : une famille dont une série est introuvable est « non conclue », ni
  réussite ni échec, et n'annule pas les autres familles ; robots.txt de FRED vérifié ; contrôle 2 vérifié (mêmes
  nombres de fourchettes pour toutes les séries d'une famille) ; diagnostic sans effet sur le verdict : observations
  par an et observations de week-end de chaque série (une série cotée le week-end aurait une volatilité diluée avec 252).

## Avenant du 2026-12-18 : famille métaux (écrit AVANT tout calcul sur les métaux)
La passe du 17/12 a laissé les métaux « non conclue » : l'argent (XAG/USD) n'est pas dans l'offre gratuite de Twelve
Data (sonde du 18/12 : « available starting with the Grow or Venture plan »). Décision de l'auteur (18/12, 5 h 08) :
clé gratuite Alpha Vantage. Rien d'autre ne change.
- Or : Twelve Data XAU/USD, comme prévu. Argent : Alpha Vantage, GOLD_SILVER_HISTORY, symbole XAG, quotidien
  (sonde du 18/12 : 5 335 valeurs de 2012-01-02 au 2026-12-17 ; robots.txt d'alphavantage.co absent, rien d'interdit).
- Alpha Vantage donne 7 jours sur 7 : pour les deux séries des métaux, samedis et dimanches retirés (volatilité
  annualisée avec 252 jours, comme prévu).
- Mêmes départs communs, horizons, critère et contrôles 1 à 3 ; passe unique des métaux seuls (workflow
  banc_fourchettes_metaux.yaml, `--metaux`) ; résultat dans registre/fourchettes-familles-metaux.json (le résultat du
  17/12 pour les taux et les changes n'est pas touché).
