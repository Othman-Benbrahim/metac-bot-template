# Préenregistrement : affiner la brique des seuils de prix par la largeur de la distribution (2026-12-10)

Statut : VALIDÉ par l'auteur le 2026-12-10 à 21 h 48, avant tout calcul. Une seule passe sur la période d'épreuve.

## Question
Nos sources améliorent-elles la brique des seuils de prix (`seuils_prix.py`, marche au hasard log-normale sur la
volatilité des 30 derniers jours) ? On cherche surtout du côté de la LARGEUR de la distribution (ampleur des
mouvements, queues, rendez-vous datés). Un bras « direction » est mesuré à côté, sans attente particulière.

## Données (déjà collectées, `registre/fred.csv`, aucune nouvelle source)
Sept actifs, cours quotidiens : S&P 500 (SP500, depuis déc. 2016), Nasdaq Composite (NASDAQCOM), Dow Jones (DJIA,
depuis déc. 2016), bitcoin (CBBTCUSD), éther (CBETHUSD, depuis mai 2016), Brent (DCOILBRENTEU), WTI (DCOILWTICO) ;
les autres depuis janvier 2015. Calendrier : dates des décisions du FOMC (`ecosystemes/fomc-reunions.csv`, depuis 1994).
Interdit, comme toujours : cotes de marchés de prédiction, prévisions de foule, volatilité implicite (le VIX est dans
fred.csv mais n'est PAS une entrée).

## Questions fabriquées à partir de l'historique (aucun modèle de langue, aucun coût, aucune fuite)
- Une date de départ tous les 5 jours de cotation, pour chaque actif.
- Trois horizons : 7, 30 et 90 jours civils.
- Huit seuils par départ : ±2 %, ±5 %, ±10 %, ±20 % du dernier cours connu.
- Deux formes : « au-dessus (ou au-dessous) du seuil À la date » et « seuil atteint AVANT la date » (sur les cours
  de clôture quotidiens).
- Issue lue dans la même série. Une question n'existe que si son échéance est connue.

## Périodes
- Mise au point (réglage des paramètres) : départs du 1er janvier 2015 au 31 décembre 2022.
- Épreuve, une seule passe : départs du 1er janvier 2023 au dernier départ dont l'échéance est connue au jour du
  calcul. Aucun réglage après avoir vu l'épreuve.

## Bras comparés
- **B0, référence** : la brique actuelle (volatilité des 30 derniers rendements, loi normale des log-prix, pas de dérive).
- **V1, vagues d'agitation** : volatilité GARCH(1,1) au lieu de la moyenne sur 30 jours (paramètres par actif réglés
  sur la mise au point).
- **V2, queues épaisses** : loi de Student au lieu de la loi normale (degrés de liberté par actif réglés sur la mise
  au point), même volatilité que B0.
- **V3, rendez-vous datés** : chaque décision du FOMC dans la fenêtre ajoute une part de variance, égale à l'excès
  moyen de rendement au carré des jours de FOMC sur la mise au point (par actif).
- **V4, direction** : dérive égale à la moitié du rendement moyen des 90 derniers jours (tendance récente), sinon B0.
- **V5, ensemble** : V1 + V2 + V3 réunis (combinaison fixée d'avance, pas choisie après coup).
- L'indice de risque géopolitique (Caldara et Iacoviello) et l'attention médiatique sont REPORTÉS à un second essai :
  il faut d'abord valider et collecter leurs historiques.

## Mesure et critère de réussite
- Score principal : perte logarithmique moyenne (plus bas = mieux) ; Brier en second.
- Les questions se recoupent (départs voisins) : intervalles à 95 % par rééchantillonnage par blocs (blocs = mois de
  départ), 2 000 tirages, graine fixée.
- Un bras GAGNE si la différence de perte logarithmique (bras − B0) a son intervalle à 95 % entièrement sous 0, après
  correction de Holm sur les cinq bras. Résultat donné aussi par actif, par horizon et par forme, sans critère (lecture).
- Vérification secondaire, descriptive : les 77 vraies questions de seuil déjà résolues du registre (trop peu pour
  trancher).
- Un bras gagnant n'entre dans le bot qu'après relecture par un agent indépendant (il touche les prévisions postées).
- Un résultat nul ou négatif est publié tel quel.

## Page « Laboratoire des marchés » (demande de l'auteur, 21 h 42)
Page à part dans lecteur-local, reliée à la carte des écosystèmes : courbes des sept actifs, éventail de la brique
(fourchettes 10-90 % pour les 30 prochains jours), puis, après l'épreuve, le score de chaque bras par actif et une
courbe de calibration. Mise à jour chaque jour par le serveur. L'affichage de la brique actuelle n'est pas un calcul de
l'essai.

## Précisions techniques (écrites après la validation, AVANT tout calcul ; elles ne changent ni les bras ni le critère)
- Probabilités bornées à [0,001 ; 0,999] pour tous les bras avant le calcul des pertes.
- Temps en jours civils / 365 comme la brique ; nombre de pas quotidiens d'un horizon h = arrondi(h × N / 365), N = 252
  (indices, pétrole) ou 365 (cryptomonnaies).
- « Atteint avant » : principe de réflexion (comme la brique) ; pour V4, formule du maximum d'un mouvement brownien avec
  dérive ; pour la loi de Student, deux fois la probabilité de dépasser le seuil à l'échéance.
- V1 : GARCH(1,1) gaussien, maximum de vraisemblance sur les rendements de la mise au point ; variance de l'horizon =
  somme des variances prévues pas à pas. Filtre poursuivi jusqu'au jour de départ avec les paramètres figés.
- V2 et V5 : degrés de liberté de Student par actif ET par horizon, réglés sur la mise au point (rendements de
  l'horizon divisés par l'écart-type prévu du bras), loi de Student ramenée à une variance égale à 1.
- V3 : excès de variance = moyenne des rendements au carré les jours de décision du FOMC moins celle des autres jours,
  sur la mise au point, ramené à 0 s'il est négatif.
- Holm : valeur p bilatérale tirée du rééchantillonnage (deux fois la plus petite des parts de tirages au-dessus et
  au-dessous de 0), seuil 0,05 ; un bras gagne si sa valeur p corrigée est sous 0,05 ET sa différence moyenne sous 0.


## Étape suivante (validée par l'auteur le 2026-12-10 à 22 h 02, après l'épreuve seulement)
Si un bras gagne et entre dans le bot : réévaluation mensuelle « champion contre challenger ». Chaque mois, les
paramètres sont réglés à nouveau sur tout le passé connu (challenger) ; le mois suivant, challenger et version en place
(champion) sont jugés sur les questions fabriquées de ce mois ; le challenger ne remplace le champion que s'il gagne.
Rappel : un « recalage en continu sur les erreurs passées » des fourchettes de prix a déjà été essayé et rejeté
(inventaire des hypothèses du 2026-12-06) ; ici on ne corrige pas les erreurs, on règle à nouveau les mêmes paramètres.
Le protocole détaillé sera écrit et validé avant de tourner. Coût nul (calcul sur le serveur).

## Compte rendu de la passe et de la relecture (2026-12-10, soir)
- Passe unique de l'épreuve : 22 h 08 (heure de Paris ; 21:08Z dans le JSON), sans relance (`--refaire` jamais
  utilisé). La section « Étape suivante » a été écrite et validée AVANT, à 22 h 02 ; « après l'épreuve seulement » veut
  dire qu'elle ne s'appliquera qu'après. Avant la passe, un seul essai de fonctionnement a tourné, sur la période de
  réglage (départs avant 2023) uniquement.
- Vérification secondaire : 150 lignes (142 questions distinctes), et non 77 comme écrit plus haut (77 venait d'un autre
  décompte, celui de la famille « Marché, prix » du 05/12 ; la lecture du calibrage d'origine, reprise ici, en reconnaît 150) ; descriptive, sans critère.
- Relecture indépendante (agent sans part au calcul) : « prêt », aucun problème bloquant ; réglage refait avec données
  coupées au 31/12/2022 identique ; brique branchée identique au banc (écart 2·10⁻¹⁴ sur 3 000 questions).
- Branchement : V2 pour les seuils des sept actifs FRED ; loi normale gardée au-delà de 120 jours (prudence, gain nul à
  90 jours) et pour les fourchettes numériques et les actions. Avec la borne du bot [0,01 ; 0,99], le gain attendu est
  −0,0040 [−0,0057 ; −0,0022].

