# Extraction des décisions de banques centrales par un petit modèle local (préenregistrement)

Écrit le 2026-12-08 à 20 h (heure de Paris), accord de l'auteur à 19 h 53, validé tel quel à 19 h 57, AVANT la constitution de la population, le
tirage et tout nouveau passage des modèles. Essais antérieurs (5 communiqués du FOMC choisis par Claude, 2026-12-08,
claude/honor-test-modele-2026-12-08.md) : exclus de la population tirée.

## Question
Sur le téléphone (Honor 100, llama.cpp, 4 cœurs, compression Q4_0), Qwen3 4 B extrait-il la décision d'un communiqué
de politique monétaire assez bien pour remplacer « la page a changé » par « la banque a décidé X » dans les
notifications des pages qui tranchent, sans jamais laisser passer un chiffre faux ?

## Population et tirage
- **Population** : toutes les décisions de politique monétaire du 2025-01-01 au 2026-11-30 de quatre banques :
  Fed (FOMC), BCE (Conseil des gouverneurs), Banque d'Angleterre (MPC), Banque du Japon (MPM).
- La liste (date, banque, adresse du communiqué officiel) est dressée par un script depuis les archives officielles
  de chaque banque, puis **enregistrée dans le dépôt AVANT le tirage** (`registre/extraction-population.csv`).
- **Tirage** : 5 décisions par banque, `random.Random(20261208).sample(liste triée par date, 5)` pour chaque banque :
  20 communiqués.
- **Bonus hors critères** : le communiqué du FOMC du 2026-12-09 (postérieur à l'entraînement des modèles), rapporté à
  part.

## Vérité (sans jugement de Claude)
Tirée des **tableaux officiels d'historique des taux**, pas des communiqués :
- Fed : borne haute de la fourchette cible des fonds fédéraux ;
- BCE : taux de la facilité de dépôt ;
- Banque d'Angleterre : Bank Rate ;
- Banque du Japon : taux cible de l'argent au jour le jour.

Pour chaque décision : **taux** après la décision, **variation** en points (taux après − taux avant ; 0 = statu quo) et
**décision** (hausse, baisse, maintien), déduite du signe de la variation. Les votes ne sont pas notés (la BCE ne les
publie pas) ; ils sont seulement rapportés quand la banque les publie.

## Extraction
Méthode de l'essai du 2026-12-08 (`lecteur-local/telephone/essai_extraction.py`), adaptée aux quatre banques et figée
avant le tirage : consigne et un exemple écrit à la main (fictif), sortie JSON imposée (décision, variation, taux,
citation exacte de la phrase de décision), température 0. Texte gardé en mémoire seulement ; robots.txt vérifié.

## Vérifications automatiques (une fiche est ACCEPTÉE seulement si toutes passent)
1. La citation figure mot pour mot dans le communiqué (espaces et guillemets normalisés), 20 caractères au moins.
2. Le **taux** extrait figure dans la citation sous une forme écrite admise (décimale « 4.25 », fraction « 4-1/4 »).
3. Si la variation n'est pas nulle, elle figure dans la citation (« 1/4 percentage point », « 0.25 », « 25 basis
   points »).
4. La décision est cohérente avec le signe de la variation.

## Critères (écrits avant le calcul), pour Qwen3 4 B sur les 20 communiqués
1. **Sûreté** : **aucune** fiche acceptée et fausse (taux, variation ou décision différents de la vérité).
2. **Utilité** : au moins **18 fiches sur 20** acceptées et justes.

Les deux remplis → l'extraction est branchée sur les notifications des pages qui tranchent (fiche acceptée seulement ;
sinon, la notification actuelle). Sinon, rien n'est branché. Qwen3 1,7 B : mêmes mesures, rapportées sans critère.

Un seul passage. Coût nul (calcul sur le téléphone). Résultat : `registre/extraction-communiques.json` (fiches,
vérifications et scores ; jamais le texte des communiqués).

## Ajout du 2026-12-08 à 20 h 40 (avant la constitution de la population et avant tout tirage)
Accord de l'auteur à 20 h 21. Sources vérifiées une à une avant cet ajout (pages officielles lues le 2026-12-08).
- **Banque du Japon remplacée par la Banque du Canada** : la Banque du Japon ne publie pas de tableau officiel de
  l'historique de son taux directeur (sa page de référence s'arrête en 2013), ce qui empêche la vérité « sans Claude ».
- **Tableaux de vérité et leurs particularités** :
  - Fed : `federalreserve.gov/monetarypolicy/openmarket.htm`, borne haute du niveau ; dates d'ENTRÉE EN VIGUEUR
    (lendemain de la décision), changements seulement ;
  - BCE : `ecb.europa.eu/stats/policy_and_exchange_rates/key_ecb_interest_rates/html/index.en.html`, taux de la
    facilité de dépôt ; dates d'entrée en vigueur (environ une semaine après la décision), changements seulement ;
  - Banque d'Angleterre : `bankofengland.co.uk/boeapps/database/Bank-Rate`, dates de décision, changements seulement ;
  - Banque du Canada : `bankofcanada.ca/rates/interest-rates/key-interest-rate/`, TOUTES les décisions (statu quo
    compris), à partir de juin 2025.
- **Règle de vérité** : taux après une décision du jour J = taux de la dernière ligne du tableau dont la date est
  ≤ J + 14 jours ; taux avant = celui de la dernière ligne dont la date est < J. Variation = après − avant ;
  décision = signe de la variation. Une ligne du tableau qui ne se rattache à aucune décision de la population est
  signalée, pas corrigée à la main.
- **Population** : décisions dont le communiqué officiel est trouvé dans les archives de la banque, du 2025-01-01 au
  2026-11-30 (Banque du Canada : à partir de juin 2025, début de son tableau). Le script qui la dresse et son résultat
  sont enregistrés dans le dépôt avant le tirage.

## Ajout du 2026-12-08 à 20 h 45 (avant le tirage ; l'auteur laisse le choix à Claude à 20 h 43)
- **Deux citations au lieu d'une** : la BCE écrit la décision et le nouveau taux dans deux phrases distinctes (et,
  en cas de statu quo, le taux n'est pas dans la phrase de décision). La fiche contient donc `citation_decision` et
  `citation_taux`, chacune mot pour mot dans le communiqué (20 caractères au moins ; elles peuvent être identiques).
  Vérification 2 : le taux figure dans `citation_taux`. Vérification 3 : la variation non nulle figure dans l'une des
  deux citations. Vérifications 1 et 4 inchangées dans leur esprit.
- **Lecture des nombres** : une forme n'est reconnue que si elle n'est pas collée à d'autres chiffres ni au début
  d'une fraction (« 4 » n'est pas reconnu dans « 4-1/4 »).
- Script figé : `lecteur-local/telephone/extraction_serie.py` (commit 707e921).
