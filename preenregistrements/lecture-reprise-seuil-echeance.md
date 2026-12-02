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

## Conventions ajoutées pendant le développement (2026-12-02, avant le tirage et avant tout étiquetage du test)
Seuil : « increase/decrease rates by 25 bps » sans « + » → exactement (égal ou intervalle) ; « drop/fall/rise by
(more than) 30% » → au-dessus (ampleur du mouvement) ; « first N » / « top N » → rang, au-dessous ; « more than half »
→ 50, au-dessus, pourcentage. Date limite : dates numériques européennes (« do 30. 6. 2027 ») ; mois en espagnol et
portugais ; « until at least DATE » → DATE ; un mois nommé sans marque (« Will July 2026 be … ») → dernier jour du mois.
Ces conventions sont transmises au contrôleur du nouveau test avec les autres.

## Gel des règles (2026-12-02, avant le tirage)
Mesures de développement (vérité du contrôleur, anciennes conventions) :
- seuil sur l'ancien test : seuil 98,6 % / 93,9 % ; sens 100 % / 93,1 % ; unité 97,9 % / 93,9 % ;
- date limite : ancien test 90,8 % / 97,0 % ; 120 questions de développement 88,8 % / 92,9 %. La baisse d'exactitude
  vient surtout de la nouvelle convention « année d'un événement → 31 décembre » face aux dates d'événements que
  l'ancien contrôleur avait mises de mémoire (Mondial, Oscars, élections) : environ 20 cas sur l'ancien test.
**Risque déclaré** : l'exactitude de la date limite est sous 95 % en développement sur les questions conditionnelles
(« if X before 2035, will Y within 3 years ») et les séries ; le nouveau test peut échouer pour cette raison.

## Résultat du test unique (2026-12-02, 8 h 03 UTC ; `registre/banc-reprise-lecture.json`)
Tirage : vivier de 985 questions Metaculus binaires jamais vues ; 340 pour la date limite, 156 pour le seuil (tout le
vivier de la famille 1). Étiquettes du contrôleur : `registre/reprise-lecture-controleur.json`.
| Champ | Exactitude | Réponse | Développement (rappel) |
|---|---|---|---|
| seuil | 79,0 % | 88,5 % | 98,6 % / 93,9 % |
| sens | 96,7 % | 77,9 % | 100 % / 93,1 % |
| unité | 83,8 % | 88,5 % | 97,9 % / 93,9 % |
| date limite | 90,3 % | 91,9 % | 90,8 % / 97,0 % |
**Critère non atteint pour les quatre champs.** Aucune règle modifiée.
Lecture : la chute du seuil vient d'un **changement de population**. L'ancien test mêlait des marchés (Polymarket,
Kalshi, Manifold : « Bitcoin above $X by D »), le nouveau ne contient que des questions Metaculus, souvent
conditionnelles et à long terme (« If >100 nuclear detonations occur by 2030, will … decline by 3%? », « a disruption
… that causes more than 100,000 deaths or 25 % of GDP »). La règle prend le premier nombre marqué, qui est la
condition ; le contrôleur prend celui de l'issue. Même cause pour une partie des dates (déclencheur contre issue).
**Conclusion** : les corrections ont amélioré la lecture des questions de marché, pas celle des questions rédigées
librement. La lecture du seuil et de la date limite reste au modèle ; la piste « règles » est close pour ces champs
selon le préenregistrement. Les règles restent utilisables comme contrôle de cohérence sur les questions de marché.
