# Registre des moments de décision : couverture des questions ForecastBench (préenregistrement)

Écrit le 2026-12-06 à 18 h 40 (heure de Paris), AVANT tout calcul. Décision de l'auteur du 2026-12-05 (21 h 24 et
21 h 27 : pistes 2 et 4 des « six pistes »), étape 1 validée le 2026-12-06 à 18 h 29.

## Ce qu'on mesure
Le registre (`registre/moments.csv`, écrit par `moments.py`) liste des moments datés : élections, réunions de banques
centrales, publications statistiques, réunions du Conseil de l'UE, sommets. Question : quand une question de prévision
porte sur un tel moment, le registre l'avait-il ?

## Données
- `registre/jugement-questions.jsonl` (ForecastBench, licence CC BY-SA 4.0), questions **Polymarket, Manifold et INFER
  uniquement**. Les questions de source Metaculus sont exclues (décision de l'auteur : aucune étude sur des questions
  Metaculus).
- Pour chaque question : date du jeu `jeu`, date de résolution `resolue_le`, titre.
- Seuls les moments des sources qui ont un historique entrent dans la mesure : élections (Wikidata), réunions du FOMC,
  publications du Bureau chinois des statistiques, Conseil de l'UE, sommets internationaux. Les calendriers ajoutés le
  6 décembre (BCE, Banque d'Angleterre, Banque du Japon) ne couvrent que l'avenir : ils ne sont pas mesurés ici.

## Règle de correspondance (fixée maintenant, inchangée ensuite)
Une question est « au registre » si un moment vérifie à la fois :
1. sa date est comprise entre la date du jeu et la date de résolution de la question ;
2. un de ses mots-clés figure dans le titre (règle de `calendrier_echeances.au_calendrier` : sans casse ; pour une
   élection, un mot distinctif de plus de 4 lettres hors termes génériques).

## Témoin
Les mêmes moments, dates décalées de +183 jours (même règle). Il mesure ce que la règle « attrape » par hasard (mots
génériques comme « Fed » présents toute l'année).

## Critère (écrit avant le calcul)
- Écart = part des questions au registre − part au registre avec le témoin décalé.
- Intervalle à 95 % par rééchantillonnage des questions (2 000 tirages, graine 20261206).
- **Réussite** si l'écart est d'au moins 2 points ET si la borne basse de l'intervalle est au-dessus de 0.
- Rapporté aussi, sans critère : la part par famille de moment, et par plateforme ; la part des élections à part (fuite
  possible : Wikidata d'aujourd'hui contient des élections anticipées annoncées après la date du jeu).

## Décision prévue
- Réussite : le registre sert de base à la liste quotidienne des « questions probables » (piste 1) et à la préparation
  des briques de recherche avant les moments.
- Échec : le registre reste affiché (calendrier sur la page de recherche), mais la règle de correspondance est revue,
  par un nouveau préenregistrement. Aucun réglage n'est fait sur ces mêmes données.

Un seul passage. Le résultat est écrit dans `registre/moments-mesure.json` et rapporté tel quel.
