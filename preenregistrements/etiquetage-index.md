# Justesse de l'étiquetage des titres de l'index (préenregistrement, 2026-12-02, 19 h 55)

Étape 2 de la feuille de route de l'auteur (19 h 32 : « se concentrer sur l'étiquetage, pour affiner la pertinence des
sources et qu'elles puissent être utilisées au bon endroit » ; 19 h 40 : « on continue »). Écrit avant le tirage de
l'échantillon et avant tout jugement.

## Étiquetage (`index_etiquetage.py`)
Pour chacun des 117 052 titres gardés par l'index (version 2) :
- **compartiments** : termes du lexique de lecteur-local (`listes/valides.txt`, lignes « + », termes de plus de 3
  lettres) reconnus tels quels dans le titre normalisé, avec leurs compartiments ;
- **famille de situation** : `familles_situation.familles(titre)`, première famille (même grille que les questions).
Couverture constatée avant le tirage : 43 989 titres avec au moins un compartiment (37,6 %), 42 591 avec une famille
(36,4 %).

## Mesure
200 titres tirés au hasard (graine 20261210) parmi ceux qui ont au moins une étiquette. Un contrôleur indépendant
(instance de Claude qui n'a écrit ni l'étiqueteur ni ce texte) voit le titre, le domaine, les étiquettes proposées et
les termes reconnus, et dit pour chaque étiquette si elle est **juste** (le titre parle vraiment de ce compartiment,
ou relève vraiment de cette famille de situation). Il dit aussi si le titre est **bien classé** dans l'ensemble (aucune
étiquette fausse et l'essentiel couvert).
Biais déclaré : le contrôleur voit les étiquettes proposées, ce qui peut gonfler l'accord ; consigne de sévérité.

## Critère
Justesse des compartiments ≥ 85 % et justesse des familles ≥ 85 % (séparément). Un étiquetage qui passe sert à
construire les profils de sources et la table « famille × sources » (étape 3). Un étiquetage qui échoue est corrigé
d'après les erreurs (développement), puis remesuré sur un nouvel échantillon. Un seul passage par version.
Conflit d'intérêts : étiqueteur et contrôleur viennent d'un modèle d'Anthropic.

## Résultat (2026-12-02, 20 h ; `registre/index-prototype/etiquetage-resultat.json`)
200 titres. **Compartiments : 68 % justes (160 / 235) ; familles : 50 % (62 / 123) ; titres bien classés : 41 %.**
**Critère non atteint** (85 %), pour les deux.
- Compartiments : les pays et régions tiennent (48 / 52) ; erreurs de sens (« russian » vers les biais de langue,
  « Chad » prénom vers le Tchad, « Georgia » l'État vers la Géorgie, « court » de tennis vers la justice, « Stock
  News » suffixe de site vers les marchés).
- Familles : la grille faite pour les titres de questions se trompe sur les titres d'articles (`marche_prix`
  fourre-tout : 18 fausses sur 31) ; familles posées sans terme qui les justifie.
- Étiquette juste mais accessoire : le pays seul, sujet réel non étiqueté.
Suite : corrections en développement d'après ces erreurs, puis nouvel échantillon (un seul passage par version).

## Version 2 (2026-12-02, 20 h 15 ; décision de l'auteur, 19 h 47 : « tu peux y aller »)
Corrections en développement d'après les erreurs du premier contrôle (`index_etiquetage.etiqueter_doc`) :
- un mot seul du lexique ne compte que s'il est un nom propre ou une entité reconnue par spaCy (les mots communs seuls,
  « business », « health », « space », « court », « research », n'étiquettent plus) ; termes « étiquette seule » écartés ;
- un terme géographique ne compte que si spaCy le reconnaît comme lieu, et pas dans un nom de personne ; « New
  Mexico » ≠ Mexique ; Georgia l'État américain (contexte gouverneur, comté…) ≠ Géorgie ; démonymes hors des
  compartiments de langue ; contexte d'élection américaine hors « élections Amérique latine » ;
- une famille seulement si au moins un compartiment la justifie ; « marche_prix » seulement avec un mot de prix.
Estimation sur l'échantillon de développement (déjà jugé, donc pas une mesure) : compartiments gardés 84 % justes
(88 / 105), familles 83 % (25 / 30). **Prix : la couverture baisse** (titres avec compartiment : 37,6 % → 20,2 % ;
avec famille : 36,4 % → 11,0 %).
**Mesure** : nouvel échantillon de 200 titres (graine 20261211), sans aucun titre du premier, même contrôle, même
critère (85 % pour chacun), un seul passage. Couverture rapportée.

## Résultat de la version 2 (2026-12-02, 20 h 30 ; `registre/index-prototype/etiquetage-resultat-v2.json`)
200 nouveaux titres. **Compartiments : 79,2 % (217 / 274) ; familles : 70,9 % (78 / 110) ; titres bien classés :
48 %.** **Critère non atteint** (85 %), mais nette hausse (68 % et 50 % en version 1). L'estimation de développement
(84 % et 83 %) était optimiste : ajustée sur les erreurs qu'elle corrigeait.
Erreurs restantes (contrôleur) : sens d'un nom propre (« Gemini » l'horoscope, « Diesel » l'acteur) ; termes larges
(« council », « government ») ; **le lexique attache chaque terme à tous ses sous-compartiments** (« Poutine » →
négociations Russie-Ukraine, « OpenAI » → sorties de modèles, « maïs » → climat) ; familles mal choisies par la grille
faite pour les questions. Le sujet principal manque souvent (pays seul).

## Version 3 : cooccurrence (préenregistrement, 2026-12-02, 20 h 25 ; décision de l'auteur, 20 h 00 : « oui »)
Remarque de l'auteur (19 h 57) : 400 titres jugés sont trop peu pour entraîner un modèle. Vérifié : 509 décisions,
186 sous-compartiments, dont 101 vus une seule fois. Donc pas d'apprentissage sur les jugements ; apprentissage sans
étiquette humaine sur les 117 052 titres de l'index.
Règle (`index_etiquetage.etiqueter_v3`, à partir des étiquettes v2) :
- un sous-compartiment thématique proposé par un terme est **confirmé** si le titre contient un autre terme de ce
  sous-compartiment, ou un **mot compagnon** de ce sous-compartiment ; sinon l'étiquette **remonte au compartiment
  général** (« russie-ukraine:negociations » → « russie-ukraine ») ;
- mots compagnons de (sous-compartiment c, terme déclencheur g) : appris sur l'index en laissant de côté les titres
  qui ne doivent c qu'à g ; mot présent dans au moins 3 de ces titres et au moins 5 fois plus fréquent qu'ailleurs ;
  au moins 10 titres requis, sinon pas de compagnon (l'étiquette remonte) ;
- lieux (« espace: ») inchangés ; familles : règle de la v2 inchangée (une règle plus stricte, essayée en
  développement, perdait surtout des familles justes : 58 justes perdues pour 24 fausses écartées).
Développement sur les 400 titres déjà jugés (pas une mesure ; réglages 3 / 5 / 10 retenus, les autres essayés à peu
près égaux) : sous-compartiments gardés 89,6 % justes (180 / 201) ; 53 des 74 fausses étiquettes écartées ; mais 128
étiquettes justes remontées au compartiment général (perte de précision, pas forcément une erreur).
Couverture : 23 605 titres avec compartiment (inchangée), 12 895 avec famille, 13 652 avec au moins une étiquette remontée.

**Mesure** : 200 nouveaux titres (graine 20261212) parmi les titres étiquetés, aucun des 400 déjà jugés. Même
contrôleur à l'aveugle, même consigne : chaque étiquette proposée (sous-compartiment ou compartiment général) juste ou
non ; famille juste ou non ; titre bien classé.
**Critère inchangé** : compartiments ≥ 85 % (toutes étiquettes, générales comprises) et familles ≥ 85 %, séparément.
Rapporté à part : justesse des sous-compartiments confirmés, justesse des étiquettes remontées, part des étiquettes
remontées. Familles : rien n'a changé pour elles, on attend environ 71 % (non atteint) ; elles demandent un autre
travail (grille faite pour des questions). Un seul passage.
Conflit d'intérêts : étiqueteur et contrôleur viennent d'un modèle d'Anthropic.

## Résultat de la version 3 (2026-12-02, 20 h 10 UTC+1 ; `registre/index-prototype/etiquetage-resultat-v3.json`)
200 nouveaux titres. **Compartiments : 77,7 % (223 / 287) ; familles : 54,9 % (62 / 113) ; titres bien classés :
41 %.** **Critère non atteint.** La cooccurrence n'apporte rien de mesurable :
- sous-compartiments confirmés : 69,4 % (34 / 49), loin des 90 % du développement (encore un réglage optimiste) ;
- étiquettes remontées au compartiment général : 68,3 % (99 / 145) : l'erreur est souvent au niveau du domaine
  lui-même (« senate », « polls » d'Inde ou du Nigeria → politique américaine ; « Turkey » la dinde, « Gold Glove ») ;
- lieux : 96,8 % (90 / 93).
Les compagnons appris disent ce qui accompagne un nom (« Putin » va avec « talks », « Xi », « leaders »), pas de quoi
parle ce titre : « Putin » + « talks » confirme encore « négociations Russie-Ukraine » pour l'APEC ou le Pakistan.
**Bruit de mesure** : les familles, inchangées depuis la v2, passent de 70,9 % à 54,9 % d'un échantillon à l'autre.
Sur 100 à 300 étiquettes, l'écart d'un échantillon à l'autre peut donc dépasser 10 points : les comparaisons entre
versions (68 → 79 → 78 %) sont moins sûres qu'elles n'en ont l'air.
