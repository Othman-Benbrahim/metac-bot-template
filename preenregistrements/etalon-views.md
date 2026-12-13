# Étalon VIEWS : notre brique de conflit tient-elle la route ? (préenregistrement)

Écrit le 2026-12-13 vers 17 h 33, avant tout calcul. **Validé par l'auteur le 2026-12-13 à 17 h 35** (« Je valide »).
Règle de l'auteur : VIEWS sert d'étalon, jamais d'entrée (2026-12-12).

## Données
- VIEWS (Uppsala / PRIO) : 62 publications archivées sur le serveur (~/donnees/views), de décembre 2021 à octobre 2026,
  chacune avec le mois de ses dernières données et sa date de sortie. Colonne « dich » (main_dich, ou
  sc_cm_sb_dich_main pour fatalities001) : probabilité d'au moins 25 morts (BRD) par pays-mois. Vérifié avant calcul dans
  la documentation (wiki prio-data/views_api, VIEWS-model-library.md : « dichotomous (probability of at least 25 BRDs
  per cm) » pour fatalities001 et 002 ; fatalities003 est pris avec la même définition).
- Vérité : UCDP GED définitif, pays-mois, violence d'État (registre/cartes/ucdp-pays-mois.csv, source « historique »).

## Comparaison
- Mois visés T : janvier 2022 à décembre 2025. Cible : au moins 25 morts dans le pays au mois T.
- VIEWS : la publication dont les données s'arrêtent à T−1 (à égalité, la plus récemment sortie), sa prévision pour T.
  Un mois sans publication de ce genre est écarté pour tous.
- Brique : régression logistique du banc conflit pays-mois (mêmes variables, C = 1), réapprise pour chaque année Y sur
  les seules cibles connues jusqu'à décembre Y−2 (comme en temps réel, où l'UCDP définitif d'une année sort l'année
  suivante). Variables au mois T−1.
- Pays : ceux que les deux couvrent. Rapportés à côté : la matrice d'enchaînements (même apprentissage) et la persistance.

## Mesure et verdict (un seul passage, `banc_views.py`)
- Score de Brier de chacun ; écart moyen (brique − VIEWS) par pays-mois ; intervalle à 95 % par rééchantillonnage des
  pays (2 000 tirages, graine 20261213).
- « **meilleure** » si la borne haute est sous 0 ; « **tient la route** » si elle est sous +0,002 ; sinon
  « **ne tient pas** ».
- Rapporté à part : les déclenchements (pays sans aucun mort UCDP sur les 12 mois avant T−1).

## Décision
- Tient la route ou meilleure : la brique reste notre référence pour les conflits.
- Ne tient pas : on étudie ce que VIEWS fait mieux (nouveau préenregistrement).

## Limites dites d'avance
- Nos variables viennent de l'UCDP définitif, VIEWS travaillait sur des chiffres provisoires : léger avantage pour nous.
- Les publications VIEWS changent de modèle (fatalities001, 002, 003) au fil du temps ; on prend ce qui était publié.

## Amendement validé par l'auteur le 2026-12-13 à 18 h 43 (option a)
Le premier passage (16 h 57 UTC) a pris pour vérité le total UCDP (violence d'État, entre groupes armés et contre les
civils : colonne « somme »), alors que ce préenregistrement vise la violence d'État, cible de VIEWS. Ce passage n'est pas
le calcul validé : il ne compte pas comme verdict (gardé, marqué invalide, dans registre/banc-views-invalide-total.json).
Nouveau passage unique : vérité = violence d'État seule (UCDP catégorie 1, colonne « somme_categorie_1 ») ; la brique
garde ses variables (calculées sur le total, comme la brique en ombre) mais est réapprise pour prévoir cette même cible ;
la persistance et la matrice portent aussi sur cette cible. Tout le reste est inchangé (mois, pays, seuil de verdict,
rééchantillonnage).
