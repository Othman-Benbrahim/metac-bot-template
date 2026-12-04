# Transférée depuis .github/workflows/collecte_meteo.yaml (2026-12-04, lot 2, définition tirée du workflow et relue).
COMMANDE="e=0; uv run python -u collecte_meteo.py || e=1; exit \$e"
FICHIERS="registre/meteo-pluie.csv registre/meteo-points.csv"
MESSAGE="meteo"
DUREE_MAX="30m"
