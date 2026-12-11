# Micro-hypothèses boursières — procédure automatique, validée une fois

Idée de l'auteur (2026-12-11, 16 h 43) : une section des micro-hypothèses rattachée aux mouvements boursiers. Au-delà de
Metaculus, ces pistes ont un potentiel de recherche et développement ; l'auteur veut aller plus loin.
Texte proposé puis validé par l'auteur le 2026-12-11 à 16 h 46 (« Je valide »).

## La procédure
- Cibles : les séries de marché déjà collectées — indices (NASDAQ, S&P, Nikkei…), BTC, ETH, pétrole, or, taux à 10 ans.
  Deux mesures pour chacune : la direction (rendement) et l'agitation (rendement en valeur absolue).
- Sources : toutes les séries de la carte qui ont un historique, plus les mécanismes du catalogue transversal qui ont un
  indicateur. Jamais de cote, de prévision de foule ni de volatilité implicite (VIX) en entrée.
- Test : le moteur des micro-hypothèses. Découverte jusqu'à fin 2022, confirmation depuis 2023, Benjamini-Hochberg à 5 %
  par lot. Retards de 1 à 12 semaines, jamais simultané (une relation simultanée ne prévoit rien).
- Deuxième niveau : une micro-hypothèse qui tient passe automatiquement au banc des questions de seuil synthétiques
  (améliore-t-elle la perte logarithmique de la brique des prix ?). Mesure seulement : rien n'entre dans le bot sans
  l'auteur.
- Mémoire : ce qui a déjà échoué (marches-humeur, marches-bots, combinaisons, familles…) n'est pas retesté.
- Rythme et affichage : un lot par semaine sur le serveur ; une section « Micro-hypothèses boursières » sur la page du
  laboratoire des marchés (gris / rouge / vert) ; un fichier texte hebdomadaire des vertes, téléchargeable, archivé au
  bout d'un mois par des liens numérotés.
- Avertissement écrit avant calcul : le nombre de tests est très grand (sources × cibles × 2 mesures × 12 retards) ; la
  correction en tient compte ; on attend très peu de vertes.

## Précisions techniques (écrites après lecture de la liste des séries disponibles, avant tout calcul ; elles ne changent
## pas la procédure)
- Cibles disponibles : NASDAQCOM et NIKKEI225 (registre/humeur-indices.csv), SP500 et DJIA (depuis fin 2016),
  CBBTCUSD (2015), CBETHUSD (2016), DCOILWTICO et DCOILBRENTEU (2015) — registre/fred.csv ; taux à 10 ans DGS10
  (registre/bots-taux.csv). L'or (ajout validé par l'auteur le 2026-12-11 à 17 h 02, avant tout calcul) : cours quotidien XAU/USD lu à la demande
  chez Twelve Data (offre gratuite, un appel par lot, essai du 2026-12-11 : 5 000 jours depuis le 2007-10-23 ; aucun
  cours écrit dans le dépôt), au pas semaine comme les autres cibles, avec le banc des seuils en second niveau (réglage
  sur 2022 et avant, épreuve depuis 2023). À défaut (appel en échec) : prix mensuel de la Banque mondiale (Pink Sheet,
  registre/matieres/banque-mondiale-mensuel.csv, série « Gold », depuis 1960), alors au pas mois seulement (sources
  regroupées au mois, retards 1 à 3 mois) et sans banc. (Correction du 2026-12-11, 16 h 58 : j'avais d'abord écrit à
  tort que l'or n'était pas collecté.)
- Mesures : rendement logarithmique hebdomadaire (dernière clôture de la semaine ISO ; pour DGS10, variation du taux en
  points) = direction ; sa valeur absolue = agitation.
- Sources : la première série utilisable de chaque compartiment de la carte (règle des micro-hypothèses), plus les séries
  du registre déjà rattachées à la carte. Exclues : les séries de marché cibles elles-mêmes, VIXCLS (volatilité
  implicite), toute cote ou prévision de foule. Les mécanismes du catalogue transversal entrent par les compartiments
  « tombe_sur » qui ont une série (leur indicateur est un texte, pas encore une série).
- Pas et retards : source au plus hebdomadaire → pas semaine, retards 1 à 12 semaines ; source mensuelle → pas mois
  (cible regroupée au mois), retards 1 à 3 mois. Variations d'une période à l'autre pour la source.
- Découverte : périodes de 2022 ou avant, retard de la plus forte |r|, p bilatéral multiplié par le nombre de retards
  essayés, au moins 24 couples ; Benjamini-Hochberg à 5 % sur tout le lot (toutes cibles, deux mesures). Confirmation :
  périodes de 2023 et après, même retard, même sens, p unilatéral ; Benjamini-Hochberg à 5 % sur les survivants.
  Vert = tient. Rouge = échoue. Gris = moins de 24 couples sur une des périodes (sortie : coupure propre à la paire,
  comme pour les hypothèses d'actualité, si l'historique commun le permet).
- Mémoire : un triplet (série source, cible, mesure) déjà jugé dans un essai de marché préenregistré, ou rouge à un lot
  précédent, n'est pas retesté ; une paire verte garde sa couleur.
- Deuxième niveau (mesure seulement) : pour les cibles qui ont le banc des seuils synthétiques (NASDAQCOM, NIKKEI225,
  CBBTCUSD, CBETHUSD), la source verte, décalée de son retard, est ajoutée comme variable de direction ou d'agitation
  (selon la mesure) au réglage du banc (mise_au_point/marches_bots_combinaisons.regler), réglée sur les jours de 2022 et
  avant, éprouvée sur les départs de 2023 et après (bootstrap par blocs mensuels, 2000 tirages, graine 20261211) ;
  pertinente si δ < 0, borne haute de l'IC < 0 et p de Holm < 0,05 sur les vertes du lot. Limite écrite d'avance : la
  période d'épreuve recouvre la période de confirmation du premier niveau ; les deux niveaux ne sont donc pas
  indépendants (le premier mesure un lien, le second un gain de prévision). Pour les autres cibles : « banc à
  construire ».
- Fichiers : registre/micro-boursieres/ (lot daté, mémoire, verts-DATE.txt). Section sur docs/marches.html du site.
- Rythme : dimanche, 6 h 17 UTC, sur le serveur. Code : micro_boursieres.py.
