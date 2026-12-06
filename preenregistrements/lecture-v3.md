# Lecture du seuil et de l'échéance, version 3, test sur des questions Metaculus résolues jamais vues
(préenregistrement, 2026-12-02, 12 h 50)

Décision de l'auteur (12 h 45 : « Oui »). Suite de `lecture-syntaxe.md` (test sur des marchés : non atteint ; la
population ne correspondait pas à celle du bot). Écrit avant tout entraînement de la version 3 et avant le tirage.

## Version 3 (développement sur les données déjà étiquetées seulement)
Même principe (la mécanique propose, une régression logistique choisit), avec :
1. **toutes les étiquettes existantes** (environ 2 000 questions : entraînements, reprises, test des marchés,
   ancien test des seuils) ;
2. **accord règles × modèle comme signal** : trait « la règle figée choisit ce candidat » déjà présent ; en plus, la
   décision de répondre tient compte de l'accord (seuil d'abstention distinct quand la règle et le modèle s'accordent
   et quand ils divergent, chacun fixé en validation croisée) ;
3. **dates sans année** (« by June 30 ») : la mécanique propose ce jour dans l'année courante et la suivante, l'année
   courante étant la plus récente année écrite dans la question ou les critères, à défaut la date du jeu ;
4. **candidat « pas d'échéance »** appris pour la date, comme « pas de seuil » pour le seuil.
Seuils d'abstention fixés en validation croisée (5 plis) pour viser 96 % d'exactitude. Modèle figé par un commit avant
l'étiquetage du test.

## Test
Questions Metaculus binaires au statut **résolu**, jamais utilisées (absentes de tous les fichiers de lecture,
d'échéances et de ForecastBench), tirées au hasard (graine 20261208) par le workflow de tirage (lancé par l'auteur),
sans lecture : 300 pour la date ; 300 dont le titre contient un nombre pour le seuil. Étiquetage par un contrôleur
indépendant à l'aveugle, après le gel, avec les conventions des bancs précédents. Un seul passage.

## Critère (inchangé)
Par champ (seuil, sens, unité, date) : exactitude ≥ 95 % et taux de réponse ≥ 90 %. (Plafond mesuré entre deux
contrôleurs : 98,4 % à 99,4 %.) Un champ qui passe peut servir aux briques (ombre, revue indépendante).
Conflit d'intérêts : règles, modèle et contrôleur viennent d'un modèle d'Anthropic.

## Gel de la version 3 (2026-12-02, avant l'étiquetage du test ; tirage non lu)
Validation croisée (5 plis), exactitude / réponse :
| | v2 | v3 |
|---|---|---|
| seuil, au seuil d'abstention | 96,4 % / 65,8 % | 96,1 % / 71,3 % (1 216 questions, toutes les étiquettes) |
| seuil, sans abstention | 92,4 % / 85,0 % | 91,5 % / 85,1 % |
| date, au seuil d'abstention | 96,2 % / 86,0 % | 96,1 % / 84,4 % (980 questions de type Metaculus) |
| date, sans abstention | 89,6 % / 99,8 % | 92,0 % / 98,0 % |
Choix de développement : la date est apprise sur les seules questions de type Metaculus (avec les marchés, la
réponse tombait à 59 % au même niveau d'exactitude). Seuils d'abstention : seuil (accord 0,84 ; désaccord 0,74),
date (accord 0,96 ; désaccord 0,66).
**Prévision déclarée avant le test** : le taux de réponse (90 %) reste le point faible pour les deux champs ; la date
est la plus proche. Modèle figé : `registre/lecture-petit-modele-v3.pkl`.

## Erreur de mesure (2026-12-02, 13 h 05, avant tout passage du test)
Le tirage (6 192 questions résolues au vivier ; 340 + 300 tirées) n'a enregistré que les titres : la liste des
questions résolues de l'API ne renvoie ni critères ni contexte. Un premier contrôleur a étiqueté les 300 questions du
seuil sur les seuls titres ; le second a été arrêté. Ces étiquettes sont écartées (le bot lit toujours les critères ;
la convention « les critères priment » ne pouvait pas s'appliquer). Correction : les fiches complètes des **mêmes**
questions sont lues une par une (`completer_reprise_lecture.py`), puis deux nouveaux contrôleurs étiquettent à
l'aveugle. Le tirage et le modèle ne changent pas.

## Clôture (2026-12-06, 17 h 39, décision de l'auteur) : abandonnée, sans verdict
Le test demandait de récolter une à une les fiches de 600 questions Metaculus résolues et d'y mesurer un algorithme.
Depuis le 2026-12-06 (10 h 51), tout algorithme se construit et se mesure sur ForecastBench ou des données publiques,
jamais sur des données de Metaculus. Le test n'est pas lancé ; aucune étiquette n'a été produite après le gel ; le
modèle figé (`registre/lecture-petit-modele-v3.pkl`) n'est branché nulle part. La lecture du seuil et de l'échéance
reste au modèle du bot, comme l'avaient conclu les essais précédents.

