# 2026-12-07 (accord de l'auteur, 15 h 09) : lecture des pages d'actualité sans flux RSS (lecteur_pages.py) ; titres,
# liens et dates seulement, robots.txt vérifié, une page toutes les 5 secondes. Les titres entrent dans l'index au
# passage suivant de recherche_index. État privé : ~/alphabet/recherche/pages-sans-flux.json.
COMMANDE="uv run python -u lecteur_pages.py"
FICHIERS=""
MESSAGE="pages sans RSS"
DUREE_MAX="20m"
