# Le puits contenait-il le fait décisif ? (procédure de mesure, 2026-11-28)

Décision de l'auteur (28/11, 20 h 30) : mesurer avant de brancher le puits sur la recherche du bot. Rédigé avant
toute issue regardée. Aucun modèle de langue dans le calcul ; la lecture est faite pendant la revue.

## Questions
Les questions Metaculus binaires résolues sur lesquelles le bot a publié, dont la date de prévision est postérieure au
27/11/2026 (le puits n'existe pas avant). Première lecture pendant la revue du lundi 30/11 ; ensuite à chaque revue.

## Procédure, pour chaque question
1. **Requête fixe** : le titre de la question, tel quel, dans `puits.chercher(titre, jusqu = date de la prévision,
   jours = 30, limite = 20)`. Aucun article postérieur à la prévision (pas de regard vers l'avant).
2. **Fait décisif** : écrit en une phrase AVANT de lire les résultats du puits, d'après la résolution de la question
   (ce qui a fait que la réponse est OUI ou NON).
3. **Lecture** des 20 titres et de leurs sources : le fait décisif, ou un signe qui l'annonçait, y figure-t-il ?
   Trois réponses : **oui** (le titre le dit), **indice** (le titre l'annonce sans le dire), **non**.
4. **Comparaison** : le même fait figurait-il dans la recherche réellement utilisée par le bot (`bot-review show …
   --section research`) ? D'où quatre cas : les deux, puits seul, recherche seule, aucun.

## Lecture prévue (sans critère de branchement automatique)
- Le cas qui compte est **« puits seul »** : le puits aurait apporté ce que la recherche n'avait pas. Si ce cas
  apparaît sur au moins 3 questions sur les 20 premières lues, proposition à l'auteur d'un essai en ombre (les liens
  du puits ajoutés à la recherche, prévision scellée à côté de la prévision postée).
- Rapportés aussi : le type de source qui portait le fait (officielle, agence, presse, média d'État), et les
  requêtes ratées faute de langue (titre dans une autre langue que la question).

## Limites déclarées
- Les titres seuls : un fait présent dans le corps d'un article mais pas dans son titre compte « non ».
- La requête est le titre brut : une meilleure requête ferait mieux ; c'est voulu, pour mesurer le minimum.
- Peu de questions au début ; le puits est jeune (collecte complète depuis le 27/11).

Conflit d'intérêts déclaré : la procédure est rédigée par un modèle d'Anthropic.
