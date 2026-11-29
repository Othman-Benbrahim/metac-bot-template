# Seuils de prix : avenant WTI (préenregistrement, 2026-11-29, 9 h 40)

Références : `seuils-de-prix-reference.md`, `seuils-de-prix-calibrage.md` (critère atteint le 2026-11-20 sur 138
questions, M − I = −0,2062). Décision de l'auteur (2026-11-29, 9 h 32) : « fait les deux dans l'ordre » (WTI d'abord,
banc GPR ensuite).

## Constat (avant calcul, issues non lues)
Questions de seuil sur le pétrole au registre (jugement + mise au point) : 17 distinctes. Le motif de
`seuils_prix.actif` ne reconnaît que « Brent » : les questions « WTI » et « Crude Oil (CL) » (contrat NYMEX sur le WTI)
échappent à la brique. La série FRED DCOILWTICO (prix au comptant du WTI, EIA) est déjà collectée depuis 2015.

## Changement
- Nouvel actif `DCOILWTICO`, motif : « WTI » ou « Crude Oil (CL) » ; 252 jours de cotation par an. Un titre qui cite à
  la fois Brent et WTI reste non reconnu (règle existante : un seul actif).
- Porte `PETROLE_WTI_DANS_LE_BOT = False` tant que le critère ci-dessous n'est pas lu ; les fourchettes (questions
  numériques) ne sont pas touchées (famille calibrée inchangée).
- Pas de cours frais API Ninjas pour le WTI dans cet avenant (nom de série non vérifié) : si le dernier prix FRED a plus
  de 5 jours, la brique se tait.

## Calcul (règles du calibrage du 20/11, inchangées)
- Même script (`mise_au_point/seuils_prix_essai.py --petrole`), mêmes règles de type, de sens, de seuil, d'échéance ;
  témoin I calculé sur l'ensemble des questions de prix hors actions (comme le 20/11), WTI compris.
- Critère lu sur le sous-ensemble pétrole (Brent + WTI). Le fichier du 20/11 (`seuils-prix.json`) n'est pas réécrit ;
  sortie : `registre/mise-au-point/seuils-prix-petrole.json`.
- Un seul passage. Relance seulement pour une erreur de MESURE prouvée (lecture de titre), consignée ici avant.

## Critère
Le mécanisme est déjà validé ; la question est seulement de savoir si le WTI s'y comporte mal. **WTI branché si la
moyenne M − I sur le sous-ensemble pétrole est < 0.** L'intervalle à 90 % est rapporté mais ne décide pas : avec moins de
20 questions, il contiendra presque sûrement 0. Sinon, la porte reste fermée.

## Rapporté sans effet sur le critère
- Nombre de questions pétrole reconnues, par actif et par type ;
- σ × 1,5 sur le sous-ensemble ;
- Biais attendu sur « hit (HIGH) / (LOW) » : ces questions se jugent sur le plus haut ou le plus bas de séance, nous
  n'avons que les clôtures, le modèle doit donc sous-estimer les franchissements ; on compte les questions « touche »
  résolues oui avec p_M < 0,5.

## Après
Si le critère est atteint, la porte s'ouvre ; le changement touche la prévision postée, donc relecture par un agent
indépendant avant de dire « prêt ».

## Résultat (2026-11-29, 9 h 50, passage unique)
Sortie : `registre/mise-au-point/seuils-prix-petrole.json`. Sous-ensemble pétrole : 12 lignes, 11 questions distinctes
(Brent 2, WTI 10 ; sur les 17 recensées, les autres ont une forme non reconnue : « cost more than », « all-time high »,
« exceed … in 2021 »…). **M − I = −0,2978, intervalle à 90 % [−0,4643 ; −0,1217] : critère atteint** (l'intervalle exclut
même 0). Rapporté : σ × 1,5 → −0,2869 ; questions « touche » résolues oui : 4, dont 2 avec p_M < 0,5 (biais attendu des
plus hauts de séance, pas assez de cas pour corriger). Ensemble hors actions avec le WTI : 148 lignes, M − I = −0,2112
[−0,273 ; −0,149] (le 20/11 : −0,2062 sur 138). Porte ouverte après relecture.

## Relecture indépendante (2026-11-29, 10 h 20) : « prêt », aucun défaut bloquant
Défauts mineurs, consignés sans changer les règles de lecture (ce qui demanderait un nouveau préenregistrement) :
1. « hit (LOW) » : le motif BAS ne connaît pas « low », le sens est lu « au-dessus ». Sans effet sur la probabilité
   (toucher est symétrique), mais le commentaire posté écrit « above ».
2. « close above … before la fin de 2023 » est classé « à la date » (mot close) au lieu de « touche » : une ligne sur 12,
   M − I passerait d'environ −0,298 à −0,286 ; verdict inchangé. Même règle que le calibrage du 20/11.
3. Fraîcheur : pas de cours frais pour le WTI, la brique se tait dès que le dernier prix FRED a plus de 5 jours ; le banc
   utilisait des prix plus frais que ceux du bot (limite déjà présente pour le Brent).
4. Échéance non lue pour « in <mois> » : décalage d'un jour possible.
5. Tests ajoutés pour 1 et 2 (comportement actuel figé, pour voir tout changement futur).

## Avenant 2 : cours frais du WTI (2026-11-29, 10 h, décision de l'auteur « On fait les deux »)
Constat de la relecture : sans secours, la brique WTI se tait dès que le dernier prix FRED a plus de 5 jours. Source
déjà validée le 2026-11-24 (API Ninjas, offre gratuite, dernier règlement journalier). Nom vérifié sur la page de l'API
(api-ninjas.com/api/commodityprice) : `crude_oil`, contrat racine CL (NYMEX, WTI), disponible en offre gratuite.
Changement : `cours_frais.NOMS["DCOILWTICO"] = "crude_oil"` ; mêmes règles que le Brent (cours admis seulement s'il date
d'avant la date d'information, à 5 jours au plus ; volatilité toujours tirée de FRED). Pas de banc possible : l'offre
gratuite n'a pas d'historique ; c'est la règle déjà appliquée au Brent depuis le 24/11. Écart connu : le dernier prix
devient un contrat à terme proche (CL) alors que la volatilité vient du comptant (EIA) ; pour les questions « Crude Oil
(CL) », c'est le contrat même du critère. Relecture indépendante avant de dire « prêt ».
Relecture indépendante (2026-11-29, 10 h 35) : « prêt », rien de bloquant. Mineurs, déjà vrais pour le Brent : le cours
du jour même est admis (écart 0) alors que FRED exige une date strictement antérieure (pas de regard vers l'avant en
direct, l'API ne renvoie qu'un prix publié) ; `source_prix` peut garder un espace si l'API omet le contrat ; libellés
encore « Brent » ou « (FRED) » dans le workflow et `dossier_interne.py` ; petit écart de niveau CL / comptant EIA pour les
questions réglées sur le comptant.
