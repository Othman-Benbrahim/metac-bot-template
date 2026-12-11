# 2026-12-11 (préenregistrement marches-humeur validé par l'auteur à 7 h 24) : pluie à New York et Tokyo (NOAA GHCN),
# NASDAQ, Nikkei et S&P 500 (FRED) depuis 1990, matchs de l'équipe du Japon. Voir collecte_marches_humeur.py.
COMMANDE="uv run python -u collecte_marches_humeur.py"
FICHIERS="registre/humeur-meteo.csv registre/humeur-indices.csv registre/humeur-japon-matchs.csv registre/humeur-japon-tirs.csv"
MESSAGE="donnees marches-humeur"
DUREE_MAX="20m"
