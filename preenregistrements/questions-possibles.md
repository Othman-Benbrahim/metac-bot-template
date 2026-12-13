# Questions possibles : nos possibles voient-ils venir les questions réellement posées ? (préenregistrement)

Écrit le 2026-12-13 vers 15 h 30 (heure de Paris), AVANT la première liste et avant tout calcul. Proposition n°1 de
l'auteur (2026-12-13, 15 h 01 : « prévoir algorithmiquement les questions posées à partir des possibles… sans toucher à
Metaculus, et pas forcément en passant par ForecastBench. Applique celle ci déjà » ; 15 h 07 : page reliée à la carte,
pistes de réponse mécaniques et sans IA payante, comparaison avec les questions réellement posées).
**Validé par l'auteur le 2026-12-13 à 15 h 20 (version corrigée après la relecture), avant toute liste.**

## Les listes
Chaque nuit, `questions_possibles.py` écrit `registre/questions-possibles/<jour>.json`. Elle n'est jamais réécrite
après son jour. Quatre mécanismes :
- **calendrier** : un moment daté dans les 30 jours ;
- **attention** : un sujet en forte hausse dans nos sources (ces deux-là sont repris de la liste des questions probables) ;
- **seuil** : la série d'un compartiment de la carte fait un saut (|z| ≥ 2 sur la dernière période close, par rapport
  aux 104 semaines ou 36 mois d'avant) ou touche son extrême de deux ans (seulement si la série a deux ans) ;
- **induction** : un lien A → B de la carte, vérifié par les micro-hypothèses, se déclenche (la série de A vient d'être
  signalée), donc B est signalé.

Chaque compartiment a des mots-clés anglais, traduits une fois par le modèle gratuit et gardés dans
`mots-compartiments.json`. Ces mots sont figés pour un compartiment dès leur première écriture.

**Épisodes.** Un signal est un épisode : un compartiment et la date du dernier point de sa série (pour l'induction :
la cible, le déclencheur et la date de son dernier point). Un épisode n'est **nouveau** que la première liste où il
apparaît ; seuls les nouveaux comptent dans le test (sinon le même signal serait compté chaque jour pendant des
semaines).

**Témoins scellés.** Chaque liste tire au hasard, avec la graine égale au jour, des compartiments dont la série est
**récente mais au calme** (ni saut ni extrême, et cible d'aucun lien déclenché), du **même pas** (semaine ou mois) :
autant que de nouveaux épisodes signalés de ce pas. Signalés et témoins sont donc tous des compartiments à série
récente. Les témoins sont écrits dans la liste du jour : on ne peut pas les choisir après coup.

## Les questions réellement posées
`questions_externes.py` collecte chaque nuit les nouvelles questions de **Manifold, Polymarket et Kalshi**. Pour
chacune : titre, date de création, plateforme, identifiant. Aucune cote. Metaculus n'y entre jamais.

Bruit écarté par une liste fixe : paris de 5 minutes sur les cryptomonnaies, sport, divertissement, questions
personnelles. Pour Kalshi, qui ne donne pas de date de création, un événement est daté du jour où on le voit pour la
première fois ; le premier passage ne compte rien.

## Correspondance (fixée maintenant)
Une question correspond à un possible si un de ses mots-clés figure dans le titre :
- en mot entier, sans tenir compte de la casse ;
- un mot de moins de 3 lettres seulement s'il est en capitales ;
- les mots vides de la liste `VIDES` sont écartés.

Code : `questions_possibles.correspond`.

## Test A, le verdict (mécanismes seuil et induction)
- Pour chaque liste à partir du 2026-12-14 : on regarde les questions créées dans les **14 jours suivants**.
  - part des **nouveaux épisodes signalés** suivis d'au moins une question qui leur correspond ;
  - part des **témoins** suivis d'au moins une question.
  - écart = part des signalés − part des témoins, sur l'ensemble des listes.
- Calcul dès que **21 listes** ont leur suivi de 14 jours complet ET qu'il y a au moins **30 nouveaux épisodes**
  signalés (vers le 18 janvier 2027 au plus tôt).
- Intervalle à 95 % par rééchantillonnage des **semaines** de liste (2 000 tirages, graine 20261213) : les jours d'une
  même semaine ne sont pas indépendants.
- **Réussite** si l'écart moyen est d'au moins **5 points** ET si la borne basse est au-dessus de 0.
- Code : `questions_possibles.mesurer` ; un seul passage ; résultat rapporté tel quel dans
  `registre/questions-possibles-mesure.json`.

## Rapporté à côté, sans verdict
- Taux par mécanisme : calendrier et attention compris.
- Exemples de questions vues venir, sur la page.

## Décision prévue
- **Réussite** : les mécanismes seuil et induction restent dans la liste. Leurs compartiments passent en tête des
  briques de recherche, qui préparent les sources avant que la question arrive.
- **Échec** : la liste reste affichée comme aide. On revoit la règle avec un nouveau préenregistrement, sans réglage sur
  les mêmes jours.

## Limites dites d'avance
- Une question peut correspondre par un mot commun sans parler du même sujet. Signalés et témoins passent par la même
  règle, donc le biais touche les deux côtés.
- Un compartiment très général (avec un mot-clé fréquent) a plus de chances d'être « suivi ». Le tirage des témoins
  parmi les séries récentes du même pas compense en moyenne, pas épisode par épisode ; les thèmes peuvent différer.
- Un même compartiment peut revenir dans plusieurs semaines (nouvel épisode à chaque nouveau point) ; le
  rééchantillonnage par semaine ne corrige pas cela.

Modifié le 2026-12-13 vers 16 h, avant toute liste, après la relecture indépendante : épisodes nouveaux seulement,
témoins parmi les séries récentes au calme et du même pas, périodes closes seulement, au moins 30 épisodes,
rééchantillonnage par semaine.

Amendement du 2026-12-13, 20 h 51 (tout local, validé par l'auteur à 19 h 53) : les mots-clés anglais des compartiments
sont écrits par le modèle local du serveur (Qwen3 4B, Q4_0) au lieu de Gemini ; les mots déjà écrits restent figés.
