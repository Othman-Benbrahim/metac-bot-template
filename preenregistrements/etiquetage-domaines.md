# Étiquetage par grands domaines (préenregistrement, 2026-12-02, 21 h 50)

Voie 1 choisie par l'auteur (21 h 39 : « d'accord, la voie 1 ») : simplifier la grille plutôt que l'outil.
Raison (`etiquetage-contexte.md`) : le modèle de plongements sépare nettement mieux les 20 familles décrites par une
phrase (AUC 0,78) que les centaines de sous-compartiments décrits par leur seul nom (0,61).
Écrit avant tout calcul de modèle et avant le jugement de l'échantillon.

## Grille (`etiquetage_domaines.DOMAINES`)
Les 71 compartiments de premier niveau du lexique sont regroupés en **18 grands domaines**, chacun décrit par une
phrase. Hors domaines : « calendriers-echeances » (une échéance n'est pas un sujet), compartiments vides ou techniques ;
les lieux restent à part (97 % justes, inchangés). Familles : les 20 descriptions déjà écrites (`etiquetage_contexte`).

## Méthode
La mécanique propose : domaines des compartiments proposés par l'étiqueteur v2, et sa famille. Le modèle
(`paraphrase-multilingual-MiniLM-L12-v2`, plongements, aucun apprentissage) lit le titre entier et classe les
18 domaines (et les 20 familles) par proximité de sens. **Une proposition est gardée si elle est parmi les 3 plus
proches.** Aucun seuil réglé sur des données : le rang 3 est fixé ici.

## Mesure
200 nouveaux titres (graine 20261214) parmi les titres qui ont un domaine ou une famille, aucun des 800 déjà jugés
(`registre/index-prototype/domaines/test.json`) : 233 domaines proposés, 136 familles. Un contrôleur indépendant juge
toutes les propositions (domaine juste si le titre relève vraiment de ce domaine décrit ; famille de même), **avant
que le modèle ait tourné**.

## Critère (domaines et familles séparément)
Précision des propositions gardées ≥ 85 % **et** part des propositions justes gardée ≥ 70 %. Référence rapportée :
la v2 telle quelle (tout gardé) sur le même échantillon. Si le critère est atteint, les domaines servent aux profils
de sources (étape 3). Un seul passage.
Bruit déclaré : environ 10 points d'un échantillon à l'autre ; la comparaison avec la v2 sur le même échantillon est
la plus sûre. Conflit d'intérêts : grille, mécanique et contrôleur viennent d'un modèle d'Anthropic ; le petit
modèle, non. Rangement : modèle seulement dans le runner GitHub (effacé à la fin) ; essai local avec un faux
encodeur, supprimé.

## Résultat du passage unique (2026-12-02, 21 h 45 ; passage 46966272325 ; `registre/index-prototype/domaines/resultat.json`)
| | Précision | Part des justes gardée |
|---|---|---|
| Domaines, v2 (tout gardé) | 68,2 % (159 / 233) | 100 % |
| **Domaines, modèle (rang ≤ 3)** | **79,7 % (122 / 153)** | **76,7 %** |
| Familles, v2 | 60,3 % (82 / 136) | 100 % |
| **Familles, modèle (rang ≤ 3)** | **79,2 % (76 / 96)** | **92,7 %** |
**Critère non atteint** (85 %), mais le plus net progrès de la journée sur le même échantillon : +11,5 points pour
les domaines, +19 points pour les familles, en gardant la plupart des étiquettes justes.
Lecture secondaire, a posteriori (pas une mesure) :
- familles, rang 1 seulement : 87,2 % de précision, 82,9 % des justes gardées (passerait) ;
- domaines : aucun rang ne passe les deux conditions (rang 2 : 82,6 % et 68,6 %).
Ces réglages ont été vus sur l'échantillon de test : ils ne valent qu'après un nouveau test préenregistré.

## Version 2 (préenregistrement, 2026-12-02, 22 h ; décision de l'auteur, 21 h 45 : « oui, prépare les »)
Écrit avant tout calcul sur le nouvel échantillon et avant son jugement.
- **Familles : rang 1 seulement** (la famille proposée est gardée si elle est la plus proche du titre parmi les 20).
  Réglage repéré a posteriori sur le premier test (87 % / 83 %) : ce passage est sa vraie mesure.
- **Domaines : descriptions réécrites** (`DESCRIPTIONS_V2`) d'après les erreurs du premier test (développement) :
  plus concrètes, en français et en anglais (la plupart des titres sont en anglais), deux ou trois formulations par
  domaine, score = meilleure formulation. Le domaine le plus souvent écarté à tort était « économie et entreprises »
  (17 fois : titres sur Nvidia, Volkswagen, Meta) ; sa description dit maintenant « une société, ses produits, ses
  résultats, son patron ». Déclaré : certaines descriptions citent des exemples tirés de ces erreurs (Nvidia, Meta,
  Volkswagen, Gaza, Ukraine, Trump) ; c'est un ajustement sur le développement, d'où la mesure sur titres neufs.
  Rang ≤ 3 inchangé. Pas de vérification possible avant le passage (le modèle ne se télécharge que dans le runner).
- Échantillon : 200 nouveaux titres (graine 20261215), aucun des 1 000 déjà jugés
  (`registre/index-prototype/domaines-v2/test.json`) : 227 domaines proposés, 122 familles ; contrôleur à l'aveugle,
  même consigne, avant le passage du modèle.
- Critère inchangé : précision ≥ 85 % et part des justes gardée ≥ 70 %, domaines et familles séparément. Un seul passage.

## Résultat de la version 2 (2026-12-02, 21 h 53 ; passage 46967601961 ; `registre/index-prototype/domaines-v2/resultat.json`)
| | Précision | Part des justes gardée |
|---|---|---|
| Domaines, mécanique seule | 61,7 % (140 / 227) | 100 % |
| **Domaines, modèle (rang ≤ 3, descriptions v2)** | **78,0 % (128 / 164)** | **91,4 %** |
| Familles, mécanique seule | 58,2 % (71 / 122) | 100 % |
| **Familles, modèle (rang 1)** | **82,3 % (51 / 62)** | **71,8 %** |
**Critère non atteint.** Gain sur la mécanique : +16 points (domaines), +24 points (familles).
- Les descriptions réécrites gardent beaucoup plus de justes (91 % contre 77 %) à précision voisine (78 % contre 80 %).
- Le réglage « familles au rang 1 », repéré a posteriori à 87 %, retombe à 82 % sur titres neufs (retour vers la
  moyenne, comme attendu d'un réglage vu sur le test).
Lecture secondaire (a posteriori) : domaines au rang ≤ 2, 81,5 % / 85,0 %. Aucun réglage ne passe 85 %.
Bilan des deux passages : avec ce petit modèle, le tri par le sens plafonne vers 80 % de précision, contre
60-68 % pour la mécanique seule.
