# Keenable en ombre (préenregistrement, 2026-11-30, 3 h)

Décision de l'auteur (2 h 53, « Maintenant ») : essayer Keenable (API de recherche web pour agents, keenable.ai ; société
identifiée, cofondée par M. Petri et A. Styskin, 26 M$ levés auprès d'Accel en août 2026) à côté de la chaîne actuelle
(Exa, seconde clé Exa, Tavily, GDELT). Aucun effet sur la prévision postée.

## Ce qui est fait
- Après chaque prévision binaire (juste après la trace par question), une requête Keenable : le titre de la question,
  `published_before` = la veille du jour de prévision (UTC), 10 résultats, mode `pro`.
- Point d'accès : avec une clé (`KEENABLE_API_KEY`, secret de l'auteur) `/v1/search` ; sans clé, le point public
  `/v1/search/public` (1 000 requêtes par heure et par IP, en-tête `X-Keenable-Title: alphabet-bot`).
- Gardé dans `registre/keenable-ombre.jsonl` : question, jour, et pour chaque résultat le titre, l'adresse, le domaine,
  les dates de publication et d'indexation. **Aucun extrait de texte n'est gardé** (règle : lien, titre, métadonnées).
- Attente coupée à 25 secondes (délai de 20 s par étape réseau) ; toute erreur est notée et n'arrête rien. Variable
  `ALPHABET_KEENABLE=0` du dépôt : coupe l'essai. Relecture indépendante : « prêt » (2026-11-30, 3 h 15).

## Lecture prévue (avec la procédure « fait décisif dans le puits », `puits-fait-decisif.md`)
Pour chaque question binaire résolue, prévue après le 30/11, le fait décisif écrit avant lecture est cherché dans trois
sources : le puits, la recherche réellement utilisée par le bot, les titres Keenable. Cas qui compte : **Keenable seul**
(le fait y est, ni dans la recherche ni dans le puits). S'il apparaît sur au moins 3 des 20 premières questions lues :
proposition à l'auteur d'ajouter Keenable à la chaîne de recherche (essai scellé, relecture indépendante).

## Rapporté
Part des résultats avec une date de publication ; part des domaines déjà étiquetés (`sources-etiquettes.csv`) et leur
type ; recouvrement des domaines avec le puits ; pannes et délais.

## Limites
Titres seulement (un fait dans le corps d'un article compte « non ») ; la requête est le titre brut ; l'index Keenable
change avec le temps.

Conflit d'intérêts déclaré : la procédure est rédigée par un modèle d'Anthropic.
