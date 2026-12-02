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
