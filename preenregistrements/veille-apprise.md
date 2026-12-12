# Essai « veille apprise »

Validé par l'auteur le 2026-12-12 à 6 h 42 (« C'est bon »).

**Question** : un tri appris sur nos tris passés met-il les bons articles en tête mieux que le score par mots-clés actuel
de la veille ?

**Données** : les digests quotidiens depuis le 18 novembre (`veille/semaine-*.md`, une vingtaine de jours, environ 12
entrées par jour) et nos tris dans le projet (`veille-…-tri`). Une entrée est « retenue » si le tri la classe dans À lire,
À retenir, À garder, Retenue, Exploité ou Lus ; « non retenue » sinon (Peut-être, Réserve, Écartés, ou non citée). Ces
étiquettes sont fixées à la main avant tout calcul et la liste est enregistrée.

**Le tri appris** : il repose sur ce qui est écrit dans le digest (mots-clés trouvés, source arXiv, GitHub, Zenodo ou
DAIR, type Zenodo). Il apprend seulement sur les jours précédents, puis classe le jour suivant. Le futur n'est jamais vu.

**Témoin** : l'ordre actuel, le score par mots-clés de la veille.

**Critère, fixé d'avance** : le tri appris gagne si son aire sous la courbe ROC dépasse celle du témoin, avec un
intervalle à 95 % au-dessus de 0 (tirages par jour, 2 000, graine 20261212). Les 5 premiers jours servent seulement à
apprendre.

**Décision** : s'il gagne, la veille trie ses entrées avec ce score, qui se réapprend à chaque nouveau tri. Rien n'est
supprimé, le bas de liste passe juste en « probablement sans intérêt ». Sinon, rien ne change.

**Limite** : les étiquettes sont surtout mes tris, éclairés par les décisions de l'auteur. Le tri appris imite donc ce tri,
avec l'avantage d'arriver déjà fait dans le digest.
