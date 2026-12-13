# 2026-12-06 (accord de l'auteur, 9 h 13) : carnet des briques de recherche (sources pertinentes par terme et par
# famille, d'après les thèmes des flux, les notes et les sources ajoutées), recalculé chaque nuit. Fichier privé
# ~/alphabet/recherche/briques.json ; puis les catégories de la section « Briques » de la page (briques-categories.json)
# (dérivé des notes : jamais dans le dépôt ; recalculable, donc pas sauvegardé).
COMMANDE="bash serveur/lecteur.sh || true; uv run python -u recherche_briques.py && uv run python -u briques_categories.py && uv run python -u questions_probables.py && uv run python -u questions_possibles.py"
FICHIERS="registre/questions-probables registre/questions-possibles"
# 2026-12-13 (proposition n°1 de l'auteur) : puis la liste étendue des questions possibles (seuil, induction, pistes).
# 2026-12-06, 20 h 06 : puis pics d'attention (attention.json, privé) et liste des questions probables (publique).
MESSAGE="briques de recherche"
DUREE_MAX="30m"
