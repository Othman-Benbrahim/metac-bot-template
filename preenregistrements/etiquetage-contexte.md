# Étiquetage par le sens de la phrase entière (préenregistrement, 2026-12-02, 20 h 40)

Idée de l'auteur (20 h 17) : comme pour la lecture des phrases, la reconnaissance doit se faire par le contexte, pas
par les mots-clés ; un petit modèle qui lit la formulation entière devrait faire mieux que les règles. Décision de
l'auteur, 20 h 21 : « tu peux y aller » (et désinstaller ensuite les modèles lourds qui ne servent pas).
Contexte : règles (v2) 79 %, cooccurrence (v3) 78 % ; critère 85 % jamais atteint (`etiquetage-index.md`).
Écrit avant tout calcul de modèle et avant le jugement de l'échantillon de test.

## Méthode (`etiquetage_contexte.py`)
La mécanique propose, le petit modèle choisit : l'étiqueteur v2 propose les étiquettes ; un modèle qui lit le titre
entier garde ou écarte chaque compartiment non géographique et la famille. Les lieux (« espace: », 97 % justes en v3)
sont toujours gardés.
Modèle de base : `paraphrase-multilingual-MiniLM-L12-v2` (multilingue, environ 120 millions de paramètres, processeur).
Chaque étiquette est décrite par son nom en clair (« russie ukraine — negociations ») ; les familles, par une phrase
écrite avant tout calcul (`FAMILLES`). Pas d'exemples de termes dans les descriptions (ils ramèneraient les mots-clés).
- **Bras E** (plongements, sans apprentissage) : similarité entre le titre et la description ; étiquette gardée si
  elle atteint un seuil.
- **Bras S** (SetFit) : la paire « titre — description » est classée juste ou non ; appris sur les 905 décisions déjà
  jugées (trois échantillons précédents : 575 justes, 330 fausses ; 1 époque, 5 itérations, graine 20261213).
- **Seuils** (compartiments et familles séparément) : le plus petit seuil dont la précision atteint 88 % sur le
  développement ; pour S, sur des prédictions hors pli (3 plis par titre, aucun titre dans deux plis).

## Mesure
200 nouveaux titres (graine 20261213) parmi les titres étiquetés v2, aucun des 600 déjà jugés
(`registre/index-prototype/contexte/test.json`) : 234 compartiments non géographiques, 102 familles. Un contrôleur
indépendant juge **toutes** les étiquettes proposées par la v2, avec la même consigne que les fois précédentes, **sans
savoir lesquelles un bras garde** (il juge avant que les modèles aient tourné).

## Critère (pour chaque bras, compartiments et familles séparément)
Précision des étiquettes gardées ≥ 85 % **et** part des étiquettes justes gardée ≥ 70 % (sinon on gagne en écartant
presque tout). Rapporté aussi : la v2 telle quelle sur le même échantillon (référence), les lieux.
Un bras qui passe remplace la v2 pour les profils de sources (étape 3). Un seul passage.
Bruit déclaré : d'un échantillon de 200 titres à l'autre, une justesse peut varier de 10 points (familles v2 : 71 %,
puis 55 % sans changement) ; la comparaison avec la v2 sur le même échantillon est la plus sûre.
Conflit d'intérêts : étiqueteur et contrôleur viennent d'un modèle d'Anthropic ; le petit modèle, non.
Rangement : les modèles ne sont téléchargés que dans le runner GitHub, effacé à la fin ; l'essai local de la chaîne
(modèle factice minuscule) a été supprimé ensuite (environ 6 Go).

## Résultat du passage unique (2026-12-02, 21 h 36 ; passage 46952881869, 1 h 02 ;
## `registre/index-prototype/contexte/resultat.json`)
Hors lieux, sur 200 titres neufs (lieux : 79 / 82 justes, gardés d'office).
| | Compartiments : précision | part des justes gardée | Familles : précision | part des justes gardée |
|---|---|---|---|---|
| v2 telle quelle (référence) | 61,1 % (143 / 234) | 100 % | 67,6 % (69 / 102) | 100 % |
| E (plongements) | 82,4 % (28 / 34) | 19,6 % | 88,6 % (31 / 35) | 44,9 % |
| S (SetFit) | 91,7 % (11 / 12) | 7,7 % | aucune gardée | 0 % |
**Critère non atteint, pour les deux bras.** Les seuils choisis pour 88 % de précision écartent presque tout.
Lecture secondaire (pas un critère) : capacité des scores à séparer justes et fausses (AUC, 0,5 = hasard) :
compartiments E 0,61, S 0,67 ; familles E 0,78, S 0,59. Même avec le meilleur seuil possible a posteriori, en gardant
70 % des justes : compartiments 65 % (E) et 68 % (S), à peine au-dessus de la v2 (61 %) ; familles 83 % (E).
Interprétation : le petit modèle sent un peu le sens, mais pas assez pour départager ; les étiquettes décrites par
leur seul nom (« securite publique — justice ») sont trop pauvres, les compartiments trop nombreux et trop fins
(plusieurs centaines), et SetFit n'a pas assez d'exemples par étiquette. Les familles (20, décrites par une phrase)
réagissent nettement mieux que les compartiments.
Rangement : rien n'est resté installé (runner effacé ; essai local supprimé).
