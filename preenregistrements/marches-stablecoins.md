# Préenregistrement : l'argent qui entre avant les prix (marches-stablecoins, 2026-12-11)

Statut : VALIDÉ par l'auteur le 2026-12-11 à 2 h 46, avant tout calcul (validation groupée des quatre pistes).

## Règles communes
Règles communes : référence R = la brique des seuils de prix en service ; perte logarithmique ; écart à R ; intervalle à
95 % par blocs (mois de départ), 2 000 tirages, graine fixée ; Holm sur les bras d'un même essai ; probabilités bornées
à [0,001 ; 0,999] ; une seule passe ; relecture indépendante avant tout branchement ; résultat publié tel quel sur la page
du laboratoire. Aucune cote de marché, aucune prévision de foule, aucune volatilité implicite.

## Plan
- Hypothèse : l'émission de stablecoins (Tether, Circle…) précède les mouvements des cryptomonnaies (Griffin et Shams,
  Journal of Finance, 2020).
- Données : offre totale quotidienne des stablecoins, API publique gratuite de DefiLlama (api.llama.fi/stablecoincharts/all,
  sans clé), à collecter (robots.txt vérifié avant). Variable : z de la variation sur 7 jours de l'offre, comparée aux
  90 jours précédents, connue la veille du départ.
- Bras S1 (amplitude) : volatilité de R × (1 + β·|z|) ; bras S2 (direction) : dérive = δ·z. β ≥ 0 et δ réglés sur 2018-2020.
- Questions fabriquées bitcoin et éther (en séance pour « atteint avant », clôtures pour « à la date »). Épreuve 2021 à
  aujourd'hui.

## Précisions techniques (écrites après la validation, AVANT tout calcul ; elles ne changent ni les bras ni le critère)
- z : variation du logarithme de l'offre sur 7 jours, centrée et réduite sur les 90 variations précédentes, lue la
  veille du départ. R = la brique en service : « atteint avant » en séance (Parkinson, repli 3×) ; « à la date » sur les
  clôtures ; Student du bitcoin et de l'éther jusqu'à 120 jours.
- S1 : β cherché de 0 à 0,5 par pas de 0,02. S2 : le seuil est décalé de δ·z écarts-types de l'horizon (direction),
  δ cherché de −0,5 à 0,5 par pas de 0,05 ; pour « atteint avant », ce décalage approche une dérive (déclaré).
- Réglage : départs 2018-2020 dont l'échéance tombe avant 2021 (l'offre de DefiLlama commence en 2017 ou 2018 : les
  départs sans 100 jours d'offre sont écartés).
