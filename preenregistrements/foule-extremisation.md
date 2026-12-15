# Foule de modèles et extrémisation (préenregistrement)

Écrit le 2026-12-15 vers 11 h 41, avant toute prévision. **Validé par l'auteur le 2026-12-15 à 11 h 42** (« Oui »).
Origine : comparaison avec les méthodes des superprévisionnistes (document « Méthodes des superprévisionnistes comparées
aux nôtres », 15/12) ; l'auteur a choisi les tests 3 et 4, avec les mesures 1 et 2 (11 h 40 : « Oui »).

## Questions
- Questions oui/non de Manifold créées depuis le jour du lancement, relevées par questions_externes.py (titres et dates
  seulement, jamais les cotes), sans les titres « bruit » (qe.bruit) ; au plus 20 par jour, dans l'ordre du relevé.
- Pas besoin de dossier : ce banc est indépendant du banc des dossiers (même source de questions, autres bras).
- Issue : oui ou non à la résolution sur Manifold ; une question annulée ou résolue autrement est retirée et comptée.

## Prévisions (scellées le jour même, jamais revues)
- Même consigne que le bras A du banc des dossiers (le modèle seul, sans dossier, sans cote ni prévision de foule).
- Q : Qwen3-4B-Instruct-2507 (modèle local « écrivain ») ; G : Gemma 3 4B (modèle local « relecteur »).
- M : moyenne de Q et G (sur l'échelle des probabilités).
- E : M extrémisée sur l'échelle logit, logit(E) = 1,3 × logit(M). Le facteur 1,3 est fixé ici, sans réglage après
  coup : la littérature extrémise d'autant plus que les avis sont nombreux et indépendants ; avec deux modèles de même
  taille, une valeur prudente.
- Toutes les probabilités bornées à [0,01 ; 0,99]. Une réponse illisible est écrite comme échec et la question n'entre
  pas dans le calcul (comptée à part).

## Contrôles d'intégrité (fixés ici, passés automatiquement avant chaque verdict, quel que soit le résultat)
1. Chaque prévision est datée avant la date de résolution de sa question.
2. Aucune question en double.
3. Échecs de modèle sous 20 % des questions scellées.
4. Seules les issues oui/non entrent ; les autres sont comptées.
Un contrôle qui échoue rend le calcul invalide (publié comme tel, sans verdict).

## Verdicts (un seul passage chacun)
- **Test 3, foule de modèles** : dès 250 questions résolues, M gagne contre Q si la borne haute de l'intervalle à 95 % de
  (Brier M − Brier Q) est sous 0 (rééchantillonnage des questions, 2 000 tirages, graine 20261215).
- **Test 4, extrémisation** : sur les mêmes questions, E gagne contre M si la borne haute de l'intervalle à 95 % de
  (Brier E − Brier M) est sous 0 (même rééchantillonnage).
- Lecture d'un « non » : le gain est probablement inférieur à 0,03 (puissance d'environ 84 % pour un vrai gain de 0,03
  avec un écart-type de 0,16 par question, puissance_bancs.py ; plus encore ici, car les bras comparés sont corrélés).
- Rapportés sans verdict : Brier de G, et écart G − Q.

## Mesures sans verdict (mesures 1 et 2)
- Penchant vers le « oui » : dès 50 questions résolues, probabilité moyenne de Q et de G moins la part réelle des
  « oui », avec un intervalle à 95 % (même rééchantillonnage). Une correction ne serait testée que par un nouveau
  préenregistrement.
- Arrondi : dès les premières prévisions, part des probabilités de Q et de G qui tombent sur un multiple de 0,05, et sur
  un multiple de 0,1.

## Suite
- Si E gagne : un préenregistrement à part pour appliquer l'extrémisation à la moyenne AB du bot (rien ne touche le bot
  pendant ce banc).
- Coût : modèles locaux du serveur seulement ; aucune donnée ni question Metaculus.

## Précisions avant la première prévision (2026-12-15, relecture indépendante)
Elles précisent l'application, sans changer les bras, les seuils ni les critères :
- Une question qui ferme le jour même, ou déjà résolue au moment de sceller (état lu sur Manifold, jamais les cotes),
  n'est pas prise ; le contrôle 1 compare l'heure exacte de la prévision et l'heure de résolution (à défaut, de
  fermeture) ; une résolution sans aucune date fait échouer le contrôle 1.
- Une panne de modèle (serveur local qui ne démarre pas) n'est pas une « réponse illisible » : rien n'est scellé ce
  jour-là et les questions restent candidates pendant leurs 3 jours.
- L'arrondi est mesuré sur la probabilité telle que le modèle l'a donnée, avant les bornes.
- Un verdict rendu (ou un calcul invalide) est figé d'un bloc avec ses contrôles et la liste des questions ; il n'est
  plus jamais recalculé.
