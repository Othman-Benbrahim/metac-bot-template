# Lecture du seuil et de l'échéance par la syntaxe (préenregistrement, 2026-12-02, 12 h 35)

Décision de l'auteur (12 h 28 : « Yep »), après une recherche de l'existant (12 h 24) : les outils libres
(Microsoft Recognizers-Text, Duckling) extraient nombres et dates, ce que notre mécanique fait déjà (98 % de
couverture des candidats) ; aucun ne choisit le nombre qui décide l'issue. Nouvel angle : l'arbre syntaxique
(analyseur spaCy, `en_core_web_sm` 3.8, libre, sur processeur) distingue la condition (subordonnée en « if ») de
l'issue (verbe principal). Écrit avant la mesure du plafond, avant tout entraînement et avant tout tirage du test.

## 1. Plafond : accord entre deux contrôleurs
Un second contrôleur indépendant (aveugle aux règles, au petit modèle et aux étiquettes du premier) étiquette les
526 questions du test de `lecture-mecanique-distillation.md` avec les mêmes conventions. Accord par champ (seuil à
0,5 % près, date à un jour près, sens et unité égaux, null = null).
**Règle fixée maintenant** : si l'accord d'un champ est inférieur à 96 %, la vérité de ce champ est jugée ambiguë au
niveau du critère, et le critère d'exactitude de ce champ devient « exactitude ≥ accord − 1 point » (au lieu de 95 %).
Le taux de réponse reste à 90 %.

## 2. Petit modèle, version 2
Même méthode que la version 1 (la mécanique propose, une régression logistique choisit), avec des traits syntaxiques
pour chaque candidat : relation du jeton à sa tête, chemin vers la racine (relations des ancêtres), présence dans une
subordonnée (advcl, relcl, ccomp) et son introducteur (if, when, given, unless…), rattachement direct au verbe
principal, tête nominale de durée (days, months, years…), profondeur. Entraînement sur les mêmes étiquettes que la
version 1 plus les 526 questions du dernier test (étiquettes du premier contrôleur). Seuil d'abstention fixé en
validation croisée (exactitude visée 96 %, ou accord − 0,5 point si la règle du § 1 s'applique).

## 3. Test
Questions jamais utilisées dans un banc de lecture : questions de plateformes (polymarket, manifold, kalshi, infer,
metaculus) des jeux ForecastBench 2026, absentes de tous les fichiers de lecture précédents (seuils, reprises,
échéances, entraînement) et du banc de la réflexion. Tirage au hasard (graine 20261207), **avant** l'entraînement,
sans lecture : 300 pour la date ; 300 dont le titre contient un nombre pour le seuil. Étiquetage par un contrôleur à
l'aveugle après le gel du modèle. Un seul passage.
Limite déclarée : ces questions sont surtout des marchés (plus formatées que celles de Metaculus) ; le résultat vaut
pour ce format. Conflit d'intérêts : règles, modèle et contrôleurs viennent d'un modèle d'Anthropic.

## Plafond mesuré (2026-12-02, avant le gel)
Accord entre les deux contrôleurs sur les 526 questions : **seuil 98,4 %, sens 98,9 %, unité 98,4 % (186) ; date
99,4 % (340)**. Tous au-dessus de 96 % : la règle du § 1 ne s'applique pas, le critère reste 95 %. La vérité n'est
pas floue : 95 % est atteignable en principe. (Le modèle du bot, gpt-5-mini, lisait 91 % et 94 % : sous ce plafond.)

## Gel de la version 2 (2026-12-02, avant l'étiquetage du test)
Ajout pendant le développement, en plus des traits syntaxiques : un candidat « pas de seuil » appris, classé avec les
autres (la plupart des questions n'ont pas de seuil). Validation croisée (5 plis ; 916 questions pour le seuil, 980
pour la date) :
| | v1 | v2 (syntaxe + « pas de seuil ») |
|---|---|---|
| seuil, sans abstention | 56,1 % / 100 % | 92,4 % / 85,0 % |
| seuil, au seuil d'abstention (96 % visés) | 96,6 % / 63,8 % | 96,4 % / 65,8 % |
| date, sans abstention | 89,6 % / 99,8 % | 89,6 % / 99,8 % |
| date, au seuil d'abstention | 96,2 % / 83,8 % | 96,2 % / 86,0 % |
(exactitude / réponse). La syntaxe seule apporte peu ; le candidat « pas de seuil » apporte l'essentiel.
**Prévision déclarée avant le test** : le critère (95 % et 90 % de réponse) a peu de chances d'être atteint ; le
taux de réponse reste le point faible. Modèle figé : `registre/lecture-petit-modele-v2.pkl`.

## Résultat du test unique (2026-12-02, 11 h 50 UTC ; `registre/banc-lecture-syntaxe.json`)
600 questions de plateformes jamais utilisées (300 seuil, dont 82 avec un seuil ; 300 date, dont 266 avec une
échéance), étiquetées à l'aveugle après le gel. Modèle inchangé depuis le gel (vérifié).
| Champ | Exactitude | Réponse |
|---|---|---|
| seuil | 82,4 % | 51,2 % |
| sens | 76,0 % | 51,2 % |
| unité | 78,4 % | 51,2 % |
| date limite | 89,5 % | 50,0 % |
**Critère non atteint pour les quatre champs**, comme annoncé avant le test.
Descriptif (hors critère), premier choix sans abstention : seuil juste 70 fois sur 82 (85 %), comme les règles
seules (70) ; « pas de seuil » mal reconnu 27 fois sur 218 ; **date juste 167 fois sur 266 (63 %)**, règles 147.
Lecture : la population a encore changé. Les marchés (Polymarket surtout) écrivent souvent des dates sans année
(« by June 30 »), que le contrôleur date d'après le texte et que la mécanique ne propose pas ; le seuil y est presque
toujours le seul nombre, d'où l'égalité avec les règles.
**Conclusion** : quatrième test, quatrième échec, et chaque fois pour une raison nouvelle liée à la population de
questions. Le plafond (98-99 % d'accord entre deux lecteurs) montre que la tâche est nette ; mais un lecteur appris
sur une population ne tient pas sur la suivante. Piste close pour la lecture du seuil et de l'échéance par la
mécanique et un petit modèle.

Correction (2026-12-02, 12 h 45, remarque de l'auteur) : la conclusion ci-dessus est trop large. Le test portait sur
des marchés, alors que le bot ne lit que des questions Metaculus ; la piste n'est close que **pour les marchés**. Le
vivier Metaculus n'était pas épuisé : le tirage n'avait demandé que les statuts « open » et « closed », pas
« resolved ». Suite : `lecture-v3.md`.
