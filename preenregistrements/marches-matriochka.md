# Préenregistrement : la brique des prix en matriochka (2026-12-10)

Statut : VALIDÉ par l'auteur le 2026-12-10 à 22 h 38, avant tout calcul. Une seule passe pour la confirmation A ;
une seule lecture le 31/03/2027 pour la confirmation B.

## Question
La brique des seuils de prix (loi de Student depuis le 10/12) est trop sûre d'elle sur les questions « atteint avant » :
déjà sur la période de réglage 2015-2022, la tranche 80-90 % se réalise 71 % du temps (85 % annoncé), et 82 % pour la
tranche 90-100 % (94 % annoncé). Une cause connue : la formule suppose un prix suivi en continu, alors que la question se
juge sur les cours de clôture ; un niveau frôlé en séance mais pas à la clôture ne compte pas. Peut-on corriger, couche
par couche (principe de la matriochka de l'auteur), sans sur-apprendre ?

## Bras (référence = la brique en service, R)
- **C1, correction de continuité** (formule fixe de Broadie, Glasserman et Kou, 1997 : le seuil est éloigné de
  0,5826 × σ × √(1 jour de cotation) pour les questions « atteint avant »). Aucun paramètre réglé.
- **C2, C1 + recalage global** : une seule correction des probabilités (régression logistique sur la log-cote), réglée
  sur 2015-2020.
- **C3, C1 + recalage en matriochka** : couches emboîtées 1. tous actifs ; 2. famille (indices, cryptomonnaies,
  pétrole) ; 3. actif ; 4. forme × horizon. Chaque couche est réglée sur 2015-2020 et n'est GARDÉE que si elle bat la
  couche du dessus sur 2021-2022 (intervalle à 95 % par blocs mensuels entièrement sous 0) ; sinon on s'arrête à la
  couche du dessus. Le découpage retenu est figé avant la confirmation.

## Confirmation, une seule passe, sur des données jamais regardées
La période 2023-2026 des sept actifs a déjà servi (essai marches-largeur, et l'excès de confiance y a été vu) : elle
n'est PAS reprise comme épreuve. Deux confirmations :
- **A. Actifs neufs** (immédiate) : cours FRED quotidiens jamais utilisés dans un essai, à ajouter à la collecte FRED :
  Nikkei 225 (NIKKEI225), litecoin (CBLTCUSD), bitcoin cash (CBBCHUSD), gaz naturel Henry Hub (DHHNGSP, déjà collecté),
  et les taux de change euro-dollar, dollar-yen, livre-dollar, dollar canadien, franc suisse (DEXUSEU, DEXJPUS,
  DEXUSUK, DEXCAUS, DEXSZUS). Départs de 2016 à aujourd'hui. Chaque actif neuf reçoit les couches de sa famille quand
  elle existe (Nikkei → indices ; litecoin, bitcoin cash → cryptomonnaies ; gaz → énergie), sinon les couches
  communes ; la couche « actif » ne s'y applique pas.
- **B. Les sept actifs, en avant** : départs à partir du 14/12/2026 ; lecture unique le 31/03/2027 (questions dont
  l'issue est connue à cette date). Seule confirmation possible de la couche « actif ».
Mêmes questions que l'essai précédent (horizons 7, 30, 90 jours ; seuils ±2 à ±20 % ; deux formes ; un départ tous les
5 jours de cotation ; probabilités bornées à [0,001 ; 0,999]).

## Critère
Perte logarithmique ; écart au bras R ; intervalle à 95 % par blocs (mois de départ), 2 000 tirages, graine fixée ;
Holm sur les trois bras. Un bras gagne s'il gagne sur A ; il n'est branché qu'après relecture indépendante. B confirme
ou infirme la couche « actif » le 31/03/2027. Résultat publié tel quel, sur la page du laboratoire des marchés.

## Limites déclarées
- Les taux de change bougent moins et autrement que les actions et les cryptomonnaies : c'est voulu (épreuve hors
  famille), mais un échec n'y prouverait pas un échec ailleurs.
- La correction de continuité suppose une marche au hasard : avec la loi de Student, elle est appliquée telle quelle,
  sans démonstration.

## Précisions techniques (écrites après la validation, AVANT tout calcul ; elles ne changent ni les bras ni le critère)
- Fenêtres : réglage = départs 2015-2020 dont l'échéance tombe avant le 1/1/2021 ; choix des couches = départs
  2021-2022 dont l'échéance tombe avant le 1/1/2023. Une fois le découpage figé, ses corrections sont réglées à nouveau
  sur toute la période 2015-2022 avant la confirmation.
- Correction de continuité : écart d'un jour de cotation = volatilité annuelle de la brique / √N (N = 252 ou 365) ;
  le seuil est éloigné du cours de départ de 0,5826 fois cet écart, pour les seules questions « atteint avant ».
- Recalage : p' = 1 / (1 + exp(−(a + b · logit p))), a et b par maximum de vraisemblance. Couche 4 = forme × horizon
  à l'intérieur de chaque actif.
- Actifs neufs : la brique en service n'a pas de loi de Student pour eux ; R y est donc la loi normale, et les bras
  C1 à C3 s'y construisent sur la loi normale. Familles : Nikkei → indices ; litecoin, bitcoin cash → cryptomonnaies ;
  gaz naturel → pétrole et énergie ; taux de change → couches communes seulement.


## Compte rendu de la confirmation A et de la relecture (2026-12-10, soir)
- Passe unique (22 h 53) : 246 224 questions sur les 9 actifs neufs. Les trois bras gagnent : C1 −0,0110
  [−0,0126 ; −0,0094] ; C2 = C3 −0,0079 [−0,0096 ; −0,0061] (aucune couche sous « tous actifs » n'a battu la couche
  commune sur 2021-2022 : la matriochka s'est arrêtée au premier niveau).
- C1 retenu plutôt que C2 et C3 : formule sans paramètre, sans effet sur les questions « à la date », que le recalage
  dégrade (+0,0059) ; sur les « atteint avant » hors taux de change, C2 ferait un peu mieux que C1 (−0,0450 contre
  −0,0429). Limite : le recalage a été réglé sur des probabilités de Student puis appliqué à des probabilités normales.
- Relecture indépendante : « pas prêt » pour un branchement général. Les questions fabriquées se jugent sur les
  clôtures ; les vraies questions « reach / hit » se jugent le plus souvent sur le plus haut ou le plus bas de séance,
  où la brique est plutôt trop prudente (contrôle exploratoire, non préenregistré : 95 vraies questions, 21,6 % annoncé,
  27,4 % réalisé ; C1 y ferait moins bien, +0,031 [−0,000 ; +0,067]).
- Décision : C1 n'est branché QUE pour les questions dont le titre dit qu'elles se jugent sur la clôture (close,
  closing, settle) ; les autres questions « atteint avant » gardent la brique telle quelle. Piste ouverte : un essai
  préenregistré sur les questions jugées au plus haut ou au plus bas de séance (il faut des cours avec plus haut et plus
  bas quotidiens, absents de FRED).
- Un excès de confiance résiduel subsiste après C1 sur les questions fabriquées (90-100 % : 91,6 % annoncé, 88,2 %
  réalisé).
