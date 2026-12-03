# Profils de sources par domaine et par famille (préenregistrement, 2026-12-02, 22 h 05)

Étape 3 de la feuille de route de l'auteur (19 h 32 : « faire correspondre les catégories de questions avec les
sources disponibles »). Voie 1 retenue par l'auteur (21 h 54) : l'étiquetage plafonne vers 80 % par titre ; on
vérifie s'il suffit à l'usage réel, qui se fait source par source. Décision : « on continue » (21 h 55).
Écrit avant l'étiquetage complet et avant tout calcul de profil.

## Étiquetage (`etiquetage_domaines.calculer_tout`)
Étiqueteur version 2 (`etiquetage-domaines.md`) appliqué à tous les titres de l'index où la mécanique propose un
domaine ou une famille (environ 19 500 sur 117 052 : **limite de couverture déclarée**, les autres titres n'ont pas
d'étiquette). Domaines gardés au rang ≤ 3, famille au rang 1. Workflow « Banc : étiquetage par grands domaines »,
valeur « tout ».

## Profils (`profils`)
Pour chaque site ayant au moins 30 titres étiquetés : part de ses titres étiquetés dans chaque domaine et chaque
famille. Pour chaque case (18 domaines, 20 familles) : les 10 sites qui y ont la plus grande part, parmi ceux qui y
ont au moins 10 titres (« sources de tête »). Cases à moins de 5 sources de tête : écartées et comptées.

## Contrôle (`controle`, `noter_profils`)
Pour chaque case retenue : ses sources de tête mêlées à 5 **leurres** (sites éligibles tirés au hasard, graine
20261216), dans un ordre aléatoire. Un contrôleur indépendant voit la case (domaine ou famille, avec sa description),
le site et 3 de ses titres tirés au hasard sans regarder les étiquettes, et dit si ce site est **une source
pertinente pour suivre l'actualité de cette case** (il en traite régulièrement, de façon substantielle). Il ne sait
pas quels sites sont de tête et lesquels sont des leurres.

## Critère
Le profil est **utilisable** pour l'étape 4 (table famille de question × sources) si :
- dans au moins 75 % des cases retenues, au moins 80 % des sources de tête sont jugées pertinentes ;
- **et** les sources de tête sont nettement meilleures que les leurres : part pertinente globale des têtes ≥ celle
  des leurres + 30 points (un site généraliste peut être pertinent partout ; ce contrôle dit si le profil apporte
  quelque chose au-delà).
Sinon : on regarde où ça casse (cases, types de sites) avant d'aller plus loin. Un seul passage.
Conflit d'intérêts : étiqueteur, profils et contrôleur viennent d'un modèle d'Anthropic ; le petit modèle, non.

## Résultat du passage unique (2026-12-02, 22 h 05 ; passage 46969269832 ; `registre/index-prototype/profils/controle-resultat.json`)
Étiquetage complet : 19 486 titres proposés, 13 469 avec un domaine gardé, 6 878 avec une famille ; 446 sites, dont
**92 seulement** avec au moins 30 titres étiquetés ; **20 cases sur 38** ont au moins 5 sources de tête (les 18 autres
sont écartées faute de volume). 264 paires jugées à l'aveugle.
**Critère non atteint** : 5 cases sur 20 ont au moins 80 % de sources de tête pertinentes (il en fallait 15).
Les têtes battent nettement les leurres (54,3 % contre 23,0 %, +31 points) : le profil porte un signal, mais trop
faible pour être utilisé tel quel.
- Tiennent (≥ 70 % et nettement au-dessus des leurres) : conflit-escalade 88 %, marché-prix 83 %, sport 83 %,
  économie-entreprises 80 %, finance 70 %, politique américaine 70 %, relations internationales 70 %, guerre 70 %,
  élections 63 %.
- Cassent : numérique-médias 0 %, climat 17 %, santé 20 %, société 20 %, procédure législative 20 %, énergie 33 %.
Lecture (pas une mesure) : le classement par **part** des titres d'un site favorise des sites peu fournis et
atypiques (dépôt universitaire, site de modèles d'IA, sites de la Fed en « climat ») ; et un sixième seulement de
l'index est étiqueté, ce qui laisse trop peu de titres par site.

## Version 2 : couverture complète (préenregistrement, 2026-12-03, 7 h 40 ; décision de l'auteur, 7 h 22 : « tu peux continuer »)
Écrit avant l'étiquetage et tout calcul de profil. Deux changements, tirés du premier contrôle :
- **Couverture** (`calculer_couverture`) : le modèle lit **tous** les titres de l'index nettoyé (117 052, même
  nettoyage que l'index v2), y compris ceux où la mécanique ne propose rien, et donne à chacun son domaine le plus
  proche (parmi 18) et sa famille la plus proche (parmi 20), avec les descriptions v2. Plus de proposition par la
  mécanique. Déclaré : la justesse titre par titre de cette règle n'est **pas mesurée** (elle devrait être plus faible
  que le tri des propositions, environ 80 %) ; on mesure directement ce qui sert, les profils.
- **Volume** : un site n'a un profil que s'il a au moins 100 titres ; une source de tête doit avoir au moins 30
  titres dans la case (au lieu de 30 et 10). Classement inchangé : part des titres du site dans la case.
Contrôle identique (10 sources de tête + 5 leurres par case ayant au moins 5 sources, graine 20261217, nouveau
contrôleur à l'aveugle, même consigne) ; **critère identique** (au moins 75 % des cases avec ≥ 80 % de têtes
pertinentes, et têtes ≥ leurres + 30 points). Un seul passage. Workflow « Banc : étiquetage par grands domaines »,
valeur « couverture ».

## Résultat de la version 2 (2026-12-03, 8 h 10 ; passage 47049888918 ; `registre/index-prototype/profils-v2/controle-resultat.json`)
117 052 titres étiquetés ; 176 sites avec au moins 100 titres ; 38 cases sur 38 avec 10 sources de tête ; 570 paires
jugées à l'aveugle. **Critère non atteint** : 9 cases sur 38 ont au moins 80 % de têtes pertinentes (il en fallait
29). Têtes 45,8 % contre leurres 11,1 % (+35 points ; v1 : +31).
- Utilisables (≥ 80 %) : marché-prix 100 %, finance 90 %, politique intérieure 90 %, banque centrale 90 %, économie-
  entreprises 80 %, guerre 80 %, sciences-technologies 80 %, conflit-escalade 80 %, élections 80 % ; proches (70 %) :
  sport (domaine et famille), décision de l'exécutif, procédure législative, technologie-IA.
- Échouent nettement (≤ 20 %) : nucléaire 0 %, maintien 0 %, accord général 0 %, alimentation, climat, transports,
  distinctions, rencontres, épidémies, statistiques 10 %, numérique-médias, santé, catastrophes 20 %.
Lecture (pas une mesure) : les cases qui échouent sont surtout des sujets **où le registre n'a pas, ou presque pas, de
source spécialisée** (nucléaire, santé, agriculture, climat) : le classement remonte alors des sites généralistes
ou atypiques. Les cases qui tiennent sont celles où des sites spécialisés existent dans le registre (marchés, Fed,
conflits, sport). La limite tient donc d'abord **aux sources disponibles**, plus qu'à l'étiquetage.
