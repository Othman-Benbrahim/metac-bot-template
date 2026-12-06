# 2026-12-06 (accord de l'auteur, 9 h 13) : carnet des briques de recherche (sources pertinentes par terme et par
# famille, d'après les thèmes des flux, les notes et les sources ajoutées), recalculé chaque nuit. Fichier privé
# ~/alphabet/recherche/briques.json ; puis les catégories de la section « Briques » de la page (briques-categories.json)
# (dérivé des notes : jamais dans le dépôt ; recalculable, donc pas sauvegardé).
COMMANDE="bash serveur/lecteur.sh || true; uv run python -u recherche_briques.py && uv run python -u briques_categories.py"
FICHIERS=""
MESSAGE="briques de recherche"
DUREE_MAX="15m"
