# Lecture du seuil et de l'échéance : mécanique + petit modèle (préenregistrement, 2026-12-02, 9 h 40)

Décision de l'auteur (9 h 30 : « pour le reste, je valide »). Suite de `lecture-reprise-seuil-echeance.md` (règles
seules : seuil 79 %, date 90 % sur des questions Metaculus jamais vues). Écrit avant tout étiquetage d'entraînement,
avant le tirage du test et avant tout code de modèle.

## Principe (auteur, 2 décembre)
1. **Prévoir les formes en amont** plutôt qu'apprendre seulement du passé : inventaire des structures d'une question
   (condition puis issue ; valeur puis durée ; deux nombres reliés par « ou » ; intervalle ; rang ; échéance d'un
   événement ; série mensuelle), chacune avec la convention de ce qui décide.
2. **La mécanique propose, le petit modèle choisit** : les règles extraient tous les candidats avec leur valeur exacte
   (chaque nombre avec son unité ; chaque échéance possible, déjà convertie selon les conventions) ; un petit modèle
   distillé choisit le bon candidat (ou « aucun »), le sens et l'unité.
3. **Aider l'IA, pas la remplacer** (auteur, 9 h 30) : les champs lus sont poussés au modèle du bot comme éléments de
   correspondance ; ils ne décident pas seuls de la prévision.

## Petit modèle
Régression logistique (scikit-learn) sur, pour chaque candidat : n-grammes de mots de sa fenêtre de contexte (8 mots
avant, 6 après), position (premier, dernier, rang), marques mécaniques (comparateur avant, « or more » après, signe
monétaire ou %, nom de durée après, mot de condition « if / conditional » avant, « or » entre deux nombres), source du
texte (titre ou critères). Choix = candidat au plus haut score ; « aucun » si le score maximal est sous un seuil fixé
sur l'entraînement (validation croisée, 5 plis). Sens : régression logistique à 3 classes sur la fenêtre du candidat
choisi. Unité : idem à 4 classes. Aucun modèle de langue à l'exécution, aucun coût ; tourne sur un processeur ordinaire.

## Données
- **Entraînement** (vérité : contrôleur indépendant, conventions de la reprise) : les 156 + 340 questions du test de
  la reprise ; les 274 questions de l'ancien test des seuils (étiquettes du contrôleur) ; et une nouvelle série
  étiquetée par un contrôleur à l'aveugle : 300 questions Metaculus des jeux ForecastBench pour la date (textes déjà
  collectés), 300 questions avec un nombre pour le seuil.
- **Test** : nouveau tirage de questions Metaculus binaires jamais vues (ni ForecastBench, ni tirage précédent), graine
  20261204 : 340 pour la date ; jusqu'à 300 dont le titre contient un nombre, toutes familles, pour le seuil.
  Étiquetées par un contrôleur à l'aveugle après le gel du modèle ; jamais lues avant le passage.

## Critère (inchangé)
Par champ (seuil, sens, unité, date) : exactitude ≥ 95 % et taux de réponse ≥ 90 %, un seul passage, modèle et
seuil d'abstention figés par un commit avant. Un champ qui passe est poussé au modèle du bot comme indice (ombre
d'abord, revue indépendante) ; sinon la piste est close pour ce champ.
Conflit d'intérêts déclaré : règles, petit modèle et contrôleur viennent d'un modèle d'Anthropic ; le contrôleur ne
voit ni les règles ni le petit modèle.

Précision (9 h 50, avant tout étiquetage reçu) : convention transmise aux contrôleurs pour les questions
conditionnelles — l'échéance est celle du déclencheur écrite, sauf si une date finale de l'issue est écrite ; pour le
seuil, la condition n'est pas l'issue (« if >100 detonations, will yields decline by 3%? » → 3).

## Gel du petit modèle (2026-12-02, avant le tirage du test)
Entraînement : 730 questions pour le seuil, 640 pour la date (étiquettes du contrôleur). Candidats : la bonne réponse
figure parmi eux dans 97,7 % (seuil) et 98,0 % (date) des cas. Validation croisée (5 plis), sur les questions qui ont
une valeur : **le bon candidat est classé premier dans 93,0 % des cas pour le seuil (règles seules : 81,8 %) et
91,0 % pour la date (règles seules : 88,7 %)**. Avec le seuil d'abstention fixé (exactitude visée 96 %) : seuil
96,5 % d'exactitude pour 72 % de réponse ; date : le seuil d'abstention retenu (0,99) ne répond presque plus.
**Prévision déclarée avant le test** : le critère (95 % et 90 %) a peu de chances d'être atteint ; le gain sur les
règles est réel pour le seuil. Modèle figé : `registre/lecture-petit-modele.pkl` (commit de ce texte).

## Résultat du test unique (2026-12-02, 8 h 46 UTC ; `registre/banc-lecture-petit-modele.json`)
Tirage : 542 questions Metaculus jamais vues ; 340 pour la date, 186 pour le seuil (63 avec un seuil selon le
contrôleur). Modèle inchangé depuis le gel (vérifié avant le passage).
| Champ | Exactitude | Réponse |
|---|---|---|
| seuil | 81,8 % | 46,0 % |
| sens | 78,8 % | 46,8 % |
| unité | 87,9 % | 46,0 % |
| date limite | 97,9 % | 15,8 % |
**Critère non atteint pour les quatre champs**, comme annoncé avant le test. Le seuil d'abstention fixé en validation
croisée (96 % visés) fait taire le modèle presque partout.
Descriptif (hors critère) : sans abstention, sur les questions qui ont une valeur, le premier choix du petit modèle
est juste pour le seuil dans 50 cas sur 63 (79 %), contre 33 (52 %) pour les règles seules ; pour la date, 278 sur
304 (91,4 %) contre 272 (89,5 %) pour les règles.
**Conclusion** : le petit modèle améliore nettement le choix du seuil par rapport aux règles, mais ni lui ni les
règles n'atteignent la fiabilité qui permettrait de remplacer la lecture du modèle du bot. La piste « remplacer » est
close pour ces champs. L'usage « indice transmis au modèle, qui peut le contredire » (principe de l'auteur, 9 h 30)
demanderait un autre banc, préenregistré à part.
