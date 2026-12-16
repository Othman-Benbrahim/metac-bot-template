# Préenregistrement : Kronos (modèle de fondation des bougies financières) contre la brique en séance (2026-12-16)

Statut : VALIDÉ par l'auteur le 2026-12-16 à 21 h 11, puis AMENDÉ à 21 h 22 (voir l'amendement), avant tout calcul de score. Une seule passe. Accord de l'auteur pour le rédiger à 21 h 08 (« Yep »).
Dépôt : github.com/shiyu-coder/Kronos (MIT ; Shi et al., arXiv 2508.02739, AAAI 2026).

## Question
Les trajectoires de bougies générées par Kronos donnent-elles de meilleures probabilités que la brique en service pour
les questions « atteindra-t-il tel seuil avant telle date », jugées au plus haut ou au plus bas de séance, sur les
cryptomonnaies ?

## Référence R (la brique telle qu'en service)
Le bras D1 de l'essai marches-seance : volatilité de séance de Parkinson sur 30 jours, loi de Student pour bitcoin et
éther (normale sinon), garde-fou du service (Parkinson > 3 × volatilité des clôtures : on garde celle des clôtures).

## Bras (deux, Holm)
- **K1 : Kronos-small** (24,7 M de paramètres, NeoQuasar/Kronos-small, tokeniseur Kronos-Tokenizer-base).
- **K2 : Kronos-base** (102,3 M, NeoQuasar/Kronos-base, même tokeniseur).
- Entrée : les 400 dernières bougies quotidiennes Coinbase jusqu'au jour du départ inclus (ouverture, plus haut, plus
  bas, clôture) ; pas de volume (la bibliothèque l'accepte en option ; nous n'en avons pas).
- Sortie : 100 trajectoires de h jours (température 1,0, top_p 0,9, graine fixée 20261216) ; probabilité = part des
  trajectoires dont le plus haut (seuil au-dessus) ou le plus bas (seuil au-dessous) franchit le seuil, bornée à
  [0,01 ; 0,99].

## Questions
- Bitcoin, éther, litecoin, bitcoin cash (registre/coinbase-ohlc.csv) ; un départ tous les 5 jours ; horizons 7, 30 et
  90 jours ; seuils ±2, 5, 10 et 20 % ; y = 1 si le plus haut (ou le plus bas) d'un jour du lendemain du départ à
  l'échéance franchit le seuil.
- **Départs à partir du 1er septembre 2025 seulement** : la date de fin des données d'entraînement de Kronos n'est pas
  publiée ; l'article est d'août 2025. Rien avant, pour qu'aucune question ne porte sur des données que le modèle a pu
  voir. Échéance au plus tard à la dernière bougie disponible.

## Critère
- Perte logarithmique moyenne ; δ = perte(bras) − perte(R), question par question.
- Intervalle à 95 % par blocs (mois du départ), 2 000 tirages, graine 20261216 ; p = part des tirages ≥ 0 ; Holm sur
  les deux bras.
- Un bras gagne si δ < 0, borne haute < 0 et p de Holm < 0,05.

## Contrôles d'intégrité (fixés d'avance, passés automatiquement quel que soit le résultat, publiés avec lui)
1. Aucune donnée future : sur un départ par actif tiré avec la graine, les bougies après le départ sont multipliées par
   1 000 ; les probabilités des deux bras doivent être identiques (même graine de tirage).
2. Mêmes questions pour R, K1 et K2 ; aucune probabilité absente ou non numérique.
3. Sanité de R : sur la grille complète de l'essai marches-seance, avec le fichier de bougies tel qu'au commit de son
   résultat, la perte de R recalculée doit retrouver 0,50441 (bras D1) à 0,001 près.
4. Reproductibilité de Kronos : un même départ tiré deux fois avec la même graine donne les mêmes probabilités.

Si les quatre contrôles passent, le verdict est celui du critère, sans autre vérification, favorable ou non.

## Décision, fixée d'avance
- Un bras gagne : candidat pour les questions des cryptomonnaies jugées en séance, après accord de l'auteur, relecture
  indépendante et suite complète des tests (et la question de le faire tourner sur le serveur).
- Aucun ne gagne : dossier fermé.

## Limites déclarées
- Environ 15 mois de départs seulement (peu de blocs mensuels pour l'intervalle) ; seuls les écarts nets seront vus.
- Pas de volume en entrée.
- Une seule place de marché (Coinbase), journées UTC.
- Gratuit : calcul sur processeur dans l'espace de travail cloud ou GitHub Actions ; modèles effacés après.

Programme prévu : mise_au_point/kronos_seance.py ; résultat : registre/kronos-seance.json. Une seule passe.

## Amendement du 2026-12-16, 21 h 22 (avant tout calcul de score ; accord de l'auteur : « va pour la version à 24 minutes »)
Chronométrage fait avant toute prévision notée (pas de score) : sur nos 2 cœurs, une étape quotidienne de 100
trajectoires prend 16 s avec Kronos-small et 59 s avec Kronos-base ; la grille d'origine demandait environ 150 h
(small) et 600 h (base). Changements, et seulement eux :
- **Kronos-base retiré** : un seul bras, K1 = Kronos-small, avec 100 trajectoires (inchangé). Holm sur un seul bras.
- **Un départ tous les 15 jours** au lieu de 5 (indices de la grille marches-seance pris de 15 en 15, à partir du même
  premier indice), toujours à partir du 1er septembre 2025.
- Pour un départ dont l'horizon de 90 jours dépasse la dernière bougie, les trajectoires sont générées sur le plus
  long horizon encore jugeable (7 ou 30 jours).
- Calcul réparti sur des travaux GitHub Actions parallèles (actif × tranche de départs) ; la graine des trajectoires
  est fixée par départ (20261216 + rang du départ), ce qui rend chaque départ reproductible quelle que soit la tranche.
- Contrôle 3 : la référence de comparaison est la perte de D1 publiée (0,50441) recalculée par la fonction de
  marches_seance sur le fichier de bougies au commit f18e9b86 (résultat du 11/12).
