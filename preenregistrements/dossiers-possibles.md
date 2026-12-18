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

## Amendement du 2026-12-15, 11 h 08, avant toute prévision (validé par l'auteur : « Oui, bon on fait ça pour tester »)
Le banc n'a encore fait aucune prévision (panne de date des dossiers, corrigée le 15/12) : rien n'a été vu.
Une simulation (puissance_bancs.py, registre/puissance-bancs.json) montre qu'avec 100 questions le verdict n°1 ne voit un
vrai gain de 0,01 que dans 7 % des cas, et de 0,02 que dans 27 % : un « non » n'aurait presque rien appris.
- **Verdict n°1 (remplace l'ancien)** : dès **250** questions résolues. B gagne si la borne haute de l'intervalle à 95 %
  de (Brier B − Brier A) est sous 0 (même rééchantillonnage, 2 000 tirages, graine 20261213). Avec un écart-type de 0,16
  à 0,19 par question, ce test a environ 84 % de chances de voir un vrai gain de 0,03, la barre retenue par l'auteur
  (gain franc, environ 15 % d'erreur en moins). Lecture d'un « non » : le gain des dossiers est probablement inférieur
  à 0,03, donc pas assez utile pour entrer dans le bot.
- Verdict n°2 inchangé (50 questions ; jugé peu exigeant par la même simulation : atteint dans 94 à 98 % des cas).

## Amendement du 2026-12-18 (validé par l'auteur le 18/12 vers 9 h 20, « Je valide » ; 1 seule prévision scellée à ce jour)
Constat (mesure du 18/12, registre/angle-mort-manifold-2026-12-18.json) : en cinq jours le banc n'a trouvé qu'une
question, car les dossiers ne naissent que des quatre mécanismes des questions possibles (calendrier, attention,
seuil, induction), centrés sur nos séries et nos sources, alors que Manifold parle surtout de sport, d'IA, de cinéma
et de marchés. Correction : un 5ᵉ mécanisme, « fréquence » (questions_possibles.depuis_frequence) : chaque nuit, les
compartiments rattachés (listes de termes validées) par au moins 3 questions des plateformes créées dans les 14 jours
AVANT le jour de la liste, 80 au plus ; mots du dossier = termes qui ont rattaché ces questions + mots-clés du
compartiment. Aucune issue ni cote n'est lue. Le test A de questions-possibles n'est pas touché (il ne compte que
seuil et induction). Dans ce banc : mêmes règles, mêmes verdicts ; l'origine des dossiers trouvés (identifiant
« frequence:… ») est déjà scellée avec chaque prévision et sera rapportée à part, à titre descriptif.
