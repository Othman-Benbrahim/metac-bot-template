# Préenregistrement : volatilité asymétrique (haut et bas séparés) contre la brique des prix (2026-12-16)

Statut : VALIDÉ par l'auteur le 2026-12-16 à 4 h 00 (« je valide le préenregistrement »), avant tout calcul. Une seule passe. Idée tirée du dépôt
NQ-stats-MX/standard-deviation-and-vol-scaled-engine (accord de l'auteur, 3 h 54 : « Allez on le teste »).

## Question
Les marchés ne bougent pas pareil à la hausse et à la baisse : les indices montent lentement et chutent vite. La brique
des prix utilise une seule volatilité pour les deux côtés. Prendre une volatilité vers le haut pour les seuils au-dessus
et une vers le bas pour les seuils au-dessous améliore-t-il ses probabilités ?

## Bras (référence R = la brique telle qu'en service pour chaque type de question)
- **A1, asymétrie des clôtures** (NASDAQ, Nikkei, bitcoin, éther ; questions jugées sur les clôtures) :
  - s+ = racine de la moyenne des carrés des rendements quotidiens positifs, s− = même chose pour les négatifs, sur les
    126 derniers rendements (logarithmiques) ;
  - le niveau reste celui de R (volatilité des 30 dernières clôtures, σ30). Seule la répartition change :
    σ+ = σ30 × s+ / s̄ et σ− = σ30 × s− / s̄, avec s̄ = √((s+² + s−²) / 2) ;
  - σ+ pour un seuil au-dessus du cours, σ− pour un seuil au-dessous. Tout le reste de R est inchangé (loi de Student,
    dérive du NASDAQ, bornes).
- **A2, asymétrie de séance** (bitcoin, éther, litecoin, bitcoin cash ; questions « atteint avant » jugées sur le plus
  haut ou le plus bas du jour, où R utilise déjà la volatilité de séance de Parkinson sur 30 jours, σP) :
  - e+ = racine de la moyenne des ln(haut / ouverture)², e− = même chose pour ln(ouverture / bas), sur les 126 dernières
    journées Coinbase ;
  - σ+ = σP × e+ / ē et σ− = σP × e− / ē, avec ē = √((e+² + e−²) / 2) ; même usage des deux côtés, reste de R inchangé.

Le niveau de volatilité est gardé tel quel exprès : l'essai mesure l'asymétrie seule, pas un changement de fenêtre.

## Questions fabriquées (mêmes grilles que les essais déjà passés)
- A1 : départs chaque semaine depuis le 2 janvier 2023 ; horizons 7, 30 et 90 jours ; seuils ±2, 5, 10 et 20 % ; les
  deux formes, « à la date » et « atteint avant » (sur les clôtures).
- A2 : un départ tous les 5 jours depuis le 1er janvier 2023 ; mêmes horizons et seuils ; forme « atteint avant » jugée
  sur le plus haut (seuil au-dessus) ou le plus bas (seuil au-dessous) de chaque jour.
- Départs dont l'échéance dépasse la dernière donnée : exclus.

## Critère
- Perte logarithmique moyenne ; δ = perte(bras) − perte(R), question par question, sur les mêmes questions.
- Intervalle à 95 % par blocs (mois du départ), 2 000 tirages, graine 20261216 ; p = part des tirages ≥ 0 ; Holm sur
  les deux bras ; probabilités bornées à [0,001 ; 0,999] pour la perte.
- Un bras gagne si les trois conditions sont réunies : δ < 0, borne haute de l'intervalle < 0, p de Holm < 0,05.

## Contrôles d'intégrité (fixés d'avance, passés automatiquement quel que soit le résultat, publiés avec lui)
1. Aucune donnée postérieure au départ dans les volatilités : test automatique sur un départ tiré au hasard (graine
   fixée), où les données après le départ sont remplacées par des valeurs absurdes ; les probabilités doivent rester
   identiques au millième.
2. Mêmes questions pour le bras et pour R : comptes égaux, aucune question perdue d'un côté seulement.
3. Aucune probabilité absente ou non numérique ; σ+ et σ− > 0 partout.
4. Sanité de R : sur la grille de l'essai des modèles de fondation (questions « à la date », départs limités à ceux
   qu'avait cet essai le 11/12), on doit retrouver 19 200 questions et une perte de la brique de 0,4406 à 0,001 près
   (registre/modeles-fondation-prix.json). Sinon : passe déclarée non valide, rien n'est conclu, et la cause est
   cherchée avant toute nouvelle passe.

Si les quatre contrôles passent, le verdict est celui du critère, sans autre vérification, qu'il soit favorable ou non.

## Décision, fixée d'avance
- Un bras gagne : il devient candidat pour la brique, seulement pour son type de questions (A1 : questions jugées sur
  les clôtures ; A2 : cryptomonnaies jugées en séance). Branchement après accord de l'auteur, relecture indépendante et
  suite complète des tests.
- Aucun bras ne gagne : dossier fermé.

## Limites déclarées
- Les années 2023 à 2026 ont déjà servi à d'autres essais sur ces grilles (modèles de fondation, séance, Chronos) ;
  jamais avec ce bras.
- Pas de plus haut et de plus bas gratuits et propres pour le NASDAQ et le Nikkei : l'asymétrie de séance n'est testée
  que sur les cryptomonnaies.
- Une seule passe, gratuite, dans l'espace de travail cloud. Rien n'entre dans le bot.

Programme prévu : mise_au_point/volatilite_asymetrique.py ; résultat : registre/volatilite-asymetrique.json.

## Précisions techniques (écrites après la validation, AVANT tout calcul ; elles ne changent ni les bras ni le critère)
- A1, grille : celle de mise_au_point/modeles_fondation_prix.py (premier jour coté de chaque semaine ISO depuis le
  2023-01-02, au moins 512 clôtures avant ; issue = dernière clôture au plus tard à départ + h jours civils), avec en
  plus la forme « atteint avant » : y = 1 si une clôture du lendemain du départ à l'issue franchit le seuil (≥ au-dessus,
  ≤ au-dessous).
- A1, R : seuils_prix.estimer tel qu'en service (fiche « lue par le modèle », jugée à la clôture, date d'information =
  lendemain du départ, échéance = départ + h). Nikkei (hors estimer) : mêmes formules que l'essai des modèles de
  fondation (30 rendements, 252 jours par an, nu_seuil, sans dérive), et pour « atteint avant » p_atteint_avant avec la
  correction de continuité à 252 jours par an ; bornes [0,01 ; 0,99] comme en service.
- A1, bras : même calcul que R, la volatilité passée aux formules étant multipliée par s+/s̄ (seuil au-dessus du cours
  de départ) ou s−/s̄ (au-dessous) ; s± sur les 126 rendements logarithmiques jusqu'au cours de départ inclus (même
  convention que la fenêtre de 30 jours de la brique).
- A2, grille et R : ceux de mise_au_point/marches_seance.py (un départ tous les 5 jours, ml.CHAUFFE, horizons et seuils
  ci-dessus, y sur le plus haut ou le plus bas du lendemain à l'issue) ; R = son bras D1 (Parkinson 30 jours, Student
  pour bitcoin et éther, normale sinon), avec le garde-fou du service (Parkinson > 3 × volatilité des clôtures : on
  garde celle des clôtures). Départs depuis le 2023-01-01, échéance au plus tard à la dernière bougie.
- A2, bras : σ du R multipliée par e+/ē ou e−/ē ; e± sur les 126 journées jusqu'au jour du départ inclus.
- Contrôle 1 : un départ par actif et par grille, tiré avec la graine 20261216 ; toutes les valeurs après le jour du
  départ multipliées par 1 000 ; écart maximal toléré 0,001 sur les probabilités de R et du bras.
- Contrôle 4 : la grille A1 « à la date » recalculée sur les fichiers de prix tels qu'au commit du résultat des modèles
  de fondation (07f18542, 2026-12-11 20 h 58), R seul.
- Holm sur les deux bras ; rééchantillonnage par mois du départ, 2 000 tirages, graine 20261216, centiles 2,5 et 97,5.
