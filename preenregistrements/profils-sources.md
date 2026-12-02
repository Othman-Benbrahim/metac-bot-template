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
