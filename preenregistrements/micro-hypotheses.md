# Micro-hypothèses de la carte — procédure automatique, validée une fois

Texte validé par l'auteur le 2026-12-11 à 14 h 40 (« Oui »), avec son ajout : « une fois confirmés, ces liens découverts
passeront par un test qui leur permettra de rentrer dans les critères du bot ; c'est le deuxième niveau de
vérification ». Idée de l'auteur (14 h 36) : sous-traiter à des automates et à des agents indépendants les tâches
redondantes de réflexion simple — tester un maximum de micro-hypothèses mesurables, celles qui passent le rasoir
d'Ockham, explorer les combinaisons existantes, et noter puis ajouter les angles morts de la carte.

## Une micro-hypothèse
Une série source, une série cible, un sens, un délai. Trois sortes :
1. Relations existantes : celles de la carte (relations des fiches et ponts entre fiches) qui ont une série aux deux
   bouts ; sens et délai écrits testés tels quels.
2. Chaînes : si A → B et B → C sont confirmées, on teste A → C au délai additionné.
3. Angles morts : deux compartiments qui ont chacun une série mais aucune relation sur la carte ; on teste s'ils
   bougent ensemble avec un décalage.

## Le test
Le même pour toutes : variations d'une période à l'autre (pas les niveaux). Deux périodes séparées : découverte
jusqu'à fin 2022, confirmation de 2023 à aujourd'hui. Une micro-hypothèse tient si elle passe les deux, dans le même
sens. Correction pour tests multiples de Benjamini-Hochberg (5 % de fausses découvertes) sur chaque lot.

## Ce que l'automate a le droit de faire sur la carte
- relation existante qui tient : statut « vérifié », avec la mesure en note ;
- relation existante qui tient dans le sens contraire : statut « contesté » ;
- angle mort qui tient : une fiche, et une relation ajoutée au statut « ombre » (visible, hors des calculs de
  propagation) ; l'auteur la promeut ou non.
Rien n'entre dans le bot automatiquement.

## Deuxième niveau (ajout de l'auteur)
Un lien confirmé n'entre dans les critères du bot qu'après un second test, préenregistré à part, qui mesure s'il
améliore les prévisions.

## Agents indépendants (modèles gratuits, sur le serveur)
- Chercheur de mesure : pour un compartiment sans série, propose une série publique gratuite qui le mesurerait ; fiche
  « mesure manquante » ; la collecte n'est ajoutée qu'ensuite, si la source respecte les règles de l'auteur.
- Relecteur : pour chaque angle mort qui tient, un agent qui n'a pas vu le calcul dit s'il existe un mécanisme
  plausible ou si c'est probablement une cause commune ou une coïncidence ; son avis va sur la fiche, il ne bloque rien.

## Rythme
Un lot par semaine sur le serveur ; une page montre les relations confirmées, contestées, les angles morts trouvés et
les mesures manquantes.

## Précisions techniques (écrites après la validation, avant tout calcul ; elles ne changent ni les sortes, ni le
## test, ni les droits de l'automate)
- Séries : première série utilisable de chaque compartiment (même règle que calibrer.py, pas de choix de la meilleure
  paire) ; pas commun semaine (si les deux séries sont au plus hebdomadaires) sinon mois ; variations d'une période à
  l'autre ; retards k = 0 à 12 pas ; au moins 24 couples par période.
- Découverte (périodes de 2022 ou avant) : retard retenu = celui de la plus forte |r| ; p bilatéral multiplié par 13
  (retards essayés ; les chaînes, à retard fixé, ne sont pas multipliées) ; Benjamini-Hochberg à 5 % sur tout le lot.
- Confirmation (périodes de 2023 et après) : au retard et dans le sens trouvés à la découverte, p unilatéral ;
  Benjamini-Hochberg à 5 % sur les survivants. Tient = survit aux deux.
- Classement d'une relation existante qui tient : sens trouvé = sens écrit (ou sens écrit « ± ») → « vérifié » ; sens
  trouvé opposé au sens écrit « + » ou « − » → « contesté ».
- Chaînes : second lot, construit APRÈS le premier à partir de ses relations confirmées, avec sa propre correction de
  Benjamini-Hochberg ; retard fixé (somme des deux), au plus 24 pas, même pas de temps aux deux maillons.
- Statuts : l'automate ne change que des relations au statut « à vérifier » (jamais un statut posé par l'auteur) ; il
  écrit dans registre/micro-hypotheses/carte-auto.json, que le chargeur de la carte applique ; les relations « ombre »
  ajoutées dans une même fiche y entrent ; celles entre deux fiches restent dans ce fichier et sur la page (pas de
  statut « ombre » pour les ponts).
- Angles morts : paires ordonnées de compartiments à série, sans relation ni pont dans un sens ou dans l'autre, séries
  différentes, lieux compatibles (règle de calibrer.py).
- Agents : decouverte_ia.demander (modèles gratuits, plafond d'appels) ; au plus 20 compartiments sans série par lot pour
  le chercheur de mesure ; relecteur pour chaque angle mort qui tient (plafond 40 par lot).
- Code : micro_hypotheses.py ; résultats registre/micro-hypotheses/ (lot daté, fiches, mesures manquantes, carte-auto).

## Filtres des angles morts (validés par l'auteur le 2026-12-11 à 16 h 14)
Proposés APRÈS un passage d'essai sans agents (déclaré à l'auteur) : 266 des 338 angles morts trouvés étaient
simultanés, 240 comparaient deux séries de la même source, et des paires revenaient plusieurs fois. Pour les seuls
angles morts : (1) au moins une période de décalage (retards 1 à 12, p multiplié par 12) ; (2) pas deux séries de la
même source (même préfixe d'adaptateur) ni deux séries météorologiques (meteo, climat, era5, pluie) ; (3) une seule
fois chaque paire de séries (premier couple de compartiments rencontré, ordre alphabétique). Relations existantes et
chaînes inchangées.

## Filtres contre les faux positifs (ajout du 2026-12-14, accord de l'auteur à 15 h 20 : « ça évitera les faux positifs »)
Proposés après lecture du lot du 13/12 (paires qui mesurent la même chose, sens tirés d'un retard 0, mesures proposées
introuvables). Appliqués à partir du lot suivant, à tous les lots et quel que soit le résultat ; jamais à rebours (les
statuts et ombres déjà écrits restent tels quels).
- F1, même quantité : une paire n'est pas testée (relations, ponts, angles morts, chaînes) si les deux séries sont la
  même série transformée (« :var12 »), la même paire de pays dans les deux sens (gestes A→B et B→A), deux mesures de trafic
  d'un même port ou détroit (FMI PortWatch, sous ses différents préfixes ; ex. navires et pétroliers à Ormuz), un même
  lieu par deux sources météorologiques, ou un même taux par deux sources (table EQUIVALENTS de micro_hypotheses.py :
  BRI zone euro = BCE ; BRI États-Unis = Fed). Précisé avant le premier lot après relecture indépendante : la règle
  « même lieu, même source » est limitée au trafic PortWatch (ailleurs, deux mesures d'un même lieu peuvent mesurer des
  choses différentes : PIB et consommation d'un pays, pollution et décès).
- F2 ne réécrit jamais un statut déjà présent dans carte-auto.json (« co-mouvement » ne remplace pas un « vérifié »
  ou un « contesté » posé par un lot précédent).
- F2, retard 0 : une relation qui tient à retard 0 reçoit le statut « co-mouvement » (ni vérifiée ni contestée, la
  carte la laisse « à vérifier ») ; une chaîne à retard 0 n'entre pas en ombre.
- F3, mesures proposées : gardées sur la page seulement si leur adresse répond (code < 400, robots.txt respecté) ;
  sinon écrites avec « rejetee » et son motif (pas d'adresse, robots.txt, code d'erreur) pour ne pas redemander,
  comptées à part dans le lot, et retirées des pistes de mesures (page et hypotheses_actualite).

## Chercheur de mesures par Keenable (2026-12-15, demande de l'auteur à 11 h 23)
Le chercheur de mesures manquantes cherche d'abord par Keenable et choisit dans la liste des résultats (procédure de
puits_grises.chercher_puits : adresse vérifiée, accès payant, série annuelle et historique trop récent écartés). Il ne
pose la question « de mémoire » au modèle que si la recherche ne donne rien ; chaque proposition dit d'où elle vient
(« par » : keenable ou memoire). Le filtre F3 s'applique toujours.
