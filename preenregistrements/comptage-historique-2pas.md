# Comptage par l'historique à 2 pas : les comptes par période de temps (préenregistrement, 2026-12-17)

Décision de l'auteur du 2026-12-17 (« Banc à 2 pas »), après la 4ᵉ relecture du branchement de la règle de comptage.
Texte soumis à la validation de l'auteur AVANT tout calcul.

## Pourquoi
Le banc comptage-historique (critère atteint : 0,830 / 0,625) a toujours prévu le pas qui suit immédiatement la dernière
valeur connue. En production, pour un compte par période de temps (jour, semaine, mois), la période qui précède la
question est encore en cours quand le bot prévoit : la dernière valeur connue est celle d'avant, et la question porte
sur le 2ᵉ pas. Le branchement se tait donc toujours sur ces comptes (GDELT : 93 % du banc). Ce banc vérifie si la même
règle reste calibrée à 2 pas.

## Ce qui change (et rien d'autre)
La cible : la valeur au 2ᵉ pas après la dernière valeur connue (le pas intermédiaire est sauté, comme une période en
cours). Tout le reste est repris tel quel du banc comptage-historique, corrections de relecture comprises : mêmes
séries, mêmes dates de questions, même fenêtre (20 dernières valeurs, au moins 5), même lissage, mêmes bornes, même
plafond de 24 pour les heures, même rang aléatoire (graine 20261217), mêmes contrôles 1 à 3. Une valeur manquante au
2ᵉ pas = pas de question.

## Critère (inchangé)
Intervalle 80 % : 75 à 85 % des valeurs réelles ; intervalle 60 % : 55 à 65 %. Jugé sur l'ensemble des séries ; par
famille à titre descriptif.

## Conséquence fixée d'avance
- Critère atteint : le branchement accepte les comptes par période de temps jusqu'au 2ᵉ pas (fin de la période de la
  question − dernière fin ≤ 2,5 pas) ; au-delà, la règle se tait toujours. Les comptes par événement restent au pas
  suivant (validé par le premier banc).
- Critère non atteint : la règle reste réservée aux comptes par événement ; le verdict est publié tel quel.

## Limites connues
GDELT pèsera le plus (≈ 93 % des questions), comme au premier banc. Le banc ne valide ni l'extraction (vérifiée en
production par le code) ni l'écart au modèle. Coût : 0 $. Passe unique.
