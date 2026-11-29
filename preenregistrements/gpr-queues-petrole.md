# Risque géopolitique et queues du pétrole : banc sur la série de prix (préenregistrement, 2026-11-29, 10 h)

Hypothèse de mécanisme (veille du 29/11, étude Zenodo « Climate policy uncertainty, geopolitical risk, and the
distribution of crude oil prices », Brent 1990-2026) retenue par l'auteur : « Oui, on peut tester », puis « fait les deux
dans l'ordre » (voie 2 : la série de prix, nos questions pétrole étant trop peu nombreuses, 11 distinctes).

Question : quand l'indice de risque géopolitique (GPR) est haut, faut-il élargir la distribution log-normale de la brique
des seuils de prix (σ plus grand) ?

## Source nouvelle (validée par l'auteur le 2026-11-29, 9 h 32)
Indice GPR quotidien de D. Caldara et M. Iacoviello (« Measuring Geopolitical Risk », *American Economic Review*, 112(4),
2022), fichier `data_gpr_daily_recent*.xls` de matteoiacoviello.com/gpr.htm, licence Creative Commons BY, mis à jour le
lundi, depuis 1985. Compté d'après des articles de presse ; ce n'est pas une cote de marché. Le fichier robots est lu par
le script avant tout téléchargement (`politesse.autorise`) ; un refus arrête le banc. Rien n'est gardé dans le dépôt
sauf le nom du fichier lu et le résultat.

## Données et questions (fixées avant toute lecture)
- Prix : Brent au comptant (FRED DCOILBRENTEU, `registre/fred.csv`, depuis 2015) ; clôtures positives.
- Origines : un jour de cotation sur cinq, dès qu'il y a 30 rendements derrière et 21 jours de cotation devant.
- Horizon : 21 jours de cotation (t = 21/252 an). Seuils : K± = S₀·e^(±0,10).
- Quatre questions par origine : au-dessus de K+ à la date ; au-dessous de K− à la date ; toucher K+ ; toucher K−
  (toucher = au moins une clôture au-delà du seuil dans la fenêtre ; formules de `seuils_prix`).

## Modèles
- M0 (la brique actuelle) : σ = volatilité réalisée sur 30 rendements, annualisée (× √252).
- MG : σ × r^β, avec r = moyenne du GPR quotidien sur 7 jours / médiane du GPR sur 365 jours, les deux fenêtres se
  terminant **8 jours avant l'origine** (publication hebdomadaire : jamais de regard vers l'avant).
- β choisi sur l'apprentissage (origines avant le 2021-01-01) dans la grille {0 ; 0,1 ; … ; 1,0}, à la perte log
  moyenne la plus basse ; puis figé.
- Test : origines du 2021-01-01 à la fin de la série.

## Critère
Sur le test, écart moyen de perte log MG − M0 < 0 **et** borne haute de l'intervalle à 90 % < 0 (bootstrap par blocs
d'un mois : les origines voisines se chevauchent). Si β choisi = 0 : pas d'effet, pas de test. Probabilités bornées à
[0,01 ; 0,99]. Un seul passage ; relance seulement pour une erreur de mesure prouvée, consignée ici avant.

## Rapporté sans effet sur le critère
- β choisi, pertes de M0 et MG sur l'apprentissage et le test ;
- variante « montée » : r₂ = moyenne 7 jours / moyenne 90 jours (même décalage, même procédure) ;
- l'écart MG − M0 sur les origines où le prix a bougé de plus de 10 % dans la fenêtre, et sur les autres (les queues) ;
- même procédure sur le WTI (DCOILWTICO).

## Après
Critère atteint → proposition à l'auteur d'un avenant pour la brique (le GPR deviendrait une entrée du bot, collecte
hebdomadaire), avec relecture indépendante. Sinon : piste close, consignée. Coût : aucun appel de modèle.

À citer si utilisé : Caldara, D. et Iacoviello, M. (2022), « Measuring Geopolitical Risk », AER 112(4), 1194-1225 ;
données téléchargées depuis https://www.matteoiacoviello.com/gpr.htm.

## Résultat (2026-11-29, run 46243883738, passage unique)
Fichier lu : `data_gpr_daily_recent.xls` (15 302 jours, 1985-01-01 → 2026-11-23). Brent : 594 origines (300
apprentissage, 294 test). **β choisi = 0 : le GPR n'améliore pas la perte sur l'apprentissage, donc pas d'effet, pas de
test ; critère non atteint.** Perte M0 : 0,546 (apprentissage), 0,523 (test). Même issue pour la variante « montée »
(r₂, rapportée à la moyenne 90 jours, donc moins portée au-dessus de 1) et pour le WTI (β = 0, M0 0,547 et 0,498).
Lecture : sur des seuils à ±10 % à un mois, la volatilité réalisée sur 30 jours absorbe déjà ce que le GPR annonce ;
élargir σ quand le GPR monte coûte plus qu'il ne rapporte. Limite : β n'était cherché que dans [0 ; 1] et le rapport au
niveau (médiane) est le plus souvent au-dessus de 1 ; le test dit « élargir avec le GPR n'aide pas », pas « le GPR ne
contient rien » (l'étude Zenodo regarde les quantiles extrêmes au jour, pas des seuils à ±10 % à un mois).
**Piste close pour la brique**, consignée.
