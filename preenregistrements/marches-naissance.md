# Préenregistrement : les questions naissent après un choc (marches-naissance, 2026-12-11)

Statut : VALIDÉ par l'auteur le 2026-12-11 à 2 h 46, avant tout calcul (validation groupée des quatre pistes).

## Règles communes
Règles communes : référence R = la brique des seuils de prix en service ; perte logarithmique ; écart à R ; intervalle à
95 % par blocs (mois de départ), 2 000 tirages, graine fixée ; Holm sur les bras d'un même essai ; probabilités bornées
à [0,001 ; 0,999] ; une seule passe ; relecture indépendante avant tout branchement ; résultat publié tel quel sur la page
du laboratoire. Aucune cote de marché, aucune prévision de foule, aucune volatilité implicite.

## Plan
- Constat à mesurer (partie A, descriptive) : au jour où une vraie question de seuil de prix est posée (registre des
  questions hors Metaculus, titres et dates seulement), la volatilité des 30 derniers jours est-elle plus haute que celle
  de l'année (rapport σ30/σ365), comparée aux autres jours ?
- Hypothèse (partie B, testée) : après un choc, l'agitation retombe ; la brique, qui lit les 30 derniers jours,
  surestime alors l'agitation à venir.
- Bras N1 : σ = σ30^w · σ365^(1−w), w réglé sur les départs « après choc » (σ30/σ365 > 1,25) de la période de réglage.
- Questions fabriquées (grille habituelle, sept actifs FRED + bougies Coinbase pour le bitcoin et l'éther en séance).
  Réglage : départs 2015-2020 ; épreuve : départs 2021 à aujourd'hui. Critère jugé sur les départs « après choc ».
- Déclaré : 2021-2026 ont déjà servi à d'autres essais (sans cette variable).

## Précisions techniques (écrites après la validation, AVANT tout calcul ; elles ne changent ni les bras ni le critère)
- Partie A : vraies questions de seuil de prix du calibrage d'origine (seuils_prix_essai), une par actif et par jour
  d'information ; témoins : un jour sur cinq de 2024 à aujourd'hui, mêmes actifs. Log du rapport σ30/σ365 (365 = une
  année de cotation : 252 rendements pour les indices et le pétrole, 365 pour les cryptomonnaies).
- Partie B : questions fabriquées sur les clôtures FRED des sept actifs (formes « à la date » et « atteint avant » ;
  pour « atteint avant », la brique en service sur les clôtures, avec la correction de continuité). w cherché sur une
  grille de 0 à 1 par pas de 0,05. Bras N1 seul (Holm sur un bras = valeur p brute).
- Les vraies questions jugées en séance (bitcoin, éther) ne sont pas reprises dans la partie B.
