# Reprise de la lecture par règles : seuil et date limite, nouveau test sur questions jamais vues (préenregistrement,
2026-12-02, 9 h)

Décision de l'auteur (8 h 51 : « ça vaut le coup, si ça fonctionne réellement »). Suite des bancs
`lecture-seuils-famille1.md` et `lecture-regles-famille1.md` (amendement 3), dont les tests uniques ont échoué de peu
(seuil : 94,4 % / 84 % ; sens 96,9 % / 86 % ; unité 92,3 % / 93 % ; date limite 96,6 % / 87 %).
Écrit avant toute modification des règles et avant le tirage des nouvelles questions.

## Pourquoi un nouveau test
Les erreurs des tests précédents ont été lues. Corriger les règles puis repasser ces tests mesurerait un ajustement
aux données d'évaluation. Les anciens tests deviennent donc des **données de développement** ; le nouveau test porte
sur des questions jamais lues par l'auteur des règles.

## Nouvelles questions (test)
- Source : API Metaculus (`/api/posts/`), questions **binaires** ouvertes ou fermées récemment, absentes de tous les
  jeux ForecastBench et de `registre/metaculus-echeances.json`. Métadonnées et textes seuls (titre, critères, fine
  print, description) ; jamais la prévision de la communauté.
- Tirage au hasard, graine 20261203, par `tirage_reprise_lecture.py` (workflow lancé par l'auteur) :
  - **date limite** : 340 questions binaires ;
  - **seuil** : jusqu'à 300 questions binaires de la famille 1 (`familles_situation.familles` : marche_prix,
    statistique_publiee, banque_centrale) dont le titre contient un nombre.
- Le fichier tiré (`registre/reprise-lecture-echantillon.json`) n'est lu par l'auteur des règles qu'à travers des
  scripts qui ne l'affichent pas, jusqu'au passage du test.

## Vérité
Un contrôleur indépendant (instance de Claude qui n'a écrit ni les règles ni ce texte, ne les lit pas, ne voit
aucune autre étiquette) étiquette toutes les questions du test, à l'aveugle, avec les définitions des bancs
précédents et les conventions ci-dessous. Le professeur (gpt-5-mini) n'est plus utilisé. Aucun coût d'API.

## Conventions fixées avant les corrections
- « no change in rates », « no rate cuts », « any X » sans nombre : **pas de seuil** (null pour les trois champs).
- Deux nombres dans la question : le seuil est **celui qui décide l'issue finale** (« VIX above 30 on more than 5
  days » → 5) ; à défaut, le nombre rattaché au comparateur le plus proche de la fin.
- Un prix d'actif coté écrit sans signe (« WTI > 106.99 », « over 600k » pour une vente) : unité **monnaie**.
- Date limite : l'année d'un événement daté (« 2026 Hungarian election », « Eurovision 2026 ») sans date dans les
  critères → **31 décembre de l'année** (pas de date apprise de mémoire) ; « mid-AAAA » → 30 juin ; « early AAAA »
  → 31 mars ; « late AAAA » → 31 décembre ; une série mensuelle (« for February 2026 ») → dernier jour du mois mesuré.
- Les autres conventions des bancs précédents sont inchangées (critères avant le titre ; « before AAAA » → 31 décembre
  AAAA−1 ; « by AAAA » → 31 décembre AAAA ; intervalle → borne basse).

## Développement
Les règles sont corrigées sur : les anciens développements, les anciens tests (étiquettes du contrôleur, et pour le
seuil celles du professeur), et les 120 questions de développement de la date limite.

## Critère (inchangé)
Par champ : exactitude ≥ 95 % (seuil à 0,5 % près ; date à un jour près ; sens et unité égaux ; une valeur rendue là
où le contrôleur dit null compte comme fausse) ET taux de réponse ≥ 90 % (sur les questions où le contrôleur donne une
valeur). Un seul passage, règles figées par un commit avant. Un champ qui passe peut être confié aux règles (ombre
d'abord, revue indépendante) ; sinon il reste au modèle et la piste est close pour ce champ.
Conflit d'intérêts déclaré : règles et contrôleur sont des modèles d'Anthropic ; le contrôleur ne voit pas les règles.
