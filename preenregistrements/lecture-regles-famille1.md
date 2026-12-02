# Banc de lecture par règles, famille 1 (préenregistrement, 2026-12-02, 2 h 30)

Plan validé par l'auteur (claude/plan-fiches-procedure-2026-12-02.md, 2 h 03 et 2 h 15). Palier 1 : lire la question
sans modèle de langue. Écrit avant tout calcul ; aucune règle n'a encore été écrite ni essayée.

## Ce qui a été vérifié avant (faisabilité, sans score)
Les jeux de questions ForecastBench (`question_sets/AAAA-MM-JJ-llm.json`, CC BY-SA 4.0) donnent, pour chaque question,
des métadonnées qui servent de vérité SANS étiquetage manuel :
- questions de séries (fred, dbnomics, yfinance, acled) : produites par des gabarits ; identifiant de la série ou des
  titres (`id`), adresse (`url`), explication de la dernière valeur ;
- questions de plateformes (metaculus, polymarket, kalshi) : date de fermeture (`market_info_close_datetime`).
La valeur gelée (`freeze_datetime_value`) des plateformes est une prévision de la foule ou un prix de marché : elle
n'est JAMAIS lue par l'extracteur ni utilisée (règle de l'auteur).

## Entrée de l'extracteur
Uniquement ce que le bot voit d'une question : `question`, `resolution_criteria`, `background`, et pour les plateformes
`market_info_resolution_criteria`. Jamais `id`, `url`, `source`, `market_info_*_datetime` ni `freeze_*`.

## Champs mesurés et vérité
| Champ | Questions | Vérité |
|---|---|---|
| gabarit (fred / dbnomics / yfinance / acled / plateforme) | toutes | `source` (metaculus, polymarket, kalshi → plateforme ; serpapi écarté) |
| série (identifiant FRED ou DBnomics) | fred, dbnomics | `id` |
| titres (paire de symboles) | yfinance | `id` (« A_B ») |
| pays et type d'événement | acled | `freeze_datetime_value_explanation` (« … of 'X' … in PAYS ») |
| date limite | plateformes | jour de `market_info_close_datetime` ; juste si l'écart est d'au plus 1 jour |

## Séparation développement / test (anti-réglage)
- **Développement** : jeux dont la date est antérieure au 2026-01-01. Les règles s'écrivent et s'ajustent sur eux seuls.
- **Test** : jeux 2026 (du 2026-01-01 au dernier jeu disponible au moment du passage). Jamais lus avant le passage de
  test ; une question (source, id) déjà présente en développement est retirée du test.
- Le passage de test est unique ; aucune règle n'est modifiée après.

## Critère
Pour chaque champ : exactitude ≥ 95 % sur le test, parmi les questions où l'extracteur rend une valeur ; ET taux de
réponse (valeur rendue) ≥ 90 %. Un champ qui passe peut être confié aux règles dans le bot (en ombre d'abord, revue
indépendante) ; un champ qui échoue reste au modèle. Résultats rapportés aussi par source et par jeu.

## Hors de ce banc (suite)
Seuil chiffré, actif ou indicateur des questions de plateformes de la famille 1 (marché, statistique, banque
centrale) : pas de vérité dans les métadonnées ; banc suivant avec un professeur (lecture actuelle du modèle) et un
échantillon jugé par l'auteur.
Aucun coût (aucun appel de modèle). Conflit d'intérêts déclaré : procédure rédigée par un modèle d'Anthropic.

## Amendement 1 (2026-12-02, 2 h 50, après le développement, AVANT tout passage de test)
- Développement (jeux 2024-07-21 à 2025-12-21 disponibles, 7 961 questions) : gabarit, série, titres, pays et type
  d'événement ACLED à 100 % après correction d'un oubli (gabarit ACLED « fatalities », sans guillemets).
- **La vérité choisie pour la date limite ne mesure pas la date limite** : `market_info_close_datetime` est la date de
  fermeture des prévisions, pas l'échéance de la question (ex. « Eurozone collapse before 2030 » fermée en 2025 ;
  « Guinea Worm eradicated by the end of 2030 » fermée en 2028 ; marchés Manifold fermés à une date choisie par leur
  créateur). Exactitude apparente 68 %, réponse 60 %, dont une large part d'erreurs de la vérité, non de l'extracteur.
- Décision : la **date limite sort du critère** de ce banc (rapportée à titre descriptif seulement). Elle sera mesurée
  plus tard sur une vérité adaptée (date de résolution prévue de l'API Metaculus, ou échantillon jugé par l'auteur).
- Les autres champs et le critère (≥ 95 % d'exactitude, ≥ 90 % de réponse) sont inchangés.

## Résultat du passage de test unique (2026-12-02, 2 h 55 ; `registre/banc-lecture-regles.json`)
Jeux 2026 (19 jeux disponibles), 3 752 questions jamais vues en développement (2 500 retirées car déjà présentes).
- **Critère atteint pour tous les champs mesurés** : gabarit 100 % (3 752) ; série FRED et DBnomics 100 % (112) ;
  titres yfinance 100 % (252, dont les paires de 2026, absentes du développement) ; type d'événement et pays ACLED
  100 % (723). Taux de réponse 100 % partout.
- Date limite (descriptive, hors critère, voir amendement 1) : 62 %, réponse 50 %.
**Portée.** Ces champs sont ceux des questions produites par gabarit : leur lecture par règles est sûre et peut
remplacer le modèle pour ces questions (en ombre d'abord, revue indépendante). La partie difficile reste les questions
de plateformes rédigées librement (échéance, seuil, actif, acteur) : bancs suivants, avec une vérité adaptée.

## Amendement 2 (2026-12-02, 3 h 05, avant toute mesure sur cette vérité) : date limite, vérité adaptée
- Vérité : date de résolution prévue (`scheduled_resolve_time`) de l'API Metaculus, pour les seules questions
  Metaculus des jeux ForecastBench (`collecte_echeances_metaculus.py`). Juste si l'écart est d'au plus 1 jour.
- Même séparation : développement = questions dont le premier jeu est antérieur à 2026 (règles ajustables) ; test =
  questions apparues en 2026 seulement, un passage unique. Même critère (≥ 95 % d'exactitude, ≥ 90 % de réponse).
- Limite connue : la date prévue peut être déplacée par les administrateurs ; elle reste plus proche de l'échéance
  que la date de fermeture.

## Amendement 3 (2026-12-02, 9 h, après un premier regard sur le développement, AVANT tout passage de test)
Collecte faite (860 questions Metaculus : 520 de développement, 340 de test, aucune erreur). Sur le développement,
l'écart entre la lecture des règles actuelles et la date de résolution prévue de Metaculus se répartit ainsi
(435 questions lues) : 254 à un jour près ; 65 à un an près (« by 2030 » lu fin 2030, Metaculus fixe le 1er janvier
2030) ; 98 où la date prévue tombe de 2 jours à plusieurs années **après** l'échéance de l'événement (délai de
publication des données : « China's CO2 emissions peak before 2030 » prévue en 2042, « exports in 2025 » prévue fin
2026) ; 18 erreurs de lecture.
**La date de résolution prévue ne mesure pas non plus l'échéance** : elle ajoute le délai de vérification. Elle sort
de la vérité, comme la date de fermeture avant elle.
- Nouvelle vérité du **test** : un contrôleur indépendant (instance de Claude qui n'a écrit ni les règles ni ce
  texte, ne les lit pas, et ne voit pas la date Metaculus) lit chaque question de test (titre, critères, contexte) et
  rend l'échéance : **le dernier jour où l'événement peut se produire et compter pour OUI**. Si les critères donnent
  une date, elle prime sur le titre ; « before 1er janvier AAAA » → 31 décembre AAAA−1 ; « by AAAA » ou « in AAAA »
  sans autre précision → 31 décembre AAAA ; un mois → son dernier jour. « Pas d'échéance » est une réponse admise.
- Critère inchangé (≥ 95 % d'exactitude à un jour près, ≥ 90 % de réponse, sur les questions où le contrôleur donne
  une date ; une date rendue là où il n'en donne pas compte comme fausse). Un seul passage.
- Les règles s'ajustent sur le développement seul. Conflit déclaré : le contrôleur et l'auteur des règles sont des
  modèles d'Anthropic.
- Gel des règles de date limite (2026-12-02, avant le test) : écrites sur le développement seul (critères d'abord,
  première échéance marquée, clauses d'annulation ou de délai écartées, borne « to January 1 » exclue). Mesure sur
  120 questions de développement étiquetées à l'aveugle par un contrôleur (`registre/banc-echeances-controleur-dev.json`) :
  92,3 % d'exactitude, 91,1 % de réponse. Les étiquettes de test (`registre/banc-echeances-controleur.json`, 340
  questions, 4 sans échéance) ont été rendues avant le gel ; leurs notes ont été reçues à ce moment et aucune règle
  n'a été changée ensuite. Limite déclarée : le contrôleur a daté quelques événements de mémoire (finales, élections).

## Résultat du passage de test unique, date limite (2026-12-02, 7 h 43 UTC ; `registre/banc-echeances.json`)
336 questions de test avec une échéance selon le contrôleur (4 sans échéance). **Exactitude 96,6 %** (284 justes sur
293 rendues, 1 date rendue là où le contrôleur n'en voit pas) : objectif atteint. **Taux de réponse 87,2 %** : sous
les 90 %. **Critère non atteint** (un seul passage, aucune règle modifiée).
- Erreurs : surtout des événements datés par le contrôleur de mémoire (Coupe du monde 2026, Nobel, élection
  municipale) alors que la règle rend le 31 décembre de l'année ; une série mensuelle (« February 2026 ») lue à la
  date de publication.
- Abstentions : années d'événement écartées volontairement (« 2026 Hungarian election », « Eurovision 2026 »),
  « mid-2027 », titres en portugais (« até 2026 »), « at the end of the program ».
**Décision** : la date limite reste au modèle. Quand la règle répond, elle est juste à 96,6 % : elle peut servir de
contrôle de cohérence de la lecture du modèle (en ombre, revue indépendante), pas de remplaçante.
