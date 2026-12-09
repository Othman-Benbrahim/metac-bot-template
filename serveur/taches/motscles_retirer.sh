# 2026-12-09 : retire la colonne de mots-clés de page et l'index séparé si les critères préenregistrés ne tiennent pas
# (preenregistrements/motscles-pages.md). Lancé à la main, sur décision.
COMMANDE="uv run python -u mise_au_point/motscles_pages.py retirer"
FICHIERS=""
MESSAGE="retrait des mots-clés de page"
DUREE_MAX="10m"
