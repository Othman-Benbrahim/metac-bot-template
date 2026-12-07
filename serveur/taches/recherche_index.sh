# 2026-12-05 (décision de l'auteur) : index de recherche de nos sources (titres, liens, dates), hors dépôt, mis à jour
# chaque heure pour la page de recherche de la carte.
COMMANDE="uv run python -u recherche_index.py && uv run python -u recherche_hybride.py vecteurs 15000"
FICHIERS=""
# 2026-12-07 : puis les vecteurs des nouveaux titres (recherche hybride, par tranches de 15 000).
MESSAGE="index de recherche"
DUREE_MAX="25m"
