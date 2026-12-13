# Dossiers prêts et taux de base : aident-ils à prévoir ? (préenregistrement)

Écrit le 2026-12-13 vers 16 h 42, avant toute prévision. **Validé par l'auteur le 2026-12-13 à 16 h 43** (« Oui, je
valide »). Décision de l'auteur, 16 h 40 : « Commence dans l'ordre prévu » (n°1 dossiers prêts, n°2 taux de base notés
hors Metaculus, n°3 angles morts vers la chasse aux sources).

## Les dossiers
Chaque nuit, pour chaque possible de la liste (`questions_possibles.py`), un dossier mécanique sans modèle
(`dossiers_possibles.py`) : série du compartiment (dernières valeurs des périodes closes, extrêmes de deux ans), puits
de données, articles du moteur interne (titres et liens), source qui tranchera. Gardés 30 jours dans un fichier privé
du serveur.

## Les questions
Les questions oui/non (BINARY) de Manifold créées à partir du 2026-12-14 qui correspondent à un dossier écrit **avant**
leur création (règle `questions_possibles.correspond`). Au plus 15 par jour, prévues dans les 3 jours de leur création.

## Trois prévisions scellées le jour du passage, sans aucune cote
- **A** : Gemini (gratuit), titre et échéance seulement.
- **B** : la même consigne, plus les dossiers trouvés (3 au plus).
- **C** : taux de base mécanique (`dossiers_possibles.taux_de_base`) quand le titre porte un seuil chiffré
  (« above 100 », « below 3% »…) dans l'échelle de la série du dossier (entre la moitié du minimum et le double du
  maximum de deux ans) : part des fenêtres passées de même durée où, partant de la dernière valeur close, la variation
  observée aurait franchi le seuil.
Si A ou B n'a pas de réponse lisible, la question n'est pas scellée (réessayée tant qu'elle a moins de 3 jours).

## Résolution
Seulement l'issue OUI / NON relevée sur Manifold après l'échéance. Annulées et résolutions partielles écartées.

## Verdicts (un seul passage chacun, `banc_dossiers.py mesure`)
- **Verdict n°1** : dès 100 questions résolues. B gagne si (Brier B − Brier A) ≤ −0,01 en moyenne ET si la borne haute de
  l'intervalle à 95 % est sous 0 (rééchantillonnage des questions, 2 000 tirages, graine 20261213).
  Si B gagne : le dossier entre dans le bot, avec relecture indépendante. Sinon : il reste en aide sur la page.
- **Verdict n°2** : dès 50 questions résolues avec un taux de base. C gagne si (Brier C − 0,25) ≤ −0,02 ET borne haute
  sous 0 (même rééchantillonnage). L'écart C − A est rapporté. Si C gagne : le taux de base entre dans le dossier.

## Coût
Gemini gratuit seulement, au plus 30 appels par jour. Rien ne touche Metaculus ni le bot pendant le banc.

## Amendement du 2026-12-13, 20 h 51, avant toute prévision (décision de l'auteur : tout local, validée à 19 h 53)
A et B ne sont plus faites par Gemini mais par le modèle local du serveur, Qwen3 4B Instruct 2507 en Q4_0
(modeles_locaux.py, « ecrivain »), lancé le temps du passage puis arrêté. Aucune prévision n'avait été scellée (banc
suspendu le soir même). Tout le reste est inchangé.
